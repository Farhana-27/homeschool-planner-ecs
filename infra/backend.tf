terraform {
  backend "s3" {
    bucket       = "planner-tfstate-389634598048"
    key          = "homeschool-planner/terraform.tfstate"
    region       = "eu-west-2"
    encrypt      = true
    use_lockfile = true
  }
}