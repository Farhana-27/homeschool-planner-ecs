# Emails when something is wrong. Destroyed with the app, so they never fire while it's off

data "aws_sns_topic" "alerts" {
  name = "planner-alerts"
}

locals {
  alerts = [data.aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "app_down" {
  alarm_name        = "${var.name}-app-down"
  alarm_description = "No healthy containers for 5 minutes, so nobody can use the planner."
  alarm_actions     = local.alerts
  ok_actions        = local.alerts

  namespace           = "AWS/ApplicationELB"
  metric_name         = "HealthyHostCount"
  statistic           = "Maximum"
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  period              = 60
  evaluation_periods  = 5
  treat_missing_data  = "breaching"

  dimensions = {
    LoadBalancer = var.alb_arn_suffix
    TargetGroup  = var.target_group_arn_suffix
  }
}

resource "aws_cloudwatch_metric_alarm" "errors" {
  alarm_name        = "${var.name}-errors"
  alarm_description = "At least 5 requests failed with a server error (5xx) in 5 minutes."
  alarm_actions     = local.alerts
  ok_actions        = local.alerts

  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = 5
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"

  metric_query {
    id          = "total"
    expression  = "FILL(app, 0) + FILL(alb, 0)"
    label       = "Server errors"
    return_data = true
  }

  # Errors from the app itself
  metric_query {
    id = "app"

    metric {
      namespace   = "AWS/ApplicationELB"
      metric_name = "HTTPCode_Target_5XX_Count"
      stat        = "Sum"
      period      = 300
      dimensions  = { LoadBalancer = var.alb_arn_suffix }
    }
  }

  # Errors from the load balancer when it can't reach the app
  metric_query {
    id = "alb"

    metric {
      namespace   = "AWS/ApplicationELB"
      metric_name = "HTTPCode_ELB_5XX_Count"
      stat        = "Sum"
      period      = 300
      dimensions  = { LoadBalancer = var.alb_arn_suffix }
    }
  }
}

resource "aws_cloudwatch_metric_alarm" "database_storage" {
  alarm_name        = "${var.name}-database-storage"
  alarm_description = "The database has less than 2 GB of its 20 GB left."
  alarm_actions     = local.alerts
  ok_actions        = local.alerts

  namespace           = "AWS/RDS"
  metric_name         = "FreeStorageSpace"
  statistic           = "Minimum"
  comparison_operator = "LessThanThreshold"
  threshold           = 2 * 1024 * 1024 * 1024
  period              = 300
  evaluation_periods  = 1

  dimensions = { DBInstanceIdentifier = var.db_identifier }
}

resource "aws_cloudwatch_metric_alarm" "high_cpu" {
  alarm_name        = "${var.name}-high-cpu"
  alarm_description = "The app has used over 80% of its CPU for 15 minutes."
  alarm_actions     = local.alerts
  ok_actions        = local.alerts

  namespace           = "AWS/ECS"
  metric_name         = "CPUUtilization"
  statistic           = "Average"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 80
  period              = 300
  evaluation_periods  = 3

  dimensions = {
    ClusterName = var.cluster_name
    ServiceName = var.service_name
  }
}
