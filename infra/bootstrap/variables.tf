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
