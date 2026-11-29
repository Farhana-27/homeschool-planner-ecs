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

module "alb" {
  source            = "./modules/alb"
  name              = var.project_name
  vpc_id            = module.vpc.vpc_id
  public_subnet_ids = module.vpc.public_subnet_ids
  certificate_arn   = module.acm.certificate_arn
}

module "rds" {
  source             = "./modules/rds"
  name               = var.project_name
  vpc_id             = module.vpc.vpc_id
  private_subnet_ids = module.vpc.private_subnet_ids
}

