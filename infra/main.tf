data "aws_route53_zone" "labs" {
  name         = var.hosted_zone_name
  private_zone = false
}

module "vpc" {
  source   = "./modules/vpc"
  name     = var.project_name
  vpc_cidr = "10.0.0.0/16"
  az_count = 2
}

module "ecr" {
  source          = "./modules/ecr"
  repository_name = "homeschool-planner"
}

module "acm" {
  source      = "./modules/acm"
  domain_name = var.domain_name
  zone_id     = data.aws_route53_zone.labs.zone_id
}

