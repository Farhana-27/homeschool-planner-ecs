output "github_actions_role_arn" {
  value = aws_iam_role.github_actions.arn
}

output "ecr_repository_url" {
  value = module.ecr.repository_url
}

output "cognito_user_pool_id" {
  value = aws_cognito_user_pool.planner.id
}

output "cognito_client_id" {
  value = aws_cognito_user_pool_client.app.id
}
