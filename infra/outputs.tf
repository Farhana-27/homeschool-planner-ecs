output "hosted_zone_id" {
  description = "ID of the labs hosted zone"
  value       = data.aws_route53_zone.labs.zone_id
}

