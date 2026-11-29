data "aws_route53_zone" "labs" {
  name         = var.hosted_zone_name
  private_zone = false
}
