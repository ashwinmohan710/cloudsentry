resource "aws_cloudwatch_log_group" "service" {
  for_each          = local.services
  name              = "/ecs/${var.name}/${each.key}"
  retention_in_days = 14
}

resource "aws_sns_topic" "alerts" {
  name = "${var.name}-alerts"
}

resource "aws_s3_bucket" "archive" {
  bucket_prefix = "${var.name}-incidents-"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "archive" {
  bucket                  = aws_s3_bucket.archive.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

data "archive_file" "archiver" {
  type        = "zip"
  source_file = "${path.module}/../lambda/archive_alert.py"
  output_path = "${path.module}/build/archive_alert.zip"
}

resource "aws_cloudwatch_log_group" "archiver" {
  name              = "/aws/lambda/${var.name}-archiver"
  retention_in_days = 14
}

resource "aws_lambda_function" "archiver" {
  function_name    = "${var.name}-archiver"
  role             = aws_iam_role.archiver.arn
  runtime          = "python3.12"
  handler          = "archive_alert.handler"
  filename         = data.archive_file.archiver.output_path
  source_code_hash = data.archive_file.archiver.output_base64sha256

  environment {
    variables = { ARCHIVE_BUCKET = aws_s3_bucket.archive.bucket }
  }

  depends_on = [aws_cloudwatch_log_group.archiver]
}

resource "aws_sns_topic_subscription" "archiver" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "lambda"
  endpoint  = aws_lambda_function.archiver.arn
}

resource "aws_lambda_permission" "sns" {
  statement_id  = "AllowAlertTopic"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.archiver.function_name
  principal     = "sns.amazonaws.com"
  source_arn    = aws_sns_topic.alerts.arn
}

resource "aws_cloudwatch_metric_alarm" "monitor_unhealthy" {
  alarm_name          = "${var.name}-monitor-unhealthy"
  namespace           = "AWS/ApplicationELB"
  metric_name         = "HealthyHostCount"
  statistic           = "Minimum"
  comparison_operator = "LessThanThreshold"
  threshold           = 1
  period              = 60
  evaluation_periods  = 3
  treat_missing_data  = "breaching"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
    TargetGroup  = aws_lb_target_group.monitor.arn_suffix
  }
}
