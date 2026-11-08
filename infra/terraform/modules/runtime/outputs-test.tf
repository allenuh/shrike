output "safety" {
  value = {
    tasks                = local.containers
    public_ips           = [for s in aws_ecs_service.main : s.network_configuration[0].assign_public_ip]
    counts               = [for s in aws_ecs_service.main : s.desired_count]
    circuit_breakers     = [for s in aws_ecs_service.main : s.deployment_circuit_breaker[0]]
    target_protocols     = [for t in aws_lb_target_group.service : t.protocol]
    worker_policy        = jsondecode(aws_iam_role_policy.task["worker"].policy)
    web_execution_policy = jsondecode(aws_iam_role_policy.execution["web"].policy)
  }
}
