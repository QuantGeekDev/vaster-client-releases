"""User-local signed installer. Requires Python 3. The 0.2.0 release uses cryptography; earlier releases use Cosign 3.

Usage: python install.py --version 0.1.3 [--directory PATH] [--update]
No privileged supplier service, Docker, profile, request or private key is changed.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import tempfile
import urllib.request
from urllib.parse import urlsplit
from uuid import uuid4
import zipfile
from functools import wraps

REPOSITORY = "QuantGeekDev/vaster-client-releases"
SOURCE_REPOSITORY = "QuantGeekDev/vaster-host"


def serialized_install(operation):
    @wraps(operation)
    def execute(version,directory,update=False):
        directory=Path(directory).absolute()
        directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        if any(path.is_symlink() for path in (directory,*directory.parents)):
            raise ValueError("Install path cannot contain symlinks.")
        if os.name=="posix":
            info=directory.stat()
            if info.st_uid!=os.getuid() or info.st_mode&0o022:
                raise ValueError("Install directory must be user-owned and not writable by other users.")
        lock=directory/".vasterctl-install.lock"
        fd=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        try:
            os.write(fd,str(os.getpid()).encode());os.fsync(fd)
            return operation(version,directory,update)
        finally:
            os.close(fd);lock.unlink()
    return execute


def target():
    machine = platform.machine().lower()
    values = {("Linux", "x86_64"): "x86_64-unknown-linux-gnu", ("Linux", "aarch64"): "aarch64-unknown-linux-gnu",
              ("Darwin", "arm64"): "aarch64-apple-darwin", ("Windows", "amd64"): "x86_64-pc-windows-msvc"}
    if (platform.system(), machine) not in values:
        raise ValueError("No qualified client release for this OS/architecture.")
    return values[platform.system(), machine]


# Only these release coordinates use the independent renter signing key.
KEY_SIGNED_RELEASES = {tag: {"x86_64-unknown-linux-gnu", "x86_64-pc-windows-msvc"}
                       for tag in ("client-v0.2.0", "client-v0.2.1")}
RENTER_PUBLIC_KEY = b"""-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEFe7W0H0HyaX/Cxr25XUUl/KKYXmX
JKmVAMEfUudnwMstWq9z5KDBf0BXNqA7i8UDqkwdd5hkANo31679lNsVqw==
-----END PUBLIC KEY-----
"""


def verify_renter_manifest(document, signature):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
    except ImportError:
        raise SystemExit("Install the Python cryptography package to verify this renter release.") from None
    key = serialization.load_pem_public_key(RENTER_PUBLIC_KEY)
    try:
        key.verify(signature, document, ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError):
        raise ValueError("Invalid renter release signature.") from None


def download(url, maximum):
    # Only public release assets, no API key or ambient proxy credentials.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=30) as response:
        if response.status != 200 or urlsplit(response.url).scheme != "https":
            raise ValueError("Unexpected release response.")
        data = response.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("Release asset exceeds its bound.")
    return data


@serialized_install
def install(version, directory, update=False):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Use an explicit release version.")
    tag = "client-v" + version
    name = "vaster-client-" + target()
    base = f"https://github.com/{REPOSITORY}/releases/download/{tag}/"
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=True)
    if any(path.is_symlink() for path in (directory, *directory.parents)):
        raise ValueError("Install path cannot contain symlinks.")
    if os.name == "nt" and any(path.stat().st_file_attributes & 0x400 for path in (directory, *directory.parents)):
        raise ValueError("Install path cannot contain reparse points.")
    filename = "vasterctl.exe" if os.name == "nt" else "vasterctl"
    destination = directory / filename
    if destination.is_symlink() or (destination.exists() and not destination.is_file()):
        raise ValueError("Install destination must be a regular file.")
    if destination.exists() and not update:
        raise ValueError("Existing executable preserved; use --update explicitly.")
    if tag in KEY_SIGNED_RELEASES and target() not in KEY_SIGNED_RELEASES[tag]:
        raise SystemExit("This release has no native qualification for this platform.")
    if tag not in KEY_SIGNED_RELEASES and not shutil.which("cosign"):
        raise ValueError("Install Cosign 3 first, or manually verify the release manifest.")
    with tempfile.TemporaryDirectory(prefix="vaster-client-verify-") as temporary:
        temporary = Path(temporary)
        manifest_file = temporary / "manifest.json"
        manifest_file.write_bytes(download(base + name + ".json", 65536))
        if tag in KEY_SIGNED_RELEASES:
            verify_renter_manifest(manifest_file.read_bytes(), download(base + name + ".sig", 128))
        else:
            bundle = temporary / "bundle.json"
            bundle.write_bytes(download(base + name + ".sigstore.json", 1_048_576))
            identity = f"https://github.com/{SOURCE_REPOSITORY}/.github/workflows/client-release.yml@refs/tags/{tag}"
            result = subprocess.run(["cosign", "verify-blob", "--bundle", str(bundle), "--certificate-identity", identity,
                                     "--certificate-oidc-issuer", "https://token.actions.githubusercontent.com", str(manifest_file)], capture_output=True, timeout=60)
            if result.returncode:
                raise ValueError("Release signature/identity verification failed; executable preserved.")
        manifest = json.loads(manifest_file.read_bytes())
        if manifest.get("schema") != 1 or manifest.get("protocol") != 1 or manifest.get("target") != target() or manifest.get("tag") != tag or manifest.get("archive") != name + ".zip" or manifest.get("executable") != filename:
            raise ValueError("Release target/protocol/version mismatch.")
        archive = download(base + name + ".zip", 100_000_000)
        if hashlib.sha256(archive).hexdigest() != manifest["archive_sha256"]:
            raise ValueError("Archive integrity check failed.")
        with zipfile.ZipFile(io.BytesIO(archive)) as package:
            if package.namelist() != [filename] or package.getinfo(filename).file_size > 150_000_000:
                raise ValueError("Unexpected archive contents.")
            binary = package.read(filename)
        if hashlib.sha256(binary).hexdigest() != manifest["executable_sha256"]:
            raise ValueError("Executable integrity check failed.")
    stage = directory / (".vasterctl-" + str(uuid4()) + (".exe" if os.name == "nt" else ".partial"))
    fd = os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o700)
    with os.fdopen(fd, "wb") as file:
        file.write(binary)
        file.flush()
        os.fsync(file.fileno())
    os.chmod(stage, stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
    checked = subprocess.run([str(stage), "--version"], capture_output=True, timeout=10)
    if checked.returncode or checked.stdout.strip() != ("vasterctl " + version).encode("ascii"):
        raise ValueError("Candidate executable failed its version check; previous executable preserved.")
    backup = None
    if destination.exists():
        backup = directory / ("vasterctl.previous-" + str(uuid4()) + (".exe" if os.name == "nt" else ""))
        shutil.copy2(destination, backup)
    try:
        os.replace(stage, destination)
    except OSError:
        raise ValueError("Atomic update failed (possibly a running Windows executable); previous file and recovery stage preserved.") from None
    print(json.dumps(dict(installed=str(destination), source_revision=manifest["source_revision"], tag=tag, backup=str(backup) if backup else None)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--directory", default=str(Path.home() / ".local/bin"))
    parser.add_argument("--update", action="store_true")
    options = parser.parse_args()
    try:
        install(options.version, options.directory, options.update)
    except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile):
        raise SystemExit("Client installation failed; existing executable and private account state preserved. Inspect verified release assets/manual recovery instructions.") from None
