variable "name" {
  description = "Prefix for alarm names"
  type        = string
}

variable "alb_arn_suffix" {
  description = "Load balancer ID as CloudWatch knows it"
  type        = string
}

variable "target_group_arn_suffix" {
  description = "Target group ID as CloudWatch knows it"
  type        = string
}

variable "db_identifier" {
  description = "Database server name"
  type        = string
}

variable "cluster_name" {
  description = "ECS cluster name"
  type        = string
}

variable "service_name" {
  description = "ECS service name"
  type        = string
}
