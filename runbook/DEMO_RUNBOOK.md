# AWS DevOps Agent — Live Demo Runbook
## Presenter Guide: What to Click, What to Say

---

## PRE-DEMO CHECKLIST (Night Before / Morning Of)

Complete these steps **before** your audience arrives.

### 1. Deploy the Sandbox (30 min, one-time)

```bash
# Clone and enter the demo repo
cd aws-devops-agent-demo/terraform

# Set your variables
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars — add your Datadog API/App keys and Slack webhook

# Deploy
terraform init
terraform apply -auto-approve

# Save the outputs — you'll need these URLs
terraform output
```

**Expected outputs:**
- `payment_endpoint` → your demo API URL
- `chaos_endpoint`   → your bug-toggle URL
- `agent_space_role_arn` → use this when creating the Agent Space

---

### 2. Create the Agent Space (AWS Console, 5 min)

1. Open **AWS Console → DevOps Agent**
2. Click **Create Agent Space**
3. Name it: `demo-payment-service`
4. Select the IAM role from Terraform output: `devops-agent-demo-AgentSpaceRole`
5. Click **Create**

Wait ~2 minutes for topology mapping to complete.

---

### 3. Connect Datadog Integration

1. In the Agent Space, click **Integrations → Add Integration → Datadog**
2. Enter your Datadog API key and App key (read-only)
3. Click **Save and Activate**
4. Copy the **Webhook URL** and **Bearer Token** shown

---

### 4. Set Up the Datadog Webhook (Datadog Console, 5 min)

1. Open **Datadog → Integrations → Webhooks**
2. Click **New Webhook**
3. Name: `aws-devops-agent`
4. URL: paste the Webhook URL from Step 3
5. Custom headers:
   ```json
   {
     "Content-Type": "application/json",
     "Authorization": "Bearer <your-bearer-token>"
   }
   ```
6. Payload:
   ```json
   {
     "eventType": "incident",
     "incidentId": "$ID",
     "action": "created",
     "priority": "$ALERT_PRIORITY",
     "title": "$ALERT_TITLE",
     "description": "$ALERT_STATUS",
     "timestamp": "$DATE",
     "service": "$HOSTNAME",
     "data": { "tags": "$TAGS", "link": "$LINK" }
   }
   ```
7. Click **Save**

Then attach to the Datadog monitor for your payment-service Lambda:
- Go to **Monitors → payment-service-error-rate**
- In "Notify your team" add: `@webhook-aws-devops-agent`

---

### 5. Start the Load Generator (5 min before demo)

Open a terminal — keep this running in the background during your talk:

```bash
# Get your API URL from Terraform outputs
API_URL=$(cd terraform && terraform output -raw api_base_url)

# Start steady traffic (3 req/s) — keeps Datadog metrics alive
python3 app/load_gen.py --url $API_URL --rps 3
```

You should see something like:
```
[14:22:11] Total:   120 | ✓   120 | ✗    0  ( 0.0%) | [░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░] | 3.0 req/s
```

---

### 6. Browser Tabs to Have Open

Open these in advance, in this order:
1. 📊 **Datadog** — payment-service dashboard (latency + error rate graph)
2. 🤖 **AWS DevOps Agent** — Agent Space Operator Web App
3. 💬 **Slack** — #incidents-prod channel
4. 🖥️ **AWS Console** — CloudWatch → Lambda → payment-service → Monitor
5. 📋 **Terminal** — load generator running

---

## DEMO SCRIPT

**Total demo time: ~7 minutes**

---

### [SLIDE 15 — DEMO SLIDE]

> *"Alright, let's see this thing work for real. Everything I've shown you so far is in production in my AWS account right now. I have a simple payment service running — Lambda, API Gateway, connected to Datadog, and the AWS DevOps Agent is watching it."*

> *"I'm going to deliberately break this service in front of you — the way a bad deployment would — and we'll watch the agent investigate it in real time."*

**[Switch to Datadog dashboard on your screen]**

> *"Here's our payment service — healthy, about 3 requests per second, error rate near zero. Everything looks good."*

---

### STEP 1 — Inject the Bug (T+0:00)

**[In your terminal, run:]**
```bash
curl -X POST $CHAOS_URL \
  -H "Content-Type: application/json" \
  -d '{"mode": "on"}'
```

Or use the shorter alias:
```bash
./demo_break.sh   # (see helper scripts below)
```

> *"I've just deployed a bug. In this case it's simulating what happens when you upgrade the Stripe SDK and forget to update your API calls — a breaking change. This kind of thing happens all the time in production."*

**[Watch the Datadog dashboard]**

> *"Watch the error rate graph. It's going to start climbing..."*

Wait ~30 seconds. You'll see errors spike on the graph.

---

### STEP 2 — Show Datadog Firing (T+0:45)

**[The Datadog monitor will fire — you'll see it in the monitor list]**

> *"There it is — Datadog just fired an alert. Error rate crossed our threshold. Normally this would page an on-call engineer. But let's see what happens instead."*

**[Switch to AWS DevOps Agent — Operator Web App]**

> *"The webhook fired automatically. The agent received the event and started investigating — look, it's already working."*

---

### STEP 3 — Watch the Investigation (T+1:30)

**[In the Operator Web App, click the active investigation]**

You'll see the agent working through steps in real time. Narrate what it's doing:

> *"So right now the agent is pulling telemetry from Datadog — it's looking at our traces, our error logs, the p95 latency..."*

**[As the deploy check step appears]**

> *"Now it's checking our recent deployments. It's going to look at what changed in the last few hours... and there it is."*

**[Root cause step appears]**

> *"It found that the error spike started exactly 1 minute after the last Lambda deployment. It pulled the code diff, and it can see that the Stripe SDK was upgraded — and the call signature changed in v13. That's the root cause."*

---

### STEP 4 — Show the Mitigation Plan (T+3:00)

**[Switch to Slack]**

> *"While I was talking, it already sent the findings to our Slack channel. Look — root cause identified, confidence score, and a step-by-step fix. Our on-call engineer just needs to run one command to roll back."*

**[Read out the mitigation from Slack]**

> *"Roll back payment-service to the previous version. Or if rollback isn't possible, here's the one-line code fix. This whole investigation — which would normally take a senior engineer 30-45 minutes at 2 AM — took the agent under 2 minutes."*

---

### STEP 5 — Restore and Show Recovery (T+4:00)

```bash
curl -X POST $CHAOS_URL \
  -H "Content-Type: application/json" \
  -d '{"mode": "off"}'
```

> *"Let me fix it now. I'll restore the service..."*

**[Watch Datadog — error rate drops back to zero]**

> *"Back to healthy. And in the agent's investigation timeline, you can see it tracked the full lifecycle — alert, investigation, mitigation delivered, and now the service recovered."*

---

### STEP 6 — Live Q&A with the Agent (T+5:00)

**[In the Operator Web App, open the chat interface]**

> *"Here's one more thing I love. You can ask the agent questions about your infrastructure in plain English. What do you want to know? Shout something out."*

**Suggested audience questions to invite:**

- *"Why did checkout latency spike today?"*
- *"Which services depend on the payment Lambda?"*
- *"Are there any services with no CloudWatch alarms?"*
- *"What's the blast radius if the payment service goes down?"*

> *"It's not just reactive — it knows your whole infrastructure topology. It's like having a senior SRE you can ask questions at any time."*

---

### CLOSE (T+7:00)

> *"That's AWS DevOps Agent. Real incident, real investigation, real fix — in under 2 minutes, fully automated. Two-month free trial, generally available today. Any questions?"*

---

## HELPER SCRIPTS

Create these for quick execution during the demo:

**demo_break.sh** — inject the bug:
```bash
#!/bin/bash
CHAOS_URL=$(cd terraform && terraform output -raw chaos_endpoint)
curl -s -X POST "$CHAOS_URL" \
  -H "Content-Type: application/json" \
  -d '{"mode": "on"}' | python3 -m json.tool
echo ""
echo "🔴 Payment service is now BROKEN"
```

**demo_fix.sh** — restore the service:
```bash
#!/bin/bash
CHAOS_URL=$(cd terraform && terraform output -raw chaos_endpoint)
curl -s -X POST "$CHAOS_URL" \
  -H "Content-Type: application/json" \
  -d '{"mode": "off"}' | python3 -m json.tool
echo ""
echo "🟢 Payment service is now HEALTHY"
```

**demo_status.sh** — check current state:
```bash
#!/bin/bash
CHAOS_URL=$(cd terraform && terraform output -raw chaos_endpoint)
curl -s -X POST "$CHAOS_URL" \
  -H "Content-Type: application/json" \
  -d '{"mode": "status"}' | python3 -m json.tool
```

Make them executable:
```bash
chmod +x demo_break.sh demo_fix.sh demo_status.sh
```

---

## TIMING GUIDE

| Time   | Action                                    | Speaker Note |
|--------|-------------------------------------------|--------------|
| T-5min | Start load generator                      | Background   |
| T+0:00 | Run `demo_break.sh`                       | "I'm deploying a bad change..." |
| T+0:30 | Show Datadog error spike                  | "Watch the error rate..." |
| T+0:45 | Show Datadog monitor firing               | "Alert fired..." |
| T+1:00 | Switch to Agent Operator Web App          | "Agent is investigating..." |
| T+1:30 | Show telemetry query step                 | "Pulling Datadog traces..." |
| T+2:00 | Show deploy check step                    | "Checking deployments..." |
| T+2:30 | Show root cause identified                | "Found it..." |
| T+3:00 | Switch to Slack — show mitigation plan    | "Already in Slack..." |
| T+4:00 | Run `demo_fix.sh` — show recovery         | "Fixing now..." |
| T+5:00 | Live Q&A with agent chat                  | "Ask me anything..." |
| T+7:00 | Close                                     | "Two-month free trial..." |

---

## CONTINGENCY PLANS

### If the webhook doesn't fire automatically:
- Manually trigger via Datadog monitor: click the monitor → "Manually trigger alarm"
- Or use the AWS Console: CloudWatch → Alarms → `devops-agent-demo-payment-service-errors` → Actions → Set to ALARM

### If the investigation doesn't start:
- In Agent Operator Web App → click **New Investigation** → paste the alert title manually
- The agent will start from there

### If Datadog isn't available:
- Use the CloudWatch alarm directly — the SNS topic can also trigger the agent
- Show the CloudWatch error metrics graph instead of Datadog

### If internet is flaky:
- Fall back to the pre-recorded investigation history in the Operator Web App
- Use the interactive HTML demo (already created) as a full fallback

### If anything goes wrong:
- Run `demo_fix.sh` to restore to healthy state
- Say: *"Let me restore that — one command, back to healthy"* — this itself demonstrates the speed of remediation

---

## TEARDOWN (After the presentation)

```bash
cd terraform
terraform destroy -auto-approve
```

This removes all resources. Cost of running the sandbox for a 1-day presentation is under **$2**.

---

## REHEARSAL CHECKLIST

Do a full dry run **the day before**:

- [ ] Terraform deployed successfully
- [ ] Agent Space created, topology visible
- [ ] Datadog webhook connected and tested
- [ ] Load generator running, metrics visible in Datadog
- [ ] `demo_break.sh` → error rate spikes in Datadog within 30s
- [ ] Datadog monitor fires and webhook triggers investigation
- [ ] Investigation appears in Operator Web App within 60s
- [ ] Mitigation plan arrives in Slack
- [ ] `demo_fix.sh` → error rate drops back to zero
- [ ] Agent chat answers at least 2 test questions about your infra
- [ ] All 5 browser tabs positioned on correct monitor
- [ ] Practiced the script at least once end-to-end
