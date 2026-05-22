"""
ui_handler.py
-------------
Demo dashboard (GET /ui), status (GET /status), DD logs proxy (GET /logs),
investigation timeline (GET /investigation).
"""
import json
import os
import boto3
import logging
import urllib.request
from datetime import datetime

logger = logging.getLogger()
logger.setLevel(logging.INFO)

AWS_REGION          = os.environ.get("AWS_REGION_NAME", "eu-west-1")
PAYMENT_LAMBDA_NAME = os.environ.get("PAYMENT_LAMBDA_NAME", "")
API_BASE_URL        = os.environ.get("API_BASE_URL", "")
PROJECT_NAME        = os.environ.get("PROJECT_NAME", "devops-agent-demo")
AGENT_SPACE_ID      = os.environ.get("AGENT_SPACE_ID", "")
DD_SITE             = "datadoghq.eu"


def handler(event, context):
    path   = event.get("path", "/ui")
    method = event.get("httpMethod", "GET")
    if path.endswith("/status") and method == "GET":
        return get_status()
    if path.endswith("/logs") and method == "GET":
        return get_logs()
    return serve_ui()


def get_status():
    break_mode = False
    try:
        lam = boto3.client("lambda", region_name=AWS_REGION)
        cfg = lam.get_function_configuration(FunctionName=PAYMENT_LAMBDA_NAME)
        break_mode = cfg.get("Environment", {}).get("Variables", {}).get("BREAK_MODE", "false").lower() == "true"
    except Exception as e:
        logger.warning(f"Lambda config read failed: {e}")
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-cache"},
        "body": json.dumps({"break_mode": break_mode}),
    }


def get_logs():
    """Proxy Datadog EU Logs API — avoids CORS and keeps credentials server-side."""
    try:
        ssm     = boto3.client("ssm", region_name=AWS_REGION)
        api_key = ssm.get_parameter(Name=f"/{PROJECT_NAME}/datadog/api_key", WithDecryption=True)["Parameter"]["Value"]
        app_key = ssm.get_parameter(Name=f"/{PROJECT_NAME}/datadog/app_key", WithDecryption=True)["Parameter"]["Value"]
    except Exception as e:
        logger.warning(f"SSM read failed: {e}")
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json", "Cache-Control": "no-cache"},
            "body": json.dumps({"logs": [], "error": "credentials_unavailable"}),
        }
    try:
        payload = json.dumps({
            "filter": {
                "query": "source:lambda service:payment-service",
                "from": "now-10m",
                "to": "now",
            },
            "sort": "-timestamp",
            "page": {"limit": 30},
        }).encode()
        req = urllib.request.Request(
            f"https://api.{DD_SITE}/api/v2/logs/events/search",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "DD-API-KEY": api_key,
                "DD-APPLICATION-KEY": app_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            result = json.loads(resp.read().decode())
        logs = []
        for ev in result.get("data", []):
            attrs = ev.get("attributes", {})
            logs.append({
                "timestamp": attrs.get("timestamp", ""),
                "status":    attrs.get("status", "info"),
                "message":   (attrs.get("message") or "")[:300],
            })
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json", "Cache-Control": "no-cache"},
            "body": json.dumps({"logs": logs}),
        }
    except Exception as e:
        logger.warning(f"Datadog logs fetch failed: {e}")
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json", "Cache-Control": "no-cache"},
            "body": json.dumps({"logs": [], "error": str(e)}),
        }



def serve_ui():
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-cache"},
        "body": _build_html(),
    }


def _build_html():
    return r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AWS DevOps Agent — Demo</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#0a0f1e;color:#e2e8f0;min-height:100vh;overflow-x:hidden}
code{font-family:'Courier New',monospace;font-size:.9em;background:#0f172a;padding:1px 4px;border-radius:3px}

/* Header */
header{background:linear-gradient(135deg,#1a2744 0%,#0f1629 100%);border-bottom:1px solid #1e3a5f;padding:10px 18px;display:flex;align-items:center;gap:12px;box-shadow:0 2px 20px rgba(0,0,0,.5);height:54px}
.aws-logo{width:30px;height:30px;background:linear-gradient(135deg,#ff9900,#e8741e);border-radius:6px;display:flex;align-items:center;justify-content:center;font-weight:900;font-size:11px;color:#000;flex-shrink:0;letter-spacing:-.5px}
.header-title{font-size:17px;font-weight:800;background:linear-gradient(90deg,#60a5fa,#a78bfa);-webkit-background-clip:text;-webkit-text-fill-color:transparent;line-height:1.2}
.header-sub{font-size:10px;color:#64748b;margin-top:1px}
.header-badges{margin-left:auto;display:flex;align-items:center;gap:8px}
.badge{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:16px;font-weight:700;font-size:11px}
.badge.ok{background:#052e16;color:#4ade80;border:1px solid #166534}
.badge.bad{background:#2d0a0a;color:#f87171;border:1px solid #991b1b}
.badge.neutral{background:#0f172a;color:#64748b;border:1px solid #1e293b;font-size:11px}
.dot{width:7px;height:7px;border-radius:50%;display:inline-block}

/* Layout */
.grid{display:grid;grid-template-columns:248px 1fr 308px;gap:10px;padding:10px;height:calc(100vh - 54px)}

/* Cards */
.card{background:#111827;border:1px solid #1e293b;border-radius:10px;padding:13px}
.card-title{font-size:10px;font-weight:700;color:#475569;text-transform:uppercase;letter-spacing:.09em;margin-bottom:11px;display:flex;align-items:center;gap:5px}

/* Buttons */
.btn{padding:7px 12px;border-radius:7px;border:none;cursor:pointer;font-weight:700;font-size:12px;transition:all .15s;width:100%;margin-bottom:6px;display:flex;align-items:center;justify-content:center;gap:5px}
.btn:hover{opacity:.85;transform:translateY(-1px)}.btn:active{transform:translateY(0)}
.btn.start{background:linear-gradient(135deg,#1d4ed8,#3b82f6);color:#fff}
.btn.stop{background:linear-gradient(135deg,#7f1d1d,#dc2626);color:#fff}
.btn.inject{background:linear-gradient(135deg,#7c2d12,#ea580c);color:#fff}
.btn.restore{background:linear-gradient(135deg,#064e3b,#10b981);color:#fff}

/* Metrics */
.metrics-row{display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px;margin-bottom:11px}
.metric{background:#0f172a;border-radius:7px;padding:8px 5px;text-align:center}
.metric-val{font-size:20px;font-weight:800;line-height:1}
.metric-lbl{font-size:9px;color:#64748b;margin-top:2px;text-transform:uppercase;letter-spacing:.05em}
.ok-v{color:#4ade80}.err-v{color:#f87171}.total-v{color:#93c5fd}
.bar-wrap{margin-bottom:11px}
.bar-row{display:flex;justify-content:space-between;margin-bottom:3px;font-size:10px;color:#64748b}
.bar-bg{height:4px;background:#1e293b;border-radius:2px}
.bar-fill{height:100%;border-radius:2px;transition:width .5s,background .5s}

/* Steps */
.step{display:flex;gap:7px;margin-bottom:7px;padding:6px 7px;background:#0f172a;border-radius:6px;border-left:2px solid transparent}
.step-num{width:18px;height:18px;border-radius:50%;background:#1e3a5f;color:#60a5fa;font-size:10px;font-weight:700;display:flex;align-items:center;justify-content:center;flex-shrink:0;margin-top:1px}
.step-text{font-size:10px;color:#94a3b8;line-height:1.5}.step-text strong{color:#e2e8f0}
.step.active-step{background:#1a2744;border-left-color:#f59e0b}

/* Pipeline boxes */
.pbox{background:#0f172a;border:1.5px solid #1e3a5f;border-radius:8px;padding:6px 8px;text-align:center;transition:all .3s;min-width:0}
.pbox .pi{font-size:15px;line-height:1;min-height:16px;display:flex;align-items:center;justify-content:center;margin-bottom:2px}
.pbox .pi img{width:17px;height:17px;object-fit:contain}
.pbox .pn{font-size:10px;font-weight:700;color:#e2e8f0;white-space:nowrap}
.pbox .ps{font-size:9px;color:#475569;margin-top:1px;white-space:nowrap}
.pbox.active{border-color:#f59e0b;box-shadow:0 0 12px rgba(245,158,11,.35);background:#1a1500}
.pbox.err{border-color:#ef4444;box-shadow:0 0 12px rgba(239,68,68,.35);background:#1a0000}
.pbox.ok{border-color:#22c55e;box-shadow:0 0 12px rgba(34,197,94,.35);background:#001a08}

/* Arrows */
.arr{color:#1e3a5f;font-size:13px;transition:color .3s;flex-shrink:0;user-select:none;display:flex;align-items:center;justify-content:center}
.arr.active{color:#f59e0b}.arr.err{color:#ef4444}.arr.ok{color:#22c55e}

/* Path badges */
.path-badge{display:inline-flex;align-items:center;gap:3px;padding:2px 7px;border-radius:10px;font-size:9px;font-weight:700;letter-spacing:.05em}
.path-badge.aws-b{background:#1a1000;border:1px solid #f59e0b30;color:#d4a017}
.path-badge.dd-b{background:#140820;border:1px solid #632CA630;color:#ae7ff0}

/* Connector lines for merge/split */
.conn-line{border-color:#1e3a5f;transition:border-color .3s}
.conn-line.active{border-color:#f59e0b}.conn-line.err{border-color:#ef4444}.conn-line.ok{border-color:#22c55e}

/* Event log */
.log-wrap{overflow-y:auto;display:flex;flex-direction:column;gap:2px}
.ev{padding:4px 7px;border-radius:4px;font-size:10px;border-left:2px solid;line-height:1.5}
.ev.info{border-color:#3b82f6;background:#0a1628}.ev.err{border-color:#ef4444;background:#1a0606}
.ev.ok{border-color:#22c55e;background:#061408}.ev.warn{border-color:#f59e0b;background:#1a1100}
.ev .ts{color:#475569;margin-right:4px;font-size:9px}

/* DD logs */
.ddl{padding:4px 7px;border-radius:4px;font-size:10px;border-left:2px solid;line-height:1.4;background:#080d18;margin-bottom:2px}
.ddl.error,.ddl.err{border-color:#ef4444;background:#140406}.ddl.warn{border-color:#f59e0b;background:#140e00}
.ddl.info,.ddl.notice{border-color:#3b82f6;background:#060e1c}.ddl.debug{border-color:#334155;background:#080d18}
.ddl .dts{color:#475569;font-size:9px;margin-right:4px}.ddl .dmsg{color:#cbd5e1;word-break:break-word}
.no-logs{text-align:center;color:#334155;padding:16px 0;font-size:10px}

/* Tabs */
.tab-bar{display:flex;gap:0;margin-bottom:10px;border-bottom:1px solid #1e293b;flex-shrink:0}
.tab-btn{padding:5px 13px;font-size:10px;font-weight:700;color:#475569;cursor:pointer;border:none;background:transparent;border-bottom:2px solid transparent;margin-bottom:-1px;transition:all .15s;letter-spacing:.04em}
.tab-btn:hover{color:#94a3b8}.tab-btn.active{color:#60a5fa;border-bottom-color:#3b82f6}
.tab-pane{display:none;flex:1;overflow-y:auto;flex-direction:column}
.tab-pane.active{display:flex}

/* Architecture diagram */
.arch{padding:4px 0;display:flex;flex-direction:column;gap:0;align-items:center}
.aws-cloud{border:1.5px dashed #1e3a5f;border-radius:10px;padding:10px 12px;width:100%;position:relative}
.aws-cloud-lbl{position:absolute;top:-8px;left:10px;background:#111827;padding:0 6px;font-size:9px;color:#475569;font-family:monospace}
.abox{background:#0f172a;border:1.5px solid #1e3a5f;border-radius:7px;padding:5px 9px;text-align:center;font-size:10px;font-weight:700;color:#e2e8f0;min-width:90px}
.abox .asub{font-size:9px;color:#475569;font-weight:400;display:block;margin-top:1px}
.abox.aws{border-color:#f59e0b60;background:#0d0900}
.abox.dd{border-color:#632CA660;background:#0a0614}
.abox.ext{border-color:#ae7ff060;background:#0c0818;font-size:9px}
.abox.agent{border-color:#3b82f660;background:#060e1c;border-width:2px}
.abox.slack-arch{border-color:#e01e5a40;background:#14060a}
.aconn{font-size:12px;color:#334155;flex-shrink:0;padding:0 2px}
.aconn.down{display:block;text-align:center;padding:1px 0;line-height:1}
.arch-row{display:flex;align-items:center;gap:4px;justify-content:center;width:100%}
.arch-2col{display:grid;grid-template-columns:1fr 12px 1fr;width:100%;align-items:start;gap:0}
.arch-col{display:flex;flex-direction:column;align-items:center;gap:0;padding:6px;border:1px dashed;border-radius:6px}
.arch-col.cw-col{border-color:#f59e0b15}
.arch-col.dd-col{border-color:#632CA620}
.path-lbl{font-size:8px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;margin-bottom:4px;padding:1px 6px;border-radius:8px}
.path-lbl.cw{color:#d4a017;background:#1a1000;border:1px solid #f59e0b20}
.path-lbl.dd-primary{color:#ae7ff0;background:#140820;border:1px solid #632CA630}
.merge-lines{display:flex;height:16px;width:80%}
.merge-l{flex:1;height:12px;border-bottom:1.5px solid #1e3a5f;border-right:1.5px solid #1e3a5f;border-radius:0 0 4px 0;margin-top:2px}
.merge-r{flex:1;height:12px;border-bottom:1.5px solid #1e3a5f;border-left:1.5px solid #1e3a5f;border-radius:0 0 0 4px;margin-top:2px}
.split-lines{display:flex;height:16px;width:60%}
.split-l{flex:1;height:12px;border-bottom:1.5px solid #1e3a5f;border-right:1.5px solid #1e3a5f;border-radius:0 0 4px 0;margin-top:2px}
.split-r{flex:1;height:12px;border-bottom:1.5px solid #1e3a5f;border-left:1.5px solid #1e3a5f;border-radius:0 0 0 4px;margin-top:2px}

/* Investigation timeline */
.inv-ev{padding:5px 8px;border-radius:4px;font-size:10px;border-left:2px solid;line-height:1.5;margin-bottom:2px}
.inv-ev.ok{border-color:#22c55e;background:#061408}.inv-ev.error{border-color:#ef4444;background:#1a0606}.inv-ev.info{border-color:#3b82f6;background:#0a1628}
.inv-ts{color:#475569;font-size:9px;margin-right:5px}

/* Animations */
@keyframes pulse{0%,100%{opacity:1}50%{opacity:.4}}
.pulse{animation:pulse 1s infinite}
@keyframes fadeIn{from{opacity:0;transform:translateY(-3px)}to{opacity:1;transform:translateY(0)}}
.fade-in{animation:fadeIn .25s ease}

::-webkit-scrollbar{width:3px}::-webkit-scrollbar-track{background:#0a0f1e}::-webkit-scrollbar-thumb{background:#1e293b;border-radius:2px}
</style>
</head>
<body>

<header>
  <div class="aws-logo">AWS</div>
  <div>
    <div class="header-title">AWS DevOps Agent — Demo</div>
    <div class="header-sub">Automated incident detection &amp; investigation &nbsp;·&nbsp; eu-west-1</div>
  </div>
  <div class="header-badges">
    <div id="svcBadge" class="badge ok">
      <span id="dot" class="dot" style="background:#4ade80"></span>
      <span id="svcLabel">HEALTHY</span>
    </div>
    <div id="alarmBadge" class="badge neutral">Alarm: <span id="alarmState">—</span></div>
  </div>
</header>

<div class="grid">

<!-- ── LEFT ─────────────────────────────────────────────────── -->
<div style="display:flex;flex-direction:column;gap:9px;overflow-y:auto">

  <div class="card">
    <div class="card-title">📊 Live Metrics</div>
    <div class="metrics-row">
      <div class="metric"><div class="metric-val total-v" id="mTotal">0</div><div class="metric-lbl">Total</div></div>
      <div class="metric"><div class="metric-val ok-v"    id="mOK">0</div><div class="metric-lbl">OK</div></div>
      <div class="metric"><div class="metric-val err-v"   id="mErr">0</div><div class="metric-lbl">Errors</div></div>
    </div>
    <div class="bar-wrap">
      <div class="bar-row"><span>Error rate</span><span id="errPct" style="font-weight:700;color:#e2e8f0">0%</span></div>
      <div class="bar-bg"><div id="errBar" class="bar-fill" style="width:0%;background:#22c55e"></div></div>
    </div>
    <button class="btn start"  id="trafficBtn" onclick="toggleTraffic()">▶ Start Traffic</button>
    <button class="btn inject" id="chaosBtn"   onclick="toggleChaos()">🐛 Inject Stripe Bug</button>
  </div>

  <div class="card">
    <div class="card-title">📋 Demo Scenario</div>
    <div class="step" id="s1">
      <div class="step-num">1</div>
      <div class="step-text"><strong>Normal traffic</strong> — payments succeed via Stripe SDK v12. Error rate near zero.</div>
    </div>
    <div class="step" id="s2">
      <div class="step-num">2</div>
      <div class="step-text"><strong>Inject bug</strong> — simulates SDK v13 breaking change. <code>payment_method</code> must be an array. All calls return HTTP 500.</div>
    </div>
    <div class="step" id="s3">
      <div class="step-num">3</div>
      <div class="step-text"><strong>Datadog detects</strong> — Extension ships Lambda logs to Datadog EU in real time. Error-rate monitor fires within seconds of the spike.</div>
    </div>
    <div class="step" id="s4">
      <div class="step-num">4</div>
      <div class="step-text"><strong>Webhook fires</strong> — DD Monitor sends a SigV4-signed webhook to the <strong>AWS DevOps Agent API</strong> with incident context.</div>
    </div>
    <div class="step" id="s5">
      <div class="step-num">5</div>
      <div class="step-text"><strong>Investigation</strong> — DevOps Agent reads logs, identifies root cause, and posts findings to <strong>Slack</strong> automatically.</div>
    </div>
  </div>



</div>

<!-- ── CENTER: Pipeline + Architecture ─────────────────────── -->
<div class="card" style="display:flex;flex-direction:column;overflow:hidden">
  <div class="card-title" style="margin-bottom:0">🔄 Event Flow</div>

  <div class="tab-bar">
    <button class="tab-btn active" data-tab="pipeline" onclick="switchTab('pipeline')">⚡ Live Pipeline</button>
    <button class="tab-btn" data-tab="arch" onclick="switchTab('arch')">🏗 Architecture</button>
  </div>

  <!-- ── Pipeline tab ── -->
  <div id="tab-pipeline" class="tab-pane active">
  <div style="display:flex;flex-direction:column;align-items:center;gap:0;flex:1;justify-content:space-evenly;padding:4px 0">

    <!-- Request path -->
    <div style="display:flex;align-items:center;gap:5px;width:100%;justify-content:center">
      <div class="pbox" id="b-browser" style="flex:1;max-width:110px">
        <div class="pi">🌐</div><div class="pn">Browser</div><div class="ps">This UI</div>
      </div>
      <div class="arr" id="a1">→</div>
      <div class="pbox" id="b-apigw" style="flex:1;max-width:130px">
        <div class="pi">🔀</div><div class="pn">API Gateway</div><div class="ps">REST · eu-west-1</div>
      </div>
      <div class="arr" id="a2">→</div>
      <div class="pbox" id="b-lambda" style="flex:1;max-width:130px">
        <div class="pi">λ</div><div class="pn">Payment Lambda</div><div class="ps" id="lambdaSub">Stripe SDK v12 ✓</div>
      </div>
    </div>

    <div style="display:flex;flex-direction:column;align-items:center;gap:2px">
      <div class="arr" id="a3" style="font-size:18px">↓</div>
      <div style="font-size:9px;color:#475569;background:#0f172a;padding:1px 7px;border-radius:8px">log forwarding</div>
    </div>

    <div class="pbox" id="b-ext" style="width:210px">
      <div class="pi">🔌</div><div class="pn">Datadog Extension</div><div class="ps">Lambda layer · auto-ships logs</div>
    </div>

    <div style="display:flex;flex-direction:column;align-items:center;gap:2px">
      <div class="arr" id="a4" style="font-size:18px">↓</div>
      <div style="font-size:9px;color:#475569;background:#0f172a;padding:1px 7px;border-radius:8px">HTTPS · datadoghq.eu</div>
    </div>

    <div class="pbox" id="b-datadog" style="width:210px">
      <div class="pi"><img src="https://cdn.simpleicons.org/datadog/ae7ff0" alt="Datadog" width="17" height="17"></div>
      <div class="pn">Datadog EU</div><div class="ps">Log ingest + error-rate monitor</div>
    </div>

    <div style="display:flex;flex-direction:column;align-items:center;gap:2px">
      <div class="arr" id="a5" style="font-size:18px">↓</div>
      <div style="font-size:9px;color:#ae7ff0;background:#0f172a;padding:1px 7px;border-radius:8px;border:1px solid #632CA630">monitor alert · webhook</div>
    </div>

    <div class="pbox" id="b-ddmon" style="width:210px">
      <div class="pi">🔔</div><div class="pn">DD Monitor</div><div class="ps">Webhook → SigV4 API call</div>
    </div>

    <div style="display:flex;flex-direction:column;align-items:center;gap:2px">
      <div class="arr" id="a6" style="font-size:18px">↓</div>
      <div style="font-size:9px;color:#60a5fa;background:#0f172a;padding:1px 7px;border-radius:8px;border:1px solid #1e3a5f">incident investigation</div>
    </div>

    <div class="pbox" id="b-agent" style="width:210px;border-color:#3b82f640">
      <div class="pi">🤖</div><div class="pn">AWS DevOps Agent</div><div class="ps" id="agentSub">Standby</div>
    </div>

    <!-- Split to outputs -->
    <div style="display:flex;height:16px;width:200px">
      <div id="sl" class="conn-line" style="flex:1;height:12px;border-bottom:1.5px solid;border-right:1.5px solid;border-radius:0 0 4px 0;margin-top:2px"></div>
      <div style="width:16px"></div>
      <div id="sr" class="conn-line" style="flex:1;height:12px;border-bottom:1.5px solid;border-left:1.5px solid;border-radius:0 0 0 4px;margin-top:2px"></div>
    </div>

    <div style="display:flex;align-items:center;gap:10px;justify-content:center;width:100%">
      <div class="pbox" id="b-slack" style="flex:1;max-width:120px">
        <div class="pi"><svg viewBox="0 0 270 270" xmlns="http://www.w3.org/2000/svg" width="18" height="18"><g fill="none" fill-rule="evenodd"><path d="M99.4 151.2c0 7.1-5.8 12.9-12.9 12.9-7.1 0-12.9-5.8-12.9-12.9 0-7.1 5.8-12.9 12.9-12.9h12.9v12.9z" fill="#E01E5A"/><path d="M105.9 151.2c0-7.1 5.8-12.9 12.9-12.9s12.9 5.8 12.9 12.9v32.3c0 7.1-5.8 12.9-12.9 12.9s-12.9-5.8-12.9-12.9v-32.3z" fill="#E01E5A"/><path d="M118.8 99.4c-7.1 0-12.9-5.8-12.9-12.9 0-7.1 5.8-12.9 12.9-12.9 7.1 0 12.9 5.8 12.9 12.9v12.9h-12.9z" fill="#36C5F0"/><path d="M118.8 105.9c7.1 0 12.9 5.8 12.9 12.9s-5.8 12.9-12.9 12.9H86.5c-7.1 0-12.9-5.8-12.9-12.9s5.8-12.9 12.9-12.9h32.3z" fill="#36C5F0"/><path d="M170.6 118.8c0-7.1 5.8-12.9 12.9-12.9 7.1 0 12.9 5.8 12.9 12.9 0 7.1-5.8 12.9-12.9 12.9h-12.9v-12.9z" fill="#2EB67D"/><path d="M164.1 118.8c0 7.1-5.8 12.9-12.9 12.9-7.1 0-12.9-5.8-12.9-12.9V86.5c0-7.1 5.8-12.9 12.9-12.9 7.1 0 12.9 5.8 12.9 12.9v32.3z" fill="#2EB67D"/><path d="M151.2 170.6c7.1 0 12.9 5.8 12.9 12.9 0 7.1-5.8 12.9-12.9 12.9-7.1 0-12.9-5.8-12.9-12.9v-12.9h12.9z" fill="#ECB22E"/><path d="M151.2 164.1c-7.1 0-12.9-5.8-12.9-12.9 0-7.1 5.8-12.9 12.9-12.9h32.3c7.1 0 12.9 5.8 12.9 12.9 0 7.1-5.8 12.9-12.9 12.9h-32.3z" fill="#ECB22E"/></g></svg></div>
        <div class="pn">Slack</div><div class="ps" id="slackSub">notifications</div>
      </div>
      <div style="font-size:10px;color:#1e293b">·</div>
      <div class="pbox" id="b-finding" style="flex:1;max-width:120px">
        <div class="pi">📋</div><div class="pn">Investigation</div><div class="ps" id="findingSub">Waiting…</div>
      </div>
    </div>

  </div>

  <div style="display:flex;gap:10px;font-size:10px;color:#475569;margin-top:8px;flex-wrap:wrap;flex-shrink:0">
    <span>■ <span style="color:#f59e0b">Active</span></span>
    <span>■ <span style="color:#ef4444">Error</span></span>
    <span>■ <span style="color:#22c55e">Success</span></span>
  </div>
  </div><!-- /tab-pipeline -->

  <!-- ── Architecture tab ── -->
  <div id="tab-arch" class="tab-pane" style="padding:4px 2px">
    <div class="arch">
      <div class="aws-cloud">
        <div class="aws-cloud-lbl">AWS Account · 008971658598 · eu-west-1</div>

        <!-- Top: request path -->
        <div class="arch-row" style="margin-bottom:4px">
          <div class="abox">🌐 Browser<span class="asub">This UI</span></div>
          <div class="aconn">→</div>
          <div class="abox aws">🔀 API Gateway<span class="asub">REST API</span></div>
          <div class="aconn">→</div>
          <div class="abox aws" style="position:relative">
            λ Payment Lambda<span class="asub">Python 3.12</span>
            <div class="abox ext" style="margin-top:3px;font-size:9px">🔌 DD Extension Layer<span class="asub">ships logs to DD EU</span></div>
          </div>
        </div>

        <!-- Single Datadog path -->
        <div style="display:flex;flex-direction:column;align-items:center;gap:0;margin:4px 0">
          <div style="font-size:9px;color:#475569;background:#0f172a;padding:1px 7px;border-radius:8px;margin-bottom:4px">log forwarding via DD Extension</div>
          <div class="abox dd"><img src="https://cdn.simpleicons.org/datadog/ae7ff0" width="11" height="11" style="vertical-align:middle;margin-right:3px">Datadog EU<span class="asub">Log ingest + monitoring</span></div>
          <div class="aconn down">↓</div>
          <div class="abox dd">🔔 DD Monitor<span class="asub">error-rate alert</span></div>
          <div class="aconn down">↓</div>
          <div class="abox dd">⚡ Webhook<span class="asub">→ SigV4 Agent API</span></div>
          <div class="aconn down">↓</div>
        </div>

        <!-- DevOps Agent -->
        <div style="display:flex;justify-content:center;margin:2px 0">
          <div class="abox agent" style="min-width:170px">🤖 AWS DevOps Agent<span class="asub">Agent Space · automated investigation</span></div>
        </div>

        <!-- Split lines -->
        <div class="split-lines" style="margin:0 auto"><div class="split-l"></div><div style="width:12px"></div><div class="split-r"></div></div>

        <!-- Outputs -->
        <div class="arch-row" style="justify-content:center;gap:12px;margin-top:2px">
          <div class="abox slack-arch">
            <svg viewBox="0 0 270 270" xmlns="http://www.w3.org/2000/svg" width="13" height="13" style="vertical-align:middle;margin-right:3px"><g fill="none" fill-rule="evenodd"><path d="M99.4 151.2c0 7.1-5.8 12.9-12.9 12.9-7.1 0-12.9-5.8-12.9-12.9 0-7.1 5.8-12.9 12.9-12.9h12.9v12.9z" fill="#E01E5A"/><path d="M105.9 151.2c0-7.1 5.8-12.9 12.9-12.9s12.9 5.8 12.9 12.9v32.3c0 7.1-5.8 12.9-12.9 12.9s-12.9-5.8-12.9-12.9v-32.3z" fill="#E01E5A"/><path d="M118.8 99.4c-7.1 0-12.9-5.8-12.9-12.9 0-7.1 5.8-12.9 12.9-12.9 7.1 0 12.9 5.8 12.9 12.9v12.9h-12.9z" fill="#36C5F0"/><path d="M118.8 105.9c7.1 0 12.9 5.8 12.9 12.9s-5.8 12.9-12.9 12.9H86.5c-7.1 0-12.9-5.8-12.9-12.9s5.8-12.9 12.9-12.9h32.3z" fill="#36C5F0"/><path d="M170.6 118.8c0-7.1 5.8-12.9 12.9-12.9 7.1 0 12.9 5.8 12.9 12.9 0 7.1-5.8 12.9-12.9 12.9h-12.9v-12.9z" fill="#2EB67D"/><path d="M164.1 118.8c0 7.1-5.8 12.9-12.9 12.9-7.1 0-12.9-5.8-12.9-12.9V86.5c0-7.1 5.8-12.9 12.9-12.9 7.1 0 12.9 5.8 12.9 12.9v32.3z" fill="#2EB67D"/><path d="M151.2 170.6c7.1 0 12.9 5.8 12.9 12.9 0 7.1-5.8 12.9-12.9 12.9-7.1 0-12.9-5.8-12.9-12.9v-12.9h12.9z" fill="#ECB22E"/><path d="M151.2 164.1c-7.1 0-12.9-5.8-12.9-12.9 0-7.1 5.8-12.9 12.9-12.9h32.3c7.1 0 12.9 5.8 12.9 12.9 0 7.1-5.8 12.9-12.9 12.9h-32.3z" fill="#ECB22E"/></g></svg>Slack<span class="asub">🔴 alerts · 📝 findings</span>
          </div>
          <div class="abox">📋 Investigation<span class="asub">Root cause + fix</span></div>
        </div>

      </div><!-- /aws-cloud -->

      <div style="font-size:9px;color:#334155;text-align:center;margin-top:8px">
        VPC · API Gateway REST · Lambda · DD Extension Layer · Datadog EU · AWS DevOps Agent
      </div>
    </div>
  </div><!-- /tab-arch -->

</div>

<!-- ── RIGHT: Event log + DD live logs ──────────────────────── -->
<div style="display:flex;flex-direction:column;gap:9px;overflow:hidden">

  <div class="card" style="flex:1;display:flex;flex-direction:column;min-height:0">
    <div class="card-title">📡 Live Event Log</div>
    <div class="log-wrap" id="eventLog" style="flex:1"></div>
  </div>

  <div class="card" style="flex:1;display:flex;flex-direction:column;min-height:0">
    <div class="card-title">
      <img src="https://cdn.simpleicons.org/datadog/ae7ff0" width="11" height="11" alt="">
      Datadog Live Logs
      <span id="ddStatus" style="margin-left:auto;font-size:9px;color:#475569;font-weight:400">polling…</span>
    </div>
    <div id="ddLogs" class="log-wrap" style="flex:1">
      <div class="no-logs">Start traffic to see live Datadog logs</div>
    </div>
  </div>

</div>
</div><!-- /grid -->

<script>
const parts = window.location.pathname.split('/').filter(Boolean);
const stage = parts[0] || 'demo';
const BASE  = window.location.origin + '/' + stage;

let isRunning = false, isChaos = false, trafficTimer = null, prevAlarm = null;
const stats = {total:0, ok:0, err:0};

function log(msg, type='info') {
  const w  = document.getElementById('eventLog');
  const el = document.createElement('div');
  el.className = 'ev ' + type + ' fade-in';
  el.innerHTML = '<span class="ts">' + new Date().toLocaleTimeString() + '</span>' + msg;
  w.insertBefore(el, w.firstChild);
  while (w.children.length > 80) w.removeChild(w.lastChild);
}

function cls(id, c, ms) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.remove('active','err','ok');
  if (c) { el.classList.add(c); if (ms > 0) setTimeout(()=>el.classList.remove(c), ms); }
}

function animateRequest(ok) {
  const c = ok ? 'ok' : 'err';
  cls('b-browser','active',700); cls('a1','active',700);
  setTimeout(()=>{ cls('b-apigw',c,800); cls('a2',c,800); }, 140);
  setTimeout(()=>{ cls('b-lambda',c,900); }, 280);
  // DD Extension ships logs for every request — always light up
  setTimeout(()=>{ cls('b-ext', ok?'ok':'active', 600); cls('a3', ok?'ok':'active', 600); }, 380);
}

function setConnLine(id, c) {
  const el = document.getElementById(id);
  if (!el) return;
  el.classList.remove('active','err','ok');
  if (c) el.classList.add(c);
}

function animateAlarm() {
  cls('b-ext','active',0); cls('a3','active',0);
  setTimeout(()=>{ cls('b-datadog','active',0); cls('a4','active',0); }, 500);
  setTimeout(()=>{ cls('b-ddmon','active',0); cls('a5','active',0); }, 1050);
  setTimeout(()=>{ cls('b-agent','ok',0); cls('a6','ok',0); document.getElementById('agentSub').textContent='🔍 Investigating…'; }, 1700);
  setTimeout(()=>{
    setConnLine('sl','ok'); setConnLine('sr','ok');
    cls('b-slack','ok',0); cls('b-finding','ok',0);
    document.getElementById('slackSub').textContent  = '🔴 alert posted';
    document.getElementById('findingSub').textContent = 'In progress';
  }, 2400);
}

function clearAlarm() {
  ['b-ext','b-datadog','b-ddmon','b-agent','b-slack','b-finding']
    .forEach(id => cls(id,'',0));
  ['sl','sr','a3','a4','a5','a6']
    .forEach(id => setConnLine(id,''));
  document.getElementById('agentSub').textContent   = 'Standby';
  document.getElementById('findingSub').textContent = 'Waiting…';
  document.getElementById('slackSub').textContent   = 'notifications';
}

function refreshMetrics() {
  document.getElementById('mTotal').textContent = stats.total;
  document.getElementById('mOK').textContent    = stats.ok;
  document.getElementById('mErr').textContent   = stats.err;
  const pct = stats.total ? stats.err/stats.total*100 : 0;
  document.getElementById('errPct').textContent = pct.toFixed(1)+'%';
  const b = document.getElementById('errBar');
  b.style.width      = Math.min(pct,100)+'%';
  b.style.background = pct>50 ? '#ef4444' : pct>15 ? '#f59e0b' : '#22c55e';
}

async function sendPayment() {
  const id = 'ord_'+Math.random().toString(36).slice(2,10);
  try {
    const r = await fetch(BASE+'/payment', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({amount:999,currency:'usd',payment_method:'pm_card_visa',order_id:id})
    });
    stats.total++;
    if (r.ok) { stats.ok++; animateRequest(true); }
    else {
      stats.err++; animateRequest(false);
      const b = await r.json().catch(()=>({}));
      log('❌ Payment failed — <strong>'+(b.error_code||b.error||'HTTP '+r.status)+'</strong>', 'err');
    }
  } catch(e) { stats.total++; stats.err++; animateRequest(false); log('⚠️ '+e.message,'warn'); }
  refreshMetrics();
}

function toggleTraffic() {
  isRunning = !isRunning;
  const btn = document.getElementById('trafficBtn');
  if (isRunning) {
    btn.textContent='⏹ Stop Traffic'; btn.className='btn stop';
    trafficTimer = setInterval(sendPayment, 800);
    log('▶ Traffic started — 1 payment/800ms','info');
    highlightStep('s1');
  } else {
    btn.textContent='▶ Start Traffic'; btn.className='btn start';
    clearInterval(trafficTimer);
    log('⏹ Traffic stopped','info');
  }
}

async function toggleChaos() {
  const mode = isChaos ? 'off' : 'on';
  try {
    await fetch(BASE+'/chaos',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})});
    isChaos = !isChaos;
    updateBadge();
    const btn = document.getElementById('chaosBtn');
    if (isChaos) {
      btn.textContent='✅ Remove Bug'; btn.className='btn restore';
      log('🐛 <strong>Stripe SDK v13 bug injected</strong> — payment_method must be array','err');
      log('⏳ Datadog will detect 5XX spike — monitor should alert within ~1 min','warn');
      highlightStep('s2');
      document.getElementById('lambdaSub').textContent='⚠️ SDK v13 bug';
      cls('b-lambda','err',0);
    } else {
      btn.textContent='🐛 Inject Stripe Bug'; btn.className='btn inject';
      log('✅ Bug removed — SDK v12 restored','ok');
      document.getElementById('lambdaSub').textContent='Stripe SDK v12 ✓';
      cls('b-lambda','ok',2500);
    }
  } catch(e) { log('Chaos toggle failed: '+e.message,'err'); }
}

function updateBadge() {
  const b=document.getElementById('svcBadge'), d=document.getElementById('dot'), l=document.getElementById('svcLabel');
  if (isChaos) { b.className='badge bad'; d.style.background='#f87171'; d.classList.add('pulse'); l.textContent='DEGRADED'; }
  else         { b.className='badge ok';  d.style.background='#4ade80'; d.classList.remove('pulse'); l.textContent='HEALTHY'; }
}

function highlightStep(id) {
  ['s1','s2','s3','s4','s5'].forEach(s=>document.getElementById(s).classList.remove('active-step'));
  if (id) document.getElementById(id).classList.add('active-step');
}

async function pollStatus() {
  try {
    const d = await fetch(BASE+'/status').then(r=>r.json());
    if (d.break_mode !== isChaos) {
      isChaos = d.break_mode; updateBadge();
      const btn=document.getElementById('chaosBtn');
      btn.textContent=isChaos?'✅ Remove Bug':'🐛 Inject Stripe Bug';
      btn.className=isChaos?'btn restore':'btn inject';
      document.getElementById('lambdaSub').textContent=isChaos?'⚠️ SDK v13 bug':'Stripe SDK v12 ✓';
      cls('b-lambda', isChaos?'err':'', 0);
    }
    const alarm = d.alarm_state;
    document.getElementById('alarmState').textContent = alarm;
    const ab = document.getElementById('alarmBadge');
    ab.style.borderColor = alarm==='ALARM'?'#ef4444':alarm==='OK'?'#166534':'#1e293b';
    ab.style.color       = alarm==='ALARM'?'#f87171':alarm==='OK'?'#4ade80':'#64748b';
    if (alarm==='ALARM' && prevAlarm!=='ALARM') {
      animateAlarm();
      log('🚨 <strong>Datadog monitor alert fired!</strong> — error rate exceeded threshold','warn');
      highlightStep('s3');
      setTimeout(()=>{ log('🔔 <strong>DD webhook triggered</strong> — calling AWS DevOps Agent API','warn'); highlightStep('s4'); },600);
      setTimeout(()=>{ log('🤖 <strong>DevOps Agent investigation started!</strong>','ok'); highlightStep('s5'); },1750);
      setTimeout(()=>{ log('💬 <strong>Slack findings posted</strong> by DevOps Agent 🔴','ok'); },2450);
    }
    if (alarm==='OK' && prevAlarm==='ALARM') {
      clearAlarm();
      log('✅ Alarm resolved — service recovered (ALARM → OK)','ok');
    }
    prevAlarm = alarm;
  } catch(e) {}
}

async function pollLogs() {
  const st = document.getElementById('ddStatus');
  try {
    const d = await fetch(BASE+'/logs').then(r=>r.json());
    if (d.error) { st.textContent='⚠️ '+d.error; return; }
    const w = document.getElementById('ddLogs');
    if (!d.logs || !d.logs.length) {
      if (!w.hasAttribute('data-has-logs'))
        w.innerHTML='<div class="no-logs">No logs in last 10 min — start traffic</div>';
      st.textContent='updated '+new Date().toLocaleTimeString(); return;
    }
    w.setAttribute('data-has-logs','1');
    w.innerHTML = '';
    d.logs.forEach(l => {
      const el  = document.createElement('div');
      const sev = (l.status||'info').toLowerCase();
      el.className = 'ddl '+sev;
      const ts = l.timestamp ? new Date(l.timestamp).toLocaleTimeString() : '';
      el.innerHTML = '<span class="dts">'+ts+'</span><span class="dmsg">'+esc(l.message)+'</span>';
      w.appendChild(el);
    });
    st.textContent = d.logs.length+' entries · '+new Date().toLocaleTimeString();
  } catch(e) { st.textContent='⚠️ fetch error'; }
}

function esc(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
}

// ── Tab switching ────────────────────────────────────────────────
function switchTab(name) {
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === name));
  document.querySelectorAll('.tab-pane').forEach(p => p.classList.toggle('active', p.id === 'tab-'+name));
}

log('Dashboard ready — click <strong>Start Traffic</strong> to begin','info');
setInterval(pollStatus, 3000);
setInterval(pollLogs,   5000);
pollStatus();
pollLogs();
</script>
</body>
</html>"""
