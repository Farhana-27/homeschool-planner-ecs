variable "name" {
  description = "Prefix for resource names"
  type        = string
}

variable "aws_region" {
  description = "Region, used for the log configuration"
  type        = string
}

variable "vpc_id" {
  description = "VPC for the tasks security group"
  type        = string
}

variable "public_subnet_ids" {
  description = "Subnets the containers run in"
  type        = list(string)
}

variable "alb_security_group_id" {
  description = "Only this group may reach the containers"
  type        = string
}

variable "target_group_arn" {
  description = "Target group the service registers containers in"
  type        = string
}

variable "db_security_group_id" {
  description = "Database security group to open to the containers"
  type        = string
}

variable "db_address" {
  description = "Database hostname"
  type        = string
}

variable "db_port" {
  description = "Database port"
  type        = number
}

variable "db_name" {
  description = "Database name"
  type        = string
}

variable "db_secret_arn" {
  description = "Secrets Manager secret holding the database username and password"
  type        = string
}

variable "ecr_repository_url" {
  description = "Where the app image lives"
  type        = string
}

variable "image_tag" {
  description = "Image tag to run, the Git commit SHA"
  type        = string
}

variable "app_port" {
  description = "Port the app listens on"
  type        = number
  default     = 8080
}

variable "cpu" {
  description = "Task CPU units (256 = 0.25 vCPU)"
  type        = number
  default     = 256
}

variable "memory" {
  description = "Task memory in MiB"
  type        = number
  default     = 512
}

variable "desired_count" {
  description = "How many containers to run"
  type        = number
  default     = 1
}

variable "cognito_user_pool_id" {
  description = "Cognito user pool holding the planner's accounts"
  type        = string
}

variable "cognito_client_id" {
  description = "Cognito app client the planner logs in with"
  type        = string
}

variable "organiser_email" {
  description = "First person who can log in and invite others"
  type        = string
}
