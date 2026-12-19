"""Webhook Automation Dispatcher (Slack, Microsoft Teams, CRM Pipeline, Custom JSON).

Supports both safe sandbox simulation (for Demo Mode / dry-runs) and real outbound HTTP POST
delivery with SSRF protection and full latency/status audit tracking.
"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from app.models.schemas import AccountRecord, AgentRunState, WebhookConfig, WebhookDeliveryLog
from app.services.intelligence_harvester import _is_safe_public_url


def build_channel_payload(
    webhook: WebhookConfig,
    account: AccountRecord,
    run: AgentRunState,
) -> dict[str, Any]:
    """Format tailored payloads for Slack, Microsoft Teams, CRM Deals, or generic JSON webhook."""
    deal_val = (
        f"Rp {run.total_opportunity_idr / 1_000_000_000:.2f} M"
        if run.currency == "IDR"
        else f"USD {run.total_opportunity_usd:,.0f}"
    )
    meddpicc_score = run.meddpicc.overall_score if run.meddpicc else run.readiness_score
    top_opps = [f"{o.treatment}: {o.solution_name}" for o in run.whitespace_opportunities[:3]]

    if webhook.channel == "slack":
        return {
            "text": f"[AccountPilot Approved] {account.company_name} — {deal_val} (MEDDPICC {meddpicc_score}/100)",
            "blocks": [
                {
                    "type": "header",
                    "text": {"type": "plain_text", "text": f"Executive Account Plan Approved: {account.company_name}"},
                },
                {
                    "type": "section",
                    "fields": [
                        {"type": "mrkdwn", "text": f"*Industry:*\n{account.industry}"},
                        {"type": "mrkdwn", "text": f"*Est. 3-Yr Opportunity:*\n{deal_val}"},
                        {"type": "mrkdwn", "text": f"*MEDDPICC Score:*\n{meddpicc_score}/100"},
                        {"type": "mrkdwn", "text": f"*Run Version:*\nv{run.version} ({run.execution_mode})"},
                    ],
                },
                {
                    "type": "section",
                    "text": {"type": "mrkdwn", "text": f"*Top White-Space Solutions:*\n• " + "\n• ".join(top_opps)},
                },
            ],
        }

    if webhook.channel == "teams":
        return {
            "@type": "MessageCard",
            "themeColor": "10B981",
            "summary": f"AccountPilot Strategy Approved: {account.company_name}",
            "sections": [
                {
                    "activityTitle": f"Account Strategy Approved — {account.company_name}",
                    "facts": [
                        {"name": "Industry", "value": account.industry},
                        {"name": "Opportunity Sizing", "value": deal_val},
                        {"name": "MEDDPICC Readiness", "value": f"{meddpicc_score}/100"},
                        {"name": "Incumbent", "value": account.incumbent_competitor},
                    ],
                    "text": run.executive_summary[:400],
                }
            ],
        }

    if webhook.channel == "discord":
        return {
            "content": f"**[AccountPilot]** Strategic Account Plan Approved: **{account.company_name}** ({deal_val})",
            "embeds": [
                {
                    "title": f"{account.company_name} — {account.industry}",
                    "description": run.executive_summary[:360],
                    "color": 1096065,
                    "fields": [
                        {"name": "3-Yr Opportunity", "value": deal_val, "inline": True},
                        {"name": "MEDDPICC / Readiness", "value": f"{meddpicc_score} / {run.readiness_score}", "inline": True},
                        {"name": "Top Solutions", "value": "\n".join(f"• {t}" for t in top_opps), "inline": False},
                    ],
                }
            ],
        }

    if webhook.channel == "n8n":
        return {
            "workflow_trigger": "accountpilot.strategy_approved",
            "account": {
                "id": account.account_id,
                "company_name": account.company_name,
                "industry": account.industry,
                "objective": account.objective,
                "incumbent": account.incumbent_competitor,
            },
            "commercial": {
                "currency": run.currency,
                "total_opportunity_idr": run.total_opportunity_idr,
                "cost_of_inaction_idr": run.cost_of_inaction_idr,
                "payback_months": run.payback_months,
                "readiness_score": run.readiness_score,
            },
            "solutions": top_opps,
            "outbound_email_subject": run.outbound_sequence.executive_email_subject if run.outbound_sequence else "",
        }

    if webhook.channel == "crm":
        return {
            "event": "enterprise_account.strategy_approved",
            "account_name": account.company_name,
            "industry": account.industry,
            "deal_stage": "Qualified Proactive Pitch",
            "currency": run.currency,
            "estimated_value_idr": run.total_opportunity_idr,
            "estimated_value_usd": run.total_opportunity_usd,
            "meddpicc_score": meddpicc_score,
            "incumbent_competitor": account.incumbent_competitor,
            "buying_committee_count": len(run.buying_committee),
            "solutions": [
                {
                    "treatment": o.treatment,
                    "solution_name": o.solution_name,
                    "sku": o.matched_sku,
                    "value_idr": o.deal_value_idr,
                    "phase": o.phase,
                }
                for o in run.whitespace_opportunities
            ],
            "run_id": run.run_id,
            "version": run.version,
        }

    return {
        "source": "AccountPilot",
        "event": "account_strategy.approved",
        "account_id": account.account_id,
        "company_name": account.company_name,
        "readiness_score": run.readiness_score,
        "total_opportunity_idr": run.total_opportunity_idr,
        "summary": run.executive_summary[:350],
        "top_opportunities": top_opps,
    }


def dispatch_webhook(
    webhook: WebhookConfig,
    account: AccountRecord,
    run: AgentRunState,
) -> WebhookDeliveryLog:
    """Deliver payload either via safe simulation or real outbound HTTP POST."""
    payload = build_channel_payload(webhook, account, run)
    now = datetime.now(timezone.utc).isoformat()
    delivery_id = f"dlv-{uuid.uuid4().hex[:10]}"

    if webhook.simulate_delivery or webhook.target_url.endswith(".local") or "sandbox.local" in webhook.target_url:
        return WebhookDeliveryLog(
            delivery_id=delivery_id,
            webhook_id=webhook.webhook_id,
            webhook_name=webhook.name,
            channel=webhook.channel,
            target_url=webhook.target_url,
            status="simulated_ok",
            http_status=200,
            latency_ms=42,
            payload_preview=payload,
            response_message=f"Simulated HTTP 200 OK ({webhook.channel.upper()} sandbox delivery verified).",
            timestamp=now,
        )

    safe, reason = _is_safe_public_url(webhook.target_url)
    if not safe:
        return WebhookDeliveryLog(
            delivery_id=delivery_id,
            webhook_id=webhook.webhook_id,
            webhook_name=webhook.name,
            channel=webhook.channel,
            target_url=webhook.target_url,
            status="failed",
            http_status=400,
            latency_ms=1,
            payload_preview=payload,
            response_message=f"Blocked by SSRF security guardrail: {reason}",
            timestamp=now,
        )

    t0 = time.perf_counter()
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.post(webhook.target_url, json=payload)
        elapsed_ms = max(1, int((time.perf_counter() - t0) * 1000))
        ok = 200 <= resp.status_code < 300
        return WebhookDeliveryLog(
            delivery_id=delivery_id,
            webhook_id=webhook.webhook_id,
            webhook_name=webhook.name,
            channel=webhook.channel,
            target_url=webhook.target_url,
            status="delivered" if ok else "failed",
            http_status=resp.status_code,
            latency_ms=elapsed_ms,
            payload_preview=payload,
            response_message=resp.text[:200] or f"HTTP {resp.status_code}",
            timestamp=now,
        )
    except Exception as exc:
        elapsed_ms = max(1, int((time.perf_counter() - t0) * 1000))
        return WebhookDeliveryLog(
            delivery_id=delivery_id,
            webhook_id=webhook.webhook_id,
            webhook_name=webhook.name,
            channel=webhook.channel,
            target_url=webhook.target_url,
            status="failed",
            http_status=0,
            latency_ms=elapsed_ms,
            payload_preview=payload,
            response_message=f"Delivery error: {str(exc)[:180]}",
            timestamp=now,
        )
