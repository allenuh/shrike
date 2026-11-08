# Every run uses plan + a mock provider: no AWS API call or resource creation.
mock_provider "aws" {
  override_during = plan
  mock_resource "aws_iam_role" { defaults = { arn = "arn:aws:iam::000000000000:role/shrike-production-synthetic" } }
  mock_resource "aws_iam_instance_profile" { defaults = { arn = "arn:aws:iam::000000000000:instance-profile/shrike-production-scanner" } }
  mock_resource "aws_cloudwatch_log_group" { defaults = { arn = "arn:aws:logs:us-east-1:000000000000:log-group:shrike-production" } }
  mock_resource "aws_s3_bucket" { defaults = { arn = "arn:aws:s3:::shrike-production-synthetic" } }
  mock_resource "aws_ecs_cluster" { defaults = { arn = "arn:aws:ecs:us-east-1:000000000000:cluster/shrike-production" } }
  mock_resource "aws_secretsmanager_secret" { defaults = { arn = "arn:aws:secretsmanager:us-east-1:000000000000:secret:shrike-production/synthetic-abc123" } }
  mock_resource "aws_db_instance" { defaults = { master_user_secret = [{ secret_arn = "arn:aws:secretsmanager:us-east-1:000000000000:secret:rds-synthetic-abc123", secret_status = "active", kms_key_id = "arn:aws:kms:us-east-1:000000000000:key/11111111-1111-1111-1111-111111111111" }] } }
  mock_resource "aws_acm_certificate" {
    defaults = {
      arn = "arn:aws:acm:us-east-1:000000000000:certificate/11111111-1111-1111-1111-111111111111"
      domain_validation_options = [
        { domain_name = "app.example.com", resource_record_name = "_app.example.com", resource_record_type = "CNAME", resource_record_value = "_app.acm-validations.aws" },
        { domain_name = "api.example.com", resource_record_name = "_api.example.com", resource_record_type = "CNAME", resource_record_value = "_api.acm-validations.aws" }
      ]
    }
  }
  mock_resource "aws_sns_topic" { defaults = { arn = "arn:aws:sns:us-east-1:000000000000:shrike-production-alerts" } }
}
variables {
  account_id                = "000000000000"
  zone_id                   = "ZSYNTHETIC"
  web_host                  = "app.example.com"
  api_host                  = "api.example.com"
  scanner_ami               = "ami-11111111111111111"
  github_app_id             = 12345
  github_client_id          = "synthetic-client"
  scanner_asset_key         = "releases/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/agent.py"
  scanner_asset_sha256      = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  cleanup_asset_key         = "releases/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/cleanup.zip"
  cleanup_asset_sha256      = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
  final_snapshot_identifier = "shrike-production-final-synthetic"
  images = {
    backend = "000000000000.dkr.ecr.us-east-1.amazonaws.com/shrike-production-backend@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    web     = "000000000000.dkr.ecr.us-east-1.amazonaws.com/shrike-production-web@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    tls     = "000000000000.dkr.ecr.us-east-1.amazonaws.com/shrike-production-tls@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    ruff    = "000000000000.dkr.ecr.us-east-1.amazonaws.com/shrike-production-ruff@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  }
}
run "private_encrypted_single_capacity" {
  command = plan
  assert {
    condition     = !module.environment.safety.data.public_database && module.environment.safety.data.encrypted_database && !module.environment.safety.data.multi_az_database && module.environment.safety.data.database_deletion_protection && module.environment.safety.data.final_snapshot && module.environment.safety.data.backup_days == 7
    error_message = "Database must remain private, encrypted, backed up and protected."
  }
  assert {
    condition     = module.environment.safety.data.redis_tls && module.environment.safety.data.redis_encryption && module.environment.safety.data.cache_nodes == 1 && one(module.environment.safety.data.auth).type == "iam" && module.environment.safety.data.default_user_policy == "off -@all"
    error_message = "Managed Redis must use TLS/IAM, disabled default access and one node."
  }
  assert {
    condition     = alltrue([for v in module.environment.safety.runtime.public_ips : !v]) && alltrue([for v in module.environment.safety.runtime.counts : v == 0]) && alltrue([for v in module.environment.safety.network.subnet_public_ips : !v])
    error_message = "Runtime defaults off; applications and data cannot have public IPv4."
  }
  assert {
    condition     = module.environment.safety.scanner.max_hosts == 1 && module.environment.safety.scanner.tokens == "required" && alltrue(module.environment.safety.scanner.public_blocks)
    error_message = "One IMDSv2-only private scanner and blocked public buckets are required."
  }
}
run "bounded_runtime_and_scanner_contract" {
  command = plan
  variables { runtime_enabled = true }
  assert {
    condition     = alltrue([for tasks in module.environment.safety.runtime.tasks : alltrue([for c in tasks : c.readonlyRootFilesystem && c.user == "10001:10001"])]) && alltrue([for tasks in module.environment.safety.runtime.tasks : one([for c in tasks : c if c.name == "app"]).stopTimeout == 120])
    error_message = "Containers must be non-root/read-only with a bounded stop timeout."
  }
  assert {
    condition     = alltrue([for tasks in module.environment.safety.runtime.tasks : one([for c in tasks : c if c.name == "app"]).environment[index(one([for c in tasks : c if c.name == "app"]).environment[*].name, "AI_PROVIDER")].value == "mock"]) && alltrue([for b in module.environment.safety.runtime.circuit_breakers : b.enable && b.rollback])
    error_message = "AI must remain mock-only and services need rollback circuit breakers."
  }
  assert {
    condition     = alltrue([for p in module.environment.safety.runtime.target_protocols : p == "HTTPS"]) && keys(module.environment.safety.scanner.document.parameters) == ["JobId"] && module.environment.safety.scanner.document.parameters.JobId.interpolationType == "ENV_VAR"
    error_message = "Target traffic must be encrypted and SSM may accept only a validated job ID."
  }
  assert {
    condition     = !strcontains(jsonencode(module.environment.safety.runtime.web_execution_policy), "secretsmanager:GetSecretValue") && !strcontains(jsonencode(module.environment.safety.scanner.host_policy), "secretsmanager:") && !strcontains(jsonencode(module.environment.safety.scanner.host_policy), "rds:")
    error_message = "Browser runtime and scanner host cannot read backend credentials."
  }
}

run "reject_mutable_or_foreign_images" {
  command = plan
  variables {
    images = {
      backend = "attacker.example/backend:latest"
      web     = "attacker.example/web:latest"
      tls     = "attacker.example/tls:latest"
      ruff    = "attacker.example/ruff:latest"
    }
  }
  expect_failures = [var.images]
}
