# AWS private MVP cost model

Planning estimate, reviewed 2026-11-07. **No cloud resources were deployed; no
AWS bill, production throughput or cloud performance was measured.** Assumptions:
us-east-1, 730 hours/month, Linux x86 On-Demand, low traffic, no credits, tax or
Savings Plans. Demo and production are separate copies; deploying both roughly
doubles idle costs. Current regional SKUs must be confirmed before provisioning.

| Driver | Calculation / allowance per month (USD) |
| --- | --- |
| Four Fargate tasks | 2.25 vCPU × $0.04048/hour + 4.5 GiB × $0.004445/hour, ×730 ≈ **$81** |
| ALB | $0.0225/hour ×730 ≈ **$16**, plus LCU usage |
| One NAT gateway | $0.045/hour ×730 ≈ **$33**, plus $0.045/GiB processing |
| Public IPv4 | Minimum two ALB addresses + one NAT address, $0.005/hour ×3×730 ≈ **$11** |
| RDS | db.t4g.small Single-AZ +20 GiB gp3: **$25–40 allowance** |
| Redis OSS | cache.t4g.micro single node: **$12–25 allowance** |
| Scanner | t3.small +12 GiB encrypted gp3: **$16–25 allowance** |
| Operations | Logs/metrics/traces, SNS/KMS key, Secrets Manager, S3, Lambda, Route53/light transfer: **$10–30 allowance** |
| Total | Approximately **$205–270/month**, including rounded allowances |

The first four rates come from published [Fargate](https://aws.amazon.com/fargate/pricing/),
[load balancer](https://aws.amazon.com/elasticloadbalancing/pricing/) and
[VPC](https://aws.amazon.com/vpc/pricing/) pricing. The other rows are budgeting
allowances, **not verified regional SKU quotes**. Consult the
[AWS calculator](https://calculator.aws/) with actual account/region selections
before approval. One customer-managed alert-encryption key adds its key charge
and requests within the operations allowance. Standard ACM certificates attached
to the ALB and the S3 gateway endpoint have no separate hourly charge.

Cost can exceed this range: ALB LCUs/additional addresses, NAT/Internet transfer,
rolling task overlap, RDS/T3 CPU credits, storage autoscaling to 40 GiB, retained
snapshots, ECR releases, logs/traces and multiple environments. No autoscaling of
application tasks or redundant database/cache/scanner capacity is enabled.
Container task memory includes sidecars; worker concurrency and scanner slots
remain two. Logs retain 14 days; scanner source/result objects are deleted after
use, swept every 5 minutes and lifecycle-expired after 1 day (lifecycle is not an
immediate deletion guarantee). State/releases are protected and retained.

Terraform creates a $250 monthly budget with actual-cost notifications above
80%/100% ($200/$250). These are delayed alerts, **not spending caps**. Activate the
`Environment` user cost-allocation tag in Billing, confirm SNS subscriptions and
test delivery; otherwise tagged-budget coverage/notifications are not established.
Budget notifications remain independent of CloudWatch `alerts_enabled`.

Desired count zero saves application Fargate usage only. RDS, Redis, NAT, ALB,
scanner and storage continue billing. Use the reviewed teardown procedure in the
[runbook](runbooks/aws-deployment.md) to remove capacity, preserving required
state, snapshots and the cumulative AI ledger. Revisit costs after the first
approved deployment using measured billing/traffic rather than these allowances.
