# ########################################################################
# # CLOUDWATCH ALERTS — DISABLED
# #
# # These resources created a duplicate investigation path:
# #   CW Alarm → SNS → Notify Lambda → DevOps Agent
# #
# # The primary path is Datadog Monitor → DD Webhook → DevOps Agent.
# # Re-enable by removing the leading "# " from each block.
# ########################################################################
#
# ########################################################################
# # Lambda — Slack Notifier / DevOps Agent trigger (SNS consumer)
# ########################################################################
#
# resource "aws_lambda_function" "notify" {
#   count            = var.slack_webhook_url != "" ? 1 : 0
#   function_name    = "${var.project_name}-notify"
#   role             = aws_iam_role.lambda_exec.arn
#   handler          = "notify.handler"
#   runtime          = "python3.12"
#   filename         = data.archive_file.payment_service.output_path
#   source_code_hash = data.archive_file.payment_service.output_base64sha256
#   timeout          = 30
#
#   environment {
#     variables = {
#       SLACK_PARAM     = "/${var.project_name}/slack/webhook_url"
#       AWS_REGION_NAME = var.aws_region
#       AGENT_SPACE_ID  = awscc_devopsagent_agent_space.demo.id
#     }
#   }
#
#   tags = local.tags
# }
#
# resource "aws_iam_role_policy" "lambda_devops_agent" {
#   name = "devops-agent-investigation"
#   role = aws_iam_role.lambda_exec.id
#   policy = jsonencode({
#     Version = "2012-10-17"
#     Statement = [{
#       Effect   = "Allow"
#       Action   = ["aidevops:CreateBacklogTask"]
#       Resource = "arn:${local.partition}:aidevops:${var.aws_region}:${local.account_id}:agentspace/${awscc_devopsagent_agent_space.demo.id}"
#     }]
#   })
# }
#
# resource "aws_lambda_permission" "sns_notify" {
#   count         = var.slack_webhook_url != "" ? 1 : 0
#   statement_id  = "AllowSNSInvoke"
#   action        = "lambda:InvokeFunction"
#   function_name = aws_lambda_function.notify[0].function_name
#   principal     = "sns.amazonaws.com"
#   source_arn    = aws_sns_topic.incidents.arn
# }
#
# resource "aws_sns_topic_subscription" "notify_lambda" {
#   count     = var.slack_webhook_url != "" ? 1 : 0
#   topic_arn = aws_sns_topic.incidents.arn
#   protocol  = "lambda"
#   endpoint  = aws_lambda_function.notify[0].arn
# }
#
# ########################################################################
# # CloudWatch — Metric Alarms
# ########################################################################
#
# # Alarm: API Gateway 5XX errors > 5 in 2 consecutive 1-minute periods
# resource "aws_cloudwatch_metric_alarm" "payment_errors" {
#   alarm_name          = "${var.project_name}-payment-service-errors"
#   alarm_description   = "Payment service 5XX error rate exceeded threshold — triggers DevOps Agent investigation"
#   comparison_operator = "GreaterThanThreshold"
#   evaluation_periods  = 2
#   metric_name         = "5XXError"
#   namespace           = "AWS/ApiGateway"
#   period              = 60
#   statistic           = "Sum"
#   threshold           = 5
#   treat_missing_data  = "notBreaching"
#
#   dimensions = {
#     ApiName = aws_api_gateway_rest_api.demo.name
#     Stage   = "demo"
#   }
#
#   alarm_actions = [aws_sns_topic.incidents.arn]
#   ok_actions    = [aws_sns_topic.incidents.arn]
#   tags          = local.tags
# }
#
# # Alarm: Lambda duration p95 > 5s
# resource "aws_cloudwatch_metric_alarm" "payment_latency" {
#   alarm_name          = "${var.project_name}-payment-service-latency"
#   alarm_description   = "Payment service p95 latency exceeded 5 seconds"
#   comparison_operator = "GreaterThanThreshold"
#   evaluation_periods  = 2
#   extended_statistic  = "p95"
#   metric_name         = "Duration"
#   namespace           = "AWS/Lambda"
#   period              = 60
#   threshold           = 5000
#   treat_missing_data  = "notBreaching"
#
#   dimensions = {
#     FunctionName = aws_lambda_function.payment_service.function_name
#   }
#
#   alarm_actions = [aws_sns_topic.incidents.arn]
#   tags          = local.tags
# }
#
# ########################################################################
# # SNS — Incident notification topic
# ########################################################################
#
# resource "aws_sns_topic" "incidents" {
#   name = "${var.project_name}-incidents"
#   tags = local.tags
# }
#
# ########################################################################
# # Outputs (CloudWatch / SNS)
# ########################################################################
#
# output "sns_topic_arn" {
#   description = "SNS topic ARN for incident notifications"
#   value       = aws_sns_topic.incidents.arn
# }
#
# output "cloudwatch_alarm_payment_errors" {
#   description = "Name of the error rate CloudWatch alarm"
#   value       = aws_cloudwatch_metric_alarm.payment_errors.alarm_name
# }
