variable "name" { type = string }
variable "region" { type = string }
variable "account_id" { type = string }
variable "subnet" { type = string }
variable "security_group" { type = string }
variable "cleanup_group" { type = string }
variable "ami_id" { type = string }
variable "image" { type = string }
variable "asset_key" { type = string }
variable "asset_sha256" { type = string }
variable "cleanup_key" { type = string }
variable "cleanup_sha256" { type = string }
variable "s3_endpoint" { type = string }
variable "assets_bucket" { type = string }

resource "aws_s3_bucket" "scans" {
  bucket        = "${var.name}-scans-${var.account_id}"
  force_destroy = false
}
locals { buckets = { scans = aws_s3_bucket.scans.id } }
resource "aws_s3_bucket_public_access_block" "all" {
  for_each                = local.buckets
  bucket                  = each.value
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_server_side_encryption_configuration" "all" {
  for_each = local.buckets
  bucket   = each.value
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}
resource "aws_s3_bucket_lifecycle_configuration" "scans" {
  bucket = aws_s3_bucket.scans.id
  rule {
    id     = "expired-scans-backstop"
    status = "Enabled"
    filter { prefix = "scans/" }
    expiration { days = 1 }
    abort_incomplete_multipart_upload { days_after_initiation = 1 }
  }
}
resource "aws_s3_bucket_policy" "all" {
  for_each = local.buckets
  bucket   = each.value
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    { Effect = "Deny", Principal = "*", Action = "s3:*", Resource = ["arn:aws:s3:::${each.value}", "arn:aws:s3:::${each.value}/*"], Condition = { Bool = { "aws:SecureTransport" = "false" } } }
    ], each.key == "scans" ? [
    { Effect = "Deny", Principal = "*", Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"], Resource = ["arn:aws:s3:::${each.value}", "arn:aws:s3:::${each.value}/*"], Condition = { StringNotEquals = { "aws:SourceVpce" = var.s3_endpoint } } }
  ] : []) })
}
resource "aws_iam_role" "host" {
  name               = "${var.name}-scanner"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole" }] })
}
resource "aws_iam_instance_profile" "host" {
  name = "${var.name}-scanner"
  role = aws_iam_role.host.name
}
resource "aws_iam_role_policy" "host" {
  role = aws_iam_role.host.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["ssm:UpdateInstanceInformation", "ssmmessages:CreateControlChannel", "ssmmessages:CreateDataChannel", "ssmmessages:OpenControlChannel", "ssmmessages:OpenDataChannel"], Resource = "*", Condition = { StringEquals = { "aws:RequestedRegion" = var.region } } },
    { Effect = "Allow", Action = ["s3:GetObject"], Resource = ["arn:aws:s3:::${var.assets_bucket}/${var.asset_key}", "${aws_s3_bucket.scans.arn}/scans/*/input.json"] },
    { Effect = "Allow", Action = ["s3:PutObject"], Resource = "${aws_s3_bucket.scans.arn}/scans/*/output.json" },
    { Effect = "Allow", Action = ["s3:DeleteObject"], Resource = "${aws_s3_bucket.scans.arn}/scans/*/input.json" },
    { Effect = "Allow", Action = ["ecr:GetAuthorizationToken"], Resource = "*" },
    { Effect = "Allow", Action = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer", "ecr:BatchCheckLayerAvailability"], Resource = "arn:aws:ecr:${var.region}:${var.account_id}:repository/${var.name}-ruff" },
    { Effect = "Allow", Action = ["cloudwatch:PutMetricData"], Resource = "*", Condition = { StringEquals = { "cloudwatch:namespace" = "Shrike", "aws:RequestedRegion" = var.region } } }
  ] })
}
resource "aws_ssm_document" "scan" {
  name            = "${var.name}-scan"
  document_type   = "Command"
  document_format = "JSON"
  content         = jsonencode({ schemaVersion = "2.2", description = "Run the fixed bounded Shrike scanner", parameters = { JobId = { type = "String", allowedPattern = "^[a-f0-9]{8}(-[a-f0-9]{4}){3}-[a-f0-9]{12}$", interpolationType = "ENV_VAR" } }, mainSteps = [{ action = "aws:runShellScript", name = "scan", inputs = { timeoutSeconds = "45", runCommand = ["exec /usr/bin/python3 /opt/shrike/agent.py"] } }] })
}
resource "aws_launch_template" "host" {
  name_prefix            = "${var.name}-scanner-"
  image_id               = var.ami_id
  instance_type          = "t3.small"
  update_default_version = true
  vpc_security_group_ids = [var.security_group]
  iam_instance_profile { name = aws_iam_instance_profile.host.name }
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_size           = 12
      volume_type           = "gp3"
      encrypted             = true
      delete_on_termination = true
    }
  }
  user_data = base64encode(templatefile("${path.module}/user-data.sh.tftpl", {
    region = var.region, account_id = var.account_id, bucket = aws_s3_bucket.scans.id,
    assets = var.assets_bucket, key = var.asset_key, checksum = var.asset_sha256,
    image  = var.image, fleet = var.name
  }))
  tag_specifications {
    resource_type = "instance"
    tags          = { ShrikeScanner = var.name, Name = "${var.name}-scanner" }
  }
}
resource "aws_autoscaling_group" "host" {
  name                      = "${var.name}-scanner"
  min_size                  = 1
  desired_capacity          = 1
  max_size                  = 1
  vpc_zone_identifier       = [var.subnet]
  health_check_type         = "EC2"
  health_check_grace_period = 180
  launch_template {
    id      = aws_launch_template.host.id
    version = aws_launch_template.host.latest_version
  }
  instance_refresh {
    strategy = "Rolling"
    preferences { min_healthy_percentage = 0 }
  }
}
resource "aws_iam_role" "cleanup" {
  name               = "${var.name}-cleanup"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }] })
}
resource "aws_cloudwatch_log_group" "cleanup" {
  name              = "/aws/lambda/${var.name}-cleanup"
  retention_in_days = 14
}
resource "aws_iam_role_policy" "cleanup" {
  role = aws_iam_role.cleanup.id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["s3:ListBucket"], Resource = aws_s3_bucket.scans.arn, Condition = { StringLike = { "s3:prefix" = "scans/*" } } },
    { Effect = "Allow", Action = ["s3:GetObject", "s3:DeleteObject"], Resource = "${aws_s3_bucket.scans.arn}/scans/*" },
    { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.cleanup.arn}:*" },
    { Effect = "Allow", Action = ["ec2:CreateNetworkInterface", "ec2:DescribeNetworkInterfaces", "ec2:DeleteNetworkInterface", "ec2:AssignPrivateIpAddresses", "ec2:UnassignPrivateIpAddresses"], Resource = "*", Condition = { StringEquals = { "aws:RequestedRegion" = var.region } } }
  ] })
}
resource "aws_lambda_function" "cleanup" {
  function_name                  = "${var.name}-cleanup"
  role                           = aws_iam_role.cleanup.arn
  runtime                        = "python3.12"
  handler                        = "cleanup.handler"
  s3_bucket                      = var.assets_bucket
  s3_key                         = var.cleanup_key
  source_code_hash               = var.cleanup_sha256
  timeout                        = 60
  memory_size                    = 128
  reserved_concurrent_executions = 1
  environment { variables = { SCANNER_BUCKET = aws_s3_bucket.scans.id } }
  vpc_config {
    subnet_ids         = [var.subnet]
    security_group_ids = [var.cleanup_group]
  }
  depends_on = [aws_iam_role_policy.cleanup, aws_cloudwatch_log_group.cleanup]
}
resource "aws_cloudwatch_event_rule" "cleanup" {
  name                = "${var.name}-cleanup"
  schedule_expression = "rate(5 minutes)"
}
resource "aws_cloudwatch_event_target" "cleanup" {
  rule = aws_cloudwatch_event_rule.cleanup.name
  arn  = aws_lambda_function.cleanup.arn
}
resource "aws_lambda_permission" "cleanup" {
  statement_id   = "ScheduledCleanup"
  action         = "lambda:InvokeFunction"
  function_name  = aws_lambda_function.cleanup.function_name
  principal      = "events.amazonaws.com"
  source_arn     = aws_cloudwatch_event_rule.cleanup.arn
  source_account = var.account_id
}
output "bucket" { value = aws_s3_bucket.scans.id }
output "bucket_arn" { value = aws_s3_bucket.scans.arn }
output "assets_bucket" { value = var.assets_bucket }
output "document" { value = aws_ssm_document.scan.arn }
output "document_version" { value = aws_ssm_document.scan.document_version }
output "cleanup_name" { value = aws_lambda_function.cleanup.function_name }
output "asg" { value = aws_autoscaling_group.host.name }
