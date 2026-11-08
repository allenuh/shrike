# ADR 0008: optional private AWS deployment

Status: accepted for configuration/local verification, 2026-11-07.

The user approved the Phase 9 topology: us-east-1, private Fargate API/web/worker/
dispatcher, single-AZ RDS PostgreSQL and non-clustered ElastiCache Redis, one NAT,
and one private EC2 scanner runner. This authorizes configuration, dependency
tooling and local mocked validation, not provisioning, terraform apply, account
bootstrap, paid deployment or live GitHub/model calls. The approved exception to
AGENTS.md covers pinned trusted Shrike AWS/OTel/Terraform/build/test packages;
analyzed repository dependencies, hooks and source remain untrusted and inert.

Fargate cannot host the existing nested Docker scanner isolation. Keep the worker
on Fargate and add an Analyzer adapter that exchanges bounded expiring S3 objects
with a fixed versioned SSM document on a private EC2 host. Only this trusted host
controls Docker. Its scan containers retain no network/mounts/credentials, a
read-only root, non-root UID and fixed resource/policy bounds. The host receives
no GitHub/database/model credentials. No scanner HTTP microservice is introduced.
An explicit deadline-aware analyzer boundary preserves worker fences/deadlines.
Source is deleted after scans; scheduled cleanup and lifecycle rules cover crashes.

Keep PostgreSQL outbox/leases/generations authoritative. Managed Redis is a
single node with TLS verification, IAM credentials refreshed on connections,
cluster mode off and noeviction. Existing local password Redis remains supported.
Fargate's 120-second stop ceiling is shorter than the 180-second review deadline;
force-terminated attempts recover through existing leases, never reset counters.

Next.js retains its server-only BFF. One public ALB routes fixed web/API hosts;
tasks/databases/cache/scanner have no public IPs. TLS proxies encrypt target hops
(ALB does not validate target certificates); security groups enforce their origin.
Separate task/execution/CI/bootstrap/migration roles minimize authority. Terraform
creates secret metadata only; secret values are populated outside Terraform.

Cloud and telemetry select explicit opt-in settings. Automatic AI stays mock-only;
publication remains independently disabled. OTel emits allowlisted content-free
spans/metrics. CI has no AWS credentials; manual protected OIDC workflows publish
immutable images and deploy existing infrastructure. No workflow applies Terraform.
Terraform owns infrastructure; CI owns release revisions/desired service counts.
Expand-only migrations precede rollouts; rollback restores images, never destroys
data or rolls back accounting. State, database and final snapshots are protected.

Tradeoffs: roughly $205-270/month at low traffic, single-AZ/NAT/scanner failure
domains, scanner-host patching and startup/SSM latency, no production availability
claim. No schema migration is required for this phase. Real AWS IAM, TLS/DNS,
managed Redis, alarms and deployment/recovery require separately approved cloud
verification. Keep Phase 9 incomplete until that evidence exists.
