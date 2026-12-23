variable "github_repo" {
  description = "GitHub repository allowed to use the role, as owner@id/name@id (the format GitHub uses in the OIDC sub claim)"
  type        = string
  default     = "Farhana-27@219519896/homeschool-planner-ecs@1473585700"
}

variable "email_domain" {
  description = "Domain verified in SES that login codes are sent from"
  type        = string
  default     = "labs.farhanatasneem.co.uk"
}

variable "alert_email" {
  description = "Where alarm emails go. Set in terraform.tfvars, which Git ignores"
  type        = string
}

variable "grafana_account_id" {
  description = "Grafana Labs' own AWS account, shown on the CloudWatch data source page in Grafana"
  type        = string
  default     = "008923505280"
}

variable "grafana_external_id" {
  description = "External ID from the same page. Set in terraform.tfvars, or leave empty to skip Grafana"
  type        = string
  default     = ""
}
