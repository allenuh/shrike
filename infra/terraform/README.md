# Optional AWS configuration

Configuration/local validation is authorized. **No apply, bootstrap, image push,
paid deployment or cloud spending has been authorized or performed.** Follow the
[deployment runbook](../../docs/runbooks/aws-deployment.md) and obtain separate
approval before using the operator procedures there.

| Root/module | Ownership |
| --- | --- |
| `bootstrap` | Protected state/assets S3 buckets, immutable ECR repositories, GitHub OIDC provider/reference, separate publish/deploy roles |
| `environments/demo`, `environments/production` | Separate accounts/parameters/state keys; both use the approved small private us-east-1 profile |
| `modules/network` | Two-AZ public/app/data subnets, one NAT, S3 gateway endpoint, service-specific security groups |
| `modules/data` | Single-AZ encrypted PostgreSQL 17, Redis OSS 7.1 TLS/IAM/noeviction, secret metadata |
| `modules/runtime` | Four Fargate services, HTTPS ingress/proxies, task/execution roles, bootstrap/migration definitions |
| `modules/scanner` | One private EC2 scanner/ASG, fixed versioned SSM document, expiring S3 input/results, cleanup Lambda/schedule |
| `modules/observability` | Logs, dashboard, alarms, encrypted SNS and $200/$250 budget notifications |

Terraform 1.17.1 and AWS provider 6.72.0 are pinned. Each root has a committed
provider lockfile covering Linux/Windows AMD64. Examples contain placeholders,
never credentials. Real `.tfvars`, backend configuration, state and saved plans
are ignored; keep them in restricted operator storage. Native S3 locking uses
`use_lockfile = true`; no DynamoDB table or long-lived AWS keys are required.

Local checks (initial trusted tool/provider downloads require registry access):

```powershell
uv --cache-dir .cache/uv sync --locked --all-packages --all-extras
uv --cache-dir .cache/uv run --locked python scripts/install_terraform.py
uv --cache-dir .cache/uv run --locked python scripts/terraform_checks.py --terraform .cache/phase9/tools/terraform.exe
```

On Linux use `.cache/phase9/tools/terraform`. The checker runs formatting,
backend-disabled initialization, provider-schema validation and **mocked plans**
for all roots. It removes inherited AWS/TF variable settings and disables EC2
credential discovery. It never runs apply or a real account plan.

ECS services start with desired count zero; **the rest of an applied environment
still incurs costs**. Release automation owns service task revisions/counts;
Terraform ignores those two fields. Changing `runtime_enabled` later does not
stop an existing service. Infrastructure/container-policy changes need a reviewed
Terraform plan and then an explicit release. Scanner code, image and SSM document
versions remain Terraform-owned and require an explicit reviewed infrastructure
update; application release automation does not silently replace the host agent.

Mock validation cannot establish AWS authorization, regional availability,
account quotas, target TLS/DNS, AMI/user-data behavior or availability. See the
[cost model](../../docs/AWS_COSTS.md), [architecture](../../docs/ARCHITECTURE.md),
and [ADR 0008](../../docs/adr/0008-optional-aws-deployment.md).
