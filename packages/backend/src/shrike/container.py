"""Trusted container entry points and local process health; never a source runner."""

import json
import os
import sys
import time
from pathlib import Path
from urllib.request import urlopen


def main() -> None:
    command = sys.argv[1] if len(sys.argv) == 2 else ""
    if command == "health":
        service = os.environ.get("SHRIKE_SERVICE", "")
        if service == "api":
            with urlopen("http://127.0.0.1:8000/health/live", timeout=2) as response:
                assert response.status == 200
        else:
            stamp = float(Path("/run/shrike-health/heartbeat").read_text())
            assert time.time() - stamp < 90
        return
    if command == "key-init":
        value = os.environ.pop("SHRIKE_GITHUB_APP_PEM", "")
        if not 1 <= len(value.encode()) <= 65536:
            raise ValueError("Signing key unavailable")
        path = Path("/run/shrike-secrets/github.pem")
        path.parent.mkdir(exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w") as handle:
            handle.write(value)
        return
    if command == "tls-init":
        from datetime import UTC, datetime, timedelta

        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID

        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "shrike.internal")])
        now = datetime.now(UTC)
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(days=30))
            .sign(key, hashes.SHA256())
        )
        values = {
            "key.pem": key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ),
            "cert.pem": cert.public_bytes(serialization.Encoding.PEM),
        }
        for name, content in values.items():
            descriptor = os.open(
                "/run/shrike-tls/" + name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
            )
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(content)
        return
    if command == "wait-secrets":
        # Operator preflight prints status only, never secret values.
        from shrike.config import Settings

        Settings()
        print(json.dumps({"configuration": "valid"}))
        return
    raise ValueError("Unknown container operation")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Shrike container operation failed", file=sys.stderr)
        sys.exit(1)
