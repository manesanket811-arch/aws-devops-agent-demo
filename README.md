# AWS DevOps Agent — Demo Package

A complete sandbox environment for demonstrating AWS DevOps Agent live
during a presentation. Deploys a realistic payment service with a
controllable bug that the agent will autonomously investigate.

## What's Included

```
aws-devops-agent-demo/
├── terraform/
│   ├── main.tf                  ← All AWS infrastructure (IaC)
│   └── terraform.tfvars.example ← Variables template
├── app/
│   ├── payment_handler.py       ← Payment service Lambda (with bug injection)
│   ├── chaos_toggle.py          ← Bug on/off toggle Lambda
│   └── load_gen.py              ← Traffic generator script
└── runbook/
    └── DEMO_RUNBOOK.md          ← Full step-by-step presenter guide
```

## Quick Start

### Prerequisites
- AWS CLI configured (`aws configure`)
- Terraform >= 1.5 installed
- Python 3.9+ installed
- Datadog account with API + App keys (read-only)
- Slack incoming webhook URL
- AWS DevOps Agent enabled in your account

### Deploy (One Time)
```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
# Fill in your values in terraform.tfvars
terraform init && terraform apply -auto-approve
```

### Before Your Presentation
```bash
# 1. Start traffic
API_URL=$(terraform -chdir=terraform output -raw api_base_url)
python3 app/load_gen.py --url $API_URL --rps 3

# 2. Verify service is healthy
curl -X POST "$API_URL/payment" \
  -H "Content-Type: application/json" \
  -d '{"amount": 1000, "currency": "usd"}'
```

### During Demo
```bash
# Inject bug (Stripe SDK breaking change)
curl -X POST "$API_URL/chaos" -H "Content-Type: application/json" -d '{"mode":"on"}'

# Restore service
curl -X POST "$API_URL/chaos" -H "Content-Type: application/json" -d '{"mode":"off"}'
```

### Teardown
```bash
terraform -chdir=terraform destroy -auto-approve
```
Estimated cost for a 1-day demo: **< $2 USD**

## What the Demo Shows

1. Realistic payment traffic → Datadog metrics populated
2. Bug injection → Stripe SDK InvalidRequestError on every call
3. Datadog monitor fires → Webhook triggers DevOps Agent automatically
4. Agent investigates → Queries Datadog telemetry + checks deploy history
5. Root cause identified → Stripe SDK v13 breaking change in last deploy
6. Mitigation delivered → Fix steps sent to Slack in < 2 minutes
7. Service restored → Error rate drops, agent marks investigation resolved

## Full Presenter Guide
See `runbook/DEMO_RUNBOOK.md` for the complete script, timing guide,
contingency plans, and rehearsal checklist.
