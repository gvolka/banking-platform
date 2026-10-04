resource "aws_kms_key" "ledgerly" {
  description             = "Everything Ledgerly stores"
  enable_key_rotation     = true
  deletion_window_in_days = 30
}

resource "aws_kms_alias" "ledgerly" {
  name          = "alias/${var.name}"
  target_key_id = aws_kms_key.ledgerly.id
}

# One database server with a database and a user per service, like docker/postgres does.
# Splitting them later only changes a DATABASE_URL.
module "postgres" {
  source  = "terraform-aws-modules/rds/aws"
  version = "7.2.2"

  identifier           = var.name
  engine               = "postgres"
  engine_version       = "17"
  family               = "postgres17"
  major_engine_version = "17"
  instance_class       = "db.t4g.medium"

  allocated_storage     = 50
  max_allocated_storage = 500
  storage_encrypted     = true
  kms_key_id            = aws_kms_key.ledgerly.arn

  # A copy in another zone that takes over by itself. Money that was committed stays committed
  multi_az = true

  db_name                     = "postgres"
  username                    = "ledgerly_admin"
  port                        = 5432
  manage_master_user_password = true

  db_subnet_group_name   = module.vpc.database_subnet_group_name
  vpc_security_group_ids = [aws_security_group.data["postgres"].id]
  parameters             = [{ name = "rds.force_ssl", value = "1" }]

  backup_retention_period         = 35
  deletion_protection             = true
  skip_final_snapshot             = false
  copy_tags_to_snapshot           = true
  performance_insights_enabled    = true
  performance_insights_kms_key_id = aws_kms_key.ledgerly.arn
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]
}

# Rate limits and caches. Nothing here is the only copy of anything
resource "aws_elasticache_replication_group" "redis" {
  replication_group_id       = var.name
  description                = "Rate limits and caches"
  engine                     = "valkey"
  engine_version             = "8.0"
  node_type                  = "cache.t4g.small"
  num_cache_clusters         = 2
  automatic_failover_enabled = true
  multi_az_enabled           = true
  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  kms_key_id                 = aws_kms_key.ledgerly.arn
  subnet_group_name          = aws_elasticache_subnet_group.redis.name
  security_group_ids         = [aws_security_group.data["redis"].id]
}

resource "aws_elasticache_subnet_group" "redis" {
  name       = var.name
  subnet_ids = module.vpc.database_subnets
}

resource "aws_msk_cluster" "kafka" {
  cluster_name           = var.name
  kafka_version          = "3.8.x"
  number_of_broker_nodes = 3

  broker_node_group_info {
    instance_type   = "kafka.t3.small"
    client_subnets  = module.vpc.database_subnets
    security_groups = [aws_security_group.data["kafka"].id]
    storage_info {
      ebs_storage_info {
        volume_size = 50
      }
    }
  }

  encryption_info {
    encryption_at_rest_kms_key_arn = aws_kms_key.ledgerly.arn
    encryption_in_transit {
      client_broker = "TLS"
    }
  }

  configuration_info {
    arn      = aws_msk_configuration.kafka.arn
    revision = aws_msk_configuration.kafka.latest_revision
  }

  logging_info {
    broker_logs {
      cloudwatch_logs {
        enabled   = true
        log_group = aws_cloudwatch_log_group.kafka.name
      }
    }
  }
}

resource "aws_msk_configuration" "kafka" {
  name              = var.name
  server_properties = <<-EOT
    auto.create.topics.enable=true
    default.replication.factor=3
    min.insync.replicas=2
    num.partitions=6
  EOT
}

resource "aws_cloudwatch_log_group" "kafka" {
  name              = "/ledgerly/kafka"
  retention_in_days = 90
}

# Only the empty boxes. A person puts the values in, so they never touch git or this state file
resource "aws_secretsmanager_secret" "app" {
  for_each                = toset(["identity", "core", "payments", "notifications", "jwt-private", "jwt-public"])
  name                    = "${var.name}/${each.key}"
  kms_key_id              = aws_kms_key.ledgerly.arn
  recovery_window_in_days = 30
}
