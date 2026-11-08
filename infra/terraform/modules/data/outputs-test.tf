output "safety" {
  value = {
    public_database              = aws_db_instance.main.publicly_accessible
    encrypted_database           = aws_db_instance.main.storage_encrypted
    multi_az_database            = aws_db_instance.main.multi_az
    database_deletion_protection = aws_db_instance.main.deletion_protection
    final_snapshot               = !aws_db_instance.main.skip_final_snapshot
    backup_days                  = aws_db_instance.main.backup_retention_period
    redis_tls                    = aws_elasticache_replication_group.main.transit_encryption_enabled
    redis_encryption             = aws_elasticache_replication_group.main.at_rest_encryption_enabled
    cache_nodes                  = aws_elasticache_replication_group.main.num_cache_clusters
    auth                         = aws_elasticache_user.worker.authentication_mode
    default_user_policy          = aws_elasticache_user.disabled_default.access_string
    maxmemory                    = aws_elasticache_parameter_group.main.parameter
  }
}
