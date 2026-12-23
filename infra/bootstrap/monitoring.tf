# Monitoring that outlives a destroy: the logs, the counts taken from them, the alert
# emails, and Grafana's read-only access

resource "aws_cloudwatch_log_group" "app" {
  name              = "/ecs/planner"
  retention_in_days = 14
}

# Turns lines in the app's log into numbers for the dashboard. No personal details are logged
locals {
  log_counts = {
    LoginSucceeded = "\"Login succeeded\""
    LoginFailed    = "\"Login failed\""
    TasksAdded     = "\"Task added\""
    TasksTicked    = "\"Task ticked\""
    EventsAdded    = "\"Event added\""
    AppErrors      = "?\"ERROR in\" ?\"[ERROR]\""
  }
}

resource "aws_cloudwatch_log_metric_filter" "app" {
  for_each = local.log_counts

  name           = each.key
  pattern        = each.value
  log_group_name = aws_cloudwatch_log_group.app.name

  metric_transformation {
    name          = each.key
    namespace     = "Planner"
    value         = "1"
    default_value = "0"
  }
}

resource "aws_sns_topic" "alerts" {
  name = "planner-alerts"
}

# AWS emails a link that has to be clicked before any alerts are sent
resource "aws_sns_topic_subscription" "alerts_email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# Grafana Cloud may use this role, but only when it sends our own external ID.
# Skipped until grafana_external_id is set

data "aws_iam_policy_document" "grafana_trust" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::${var.grafana_account_id}:root"]
    }

    condition {
      test     = "StringEquals"
      variable = "sts:ExternalId"
      values   = [var.grafana_external_id]
    }
  }
}

data "aws_iam_policy_document" "grafana_read" {
  # These actions can't be limited to particular resources
  statement {
    actions = [
      "cloudwatch:DescribeAlarms",
      "cloudwatch:DescribeAlarmHistory",
      "cloudwatch:DescribeAlarmsForMetric",
      "cloudwatch:GetMetricData",
      "cloudwatch:ListMetrics",
      "ec2:DescribeRegions",
      "logs:DescribeLogGroups",
      "logs:GetQueryResults",
      "logs:StopQuery"
    ]
    resources = ["*"]
  }

  # Only the planner's own logs can be read
  statement {
    actions = [
      "logs:GetLogEvents",
      "logs:GetLogGroupFields",
      "logs:StartQuery"
    ]
    resources = [
      aws_cloudwatch_log_group.app.arn,
      "${aws_cloudwatch_log_group.app.arn}:*"
    ]
  }
}

resource "aws_iam_role" "grafana" {
  count = var.grafana_external_id == "" ? 0 : 1

  name               = "planner-grafana-read"
  assume_role_policy = data.aws_iam_policy_document.grafana_trust.json
}

resource "aws_iam_role_policy" "grafana_read" {
  count = var.grafana_external_id == "" ? 0 : 1

  name   = "read-cloudwatch"
  role   = aws_iam_role.grafana[0].id
  policy = data.aws_iam_policy_document.grafana_read.json
}
