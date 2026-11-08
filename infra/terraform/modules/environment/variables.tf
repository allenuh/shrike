variable "account_id" { type = string }
variable "environment" { type = string }
variable "zone_id" { type = string }
variable "web_host" { type = string }
variable "api_host" { type = string }
variable "scanner_ami" { type = string }
variable "images" { type = map(string) }
variable "scanner_asset_key" { type = string }
variable "scanner_asset_sha256" { type = string }
variable "cleanup_asset_key" { type = string }
variable "cleanup_asset_sha256" { type = string }
variable "github_client_id" { type = string }
variable "github_app_id" { type = number }
variable "final_snapshot_identifier" { type = string }
variable "region" {
  type    = string
  default = "us-east-1"
}
variable "runtime_enabled" {
  type    = bool
  default = false
}
variable "alerts_enabled" {
  type    = bool
  default = false
}
