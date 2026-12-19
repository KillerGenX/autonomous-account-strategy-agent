"""Executive Account Strategy Brief Exporters (PDF via ReportLab & Clean Markdown)."""

from __future__ import annotations

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.schemas import AccountRecord, AgentRunState
from app.services.agent_graph import _fmt_money


def export_account_brief_markdown(account: AccountRecord, run: AgentRunState) -> str:
    """Export complete versioned Account Strategy Brief as crisp Markdown."""
    med_score = run.meddpicc.overall_score if run.meddpicc else run.readiness_score
    lines = [
        f"# Executive Account Strategy Plan — {account.company_name}",
        f"- **Industry:** {account.industry}",
        f"- **Objective:** {account.objective}",
        f"- **Incumbent Competitor:** {account.incumbent_competitor}",
        f"- **Run Version:** v{run.version} | **Status:** {run.status} | **Mode:** {run.execution_mode} ({run.llm_provider_used})",
        f"- **MEDDPICC Score:** {med_score}/100 | **Agent Readiness:** {run.readiness_score}/100",
        f"- **3-Yr Opportunity Sizing:** {_fmt_money(run.total_opportunity_idr, run.currency)} | **Cost of Inaction:** {_fmt_money(run.cost_of_inaction_idr, run.currency)}",
        "",
        "## 1. Executive Summary",
        run.executive_summary,
        "",
        "## 2. White-Space Opportunities (Multi-Treatment)",
        "| Treatment | Solution | SKU | Billing | 3-Yr Value | Phase |",
        "|---|---|---|---|---|---|",
    ]
    for o in run.whitespace_opportunities:
        lines.append(
            f"| {o.treatment} | {o.solution_name} | `{o.matched_sku}` | {o.billing_model} | "
            f"{_fmt_money(o.deal_value_idr, run.currency)} | {o.phase} |"
        )

    lines.extend(["", "## 3. Buying Committee & Discovery Playbook"])
    for p in run.buying_committee:
        lines.append(f"### {p.role} — {p.title} ({p.influence})")
        lines.append(f"- **Value Hook:** {p.value_hook}")
        lines.append(f"- **Pain Points:** {'; '.join(p.pain_points)}")
        lines.append("- **Discovery Questions:**")
        for q in p.discovery_questions:
            lines.append(f"  - {q}")

    if run.battlecard:
        lines.extend(
            [
                "",
                f"## 4. Competitor Battlecard vs {run.battlecard.incumbent_name}",
                f"- **Vulnerabilities:** {'; '.join(run.battlecard.incumbent_vulnerabilities)}",
                f"- **Displacement Plays:** {'; '.join(run.battlecard.displacement_plays)}",
                f"- **Landmine Questions:** {'; '.join(run.battlecard.trap_questions)}",
            ]
        )

    if run.outbound_sequence:
        lines.extend(
            [
                "",
                "## 5. Multi-Channel Outbound Sequence",
                f"**Email Subject:** {run.outbound_sequence.executive_email_subject}",
                "",
                run.outbound_sequence.executive_email_body,
                "",
                f"**LinkedIn DM:** {run.outbound_sequence.linkedin_dm}",
                "",
                f"**WhatsApp Executive Brief:**\n{run.outbound_sequence.whatsapp_brief}",
            ]
        )

    lines.extend(["", "## 6. Verified Evidence Traceability"])
    for eid, meta in run.evidence_map.items():
        lines.append(f"- **[{eid}] ({meta.get('badge')})** {meta.get('title')}: {meta.get('excerpt', '')[:220]}")

    return "\n".join(lines)


def export_account_brief_pdf(account: AccountRecord, run: AgentRunState) -> bytes:
    """Render an A4 Executive Account Strategy Brief PDF using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Account Strategy Plan - {account.company_name}",
    )
    styles = getSampleStyleSheet()
    emerald = colors.HexColor("#10B981")
    slate_dark = colors.HexColor("#0F172A")
    slate_muted = colors.HexColor("#475569")

    title_style = ParagraphStyle("TitleCustom", parent=styles["Title"], textColor=slate_dark, fontSize=18, leading=22, alignment=0)
    h2_style = ParagraphStyle("H2Custom", parent=styles["Heading2"], textColor=emerald, fontSize=12, spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("BodyCustom", parent=styles["BodyText"], textColor=slate_dark, fontSize=9.5, leading=13.5)
    meta_style = ParagraphStyle("MetaCustom", parent=styles["BodyText"], textColor=slate_muted, fontSize=8.5, leading=12)

    story = [
        Paragraph(f"Executive Account Strategy Plan: {escape(account.company_name)}", title_style),
        Paragraph(
            f"Industry: {escape(account.industry)}  |  Run v{run.version} ({escape(run.status)})  |  "
            f"Readiness: {run.readiness_score}/100  |  3-Yr Opportunity: {escape(_fmt_money(run.total_opportunity_idr, run.currency))}",
            meta_style,
        ),
        Spacer(1, 8),
        Paragraph("1. Executive Point-of-View", h2_style),
        Paragraph(escape(run.executive_summary), body_style),
        Spacer(1, 6),
        Paragraph("2. Multi-Treatment White-Space Opportunity Matrix", h2_style),
    ]

    table_rows = [["Treatment", "Solution", "Billing", "3-Yr Value", "Phase"]]
    for o in run.whitespace_opportunities:
        table_rows.append(
            [
                o.treatment,
                o.solution_name[:44],
                o.billing_model[:18],
                _fmt_money(o.deal_value_idr, run.currency),
                o.phase,
            ]
        )
    tbl = Table(table_rows, colWidths=[28 * mm, 60 * mm, 28 * mm, 28 * mm, 30 * mm])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), slate_dark),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(tbl)
    story.append(Spacer(1, 6))

    story.append(Paragraph("3. Buying Committee & Value Hooks", h2_style))
    for p in run.buying_committee:
        story.append(
            Paragraph(
                f"<b>{escape(p.role)} ({escape(p.influence)}):</b> {escape(p.value_hook)}",
                body_style,
            )
        )

    if run.battlecard:
        story.append(Paragraph(f"4. Incumbent Battlecard vs {escape(run.battlecard.incumbent_name)}", h2_style))
        for play in run.battlecard.displacement_plays:
            story.append(Paragraph(f"• {escape(play)}", body_style))

    if run.red_team_critiques:
        story.append(Paragraph("5. Red-Team Objections & Counter-Arguments", h2_style))
        for rt in run.red_team_critiques:
            story.append(
                Paragraph(
                    f"<b>[{escape(rt.persona)}]</b> {escape(rt.challenge)}<br/>"
                    f"<i>Counter:</i> {escape(rt.counter_argument)}",
                    body_style,
                )
            )

    story.append(Paragraph("6. Verified Evidence Citations", h2_style))
    for eid, meta in list(run.evidence_map.items())[:8]:
        story.append(
            Paragraph(
                f"<b>[{escape(eid)}] {escape(meta.get('badge', 'OSINT'))}:</b> {escape(meta.get('title', ''))}",
                meta_style,
            )
        )

    doc.build(story)
    return buf.getvalue()
