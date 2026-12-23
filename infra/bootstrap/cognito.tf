# User accounts live here, not in the infra layer, so a destroy never deletes them

# Verified by hand in the SES console
data "aws_sesv2_email_identity" "login" {
  email_identity = var.email_domain
}

resource "aws_cognito_user_pool" "planner" {
  name                = "planner-users"
  user_pool_tier      = "ESSENTIALS" # Needed for emailed codes
  deletion_protection = "ACTIVE"

  # People log in with their email address, in upper or lower case
  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  username_configuration {
    case_sensitive = false
  }

  # Cognito insists on PASSWORD being listed, but the app client below doesn't allow it
  sign_in_policy {
    allowed_first_auth_factors = ["PASSWORD", "EMAIL_OTP"]
  }

  # Invite-only: nobody can sign themselves up
  admin_create_user_config {
    allow_admin_create_user_only = true
  }

  # There are no passwords to reset
  account_recovery_setting {
    recovery_mechanism {
      name     = "admin_only"
      priority = 1
    }
  }

  email_configuration {
    email_sending_account = "DEVELOPER"
    source_arn            = data.aws_sesv2_email_identity.login.arn
    from_email_address    = "Homeschool Planner <planner@${var.email_domain}>"
  }

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_cognito_user_pool_client" "app" {
  name         = "planner-app"
  user_pool_id = aws_cognito_user_pool.planner.id

  # USER_AUTH is the flow that sends emailed codes
  explicit_auth_flows = ["ALLOW_USER_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"]

  # Minutes to enter the code
  auth_session_validity = 10

  # Don't reveal whether an email address has an account
  prevent_user_existence_errors = "ENABLED"
}

# The infra layer reads these to tell the app which user pool to use
resource "aws_ssm_parameter" "cognito_user_pool_id" {
  name  = "/planner/cognito/user-pool-id"
  type  = "String"
  value = aws_cognito_user_pool.planner.id
}

resource "aws_ssm_parameter" "cognito_client_id" {
  name  = "/planner/cognito/client-id"
  type  = "String"
  value = aws_cognito_user_pool_client.app.id
}
