locals {
  name      = "shrike-${var.environment}"
  collector = "public.ecr.aws/aws-observability/aws-otel-collector@sha256:955e240b27d7fd3c7995fd937db4b963975948eb553f656d8c37a564e5b5e07d"
}
resource "terraform_data" "guard" {
  lifecycle {
    precondition {
      condition     = can(regex("^[0-9]{12}$", var.account_id)) && contains(["demo", "production"], var.environment) && var.region == "us-east-1"
      error_message = "Use the approved account/environment/region."
    }
    precondition {
      condition     = alltrue([for kind in ["backend", "web", "tls", "ruff"] : can(regex("^${var.account_id}\\.dkr\\.ecr\\.${var.region}\\.amazonaws\\.com/${local.name}-${kind}@sha256:[a-f0-9]{64}$", var.images[kind]))])
      error_message = "Images must use this deployment's ECR repositories and immutable digests."
    }
    precondition {
      condition     = can(regex("^ami-[a-f0-9]{17}$", var.scanner_ami)) && can(regex("^[a-f0-9]{64}$", var.scanner_asset_sha256)) && can(regex("^[A-Za-z0-9+/]{43}=$", var.cleanup_asset_sha256))
      error_message = "Pin the reviewed AL2023 AMI and scanner/cleanup release checksums."
    }
    precondition {
      condition     = can(regex("^releases/[a-f0-9]{40}/agent\\.py$", var.scanner_asset_key)) && can(regex("^releases/[a-f0-9]{40}/cleanup\\.zip$", var.cleanup_asset_key))
      error_message = "Use commit-addressed scanner assets."
    }
  }
}

module "network" {
  depends_on = [terraform_data.guard]
  source     = "../network"
  name       = local.name
  region     = var.region
}
module "data" {
  source                    = "../data"
  name                      = local.name
  region                    = var.region
  subnets                   = module.network.data_subnets
  database_group            = module.network.groups["database"]
  cache_group               = module.network.groups["cache"]
  final_snapshot_identifier = var.final_snapshot_identifier
}
module "scanner" {
  source         = "../scanner"
  name           = local.name
  account_id     = var.account_id
  region         = var.region
  subnet         = module.network.app_subnets[0]
  security_group = module.network.groups["scanner"]
  cleanup_group  = module.network.groups["cleanup"]
  ami_id         = var.scanner_ami
  image          = var.images["ruff"]
  assets_bucket  = "${local.name}-assets-${var.account_id}"
  asset_key      = var.scanner_asset_key
  asset_sha256   = var.scanner_asset_sha256
  cleanup_key    = var.cleanup_asset_key
  cleanup_sha256 = var.cleanup_asset_sha256
  s3_endpoint    = module.network.s3_endpoint
}
module "runtime" {
  source                   = "../runtime"
  name                     = local.name
  account_id               = var.account_id
  region                   = var.region
  vpc_id                   = module.network.vpc_id
  public_subnets           = module.network.public_subnets
  app_subnets              = module.network.app_subnets
  groups                   = module.network.groups
  zone_id                  = var.zone_id
  web_host                 = var.web_host
  api_host                 = var.api_host
  images                   = var.images
  runtime_enabled          = var.runtime_enabled
  github_app_id            = var.github_app_id
  github_client_id         = var.github_client_id
  secrets                  = module.data.secrets
  database_host            = module.data.database_host
  master_secret_arn        = module.data.master_secret_arn
  cache_endpoint           = module.data.cache_endpoint
  cache_arn                = module.data.cache_arn
  cache_user               = module.data.cache_user
  cache_user_arn           = module.data.cache_user_arn
  scanner_bucket           = module.scanner.bucket
  scanner_bucket_arn       = module.scanner.bucket_arn
  scanner_document         = module.scanner.document
  scanner_document_version = module.scanner.document_version
  collector_image          = local.collector
}
module "observability" {
  source         = "../observability"
  name           = local.name
  account_id     = var.account_id
  region         = var.region
  cluster        = module.runtime.cluster
  alb            = module.runtime.alb_arn_suffix
  targets        = module.runtime.target_suffixes
  database       = module.data.database_identifier
  cleanup        = module.scanner.cleanup_name
  alerts_enabled = var.alerts_enabled
}
output "deployment" {
  value = {
    environment              = var.environment, region = var.region, account_id = var.account_id,
    cluster                  = module.runtime.cluster, subnet = module.network.app_subnets[0],
    migration_security_group = module.network.groups["migration"],
    repositories             = module.runtime.repositories, assets_bucket = module.scanner.assets_bucket,
    scanner_document         = module.scanner.document, scanner_document_version = module.scanner.document_version,
    scanner_fleet            = module.scanner.asg, alerts_topic = module.observability.alerts_topic
  }
}
output "safety" {
  value = {
    network = module.network.safety
    data    = module.data.safety
    runtime = module.runtime.safety
    scanner = module.scanner.safety
  }
}
