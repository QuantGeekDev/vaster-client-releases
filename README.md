# Vaster client downloads

Download the renter CLI or Python SDK from the [versioned releases](https://github.com/QuantGeekDev/vaster-client-releases/releases).

## Renter CLI 0.2.0

This release supports Windows x64 and Linux x86_64 with glibc. Native installation was exercised on Windows x64 and Debian 12 x86_64. The CLI uses renter API protocol 1. Its recipe checker can run offline.

Use Python 3 with the `cryptography` package installed. Download this repository's versioned `install.py` from the commit linked in the release notes. Choose an installation directory you own.

```sh
python install.py --version 0.2.0 --directory ./vaster-bin
```

The installer verifies the release manifest with Vaster's renter-client ECDSA P-256 key, checks the platform, archive and executable hashes, then checks the executable version before installation. The public key SHA-256 fingerprint over DER SubjectPublicKeyInfo is `750e098e3be9e5bd992c0e8a31ca1e43f4aeaba1928b99f0936f575efc7b21e1`. [Renter-client public key](renter-client-public.pem)

## Earlier releases and Python SDK

Earlier CLI versions use Python 3 and Cosign 3. Their manifests are verified against the versioned `QuantGeekDev/vaster-host/.github/workflows/client-release.yml` workflow. SDK releases include `install_sdk.py` for Python 3.11+ and a `hello.py` example. The SDK signer is the versioned `QuantGeekDev/vaster-control/.github/workflows/python-client.yml` workflow. Both workflows use the GitHub Actions OIDC issuer.

Keep API keys out of command arguments, public issues and logs. [Client documentation](https://vaster.cloud/docs/clients/install)
