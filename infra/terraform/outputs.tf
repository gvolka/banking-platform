output "cluster_name" {
  value = module.eks.cluster_name
}

output "image_repositories" {
  value = { for name, repo in aws_ecr_repository.app : name => repo.repository_url }
}

output "database_address" {
  value = module.postgres.db_instance_address
}

output "redis_address" {
  value = aws_elasticache_replication_group.redis.primary_endpoint_address
}

output "kafka_servers" {
  value = aws_msk_cluster.kafka.bootstrap_brokers_tls
}
