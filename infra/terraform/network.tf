data "aws_availability_zones" "here" {
  state = "available"
}

locals {
  cidr  = "10.0.0.0/16"
  zones = slice(data.aws_availability_zones.here.names, 0, 3)
}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "6.9.0"

  name = var.name
  cidr = local.cidr
  azs  = local.zones

  # Load balancer
  public_subnets = [for n in range(3) : cidrsubnet(local.cidr, 8, n)]
  # Kubernetes
  private_subnets = [for n in range(3) : cidrsubnet(local.cidr, 4, n + 1)]
  # Databases, with no way out to the internet
  database_subnets = [for n in range(3) : cidrsubnet(local.cidr, 8, n + 100)]

  enable_nat_gateway     = true
  one_nat_gateway_per_az = true

  enable_flow_log                                 = true
  create_flow_log_cloudwatch_log_group            = true
  create_flow_log_cloudwatch_iam_role             = true
  flow_log_cloudwatch_log_group_retention_in_days = 90

  public_subnet_tags  = { "kubernetes.io/role/elb" = 1 }
  private_subnet_tags = { "kubernetes.io/role/internal-elb" = 1 }
}

# Only the cluster's machines can talk to the data stores
resource "aws_security_group" "data" {
  for_each    = { postgres = 5432, redis = 6379, kafka = 9094 }
  name        = "${var.name}-${each.key}"
  description = "${each.key} from the cluster only"
  vpc_id      = module.vpc.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "data" {
  for_each                     = { postgres = 5432, redis = 6379, kafka = 9094 }
  security_group_id            = aws_security_group.data[each.key].id
  referenced_security_group_id = module.eks.node_security_group_id
  description                  = "From the cluster"
  ip_protocol                  = "tcp"
  from_port                    = each.value
  to_port                      = each.value
}
