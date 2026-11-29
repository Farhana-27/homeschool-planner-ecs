variable "domain_name" {
  description = "Domain the certificate is for"
  type        = string
}

variable "zone_id" {
  description = "Route 53 hosted zone to put the validation record in"
  type        = string
}