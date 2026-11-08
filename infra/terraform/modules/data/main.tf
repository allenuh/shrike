variable "name" { type = string }
variable "region" { type = string }
variable "subnets" { type = list(string) }
variable "database_group" { type = string }
variable "cache_group" { type = string }
variable "final_snapshot_identifier" { type = string }

resource "aws_db_subnet_group" "main" {
  name       = var.name
  subnet_ids = var.subnets
}
resource "aws_db_parameter_group" "main" {
  name   = var.name
  family = "postgres17"
  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }
  parameter {
    name  = "log_statement"
    value = "none"
  }
  parameter {
    name  = "log_min_error_statement"
    value = "panic"
  }
}
resource "aws_db_instance" "main" {
  identifier                  = var.name
  engine                      = "postgres"
  engine_version              = "17"
  instance_class              = "db.t4g.small"
  allocated_storage           = 20
  max_allocated_storage       = 40
  storage_type                = "gp3"
  storage_encrypted           = true
  db_name                     = "shrike"
  username                    = "shrike_admin"
  manage_master_user_password = true
  publicly_accessible         = false
  multi_az                    = false
  availability_zone           = "${var.region}a"
  db_subnet_group_name        = aws_db_subnet_group.main.name
  parameter_group_name        = aws_db_parameter_group.main.name
  vpc_security_group_ids      = [var.database_group]
  backup_retention_period     = 7
  backup_window               = "04:00-05:00"
  maintenance_window          = "sun:05:00-sun:06:00"
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = var.final_snapshot_identifier
  copy_tags_to_snapshot       = true
  auto_minor_version_upgrade  = true
  apply_immediately           = false
  lifecycle { prevent_destroy = true }
}
resource "aws_elasticache_subnet_group" "main" {
  name       = var.name
  subnet_ids = var.subnets
}
resource "aws_elasticache_parameter_group" "main" {
  name   = var.name
  family = "redis7"
  parameter {
    name  = "maxmemory-policy"
    value = "noeviction"
  }
}
resource "aws_elasticache_user" "disabled_default" {
  user_id       = "${var.name}-default"
  user_name     = "default"
  engine        = "redis"
  access_string = "off -@all"
  authentication_mode { type = "no-password-required" }
}
resource "aws_elasticache_user" "worker" {
  user_id   = "${var.name}-celery"
  user_name = "${var.name}-celery"
  engine    = "redis"
  # Only the application's namespace. No CONFIG, FLUSH*, ACL or administrative commands.
  access_string = "on ~${var.name}:* &${var.name}:* +@read +@write +@connection +@transaction +@scripting -@dangerous"
  authentication_mode { type = "iam" }
}
resource "aws_elasticache_user_group" "main" {
  engine        = "redis"
  user_group_id = var.name
  user_ids      = [aws_elasticache_user.disabled_default.user_id, aws_elasticache_user.worker.user_id]
}
resource "aws_elasticache_replication_group" "main" {
  replication_group_id        = var.name
  description                 = "Shrike durable-outbox transport; not the source of job truth"
  engine                      = "redis"
  engine_version              = "7.1"
  node_type                   = "cache.t4g.micro"
  num_cache_clusters          = 1
  automatic_failover_enabled  = false
  multi_az_enabled            = false
  preferred_cache_cluster_azs = ["${var.region}a"]
  subnet_group_name           = aws_elasticache_subnet_group.main.name
  security_group_ids          = [var.cache_group]
  parameter_group_name        = aws_elasticache_parameter_group.main.name
  at_rest_encryption_enabled  = true
  transit_encryption_enabled  = true
  transit_encryption_mode     = "required"
  user_group_ids              = [aws_elasticache_user_group.main.user_group_id]
  snapshot_retention_limit    = 0
  apply_immediately           = false
}
resource "aws_secretsmanager_secret" "application" {
  for_each                = toset(["database-api", "database-worker", "database-dispatcher", "database-migration", "github-key", "github-webhook", "github-oauth", "dashboard-key"])
  name                    = "${var.name}/${each.key}"
  recovery_window_in_days = 7
  lifecycle { prevent_destroy = true }
}
output "database_host" { value = aws_db_instance.main.address }
output "database_identifier" { value = aws_db_instance.main.identifier }
output "master_secret_arn" { value = aws_db_instance.main.master_user_secret[0].secret_arn }
output "cache_endpoint" { value = aws_elasticache_replication_group.main.primary_endpoint_address }
output "cache_arn" { value = aws_elasticache_replication_group.main.arn }
output "cache_user" { value = aws_elasticache_user.worker.user_id }
output "cache_user_arn" { value = aws_elasticache_user.worker.arn }
output "secrets" { value = { for k, v in aws_secretsmanager_secret.application : k => v.arn } }
