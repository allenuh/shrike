output "safety" {
  value = {
    max_hosts     = aws_autoscaling_group.host.max_size
    tokens        = aws_launch_template.host.metadata_options[0].http_tokens
    document      = jsondecode(aws_ssm_document.scan.content)
    host_policy   = jsondecode(aws_iam_role_policy.host.policy)
    public_blocks = [for b in aws_s3_bucket_public_access_block.all : b.block_public_policy && b.restrict_public_buckets]
  }
}
