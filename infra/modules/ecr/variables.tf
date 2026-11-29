variable "repository_name" {
  description = "Name of the ECR repository"
  type        = string
}

variable "images_to_keep" {
  description = "How many recent images to keep"
  type        = number
  default     = 10
}

