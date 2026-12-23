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

output "grafana_role_arn" {
  description = "Paste this into Grafana's CloudWatch data source"
  value       = one(aws_iam_role.grafana[*].arn)
}
