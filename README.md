# Vaster client downloads

Download the renter CLI or Python SDK from the [versioned releases](https://github.com/QuantGeekDev/vaster-client-releases/releases).

## Renter CLI 0.2.1

This release supports Windows x64 and Linux x86_64 with glibc. Native installation was exercised on Windows x64 and Debian 12 x86_64. The CLI uses renter API protocol 1. Use `vasterctl show --help` to find price history, supplier market trends, machine and instance metrics, and payment records. Use `vasterctl billing --help` for funding, checkout and autobilling. Its recipe checker can run offline.

Use Python 3 with the `cryptography` package installed. Download this repository's versioned `install.py` from the commit linked in the release notes. Choose an installation directory you own.

```sh
python install.py --version 0.2.1 --directory ./vaster-bin
```

The installer verifies the release manifest with Vaster's renter-client ECDSA P-256 key, checks the platform, archive and executable hashes, then checks the executable version before installation. The public key SHA-256 fingerprint over DER SubjectPublicKeyInfo is `750e098e3be9e5bd992c0e8a31ca1e43f4aeaba1928b99f0936f575efc7b21e1`. [Renter-client public key](renter-client-public.pem)

## Python SDK 0.1.0a5

This version adds supplier price history and market trends, machine and instance metrics, paginated usage, and recoverable funding and autobilling requests. Python 3.11+ runs the SDK. With Python and the `cryptography` package available for verification, use the installer pinned in the SDK release notes.

```sh
python install_sdk.py --version 0.1.0a5 --directory ./vaster-wheels
python -m pip install --no-index --no-deps ./vaster-wheels/vaster_gpu-0.1.0a5-py3-none-any.whl
```

The SDK signing key has DER SubjectPublicKeyInfo SHA-256 `fc07b8cc3c38d207de29ac1f83013342ab8cbc82028112a964ce4aba9c1a232c`. [Python SDK public key](python-sdk-public.pem)

## Earlier releases

CLI 0.2.0 and SDK 0.1.0a4 use the signing keys above. CLI releases through 0.1.3 use Python 3 and Cosign 3. Their manifests are verified against the versioned `QuantGeekDev/vaster-host/.github/workflows/client-release.yml` workflow. SDK releases through 0.1.0a3 include `install_sdk.py` for Python 3.11+ and a `hello.py` example. Their SDK signer is the versioned `QuantGeekDev/vaster-control/.github/workflows/python-client.yml` workflow. Both workflows use the GitHub Actions OIDC issuer.

Keep API keys out of command arguments, public issues and logs. [Client documentation](https://vaster.cloud/docs/clients/install)
