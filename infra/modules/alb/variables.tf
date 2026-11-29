variable "name" {
  description = "Prefix for resource names"
  type        = string
}

variable "vpc_id" {
  description = "VPC to create the load balancer in"
  type        = string
}

variable "public_subnet_ids" {
  description = "Public subnets for the load balancer"
  type        = list(string)
}

variable "certificate_arn" {
  description = "ACM certificate for HTTPS"
  type        = string
}

variable "app_port" {
  description = "Port the app listens on inside the container"
  type        = number
  default     = 8080
}

variable "health_check_path" {
  description = "Path the load balancer checks"
  type        = string
  default     = "/health"
}

