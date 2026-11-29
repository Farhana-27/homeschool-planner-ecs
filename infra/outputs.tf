output "hosted_zone_id" {
  description = "ID of the labs hosted zone"
  value       = data.aws_route53_zone.labs.zone_id
}

output "ecr_repository_url" {
  description = "Where to push the app image"
  value       = data.aws_ecr_repository.app.repository_url
}

output "app_url" {
  description = "The live site"
  value       = "https://${var.domain_name}"
}

