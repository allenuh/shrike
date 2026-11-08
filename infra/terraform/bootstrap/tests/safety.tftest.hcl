mock_provider "aws" {
  override_during = plan
  mock_resource "aws_iam_openid_connect_provider" { defaults = { arn = "arn:aws:iam::000000000000:oidc-provider/token.actions.githubusercontent.com" } }
  mock_resource "aws_ecr_repository" { defaults = { arn = "arn:aws:ecr:us-east-1:000000000000:repository/shrike-demo-backend" } }
  mock_resource "aws_s3_bucket" { defaults = { arn = "arn:aws:s3:::shrike-demo-state-000000000000" } }
}
variables {
  account_id  = "000000000000"
  environment = "demo"
}
run "oidc_and_state_boundary" {
  command = plan
  assert {
    condition     = alltrue([for r in aws_iam_role.ci : jsondecode(r.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:aud"] == "sts.amazonaws.com" && jsondecode(r.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:allenuh/shrike:environment:shrike-demo"])
    error_message = "Every CI role must bind exact repository/environment and STS audience."
  }
  assert {
    condition     = alltrue([for b in aws_s3_bucket_public_access_block.all : b.block_public_acls && b.block_public_policy && b.ignore_public_acls && b.restrict_public_buckets]) && alltrue([for b in aws_s3_bucket_versioning.all : b.versioning_configuration[0].status == "Enabled"])
    error_message = "State and release buckets must be private and versioned."
  }
  assert {
    condition     = !strcontains(aws_iam_role_policy.publish.policy, "secretsmanager") && !strcontains(aws_iam_role_policy.deploy.policy, "GetSecretValue") && !strcontains(aws_iam_role_policy.deploy.policy, "bootstrap-execution")
    error_message = "CI cannot retrieve application secrets or pass privileged bootstrap roles."
  }
}
