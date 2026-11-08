terraform {
  required_version = "= 1.17.1"
  required_providers {
    aws = { source = "hashicorp/aws", version = "= 6.72.0" }
  }
  # Initially use an ignored local state path. Migrate to S3 only after approved bootstrap.
}
variable "account_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "Supply the approved AWS account ID."
  }
}
variable "environment" {
  type = string
  validation {
    condition     = contains(["demo", "production"], var.environment)
    error_message = "Use a separate demo or production environment."
  }
}
variable "region" {
  type    = string
  default = "us-east-1"
  validation {
    condition     = var.region == "us-east-1"
    error_message = "This approved costed topology is scoped to us-east-1."
  }
}
variable "existing_oidc_provider_arn" {
  type    = string
  default = ""
}
provider "aws" {
  region              = var.region
  allowed_account_ids = [var.account_id]
  default_tags { tags = { Project = "Shrike", Environment = var.environment, ManagedBy = "Terraform" } }
}
locals {
  name        = "shrike-${var.environment}"
  role_prefix = "arn:aws:iam::${var.account_id}:role/${local.name}"
  ecr_arns    = [for kind in ["backend", "web", "tls", "ruff"] : aws_ecr_repository.image[kind].arn]
  oidc        = var.existing_oidc_provider_arn != "" ? var.existing_oidc_provider_arn : aws_iam_openid_connect_provider.github[0].arn
  trust       = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Federated = local.oidc }, Action = "sts:AssumeRoleWithWebIdentity", Condition = { StringEquals = { "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com", "token.actions.githubusercontent.com:sub" = "repo:allenuh/shrike:environment:${local.name}" } } }] })
}
resource "aws_s3_bucket" "state" {
  bucket        = "${local.name}-state-${var.account_id}"
  force_destroy = false
  lifecycle { prevent_destroy = true }
}
resource "aws_s3_bucket" "assets" {
  bucket        = "${local.name}-assets-${var.account_id}"
  force_destroy = false
  lifecycle { prevent_destroy = true }
}
locals { buckets = { state = aws_s3_bucket.state.id, assets = aws_s3_bucket.assets.id } }
resource "aws_s3_bucket_public_access_block" "all" {
  for_each                = local.buckets
  bucket                  = each.value
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_versioning" "all" {
  for_each = local.buckets
  bucket   = each.value
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "all" {
  for_each = local.buckets
  bucket   = each.value
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_s3_bucket_policy" "all" {
  for_each = local.buckets
  bucket   = each.value
  policy   = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Deny", Principal = "*", Action = "s3:*", Resource = ["arn:aws:s3:::${each.value}", "arn:aws:s3:::${each.value}/*"], Condition = { Bool = { "aws:SecureTransport" = "false" } } }] })
}
resource "aws_ecr_repository" "image" {
  for_each             = toset(["backend", "web", "tls", "ruff"])
  name                 = "${local.name}-${each.key}"
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false
  image_scanning_configuration { scan_on_push = true }
  encryption_configuration { encryption_type = "AES256" }
}
resource "aws_ecr_lifecycle_policy" "image" {
  for_each   = aws_ecr_repository.image
  repository = each.value.name
  policy     = jsonencode({ rules = [{ rulePriority = 1, description = "Expire only untagged layers", selection = { tagStatus = "untagged", countType = "sinceImagePushed", countUnit = "days", countNumber = 7 }, action = { type = "expire" } }] })
}
resource "aws_iam_openid_connect_provider" "github" {
  count          = var.existing_oidc_provider_arn == "" ? 1 : 0
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}
resource "aws_iam_role" "ci" {
  for_each             = toset(["publish", "deploy"])
  name                 = "${local.name}-github-${each.key}"
  assume_role_policy   = local.trust
  max_session_duration = 3600
}
resource "aws_iam_role_policy" "publish" {
  role = aws_iam_role.ci["publish"].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["ecr:GetAuthorizationToken"], Resource = "*" },
    { Effect = "Allow", Action = ["ecr:BatchCheckLayerAvailability", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage", "ecr:BatchGetImage", "ecr:DescribeImages"], Resource = local.ecr_arns },
    { Effect = "Allow", Action = ["s3:PutObject", "s3:GetObject"], Resource = "${aws_s3_bucket.assets.arn}/releases/????????????????????????????????????????/*" }
  ] })
}
resource "aws_iam_role_policy" "deploy" {
  role = aws_iam_role.ci["deploy"].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["ecs:UpdateService", "ecs:DescribeServices"], Resource = [for service in ["api", "web", "worker", "dispatcher"] : "arn:aws:ecs:${var.region}:${var.account_id}:service/${local.name}/${service}"] },
    { Effect = "Allow", Action = ["ecs:RegisterTaskDefinition"], Resource = "*", Condition = { StringEquals = { "aws:RequestTag/Project" = "Shrike", "aws:RequestTag/Environment" = var.environment, "aws:RequestedRegion" = var.region } } },
    { Effect = "Allow", Action = ["ecs:TagResource"], Resource = [for service in ["api", "web", "worker", "dispatcher", "migration"] : "arn:aws:ecs:${var.region}:${var.account_id}:task-definition/${local.name}-${service}:*"], Condition = { StringEquals = { "ecs:CreateAction" = "RegisterTaskDefinition" } } },
    { Effect = "Allow", Action = ["ecs:DescribeTaskDefinition"], Resource = "arn:aws:ecs:${var.region}:${var.account_id}:task-definition/${local.name}-*:*" },
    { Effect = "Allow", Action = ["ecs:RunTask"], Resource = "arn:aws:ecs:${var.region}:${var.account_id}:task-definition/${local.name}-migration:*", Condition = { ArnEquals = { "ecs:cluster" = "arn:aws:ecs:${var.region}:${var.account_id}:cluster/${local.name}" } } },
    { Effect = "Allow", Action = ["ecs:DescribeTasks", "ecs:StopTask"], Resource = "arn:aws:ecs:${var.region}:${var.account_id}:task/${local.name}/*" },
    { Effect = "Allow", Action = ["iam:PassRole"], Resource = flatten([for service in ["api", "web", "worker", "dispatcher", "migration"] : ["${local.role_prefix}-${service}-execution", "${local.role_prefix}-${service}-task"]]), Condition = { StringEquals = { "iam:PassedToService" = "ecs-tasks.amazonaws.com" } } },
    { Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${aws_s3_bucket.assets.arn}/releases/*", "${aws_s3_bucket.assets.arn}/config/deployment.json"] },
    { Effect = "Allow", Action = ["s3:PutObject"], Resource = "${aws_s3_bucket.assets.arn}/releases/????????????????????????????????????????/rollback-*.json" },
    { Effect = "Allow", Action = ["ecr:DescribeImages"], Resource = local.ecr_arns }
  ] })
}
output "state_bucket" { value = aws_s3_bucket.state.id }
output "assets_bucket" { value = aws_s3_bucket.assets.id }
output "repositories" { value = { for k, v in aws_ecr_repository.image : k => v.repository_url } }
output "ci_roles" { value = { for k, v in aws_iam_role.ci : k => v.arn } }
