########################################################################
# AWS DevOps Agent — Demo Sandbox Environment
# Creates: Agent Space, IAM roles, sample payment app, Datadog webhook
########################################################################

terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.40"
    }
    awscc = {
      source  = "hashicorp/awscc"
      version = "~> 1.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

provider "awscc" {
  region = var.aws_region
}

########################################################################
# VARIABLES
########################################################################

variable "aws_region" {
  description = "AWS region to deploy into (must be a supported DevOps Agent region)"
  default     = "us-east-1"
  validation {
    condition = contains([
      "us-east-1", "us-west-2",
      "ap-southeast-2", "ap-northeast-1",
      "eu-central-1", "eu-west-1"
    ], var.aws_region)
    error_message = "Region must be one supported by AWS DevOps Agent."
  }
}

variable "project_name" {
  description = "Prefix used for all resource names"
  default     = "devops-agent-demo"
}

variable "datadog_api_key" {
  description = "Datadog API key (read-only) for telemetry integration"
  type        = string
  sensitive   = true
  default     = ""
}

variable "datadog_app_key" {
  description = "Datadog APP key (read-only) for telemetry integration"
  type        = string
  sensitive   = true
  default     = ""
}

variable "slack_webhook_url" {
  description = "Slack incoming webhook URL for incident notifications"
  type        = string
  sensitive   = true
  default     = ""
}

########################################################################
# DATA SOURCES
########################################################################

data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  partition  = data.aws_partition.current.partition
  tags = {
    Project     = var.project_name
    Environment = "demo"
    ManagedBy   = "terraform"
  }
}

########################################################################
# IAM — Agent Space Role
########################################################################

data "aws_iam_policy_document" "agent_space_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "AWS"
      identifiers = ["arn:${local.partition}:iam::${local.account_id}:root"]
    }
  }
}

resource "aws_iam_role" "agent_space" {
  name               = "${var.project_name}-AgentSpaceRole"
  assume_role_policy = data.aws_iam_policy_document.agent_space_assume.json
  tags               = local.tags
}

resource "aws_iam_role_policy_attachment" "agent_space_policy" {
  role       = aws_iam_role.agent_space.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/AIDevOpsAgentAccessPolicy"
}

########################################################################
# IAM — Operator Web App Role
########################################################################

data "aws_iam_policy_document" "operator_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "AWS"
      identifiers = ["arn:${local.partition}:iam::${local.account_id}:root"]
    }
  }
}

resource "aws_iam_role" "operator" {
  name               = "${var.project_name}-OperatorRole"
  assume_role_policy = data.aws_iam_policy_document.operator_assume.json
  tags               = local.tags
}

resource "aws_iam_role_policy_attachment" "operator_policy" {
  role       = aws_iam_role.operator.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/AIDevOpsOperatorAppAccessPolicy"
}

########################################################################
# DevOps Agent Space
########################################################################

resource "awscc_devopsagent_agent_space" "demo" {
  name        = var.project_name
  description = "Test Agent for CC Session"
  tags = [
    { key = "Project", value = var.project_name },
    { key = "Environment", value = "demo" },
    { key = "ManagedBy", value = "terraform" },
    { key = "Name", value = "${var.project_name}-agent-space" },
  ]
}

########################################################################
# SSM — Store Datadog credentials securely
########################################################################

resource "aws_ssm_parameter" "datadog_api_key" {
  name        = "/${var.project_name}/datadog/api_key"
  type        = "SecureString"
  value       = var.datadog_api_key != "" ? var.datadog_api_key : "placeholder"
  description = "Datadog API key for DevOps Agent integration"
  tags        = local.tags

  lifecycle {
    ignore_changes = [value]
  }
}

data "aws_ssm_parameter" "dd_api_key" {
  name            = "/${var.project_name}/datadog/api_key"
  with_decryption = true
  depends_on      = [aws_ssm_parameter.datadog_api_key]
}

resource "aws_ssm_parameter" "datadog_app_key" {
  name        = "/${var.project_name}/datadog/app_key"
  type        = "SecureString"
  value       = var.datadog_app_key != "" ? var.datadog_app_key : "placeholder"
  description = "Datadog App key for DevOps Agent integration"
  tags        = local.tags

  lifecycle {
    ignore_changes = [value]
  }
}

resource "aws_ssm_parameter" "slack_webhook" {
  name        = "/${var.project_name}/slack/webhook_url"
  type        = "SecureString"
  value       = var.slack_webhook_url != "" ? var.slack_webhook_url : "placeholder"
  description = "Slack webhook URL for incident notifications"
  tags        = local.tags

  lifecycle {
    ignore_changes = [value]
  }
}

########################################################################
# VPC — Simple demo VPC for the sample app
########################################################################

resource "aws_vpc" "demo" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags                 = merge(local.tags, { Name = "${var.project_name}-vpc" })
}

resource "aws_subnet" "public_a" {
  vpc_id                  = aws_vpc.demo.id
  cidr_block              = "10.0.1.0/24"
  availability_zone       = "${var.aws_region}a"
  map_public_ip_on_launch = true
  tags                    = merge(local.tags, { Name = "${var.project_name}-public-a" })
}

resource "aws_subnet" "public_b" {
  vpc_id                  = aws_vpc.demo.id
  cidr_block              = "10.0.2.0/24"
  availability_zone       = "${var.aws_region}b"
  map_public_ip_on_launch = true
  tags                    = merge(local.tags, { Name = "${var.project_name}-public-b" })
}

resource "aws_internet_gateway" "demo" {
  vpc_id = aws_vpc.demo.id
  tags   = merge(local.tags, { Name = "${var.project_name}-igw" })
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.demo.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.demo.id
  }
  tags = merge(local.tags, { Name = "${var.project_name}-rt-public" })
}

resource "aws_route_table_association" "public_a" {
  subnet_id      = aws_subnet.public_a.id
  route_table_id = aws_route_table.public.id
}

resource "aws_route_table_association" "public_b" {
  subnet_id      = aws_subnet.public_b.id
  route_table_id = aws_route_table.public.id
}

########################################################################
# Security Groups
########################################################################

resource "aws_security_group" "lambda" {
  name        = "${var.project_name}-lambda-sg"
  description = "Security group for demo Lambda functions"
  vpc_id      = aws_vpc.demo.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = local.tags
}

resource "aws_security_group" "alb" {
  name        = "${var.project_name}-alb-sg"
  description = "Security group for demo ALB"
  vpc_id      = aws_vpc.demo.id

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = local.tags
}

########################################################################
# IAM — Lambda Execution Role
########################################################################

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda_exec" {
  name               = "${var.project_name}-lambda-exec"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
  tags               = local.tags
}

resource "aws_iam_role_policy_attachment" "lambda_basic" {
  role       = aws_iam_role.lambda_exec.name
  policy_arn = "arn:${local.partition}:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

resource "aws_iam_role_policy" "lambda_ssm" {
  name = "ssm-read"
  role = aws_iam_role.lambda_exec.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["ssm:GetParameter", "ssm:GetParameters"]
      Resource = "arn:${local.partition}:ssm:${var.aws_region}:${local.account_id}:parameter/${var.project_name}/*"
    }]
  })
}

########################################################################
# Lambda — Payment Service (Normal mode)
########################################################################

data "archive_file" "payment_service" {
  type        = "zip"
  source_dir  = "${path.module}/../app"
  output_path = "${path.module}/payment_service.zip"
}

resource "aws_lambda_function" "payment_service" {
  function_name    = "${var.project_name}-payment-service"
  role             = aws_iam_role.lambda_exec.arn
  handler          = "payment_handler.handler"
  runtime          = "python3.12"
  filename         = data.archive_file.payment_service.output_path
  source_code_hash = data.archive_file.payment_service.output_base64sha256
  timeout          = 30
  memory_size      = 256

  layers = [
    "arn:aws:lambda:${var.aws_region}:464622532012:layer:Datadog-Extension:68"
  ]

  environment {
    variables = {
      ENVIRONMENT  = "demo"
      SERVICE_NAME = "payment-service"
      BREAK_MODE   = "false"
      ERROR_RATE   = "0"
      SLACK_PARAM  = "/${var.project_name}/slack/webhook_url"
      DD_API_KEY   = data.aws_ssm_parameter.dd_api_key.value
      DD_SITE      = "datadoghq.eu"
      DD_SERVICE   = "payment-service"
      DD_ENV       = "demo"
      DD_VERSION   = "1.0.0"
      DD_SERVERLESS_LOGS_ENABLED = "true"
      DD_FLUSH_TO_LOG            = "false"
    }
  }

  tags = merge(local.tags, {
    "devops-agent:service" = "payment-service"
    "devops-agent:env"     = "demo"
  })
}

########################################################################
# Lambda — Chaos Toggle (flips BREAK_MODE on payment-service)
########################################################################

resource "aws_iam_role_policy" "lambda_update_env" {
  name = "update-lambda-env"
  role = aws_iam_role.lambda_exec.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["lambda:UpdateFunctionConfiguration", "lambda:GetFunctionConfiguration"]
      Resource = aws_lambda_function.payment_service.arn
    }]
  })
}


resource "aws_lambda_function" "chaos_toggle" {
  function_name    = "${var.project_name}-chaos-toggle"
  role             = aws_iam_role.lambda_exec.arn
  handler          = "chaos_toggle.handler"
  runtime          = "python3.12"
  filename         = data.archive_file.payment_service.output_path
  source_code_hash = data.archive_file.payment_service.output_base64sha256
  timeout          = 30

  environment {
    variables = {
      TARGET_FUNCTION = aws_lambda_function.payment_service.function_name
      AWS_REGION_NAME = var.aws_region
    }
  }

  tags = local.tags
}

########################################################################
# API Gateway — REST API for the demo app
########################################################################

resource "aws_api_gateway_rest_api" "demo" {
  name        = "${var.project_name}-api"
  description = "Demo payment API for AWS DevOps Agent presentation"
  tags        = local.tags
}

resource "aws_api_gateway_resource" "payment" {
  rest_api_id = aws_api_gateway_rest_api.demo.id
  parent_id   = aws_api_gateway_rest_api.demo.root_resource_id
  path_part   = "payment"
}

resource "aws_api_gateway_method" "payment_post" {
  rest_api_id   = aws_api_gateway_rest_api.demo.id
  resource_id   = aws_api_gateway_resource.payment.id
  http_method   = "POST"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "payment" {
  rest_api_id             = aws_api_gateway_rest_api.demo.id
  resource_id             = aws_api_gateway_resource.payment.id
  http_method             = aws_api_gateway_method.payment_post.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.payment_service.invoke_arn
}

resource "aws_api_gateway_resource" "chaos" {
  rest_api_id = aws_api_gateway_rest_api.demo.id
  parent_id   = aws_api_gateway_rest_api.demo.root_resource_id
  path_part   = "chaos"
}

resource "aws_api_gateway_method" "chaos_post" {
  rest_api_id   = aws_api_gateway_rest_api.demo.id
  resource_id   = aws_api_gateway_resource.chaos.id
  http_method   = "POST"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "chaos" {
  rest_api_id             = aws_api_gateway_rest_api.demo.id
  resource_id             = aws_api_gateway_resource.chaos.id
  http_method             = aws_api_gateway_method.chaos_post.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.chaos_toggle.invoke_arn
}

########################################################################
# Lambda — Demo UI (serves dashboard + /status endpoint)
########################################################################

resource "aws_lambda_function" "ui" {
  function_name    = "${var.project_name}-ui"
  role             = aws_iam_role.lambda_exec.arn
  handler          = "ui_handler.handler"
  runtime          = "python3.12"
  filename         = data.archive_file.payment_service.output_path
  source_code_hash = data.archive_file.payment_service.output_base64sha256
  timeout          = 10

  environment {
    variables = {
      PAYMENT_LAMBDA_NAME = aws_lambda_function.payment_service.function_name
      AWS_REGION_NAME     = var.aws_region
      API_BASE_URL        = "https://${aws_api_gateway_rest_api.demo.id}.execute-api.${var.aws_region}.amazonaws.com/demo"
      PROJECT_NAME        = var.project_name
      AGENT_SPACE_ID      = awscc_devopsagent_agent_space.demo.id
    }
  }
  tags = local.tags
}

resource "aws_iam_role_policy" "lambda_ui_read" {
  name = "ui-read-access"
  role = aws_iam_role.lambda_exec.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["lambda:GetFunctionConfiguration"]
        Resource = aws_lambda_function.payment_service.arn
      },
      {
        Effect = "Allow"
        Action = ["ssm:GetParameter"]
        Resource = [
          "arn:${local.partition}:ssm:${var.aws_region}:${local.account_id}:parameter/${var.project_name}/datadog/api_key",
          "arn:${local.partition}:ssm:${var.aws_region}:${local.account_id}:parameter/${var.project_name}/datadog/app_key",
        ]
      }
    ]
  })
}

# API Gateway — GET /ui
resource "aws_api_gateway_resource" "ui" {
  rest_api_id = aws_api_gateway_rest_api.demo.id
  parent_id   = aws_api_gateway_rest_api.demo.root_resource_id
  path_part   = "ui"
}

resource "aws_api_gateway_method" "ui_get" {
  rest_api_id   = aws_api_gateway_rest_api.demo.id
  resource_id   = aws_api_gateway_resource.ui.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "ui" {
  rest_api_id             = aws_api_gateway_rest_api.demo.id
  resource_id             = aws_api_gateway_resource.ui.id
  http_method             = aws_api_gateway_method.ui_get.http_method
  type                    = "AWS_PROXY"
  integration_http_method = "POST"
  uri                     = aws_lambda_function.ui.invoke_arn
}

# API Gateway — GET /status
resource "aws_api_gateway_resource" "status" {
  rest_api_id = aws_api_gateway_rest_api.demo.id
  parent_id   = aws_api_gateway_rest_api.demo.root_resource_id
  path_part   = "status"
}

resource "aws_api_gateway_method" "status_get" {
  rest_api_id   = aws_api_gateway_rest_api.demo.id
  resource_id   = aws_api_gateway_resource.status.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "status" {
  rest_api_id             = aws_api_gateway_rest_api.demo.id
  resource_id             = aws_api_gateway_resource.status.id
  http_method             = aws_api_gateway_method.status_get.http_method
  type                    = "AWS_PROXY"
  integration_http_method = "POST"
  uri                     = aws_lambda_function.ui.invoke_arn
}

# API Gateway — GET /logs (Datadog logs proxy)
resource "aws_api_gateway_resource" "logs" {
  rest_api_id = aws_api_gateway_rest_api.demo.id
  parent_id   = aws_api_gateway_rest_api.demo.root_resource_id
  path_part   = "logs"
}

resource "aws_api_gateway_method" "logs_get" {
  rest_api_id   = aws_api_gateway_rest_api.demo.id
  resource_id   = aws_api_gateway_resource.logs.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "logs" {
  rest_api_id             = aws_api_gateway_rest_api.demo.id
  resource_id             = aws_api_gateway_resource.logs.id
  http_method             = aws_api_gateway_method.logs_get.http_method
  type                    = "AWS_PROXY"
  integration_http_method = "POST"
  uri                     = aws_lambda_function.ui.invoke_arn
}

# API Gateway — GET /investigation (investigation timeline proxy)
resource "aws_api_gateway_resource" "investigation" {
  rest_api_id = aws_api_gateway_rest_api.demo.id
  parent_id   = aws_api_gateway_rest_api.demo.root_resource_id
  path_part   = "investigation"
}

resource "aws_api_gateway_method" "investigation_get" {
  rest_api_id   = aws_api_gateway_rest_api.demo.id
  resource_id   = aws_api_gateway_resource.investigation.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "investigation" {
  rest_api_id             = aws_api_gateway_rest_api.demo.id
  resource_id             = aws_api_gateway_resource.investigation.id
  http_method             = aws_api_gateway_method.investigation_get.http_method
  type                    = "AWS_PROXY"
  integration_http_method = "POST"
  uri                     = aws_lambda_function.ui.invoke_arn
}

resource "aws_lambda_permission" "apigw_ui" {
  statement_id  = "AllowAPIGatewayUI"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.ui.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.demo.execution_arn}/*/*"
}

resource "aws_api_gateway_deployment" "demo" {
  rest_api_id = aws_api_gateway_rest_api.demo.id
  depends_on = [
    aws_api_gateway_integration.payment,
    aws_api_gateway_integration.chaos,
    aws_api_gateway_integration.ui,
    aws_api_gateway_integration.status,
    aws_api_gateway_integration.logs,
    aws_api_gateway_integration.investigation,
  ]
  triggers = {
    redeployment = sha1(jsonencode([
      aws_api_gateway_resource.ui.id,
      aws_api_gateway_resource.status.id,
      aws_api_gateway_resource.logs.id,
      aws_api_gateway_resource.investigation.id,
      aws_api_gateway_method.ui_get.id,
      aws_api_gateway_method.status_get.id,
      aws_api_gateway_method.logs_get.id,
      aws_api_gateway_method.investigation_get.id,
    ]))
  }
  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_api_gateway_stage" "demo" {
  rest_api_id   = aws_api_gateway_rest_api.demo.id
  deployment_id = aws_api_gateway_deployment.demo.id
  stage_name    = "demo"

  tags = local.tags
}

resource "aws_lambda_permission" "apigw_payment" {
  statement_id  = "AllowAPIGatewayPayment"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.payment_service.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.demo.execution_arn}/*/*"
}

resource "aws_lambda_permission" "apigw_chaos" {
  statement_id  = "AllowAPIGatewayChaos"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.chaos_toggle.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.demo.execution_arn}/*/*"
}

########################################################################
# CloudWatch — Log Groups
########################################################################

resource "aws_cloudwatch_log_group" "payment_service" {
  name              = "/aws/lambda/${var.project_name}-payment-service"
  retention_in_days = 7
  tags              = local.tags
}

resource "aws_cloudwatch_log_group" "api_gw" {
  name              = "/aws/apigateway/${var.project_name}"
  retention_in_days = 7
  tags              = local.tags
}

########################################################################
# OUTPUTS
########################################################################

output "api_base_url" {
  description = "Base URL for the demo payment API"
  value       = aws_api_gateway_stage.demo.invoke_url
}

output "demo_ui_url" {
  description = "URL for the interactive demo dashboard"
  value       = "${aws_api_gateway_stage.demo.invoke_url}/ui"
}

output "payment_endpoint" {
  description = "POST endpoint to simulate payments (normal traffic)"
  value       = "${aws_api_gateway_stage.demo.invoke_url}/payment"
}

output "chaos_endpoint" {
  description = "POST endpoint to toggle break mode on/off"
  value       = "${aws_api_gateway_stage.demo.invoke_url}/chaos"
}

output "agent_space_role_arn" {
  description = "ARN of the IAM role to use when creating the Agent Space"
  value       = aws_iam_role.agent_space.arn
}

output "operator_role_arn" {
  description = "ARN of the IAM role for the Operator Web App"
  value       = aws_iam_role.operator.arn
}


output "lambda_payment_service" {
  description = "Name of the payment service Lambda function"
  value       = aws_lambda_function.payment_service.function_name
}

output "agent_space_arn" {
  description = "ARN of the DevOps Agent Space"
  value       = awscc_devopsagent_agent_space.demo.arn
}

output "agent_space_id" {
  description = "ID of the DevOps Agent Space"
  value       = awscc_devopsagent_agent_space.demo.agent_space_id
}
