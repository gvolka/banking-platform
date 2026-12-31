terraform {
  required_version = ">= 1.10"
  required_providers {
    tls = {
      source  = "hashicorp/tls"
      version = "4.4.2"
    }
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.66.0"
    }
  }

  # Make the bucket first, then uncomment. The state holds passwords, so never keep it in git.
  # backend "s3" {
  #   bucket       = "your-state-bucket"
  #   key          = "ledgerly/terraform.tfstate"
  #   region       = "eu-west-2"
  #   encrypt      = true
  #   use_lockfile = true
  # }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { project = var.name, managed_by = "terraform" }
  }
}
