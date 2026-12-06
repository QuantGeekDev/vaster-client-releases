"""Download a signature-verified SDK wheel. Installation is a separate pip command."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request


SDK_KEY_TAGS = {"sdk-v0.1.0a4", "sdk-v0.1.0a5"}
SDK_PURPOSE = "vaster-python-renter-sdk-release-v1"
SDK_PUBLIC_KEY = b"""-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEvhfL3OwmM6mELyYHDP+aETk5umlk
Gfy+ival3fat4LLDETVznie1RB5iyn9eS0WLaWY3vi87oSsza13P5edU1Q==
-----END PUBLIC KEY-----
"""


def verify_sdk_manifest(document, signature):
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
    except ImportError:
        raise SystemExit("Install cryptography to verify the SDK release manifest.") from None
    key = serialization.load_pem_public_key(SDK_PUBLIC_KEY)
    try:
        key.verify(signature, document, ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError):
        raise ValueError("Invalid Python SDK release signature") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:a\d+)?", args.version):
        parser.error("Use an exact SDK version.")
    tag = "sdk-v" + args.version
    base = "https://github.com/QuantGeekDev/vaster-client-releases/releases/download/" + tag + "/"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def fetch(name, maximum):
        with opener.open(base + name, timeout=30) as response:
            if response.status != 200 or not response.url.startswith("https://"):
                raise ValueError("Unexpected release response")
            data = response.read(maximum + 1)
        if len(data) > maximum:
            raise ValueError("Oversized release asset")
        return data

    with tempfile.TemporaryDirectory(prefix="vaster-sdk-verify-") as temporary:
        root = Path(temporary)
        manifest = root / "release.json"
        manifest.write_bytes(fetch("release.json", 65536))
        if tag in SDK_KEY_TAGS:
            verify_sdk_manifest(manifest.read_bytes(), fetch("release.sig", 128))
        else:
            bundle = root / "release.sigstore.json"
            bundle.write_bytes(fetch("release.sigstore.json", 1048576))
            identity = "https://github.com/QuantGeekDev/vaster-control/.github/workflows/python-client.yml@refs/tags/" + tag
            subprocess.run(["cosign", "verify-blob", "--bundle", str(bundle), "--certificate-identity", identity,
                            "--certificate-oidc-issuer", "https://token.actions.githubusercontent.com", str(manifest)],
                           check=True, timeout=60, capture_output=True)
        metadata = json.loads(manifest.read_bytes())
        if tag in SDK_KEY_TAGS and (metadata.get("purpose") != SDK_PURPOSE or metadata.get("tag") != tag):
            raise ValueError("Unexpected SDK release identity")
        expected = "vaster_gpu-" + args.version + "-py3-none-any.whl"
        if metadata.get("schema") != 1 or metadata.get("protocol") != 1 or metadata.get("version") != args.version or metadata.get("wheel") != expected:
            raise ValueError("Release version or protocol mismatch")
        if not re.fullmatch(r"[0-9a-f]{40}", metadata.get("source_revision", "")):
            raise ValueError("Missing immutable source identity")
        wheel = fetch(expected, 5000000)
        if hashlib.sha256(wheel).hexdigest() != metadata.get("sha256"):
            raise ValueError("Wheel checksum mismatch")
    directory = args.directory.absolute()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(p.is_symlink() for p in (directory, *directory.parents)):
        raise ValueError("Download path must not contain links")
    # Exclusive creation preserves any existing download; no code has run from the wheel.
    fd = os.open(directory / expected, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as output:
        output.write(wheel)
        output.flush()
        os.fsync(output.fileno())
    print(json.dumps({"verified_wheel": str(directory / expected), "sha256": metadata["sha256"],
                      "source_revision": metadata["source_revision"]}))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError):
        raise SystemExit("SDK download/verification failed. No package was installed; existing files were preserved.") from None
