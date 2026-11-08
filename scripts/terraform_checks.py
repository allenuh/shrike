"""Local/mock Terraform verification only. Intentionally contains no apply command."""

import argparse
import os
import subprocess
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--terraform", default="terraform")
    args = parser.parse_args()
    executable = (
        str(Path(args.terraform).resolve()) if Path(args.terraform).exists() else args.terraform
    )
    env = {
        key: value for key, value in os.environ.items() if not key.startswith(("AWS_", "TF_VAR_"))
    }
    env.update(AWS_EC2_METADATA_DISABLED="true", TF_IN_AUTOMATION="true", CHECKPOINT_DISABLE="1")
    commands = [[executable, "fmt", "-check", "-recursive", "infra/terraform"]]
    for root in ("bootstrap", "environments/demo", "environments/production"):
        prefix = [executable, "-chdir=infra/terraform/" + root]
        commands.extend(
            [
                prefix + ["init", "-backend=false", "-input=false", "-lockfile=readonly"],
                prefix + ["validate", "-no-color"],
            ]
        )
        commands.append(prefix + ["test", "-no-color"])
    for command in commands:
        if subprocess.run(command, env=env, check=False, timeout=300).returncode:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
