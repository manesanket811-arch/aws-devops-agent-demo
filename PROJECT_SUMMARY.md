# AWS DevOps Agent Demo - Project Summary

## Quick Reference

**GitHub Repository:** https://github.com/manesanket811-arch/aws-devops-agent-demo

**AWS Region:** eu-west-1

**Project Status:** ✅ FULLY DEPLOYED AND OPERATIONAL

---

## API Endpoints (Base URL)

```
https://oltb6bajp4.execute-api.eu-west-1.amazonaws.com/demo
```

| Endpoint | Method | Purpose | Status |
|----------|--------|---------|--------|
| `/ui` | GET | Dashboard UI | ✅ Working |
| `/status` | GET | Break mode status | ✅ Working |
| `/chaos` | POST | Toggle break mode | ✅ Working |
| `/logs` | GET | View Lambda logs | ✅ Working |
| `/investigation` | GET | Timeline investigation | ✅ Working |
| `/payment` | POST | Process payments | ✅ Working |

**Dashboard URL:** https://oltb6bajp4.execute-api.eu-west-1.amazonaws.com/demo/ui

---

## Infrastructure Overview

### AWS Resources Deployed

- **AWS DevOps Agent Space** (eu-west-1)
  - Space ID: `f7ba56a6-fba0-47b1-ae57-7dc887938c52`
  - Agent Space Role ARN: `arn:aws:aidevops:eu-west-1:604218333793:agentspace/f7ba56a6-fba0-47b1-ae57-7dc887938c52`

- **Lambda Functions** (3 total)
  - `devops-agent-demo-payment-service` - Processes payments with optional break mode
  - `devops-agent-demo-chaos-toggle` - Toggles break mode on payment service
  - `devops-agent-demo-ui` - Serves dashboard and handles all GET endpoints

- **API Gateway**
  - REST API ID: `oltb6bajp4`
  - Stage: `demo`
  - Integrated with all Lambda functions

- **VPC Setup**
  - VPC: `vpc-04049c3c631f4286d`
  - Public subnets in 2 AZs (eu-west-1a, eu-west-1b)
  - Security groups for Lambda and ALB

- **Systems Manager (SSM) Parameter Store**
  - `/devops-agent-demo/datadog/api_key` - Datadog API key (SecureString)
  - `/devops-agent-demo/datadog/app_key` - Datadog App key (SecureString)
  - `/devops-agent-demo/slack/webhook_url` - Slack webhook (SecureString)

---

## Datadog Integration

### Status: ✅ FULLY CONFIGURED AND WORKING

**Configuration:**
- Lambda Extension Layer: Version 68 (Datadog-Extension)
- Service name: `payment-service`
- Environment: `demo`
- Datadog instance: datadoghq.eu (EU region)
- Log collection: Enabled (`DD_SERVERLESS_LOGS_ENABLED=true`)

**How to view logs in Datadog:**
1. Go to Logs → Log Explorer in your Datadog account
2. Search: `service:payment-service env:demo`
3. You'll see JSON logs with events: payment_succeeded, request_received, errors, etc.

**Environment Variables Set in Lambda:**
```
DD_API_KEY = [actual credentials from Parameter Store]
DD_SITE = datadoghq.eu
DD_SERVICE = payment-service
DD_ENV = demo
DD_VERSION = 1.0.0
DD_SERVERLESS_LOGS_ENABLED = true
DD_FLUSH_TO_LOG = false
```

---

## Terraform Configuration

### Files Structure
```
terraform/
├── main.tf                          # Main infrastructure definition (737 lines)
├── terraform.tfvars                 # Local config (git-ignored, contains credentials)
├── terraform.tfvars.example         # Template for terraform.tfvars
└── cloudwatch_alerts_disabled.tf    # CloudWatch configuration
```

### Key Variables (terraform.tfvars)
```hcl
aws_region      = "eu-west-1"
project_name    = "devops-agent-demo"
datadog_api_key = "YOUR-ACTUAL-API-KEY"    # Must be provided
datadog_app_key = "YOUR-ACTUAL-APP-KEY"    # Must be provided
slack_webhook_url = "YOUR-SLACK-WEBHOOK"   # Optional
```

### Important Configuration Notes

**Credential Management:**
- Credentials are stored in **AWS SSM Parameter Store** with SecureString encryption
- Terraform uses `lifecycle { ignore_changes = [value] }` to prevent overwriting manually-updated credentials
- To update credentials: Edit `terraform.tfvars` → Run `terraform apply`

**Lambda Environment Variables:**
- Set at Terraform apply time
- Read from SSM Parameter Store via data sources
- Cannot be updated without running `terraform apply` again

---

## How to Deploy/Update

### Prerequisites
```bash
# AWS CLI configured with profile
aws configure --profile 008971658598_ccoe-administrator-dev

# Terraform installed (v1.5.0+)
terraform --version
```

### Initial Deployment
```bash
cd terraform/

# Copy and fill in credentials
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your Datadog API key, app key, and Slack webhook

# Deploy
terraform init
terraform plan
terraform apply
```

### Update Credentials
```bash
# 1. Edit terraform.tfvars with new credentials
# 2. Run apply (removes lifecycle restriction temporarily)
terraform apply -auto-approve
# 3. Lifecycle restrictions are automatically restored
```

### Update Lambda Code
```bash
# 1. Modify app/*.py files
# 2. Terraform will detect source_code_hash change and redeploy
terraform apply -auto-approve
```

### Destroy Infrastructure
```bash
terraform destroy
# Note: This will delete all AWS resources but NOT the SSM parameters (due to lifecycle rules)
```

---

## Testing

### Manual Test - Payment Endpoint
```bash
curl -X POST https://oltb6bajp4.execute-api.eu-west-1.amazonaws.com/demo/payment \
  -H "Content-Type: application/json" \
  -d '{"amount": 1000, "currency": "usd", "payment_method": "pm_card_visa"}'
```

### Manual Test - Toggle Chaos Mode
```bash
curl -X POST https://oltb6bajp4.execute-api.eu-west-1.amazonaws.com/demo/chaos
```

### Check Status
```bash
curl https://oltb6bajp4.execute-api.eu-west-1.amazonaws.com/demo/status
```

---

## Lambda Functions Explained

### payment_service (payment_handler.py)
- **Purpose:** Process payments with optional chaos injection
- **Break Mode:** When enabled, simulates Stripe SDK v13 breaking change
- **Environment Variables:**
  - `BREAK_MODE`: Toggle chaos injection
  - `ERROR_RATE`: Random error injection percentage
  - `SLACK_PARAM`: Slack webhook reference
- **Logs:** JSON structured logs sent to Datadog
- **Response:** 200 (success) or 500 (error)

### chaos_toggle (chaos_toggle.py)
- **Purpose:** Toggle BREAK_MODE on payment service
- **Function:** Updates payment_service Lambda environment variables
- **Use Case:** Simulate failures without redeploying

### ui_handler (ui_handler.py)
- **Purpose:** Serve dashboard and handle utility endpoints
- **Endpoints:**
  - `/ui` - HTML dashboard
  - `/status` - JSON status response
  - `/logs` - Proxy to Datadog logs
  - `/investigation` - Timeline view

---

## Important Files

| File | Purpose |
|------|---------|
| `terraform/main.tf` | Core infrastructure (IaC) |
| `app/payment_handler.py` | Payment Lambda handler |
| `app/chaos_toggle.py` | Chaos injection toggle Lambda |
| `app/ui_handler.py` | Dashboard and utility endpoints |
| `app/load_gen.py` | Load generation for testing |
| `terraform/terraform.tfvars.example` | Template for credentials |
| `.gitignore` | Prevents committing sensitive files |

---

## Troubleshooting

### Problem: Datadog logs not appearing
**Solution:**
1. Verify credentials in SSM Parameter Store: AWS Console → Systems Manager → Parameter Store
2. Check if `terraform.tfvars` has been updated with actual API key
3. Run `terraform apply` to sync credentials to Lambda environment
4. Make a test payment request and check Datadog Logs Explorer

### Problem: Payment endpoint returns 500
**Solution:**
1. Check Lambda logs: CloudWatch → Log Groups → `/aws/lambda/devops-agent-demo-payment-service`
2. Verify Lambda has IAM permissions for SSM access
3. Verify Python syntax in payment_handler.py

### Problem: Cannot access terraform state
**Solution:**
- Terraform state is stored locally in `terraform/.terraform/`
- Ensure AWS credentials are configured: `aws configure --profile <profile-name>`

### Problem: API Gateway endpoint not working
**Solution:**
1. Verify API Gateway is deployed: `terraform apply`
2. Check stage is `demo`: AWS Console → API Gateway
3. Verify Lambda permissions: CloudWatch Logs for API Gateway

---

## AWS CLI Configuration

**Profile Name:** `008971658598_ccoe-administrator-dev`

**Usage:**
```bash
aws s3 ls --profile 008971658598_ccoe-administrator-dev
aws ssm get-parameter --name /devops-agent-demo/datadog/api_key --with-decryption --profile 008971658598_ccoe-administrator-dev
```

---

## Quick Commands Reference

```bash
# Navigate to terraform directory
cd terraform/

# Check what will change
terraform plan

# Apply changes
terraform apply -auto-approve

# Destroy everything
terraform destroy -auto-approve

# View specific resource
terraform state show aws_lambda_function.payment_service

# List all resources
terraform state list

# View outputs
terraform output
```

---

## Next Steps for Development

1. **Modify Lambda code** → Edit `app/*.py` files → Run `terraform apply`
2. **Add new endpoints** → Update `terraform/main.tf` (API Gateway resources) → Run `terraform apply`
3. **Change environment** → Update `terraform.tfvars` variables → Run `terraform apply`
4. **Monitor in Datadog** → Check Logs Explorer for `service:payment-service`
5. **Scale resources** → Adjust Lambda memory/timeout in `terraform/main.tf` → Run `terraform apply`

---

## Repository Structure

```
aws-devops-agent-demo/
├── terraform/                      # Infrastructure as Code
│   ├── main.tf                    # Main configuration
│   ├── terraform.tfvars           # Credentials (git-ignored)
│   ├── terraform.tfvars.example   # Template
│   └── cloudwatch_alerts_disabled.tf
├── app/                           # Lambda function code
│   ├── payment_handler.py         # Payment processing
│   ├── chaos_toggle.py            # Chaos injection
│   ├── ui_handler.py              # Dashboard
│   ├── load_gen.py                # Load testing
│   └── notify.py                  # Notifications
├── runbook/                       # Documentation
│   └── DEMO_RUNBOOK.md
├── .gitignore                     # Git ignore rules
├── README.md                      # Project documentation
└── PROJECT_SUMMARY.md             # This file

```

---

## Contact & Support

**GitHub:** https://github.com/manesanket811-arch/aws-devops-agent-demo

**Email:** manesanket811@gmail.com

---

## Version History

| Date | Changes |
|------|---------|
| 2026-05-22 | Datadog integration fixed, credentials synced, GitHub repository created |
| 2026-05-20 | Infrastructure deployed in eu-west-1 |

---

**Last Updated:** 2026-05-22
**Status:** Production Ready ✅
**Deployment Verification:** 2026-05-22 16:45 UTC - All endpoints tested and operational, Datadog integration confirmed working
