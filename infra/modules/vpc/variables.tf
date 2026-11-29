variable "name" {
  description = "Prefix for resource names"
  type        = string
}

variable "vpc_cidr" {
  description = "IP range for the whole VPC"
  type        = string
}

variable "az_count" {
  description = "How many availability zones to use"
  type        = number
  default     = 2
}