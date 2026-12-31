module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "21.25.3"

  name               = var.name
  kubernetes_version = "1.35"

  vpc_id     = module.vpc.vpc_id
  subnet_ids = module.vpc.private_subnets

  endpoint_public_access       = true
  endpoint_public_access_cidrs = var.admin_cidrs
  enabled_log_types            = ["api", "audit", "authenticator"]

  # Encrypts Kubernetes secrets with our own key
  encryption_config = {
    provider_key_arn = aws_kms_key.ledgerly.arn
    resources        = ["secrets"]
  }

  enable_cluster_creator_admin_permissions = true

  addons = {
    coredns                = {}
    kube-proxy             = {}
    vpc-cni                = { before_compute = true, configuration_values = jsonencode({ enableNetworkPolicy = "true" }) }
    eks-pod-identity-agent = { before_compute = true }
    metrics-server         = {}
  }

  eks_managed_node_groups = {
    main = {
      instance_types = ["t3.large"]
      min_size       = 3
      max_size       = 6
      desired_size   = 3
    }
  }
}

# Makes a load balancer for the Ingress
module "load_balancer_identity" {
  source  = "terraform-aws-modules/eks-pod-identity/aws"
  version = "2.12.0"

  name                            = "${var.name}-load-balancer"
  attach_aws_lb_controller_policy = true
  associations = {
    main = {
      cluster_name    = module.eks.cluster_name
      namespace       = "kube-system"
      service_account = "aws-load-balancer-controller"
    }
  }
}

# Copies our secrets, and only ours, from Secrets Manager into the cluster
module "secrets_identity" {
  source  = "terraform-aws-modules/eks-pod-identity/aws"
  version = "2.12.0"

  name                                  = "${var.name}-external-secrets"
  attach_external_secrets_policy        = true
  external_secrets_secrets_manager_arns = [for secret in aws_secretsmanager_secret.app : secret.arn]
  external_secrets_kms_key_arns         = [aws_kms_key.ledgerly.arn]
  associations = {
    main = {
      cluster_name    = module.eks.cluster_name
      namespace       = "external-secrets"
      service_account = "external-secrets"
    }
  }
}

resource "aws_ecr_repository" "app" {
  for_each             = toset(["identity", "core", "payments", "notifications", "web"])
  name                 = "${var.name}/${each.key}"
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
  encryption_configuration {
    encryption_type = "KMS"
    kms_key         = aws_kms_key.ledgerly.arn
  }
}
