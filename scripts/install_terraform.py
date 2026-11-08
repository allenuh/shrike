"""Install only the approved checksummed Terraform binary into an ignored local directory."""

import hashlib
import io
import json
import os
import urllib.request
import zipfile
from pathlib import Path


def main() -> None:
    config = json.loads(Path("infra/tools/versions.json").read_text())["terraform"]
    platform = "windows" if os.name == "nt" else "linux"
    version = config["version"]
    url = f"https://releases.hashicorp.com/terraform/{version}/terraform_{version}_{platform}_amd64.zip"
    with urllib.request.urlopen(url, timeout=60) as response:
        data = response.read(100000000)
    if hashlib.sha256(data).hexdigest() != config[platform + "_amd64_sha256"]:
        raise ValueError("Terraform checksum mismatch")
    directory = Path(".cache/phase9/tools")
    directory.mkdir(parents=True, exist_ok=True)
    name = "terraform.exe" if os.name == "nt" else "terraform"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        content = archive.read(name)
    target = directory / name
    target.write_bytes(content)
    target.chmod(0o755)
    print("Verified Terraform " + version)


if __name__ == "__main__":
    main()
