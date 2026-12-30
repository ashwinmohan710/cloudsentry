# Incident alerts: SNS to Lambda to S3, plus an alarm if the instance fails its status checks.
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

resource "aws_iam_role" "archiver" {
  name = "${var.name}-archiver"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy" "archiver" {
  role = aws_iam_role.archiver.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "s3:PutObject", Resource = "${aws_s3_bucket.archive.arn}/incidents/*" },
      { Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"], Resource = "${aws_cloudwatch_log_group.archiver.arn}:*" },
    ]
  })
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

resource "aws_cloudwatch_metric_alarm" "status" {
  alarm_name          = "${var.name}-status-check"
  namespace           = "AWS/EC2"
  metric_name         = "StatusCheckFailed"
  statistic           = "Maximum"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  period              = 300
  evaluation_periods  = 2
  alarm_actions       = [aws_sns_topic.alerts.arn]
  dimensions          = { InstanceId = aws_instance.app.id }
}
