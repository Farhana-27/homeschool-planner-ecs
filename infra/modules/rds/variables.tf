variable "name" {
  description = "Prefix for resource names"
  type        = string
}

variable "vpc_id" {
  description = "VPC for the database security group"
  type        = string
}

variable "private_subnet_ids" {
  description = "Private subnets for the database"
  type        = list(string)
}

variable "db_name" {
  description = "Name of the database created inside Postgres"
  type        = string
  default     = "planner"
}

variable "db_username" {
  description = "Master username"
  type        = string
  default     = "planner"
}

variable "instance_class" {
  description = "Size of the database server"
  type        = string
  default     = "db.t4g.micro"
}

variable "snapshot_identifier" {
  description = "Snapshot to restore the database from, or null to start empty"
  type        = string
  default     = null
}
