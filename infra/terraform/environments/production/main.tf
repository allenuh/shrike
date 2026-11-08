terraform {
  required_version = "= 1.17.1"
  required_providers {
    aws = { source = "hashicorp/aws", version = "= 6.72.0" }
  }
  backend "s3" {}
}
variable "account_id" { type = string }
variable "zone_id" { type = string }
variable "web_host" { type = string }
variable "api_host" { type = string }
variable "scanner_ami" { type = string }
variable "images" {
  type = map(string)
  validation {
    condition     = alltrue([for kind in ["backend", "web", "tls", "ruff"] : can(regex("^${var.account_id}\\.dkr\\.ecr\\.us-east-1\\.amazonaws\\.com/shrike-production-${kind}@sha256:[a-f0-9]{64}$", var.images[kind]))])
    error_message = "Images require this environment repository and an immutable SHA-256 digest."
  }
}
variable "scanner_asset_key" { type = string }
variable "scanner_asset_sha256" { type = string }
variable "cleanup_asset_key" { type = string }
variable "cleanup_asset_sha256" { type = string }
variable "github_client_id" { type = string }
variable "github_app_id" { type = number }
variable "final_snapshot_identifier" { type = string }
variable "runtime_enabled" {
  type    = bool
  default = false
}
variable "alerts_enabled" {
  type    = bool
  default = false
}
provider "aws" {
  region              = "us-east-1"
  allowed_account_ids = [var.account_id]
  default_tags { tags = { Project = "Shrike", Environment = "production", ManagedBy = "Terraform" } }
}
module "environment" {
  source                    = "../../modules/environment"
  environment               = "production"
  account_id                = var.account_id
  zone_id                   = var.zone_id
  web_host                  = var.web_host
  api_host                  = var.api_host
  scanner_ami               = var.scanner_ami
  images                    = var.images
  scanner_asset_key         = var.scanner_asset_key
  scanner_asset_sha256      = var.scanner_asset_sha256
  cleanup_asset_key         = var.cleanup_asset_key
  cleanup_asset_sha256      = var.cleanup_asset_sha256
  github_client_id          = var.github_client_id
  github_app_id             = var.github_app_id
  final_snapshot_identifier = var.final_snapshot_identifier
  runtime_enabled           = var.runtime_enabled
  alerts_enabled            = var.alerts_enabled
}
output "deployment" { value = module.environment.deployment }
