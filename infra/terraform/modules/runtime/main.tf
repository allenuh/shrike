variable "name" { type = string }
variable "region" { type = string }
variable "account_id" { type = string }
variable "vpc_id" { type = string }
variable "public_subnets" { type = list(string) }
variable "app_subnets" { type = list(string) }
variable "groups" { type = map(string) }
variable "zone_id" { type = string }
variable "web_host" { type = string }
variable "api_host" { type = string }
variable "images" { type = map(string) }
variable "runtime_enabled" { type = bool }
variable "github_app_id" { type = number }
variable "github_client_id" { type = string }
variable "secrets" { type = map(string) }
variable "cache_endpoint" { type = string }
variable "cache_arn" { type = string }
variable "cache_user" { type = string }
variable "cache_user_arn" { type = string }
variable "scanner_bucket" { type = string }
variable "scanner_bucket_arn" { type = string }
variable "scanner_document" { type = string }
variable "scanner_document_version" { type = string }
variable "collector_image" { type = string }

locals {
  services = {
    api        = { cpu = 512, memory = 1024, image = "backend", port = 8000, command = ["uvicorn", "shrike_api.main:create_app", "--factory", "--host", "127.0.0.1", "--port", "8000", "--no-access-log"] }
    web        = { cpu = 512, memory = 1024, image = "web", port = 3000, command = ["node", "server.js"] }
    worker     = { cpu = 1024, memory = 2048, image = "backend", port = 0, command = ["python", "-m", "shrike_worker.queue", "worker"] }
    dispatcher = { cpu = 256, memory = 512, image = "backend", port = 0, command = ["python", "-m", "shrike_worker.queue", "dispatch", "--watch"] }
  }
  service_secrets = {
    api        = { DATABASE_URL = var.secrets["database-api"], GITHUB_WEBHOOK_SECRET = var.secrets["github-webhook"], GITHUB_OAUTH_CLIENT_SECRET = var.secrets["github-oauth"], DASHBOARD_TOKEN_KEY = var.secrets["dashboard-key"] }
    worker     = { DATABASE_URL = var.secrets["database-worker"] }
    dispatcher = { DATABASE_URL = var.secrets["database-dispatcher"] }
    web        = {}
  }
  task_trust = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Principal = { Service = "ecs-tasks.amazonaws.com" }, Action = "sts:AssumeRole", Condition = { StringEquals = { "aws:SourceAccount" = var.account_id }, ArnLike = { "aws:SourceArn" = "arn:aws:ecs:${var.region}:${var.account_id}:*" } } }] })
}
resource "aws_ecs_cluster" "main" { name = var.name }
resource "aws_cloudwatch_log_group" "service" {
  for_each          = local.services
  name              = "/shrike/${var.name}/${each.key}"
  retention_in_days = 14
}
resource "aws_iam_role" "execution" {
  for_each           = local.services
  name               = "${var.name}-${each.key}-execution"
  assume_role_policy = local.task_trust
}
resource "aws_iam_role" "task" {
  for_each           = local.services
  name               = "${var.name}-${each.key}-task"
  assume_role_policy = local.task_trust
}
resource "aws_iam_role_policy" "execution" {
  for_each = local.services
  role     = aws_iam_role.execution[each.key].id
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    { Effect = "Allow", Action = ["ecr:GetAuthorizationToken"], Resource = "*" },
    { Effect = "Allow", Action = ["ecr:BatchCheckLayerAvailability", "ecr:GetDownloadUrlForLayer", "ecr:BatchGetImage"], Resource = [for kind in(each.key == "web" ? ["backend", "web", "tls"] : (each.key == "api" ? ["backend", "tls"] : ["backend"])) : "arn:aws:ecr:${var.region}:${var.account_id}:repository/${var.name}-${kind}"] },
    { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.service[each.key].arn}:*" }
    ], length(local.service_secrets[each.key]) > 0 ? [
    { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = concat(values(local.service_secrets[each.key]), each.key == "worker" ? [var.secrets["github-key"]] : []) }
  ] : []) })
}
resource "aws_iam_role_policy" "task" {
  for_each = local.services
  role     = aws_iam_role.task[each.key].id
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    # X-Ray write APIs cannot be resource-scoped; restrict actions and requested region.
    { Effect = "Allow", Action = ["xray:PutTraceSegments", "xray:PutTelemetryRecords"], Resource = "*", Condition = { StringEquals = { "aws:RequestedRegion" = var.region } } },
    { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogStreams", "logs:CreateLogGroup"], Resource = [aws_cloudwatch_log_group.service[each.key].arn, "${aws_cloudwatch_log_group.service[each.key].arn}:*"] }
    ], contains(["worker", "dispatcher"], each.key) ? [
    { Effect = "Allow", Action = ["elasticache:Connect"], Resource = [var.cache_arn, var.cache_user_arn] }
    ] : [], [for statement in [
      { Effect = "Allow", Action = ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"], Resource = "${var.scanner_bucket_arn}/scans/*" },
      { Effect = "Allow", Action = ["ssm:SendCommand"], Resource = var.scanner_document },
      { Effect = "Allow", Action = ["ssm:SendCommand"], Resource = "arn:aws:ec2:${var.region}:${var.account_id}:instance/*", Condition = { StringEquals = { "ssm:resourceTag/ShrikeScanner" = var.name } } },
      { Effect = "Allow", Action = ["ssm:DescribeInstanceInformation", "ssm:GetCommandInvocation", "ssm:CancelCommand"], Resource = "*", Condition = { StringEquals = { "aws:RequestedRegion" = var.region } } }
  ] : statement if each.key == "worker"]) })
}
resource "aws_lb" "main" {
  name                       = var.name
  internal                   = false
  load_balancer_type         = "application"
  security_groups            = [var.groups["alb"]]
  subnets                    = var.public_subnets
  drop_invalid_header_fields = true
  enable_deletion_protection = true
  # Access logs intentionally off: ALB query strings can contain OAuth codes/state.
}
resource "aws_acm_certificate" "main" {
  domain_name               = var.web_host
  subject_alternative_names = [var.api_host]
  validation_method         = "DNS"
  lifecycle { create_before_destroy = true }
}
resource "aws_route53_record" "validation" {
  for_each = { for option in aws_acm_certificate.main.domain_validation_options : option.domain_name => option }
  zone_id  = var.zone_id
  name     = each.value.resource_record_name
  type     = each.value.resource_record_type
  records  = [each.value.resource_record_value]
  ttl      = 300
}
resource "aws_acm_certificate_validation" "main" {
  certificate_arn         = aws_acm_certificate.main.arn
  validation_record_fqdns = [for r in aws_route53_record.validation : r.fqdn]
}
resource "aws_route53_record" "host" {
  for_each = toset([var.web_host, var.api_host])
  zone_id  = var.zone_id
  name     = each.value
  type     = "A"
  alias {
    name                   = aws_lb.main.dns_name
    zone_id                = aws_lb.main.zone_id
    evaluate_target_health = true
  }
}
resource "aws_lb_target_group" "service" {
  for_each             = toset(["api", "web"])
  name                 = "${var.name}-${each.key}"
  port                 = 8443
  protocol             = "HTTPS"
  target_type          = "ip"
  vpc_id               = var.vpc_id
  deregistration_delay = 30
  health_check {
    protocol            = "HTTPS"
    path                = each.key == "api" ? "/health/ready" : "/api/backend/auth/session"
    matcher             = "200"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
}
resource "aws_lb_listener" "https" {
  load_balancer_arn = aws_lb.main.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = aws_acm_certificate_validation.main.certificate_arn
  default_action {
    type = "fixed-response"
    fixed_response {
      content_type = "text/plain"
      message_body = "Not found"
      status_code  = "404"
    }
  }
}
resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.main.arn
  port              = 80
  protocol          = "HTTP"
  default_action {
    type = "redirect"
    redirect {
      port        = "443"
      protocol    = "HTTPS"
      status_code = "HTTP_301"
    }
  }
}
resource "aws_lb_listener_rule" "host" {
  for_each     = toset(["api", "web"])
  listener_arn = aws_lb_listener.https.arn
  priority     = each.key == "api" ? 10 : 20
  condition {
    host_header { values = [each.key == "api" ? var.api_host : var.web_host] }
  }
  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.service[each.key].arn
  }
}
resource "aws_ecs_task_definition" "service" {
  for_each                 = local.services
  family                   = "${var.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = each.value.cpu
  memory                   = each.value.memory
  execution_role_arn       = aws_iam_role.execution[each.key].arn
  task_role_arn            = aws_iam_role.task[each.key].arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  volume { name = "tmp" }
  volume { name = "health" }
  volume { name = "tls" }
  volume { name = "key" }
  container_definitions = jsonencode(local.containers[each.key])
}
resource "aws_ecs_service" "main" {
  for_each                           = local.services
  name                               = each.key
  cluster                            = aws_ecs_cluster.main.id
  task_definition                    = aws_ecs_task_definition.service[each.key].arn
  desired_count                      = var.runtime_enabled ? 1 : 0
  launch_type                        = "FARGATE"
  platform_version                   = "1.4.0"
  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  enable_execute_command             = false
  health_check_grace_period_seconds  = each.value.port > 0 ? 90 : null
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  network_configuration {
    subnets          = [var.app_subnets[0]]
    security_groups  = [var.groups[each.key]]
    assign_public_ip = false
  }
  dynamic "load_balancer" {
    for_each = each.value.port > 0 ? [each.key] : []
    content {
      target_group_arn = aws_lb_target_group.service[each.key].arn
      container_name   = "tls"
      container_port   = 8443
    }
  }
  lifecycle { ignore_changes = [task_definition, desired_count] }
  depends_on = [aws_lb_listener_rule.host, aws_iam_role_policy.execution, aws_iam_role_policy.task]
}
output "cluster" { value = aws_ecs_cluster.main.name }
output "cluster_arn" { value = aws_ecs_cluster.main.arn }
output "repositories" { value = { for kind in ["backend", "web", "tls", "ruff"] : kind => "${var.account_id}.dkr.ecr.${var.region}.amazonaws.com/${var.name}-${kind}" } }
output "roles" { value = concat([for r in aws_iam_role.task : r.arn], [for r in aws_iam_role.execution : r.arn]) }
output "alb_arn_suffix" { value = aws_lb.main.arn_suffix }
output "target_suffixes" { value = { for k, v in aws_lb_target_group.service : k => v.arn_suffix } }
output "log_groups" { value = { for k, v in aws_cloudwatch_log_group.service : k => v.name } }

locals {
  containers = { for service, settings in local.services : service => concat([
    {
      name                   = "app", image = var.images[settings.image], essential = true, user = "10001:10001",
      readonlyRootFilesystem = true, command = settings.command, stopTimeout = 120,
      memory                 = settings.memory - (settings.port > 0 ? 320 : 192),
      linuxParameters        = { initProcessEnabled = true, capabilities = { drop = ["ALL"] } },
      mountPoints            = [{ sourceVolume = "tmp", containerPath = "/tmp", readOnly = false }, { sourceVolume = "health", containerPath = "/run/shrike-health", readOnly = false }, { sourceVolume = "key", containerPath = "/run/shrike-secrets", readOnly = true }],
      dependsOn              = settings.port > 0 ? [{ containerName = "tls-init", condition = "SUCCESS" }] : (service == "worker" ? [{ containerName = "key-init", condition = "SUCCESS" }] : []),
      environment = [for k, v in merge({
        APP_ENV                     = "production", AI_PROVIDER = "mock", LLM_LIVE_ENABLED = "false", GITHUB_PUBLISHING_ENABLED = "false", ENABLE_DEV_AUTH = "false",
        AWS_REGION                  = var.region, SHRIKE_SERVICE = service, SHRIKE_DEPLOYMENT_NAME = var.name, SHRIKE_OTEL_ENABLED = "true", SHRIKE_HEALTH_ENABLED = "true",
        GITHUB_APP_ID               = tostring(var.github_app_id), GITHUB_APP_CLIENT_ID = var.github_client_id,
        GITHUB_MODE                 = service == "worker" ? "live" : "disabled", GITHUB_WEBHOOKS_ENABLED = service == "api" ? "true" : "false", GITHUB_USER_AUTH_ENABLED = service == "api" ? "true" : "false",
        DASHBOARD_ORIGIN            = "https://${var.web_host}", SHRIKE_WEB_MODE = "live", SHRIKE_WEB_ORIGIN = "https://${var.web_host}", SHRIKE_API_ORIGIN = "https://${var.api_host}",
        GITHUB_APP_PRIVATE_KEY_PATH = "/run/shrike-secrets/github.pem", SCANNER_BACKEND = "ssm", SCANNER_BUCKET = var.scanner_bucket, SCANNER_DOCUMENT_ARN = var.scanner_document, SCANNER_DOCUMENT_VERSION = var.scanner_document_version, SCANNER_FLEET = var.name,
        CELERY_BROKER_URL           = "rediss://${var.cache_endpoint}:6379/0", BROKER_AUTH = "iam", CACHE_IAM_USER = var.cache_user, CACHE_REPLICATION_GROUP = var.name, QUEUE_NAMESPACE = var.name,
        REVIEW_MAX_CONCURRENCY      = "2", REVIEW_MAX_PER_REPOSITORY = "1", WORKER_PROVIDER_REQUESTS_PER_MINUTE = "60", NODE_ENV = "production", HOSTNAME = "127.0.0.1", PORT = "3000", NEXT_TELEMETRY_DISABLED = "1"
      }) : { name = k, value = v }],
      secrets          = [for k, v in local.service_secrets[service] : { name = k, valueFrom = v }],
      healthCheck      = service == "web" ? { command = ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/api/backend/auth/session').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"], interval = 30, timeout = 5, retries = 3, startPeriod = 60 } : { command = ["CMD", "python", "-m", "shrike.container", "health"], interval = 30, timeout = 5, retries = 3, startPeriod = 90 },
      logConfiguration = { logDriver = "awslogs", options = { awslogs-group = aws_cloudwatch_log_group.service[service].name, awslogs-region = var.region, awslogs-stream-prefix = "app" } }
    },
    {
      name             = "otel", image = var.collector_image, essential = false, user = "10001:10001", memory = 128, readonlyRootFilesystem = true,
      command          = ["--config=env:SHRIKE_COLLECTOR_CONFIG"],
      environment      = [{ name = "SHRIKE_COLLECTOR_CONFIG", value = templatefile("${path.module}/collector.yaml.tftpl", { region = var.region, log_group = aws_cloudwatch_log_group.service[service].name, service = "shrike-${service}" }) }],
      logConfiguration = { logDriver = "awslogs", options = { awslogs-group = aws_cloudwatch_log_group.service[service].name, awslogs-region = var.region, awslogs-stream-prefix = "otel" } }
    }
    ], [for container in [
      { name = "tls-init", image = var.images["backend"], essential = false, user = "10001:10001", readonlyRootFilesystem = true, command = ["python", "-m", "shrike.container", "tls-init"], mountPoints = [{ sourceVolume = "tls", containerPath = "/run/shrike-tls", readOnly = false }] },
      { name = "tls", image = var.images["tls"], essential = true, user = "10001:10001", memory = 64, readonlyRootFilesystem = true, portMappings = [{ containerPort = 8443, protocol = "tcp" }], environment = [{ name = "UPSTREAM_PORT", value = tostring(settings.port) }], dependsOn = [{ containerName = "tls-init", condition = "SUCCESS" }], mountPoints = [{ sourceVolume = "tls", containerPath = "/run/shrike-tls", readOnly = true }, { sourceVolume = "tmp", containerPath = "/tmp", readOnly = false }] }
    ] : container if settings.port > 0], service == "worker" ? [
    { name = "key-init", image = var.images["backend"], essential = false, user = "10001:10001", readonlyRootFilesystem = true, command = ["python", "-m", "shrike.container", "key-init"], secrets = [{ name = "SHRIKE_GITHUB_APP_PEM", valueFrom = var.secrets["github-key"] }], mountPoints = [{ sourceVolume = "key", containerPath = "/run/shrike-secrets", readOnly = false }] }
  ] : []) }
}
