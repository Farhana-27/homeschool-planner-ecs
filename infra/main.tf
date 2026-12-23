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

removed {
  from = module.ecr

  lifecycle {
    destroy = false
  }
}

data "aws_ecr_repository" "app" {
  name = "homeschool-planner"
}

# Saved by the bootstrap layer, which owns the user accounts
data "aws_ssm_parameter" "cognito_user_pool_id" {
  name = "/planner/cognito/user-pool-id"
}

data "aws_ssm_parameter" "cognito_client_id" {
  name = "/planner/cognito/client-id"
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
  source              = "./modules/rds"
  name                = var.project_name
  vpc_id              = module.vpc.vpc_id
  private_subnet_ids  = module.vpc.private_subnet_ids
  snapshot_identifier = var.db_snapshot_identifier
}

module "ecs" {
  source                = "./modules/ecs"
  name                  = var.project_name
  aws_region            = var.aws_region
  vpc_id                = module.vpc.vpc_id
  public_subnet_ids     = module.vpc.public_subnet_ids
  alb_security_group_id = module.alb.alb_security_group_id
  target_group_arn      = module.alb.target_group_arn
  db_security_group_id  = module.rds.db_security_group_id
  db_address            = module.rds.db_address
  db_port               = module.rds.db_port
  db_name               = module.rds.db_name
  db_secret_arn         = module.rds.master_secret_arn
  ecr_repository_url    = data.aws_ecr_repository.app.repository_url
  image_tag             = var.image_tag
  cognito_user_pool_id  = data.aws_ssm_parameter.cognito_user_pool_id.insecure_value
  cognito_client_id     = data.aws_ssm_parameter.cognito_client_id.insecure_value
  organiser_email       = var.organiser_email
}

module "alarms" {
  source                  = "./modules/alarms"
  name                    = var.project_name
  alb_arn_suffix          = module.alb.alb_arn_suffix
  target_group_arn_suffix = module.alb.target_group_arn_suffix
  db_identifier           = module.rds.db_identifier
  cluster_name            = module.ecs.cluster_name
  service_name            = module.ecs.service_name
}

resource "aws_route53_record" "app" {
  zone_id = data.aws_route53_zone.labs.zone_id
  name    = var.domain_name
  type    = "A"

  alias {
    name                   = module.alb.alb_dns_name
    zone_id                = module.alb.alb_zone_id
    evaluate_target_health = true
  }
}

