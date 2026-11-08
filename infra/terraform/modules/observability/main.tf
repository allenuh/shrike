variable "name" { type = string }
variable "account_id" { type = string }
variable "region" { type = string }
variable "cluster" { type = string }
variable "alb" { type = string }
variable "targets" { type = map(string) }
variable "database" { type = string }
variable "cleanup" { type = string }
variable "alerts_enabled" { type = bool }

resource "aws_sns_topic" "alerts" {
  name              = "${var.name}-alerts"
  kms_master_key_id = aws_kms_key.alerts.arn
}
resource "aws_kms_key" "alerts" {
  description             = "Shrike alert encryption (CloudWatch and Budgets publishers only)"
  enable_key_rotation     = true
  deletion_window_in_days = 30
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Principal = { AWS = "arn:aws:iam::${var.account_id}:root" }, Action = "kms:*", Resource = "*" },
    { Effect = "Allow", Principal = { Service = ["cloudwatch.amazonaws.com", "budgets.amazonaws.com"] }, Action = ["kms:Decrypt", "kms:GenerateDataKey*"], Resource = "*", Condition = { StringEquals = { "aws:SourceAccount" = var.account_id } } }
  ] })
}
resource "aws_sns_topic_policy" "alerts" {
  arn    = aws_sns_topic.alerts.arn
  policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = ["cloudwatch.amazonaws.com", "budgets.amazonaws.com"] }, Action = "sns:Publish", Resource = aws_sns_topic.alerts.arn, Condition = { StringEquals = { "aws:SourceAccount" = split(":", aws_sns_topic.alerts.arn)[4] } } }] })
}
resource "aws_cloudwatch_metric_alarm" "unhealthy" {
  for_each            = var.targets
  alarm_name          = "${var.name}-${each.key}-unhealthy"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HealthyHostCount"
  statistic           = "Minimum"
  period              = 60
  evaluation_periods  = 3
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"
  dimensions          = { LoadBalancer = var.alb, TargetGroup = each.value }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  actions_enabled     = var.alerts_enabled
}
resource "aws_cloudwatch_metric_alarm" "api_errors" {
  alarm_name          = "${var.name}-api-errors"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HTTPCode_Target_5XX_Count"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 3
  threshold           = 5
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { LoadBalancer = var.alb, TargetGroup = var.targets["api"] }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  actions_enabled     = var.alerts_enabled
}
resource "aws_cloudwatch_metric_alarm" "latency" {
  alarm_name          = "${var.name}-api-latency"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "TargetResponseTime"
  extended_statistic  = "p95"
  period              = 300
  evaluation_periods  = 3
  threshold           = 1
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { LoadBalancer = var.alb, TargetGroup = var.targets["api"] }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  actions_enabled     = var.alerts_enabled
}
resource "aws_cloudwatch_metric_alarm" "cpu" {
  for_each            = toset(["api", "web", "worker", "dispatcher"])
  alarm_name          = "${var.name}-${each.key}-cpu"
  namespace           = "AWS/ECS"
  metric_name         = "CPUUtilization"
  statistic           = "Average"
  period              = 300
  evaluation_periods  = 3
  threshold           = 80
  comparison_operator = "GreaterThanThreshold"
  dimensions          = { ClusterName = var.cluster, ServiceName = each.value }
  treat_missing_data  = "notBreaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  actions_enabled     = var.alerts_enabled
}
resource "aws_cloudwatch_metric_alarm" "heartbeat" {
  for_each            = toset(["worker", "dispatcher"])
  alarm_name          = "${var.name}-${each.key}-heartbeat"
  namespace           = "Shrike"
  metric_name         = "shrike.events"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 3
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"
  dimensions          = { deployment = var.name, service = each.value, stage = "heartbeat", outcome = "ok" }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  actions_enabled     = var.alerts_enabled
}
resource "aws_cloudwatch_metric_alarm" "scanner" {
  alarm_name          = "${var.name}-scanner-heartbeat"
  namespace           = "Shrike"
  metric_name         = "ScannerHeartbeat"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 3
  threshold           = 1
  comparison_operator = "LessThanThreshold"
  treat_missing_data  = "breaching"
  dimensions          = { Fleet = var.name }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  actions_enabled     = var.alerts_enabled
}
resource "aws_cloudwatch_metric_alarm" "backlog" {
  alarm_name          = "${var.name}-backlog-age"
  namespace           = "Shrike"
  metric_name         = "shrike.queue_oldest_age_seconds"
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 3
  threshold           = 300
  comparison_operator = "GreaterThanThreshold"
  treat_missing_data  = "breaching"
  dimensions          = { deployment = var.name, service = "dispatcher" }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  actions_enabled     = var.alerts_enabled
}
resource "aws_cloudwatch_metric_alarm" "cleanup" {
  alarm_name          = "${var.name}-cleanup-failure"
  namespace           = "AWS/Lambda"
  metric_name         = "Errors"
  statistic           = "Sum"
  period              = 300
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  dimensions          = { FunctionName = var.cleanup }
  alarm_actions       = [aws_sns_topic.alerts.arn]
  actions_enabled     = var.alerts_enabled
}
resource "aws_budgets_budget" "monthly" {
  name         = "${var.name}-monthly"
  budget_type  = "COST"
  limit_amount = "250"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  cost_filter {
    name   = "TagKeyValue"
    values = [format("user:Environment$%s", trimprefix(var.name, "shrike-"))]
  }
  dynamic "notification" {
    for_each = [80, 100]
    content {
      comparison_operator       = "GREATER_THAN"
      threshold                 = notification.value
      threshold_type            = "PERCENTAGE"
      notification_type         = "ACTUAL"
      subscriber_sns_topic_arns = [aws_sns_topic.alerts.arn]
    }
  }
}
resource "aws_cloudwatch_dashboard" "main" {
  dashboard_name = var.name
  dashboard_body = jsonencode({ widgets = [
    { type = "metric", x = 0, y = 0, width = 12, height = 6, properties = { title = "API errors and latency (different units)", region = var.region, metrics = [["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", "LoadBalancer", var.alb, "TargetGroup", var.targets["api"], { stat = "Sum" }], ["AWS/ApplicationELB", "TargetResponseTime", "LoadBalancer", var.alb, "TargetGroup", var.targets["api"], { stat = "p95", yAxis = "right" }]], period = 60 } },
    { type = "metric", x = 12, y = 0, width = 12, height = 6, properties = { title = "Service CPU", region = var.region, metrics = [for service in ["api", "web", "worker", "dispatcher"] : ["AWS/ECS", "CPUUtilization", "ClusterName", var.cluster, "ServiceName", service]], period = 300 } },
    { type = "metric", x = 0, y = 6, width = 12, height = 6, properties = { title = "Queue backlog / oldest age", region = var.region, metrics = [["Shrike", "shrike.queue_pending", "service", "dispatcher", "deployment", var.name], ["Shrike", "shrike.queue_oldest_age_seconds", "service", "dispatcher", "deployment", var.name, { yAxis = "right" }]], period = 60 } },
    { type = "metric", x = 12, y = 6, width = 12, height = 6, properties = { title = "Database memory / connections", region = var.region, metrics = [["AWS/RDS", "FreeableMemory", "DBInstanceIdentifier", var.database], ["AWS/RDS", "DatabaseConnections", "DBInstanceIdentifier", var.database, { yAxis = "right" }]], period = 300 } }
  ] })
}
output "alerts_topic" { value = aws_sns_topic.alerts.arn }
