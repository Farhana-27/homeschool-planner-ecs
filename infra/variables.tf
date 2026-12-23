variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "eu-west-2"
}

variable "project_name" {
  description = "Prefix used in resource names"
  type        = string
  default     = "planner"
}

variable "hosted_zone_name" {
  description = "Existing Route 53 hosted zone, created by hand and delegated from Cloudflare"
  type        = string
  default     = "labs.farhanatasneem.co.uk"
}

variable "domain_name" {
  description = "Public address of the app"
  type        = string
  default     = "tm.labs.farhanatasneem.co.uk"
}

variable "image_tag" {
  description = "Image tag to deploy (Git commit SHA), passed in at apply time"
  type        = string
}

variable "db_snapshot_identifier" {
  description = "Snapshot to restore the database from, found by the deploy pipeline"
  type        = string
  default     = null
}

variable "organiser_email" {
  description = "First person who can log in and invite others, from the ORGANISER_EMAIL secret in GitHub"
  type        = string
  default     = ""
}
