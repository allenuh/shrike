"""Download the pinned upstream workflow checker, verifying its published SHA-256."""

import hashlib
import io
import json
import os
import tarfile
import urllib.request
import zipfile
from pathlib import Path


def main() -> None:
    config = json.loads(Path("infra/tools/versions.json").read_text())["actionlint"]
    platform = "windows" if os.name == "nt" else "linux"
    version = config["version"]
    suffix = "zip" if os.name == "nt" else "tar.gz"
    url = (
        f"https://github.com/rhysd/actionlint/releases/download/v{version}/"
        f"actionlint_{version}_{platform}_amd64.{suffix}"
    )
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(20000000)
    if hashlib.sha256(data).hexdigest() != config[platform + "_amd64_sha256"]:
        raise ValueError("Workflow checker checksum mismatch")
    name = "actionlint.exe" if os.name == "nt" else "actionlint"
    if suffix == "zip":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            content = archive.read(name)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
            member = tar.extractfile(name)
            if member is None:
                raise ValueError("Workflow checker missing")
            content = member.read()
    target = Path(".cache/phase9/tools") / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    target.chmod(0o755)
    print("Verified actionlint " + version)


if __name__ == "__main__":
    main()
