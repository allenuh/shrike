variable "database_host" { type = string }
variable "master_secret_arn" { type = string }
locals { jobs = toset(["migration", "bootstrap"]) }
resource "aws_iam_role" "job_execution" {
  for_each           = local.jobs
  name               = "${var.name}-${each.key}-execution"
  assume_role_policy = local.task_trust
}
resource "aws_iam_role" "job_task" {
  for_each           = local.jobs
  name               = "${var.name}-${each.key}-task"
  assume_role_policy = local.task_trust
}
resource "aws_cloudwatch_log_group" "job" {
  for_each          = local.jobs
  name              = "/shrike/${var.name}/${each.key}"
  retention_in_days = 14
}
resource "aws_iam_role_policy" "job_execution" {
  for_each = local.jobs
  role     = aws_iam_role.job_execution[each.key].id
  policy = jsonencode({ Version = "2012-10-17", Statement = concat([
    { Effect = "Allow", Action = ["ecr:GetAuthorizationToken"], Resource = "*" },
    { Effect = "Allow", Action = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer", "ecr:BatchCheckLayerAvailability"], Resource = "arn:aws:ecr:${var.region}:${var.account_id}:repository/${var.name}-backend" },
    { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.job[each.key].arn}:*" }
    ], each.key == "migration" ? [
    { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = var.secrets["database-migration"] }
  ] : []) })
}
resource "aws_iam_role_policy" "bootstrap" {
  role = aws_iam_role.job_task["bootstrap"].id
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = concat([var.master_secret_arn], [for key in ["database-api", "database-worker", "database-dispatcher", "database-migration"] : var.secrets[key]]) },
    { Effect = "Allow", Action = ["secretsmanager:PutSecretValue"], Resource = [for key in ["database-api", "database-worker", "database-dispatcher", "database-migration"] : var.secrets[key]] }
  ] })
}
resource "aws_ecs_task_definition" "job" {
  for_each                 = local.jobs
  family                   = "${var.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.job_execution[each.key].arn
  task_role_arn            = aws_iam_role.job_task[each.key].arn
  container_definitions = jsonencode([{
    name                   = "app", image = var.images["backend"], user = "10001:10001", essential = true,
    readonlyRootFilesystem = true, stopTimeout = 120,
    linuxParameters        = { initProcessEnabled = true, capabilities = { drop = ["ALL"] } },
    command                = each.key == "migration" ? ["python", "-m", "shrike.migrate"] : ["python", "-m", "shrike.cloud_database"],
    environment            = [for k, v in merge({ APP_ENV = "production", AWS_REGION = var.region, AI_PROVIDER = "mock", LLM_LIVE_ENABLED = "false", GITHUB_MODE = "disabled", GITHUB_PUBLISHING_ENABLED = "false", SHRIKE_DATABASE_HOST = var.database_host, RDS_MASTER_SECRET_ARN = var.master_secret_arn, SHRIKE_BOOTSTRAP_DATABASE = "operator-must-explicitly-override" }, { for service in ["api", "worker", "dispatcher", "migration"] : "DATABASE_${upper(service)}_SECRET_ARN" => var.secrets["database-${service}"] }) : { name = k, value = v }],
    secrets                = each.key == "migration" ? [{ name = "DATABASE_URL", valueFrom = var.secrets["database-migration"] }] : [],
    logConfiguration       = { logDriver = "awslogs", options = { awslogs-group = aws_cloudwatch_log_group.job[each.key].name, awslogs-region = var.region, awslogs-stream-prefix = "job" } }
  }])
}
