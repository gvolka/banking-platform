variable "name" {
  description = "Goes in front of everything's name"
  type        = string
  default     = "ledgerly"
}

variable "region" {
  description = "London, so customer data stays in the UK"
  type        = string
  default     = "eu-west-2"
}

variable "admin_cidrs" {
  description = "Addresses that may reach the Kubernetes API, such as your office's"
  type        = list(string)

  validation {
    condition     = !contains(var.admin_cidrs, "0.0.0.0/0")
    error_message = "Don't open the cluster to the whole internet."
  }
}
