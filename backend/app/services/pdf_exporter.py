"""Consulting-Grade Multi-Page Enterprise Strategic Account Plan PDF & Markdown Exporter."""

from __future__ import annotations

import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.schemas import AccountRecord, AgentRunState
from app.services.agent_graph import _fmt_money

# Consulting Color Palette (Dark Slate + Supabase Emerald)
NAVY = colors.HexColor("#0F172A")
SLATE_CARD = colors.HexColor("#1E293B")
EMERALD = colors.HexColor("#10B981")
EMERALD_DARK = colors.HexColor("#047857")
EMERALD_SOFT = colors.HexColor("#ECFDF5")
AMBER = colors.HexColor("#D97706")
AMBER_SOFT = colors.HexColor("#FFFBEB")
ROSE = colors.HexColor("#E11D48")
ROSE_SOFT = colors.HexColor("#FFF1F2")
BLUE = colors.HexColor("#2563EB")
BLUE_SOFT = colors.HexColor("#EFF6FF")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_BODY = colors.HexColor("#334155")
TEXT_MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")
BG_LIGHT = colors.HexColor("#F8FAFC")


def _score_bar(score: int, width: float = 42 * mm, height: float = 4.5 * mm) -> Drawing:
    """Render a crisp vector horizontal score bar for the MEDDPICC scorecard."""
    d = Drawing(width + 12 * mm, height + 1 * mm)
    # Track
    d.add(Rect(0, 0.5 * mm, width, height - 1 * mm, rx=2, ry=2, fillColor=colors.HexColor("#E2E8F0"), strokeWidth=0))
    fill_col = EMERALD if score >= 80 else (AMBER if score >= 62 else ROSE)
    fill_w = max(2 * mm, width * min(100, max(0, score)) / 100.0)
    d.add(Rect(0, 0.5 * mm, fill_w, height - 1 * mm, rx=2, ry=2, fillColor=fill_col, strokeWidth=0))
    d.add(String(width + 2 * mm, 1.1 * mm, f"{score}%", fontName="Helvetica-Bold", fontSize=7.5, fillColor=TEXT_DARK))
    return d


def export_account_brief_markdown(account: AccountRecord, run: AgentRunState) -> str:
    """Export complete Enterprise Strategic Account Plan as structured Markdown."""
    med_score = run.meddpicc.overall_score if run.meddpicc else run.readiness_score
    lines = [
        f"# Enterprise Strategic Account Plan — {account.company_name}",
        f"- **Industry:** {account.industry} | **Incumbent:** {account.incumbent_competitor}",
        f"- **Strategic Objective:** {account.objective}",
        f"- **Run:** v{run.version} (`{run.status}`) | **Engine:** `{run.llm_provider_used}`",
        f"- **3-Yr Opportunity:** {_fmt_money(run.total_opportunity_idr, run.currency)} | **Cost of Inaction:** {_fmt_money(run.cost_of_inaction_idr, run.currency)} | **Est. Payback:** ~{run.payback_months} bln",
        f"- **MEDDPICC:** {med_score}/100 | **Agent Readiness:** {run.readiness_score}/100",
        "",
        "## 1. Executive Account Thesis",
        run.executive_summary,
    ]
    if run.company_profile:
        lines.extend(
            [
                "",
                "## 2. Company Profile & Regulatory Drivers",
                f"- **Business Model:** {run.company_profile.business_model}",
                f"- **Regulatory Pressures:** {'; '.join(run.company_profile.regulatory_context)}",
            ]
        )
    if run.swot:
        lines.extend(
            [
                "",
                "## 3. Strategic SWOT Analysis",
                f"- **Strengths:** {'; '.join(run.swot.strengths)}",
                f"- **Weaknesses:** {'; '.join(run.swot.weaknesses)}",
                f"- **Opportunities:** {'; '.join(run.swot.opportunities)}",
                f"- **Threats:** {'; '.join(run.swot.threats)}",
            ]
        )
    lines.extend(
        [
            "",
            "## 4. Multi-Treatment White-Space Commercial Matrix",
            "| Treatment | Solution | SKU | Billing | 3-Yr Value | Phase |",
            "|---|---|---|---|---|---|",
        ]
    )
    for o in run.whitespace_opportunities:
        lines.append(
            f"| {o.treatment} | {o.solution_name} | `{o.matched_sku}` | {o.billing_model} | "
            f"{_fmt_money(o.deal_value_idr, run.currency)} | {o.phase} |"
        )

    lines.extend(["", "## 5. Buying Committee & Discovery Playbook"])
    for p in run.buying_committee:
        lines.append(f"### {p.role} — {p.title} ({p.influence})")
        lines.append(f"- **Value Hook:** {p.value_hook}")
        lines.append(f"- **Pain Points:** {'; '.join(p.pain_points)}")

    if run.battlecard:
        lines.extend(
            [
                "",
                f"## 6. Incumbent Battlecard vs {run.battlecard.incumbent_name}",
                f"- **Vulnerabilities:** {'; '.join(run.battlecard.incumbent_vulnerabilities)}",
                f"- **Displacement Plays:** {'; '.join(run.battlecard.displacement_plays)}",
                f"- **Landmine Questions:** {'; '.join(run.battlecard.trap_questions)}",
            ]
        )

    if run.mutual_action_plan:
        lines.extend(
            [
                "",
                "## 7. 30-60-90 Day Mutual Action Plan",
                "| Phase | Milestone | Owner | Deliverable | Success KPI |",
                "|---|---|---|---|---|",
            ]
        )
        for m in run.mutual_action_plan:
            lines.append(f"| {m.phase} | {m.milestone} | {m.owner} | {m.deliverable} | {m.success_kpi} |")

    lines.extend(["", "## 8. Verified Evidence Appendix"])
    for eid, meta in run.evidence_map.items():
        lines.append(f"- **[{eid}] ({meta.get('badge')})** {meta.get('title')}: {meta.get('excerpt', '')[:220]}")

    return "\n".join(lines)


def export_account_brief_pdf(account: AccountRecord, run: AgentRunState) -> bytes:
    """Render a Consulting-Grade Multi-Page Strategic Account Plan PDF (A4, 4-5 pages)."""
    buf = io.BytesIO()
    page_w, page_h = A4
    margin = 16 * mm
    usable_w = page_w - 2 * margin

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=22 * mm,
        bottomMargin=18 * mm,
        title=f"Strategic Account Plan - {account.company_name}",
    )

    styles = getSampleStyleSheet()
    s_section = ParagraphStyle(
        "SectionHdr",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12.5,
        textColor=NAVY,
        spaceBefore=8,
        spaceAfter=5,
    )
    s_body = ParagraphStyle(
        "BodyClean",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9.2,
        leading=13.5,
        textColor=TEXT_BODY,
    )
    s_small = ParagraphStyle(
        "SmallClean",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.0,
        leading=11.0,
        textColor=TEXT_BODY,
    )
    s_small_bold = ParagraphStyle(
        "SmallBold",
        parent=s_small,
        fontName="Helvetica-Bold",
        textColor=TEXT_DARK,
    )
    s_white_h1 = ParagraphStyle(
        "WhiteH1",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=25,
        textColor=colors.white,
        alignment=0,
    )
    s_white_sub = ParagraphStyle(
        "WhiteSub",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14,
        textColor=colors.HexColor("#CBD5E1"),
    )
    s_emerald_tag = ParagraphStyle(
        "EmTag",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        textColor=EMERALD,
    )

    med_score = run.meddpicc.overall_score if run.meddpicc else run.readiness_score
    date_str = datetime.now().strftime("%d %B %Y")

    def _draw_running_chrome(canvas, doc_obj):
        canvas.saveState()
        # Top emerald line + running header on pages 2+
        if doc_obj.page > 1:
            canvas.setFillColor(EMERALD)
            canvas.rect(0, page_h - 3.5 * mm, page_w, 3.5 * mm, stroke=0, fill=1)
            canvas.setFont("Helvetica-Bold", 8)
            canvas.setFillColor(NAVY)
            canvas.drawString(margin, page_h - 12 * mm, f"STRATEGIC ACCOUNT PLAN  |  {account.company_name.upper()}")
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(TEXT_MUTED)
            canvas.drawRightString(page_w - margin, page_h - 12 * mm, f"Run v{run.version}  ·  {run.status}")
            canvas.setStrokeColor(BORDER)
            canvas.setLineWidth(0.5)
            canvas.line(margin, page_h - 14.5 * mm, page_w - margin, page_h - 14.5 * mm)

        # Running Footer on all pages
        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.4)
        canvas.line(margin, 13 * mm, page_w - margin, 13 * mm)
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(TEXT_MUTED)
        canvas.drawString(margin, 8.5 * mm, f"Confidential — AccountPilot Enterprise Solution Architecture Suite · Generated {date_str}")
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColor(NAVY)
        canvas.drawRightString(page_w - margin, 8.5 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    story = []

    # =========================================================================
    # PAGE 1: EXECUTIVE COVER BANNER + 4 KPI CARDS + THESIS + COMPANY PROFILE
    # =========================================================================
    cover_table = Table(
        [
            [Paragraph(f"ENTERPRISE STRATEGIC ACCOUNT PLAN  ·  VERSION {run.version}  ·  {escape(run.status)}", s_emerald_tag)],
            [Paragraph(escape(account.company_name), s_white_h1)],
            [Paragraph(f"<b>Industry:</b> {escape(account.industry)}   |   <b>Target Objective:</b> {escape(account.objective)}", s_white_sub)],
            [Paragraph(f"<b>Incumbent Competitor:</b> {escape(account.incumbent_competitor)}   |   <b>Engine:</b> {escape(run.llm_provider_used)}", s_white_sub)],
        ],
        colWidths=[usable_w],
    )
    cover_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LINEABOVE", (0, 0), (-1, 0), 4, EMERALD),
                ("LEFTPADDING", (0, 0), (-1, -1), 16),
                ("RIGHTPADDING", (0, 0), (-1, -1), 16),
                ("TOPPADDING", (0, 0), (-1, 0), 14),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 14),
                ("TOPPADDING", (0, 1), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 3),
            ]
        )
    )
    story.append(cover_table)
    story.append(Spacer(1, 7 * mm))

    # 4 Executive KPI Cards
    def _kpi_cell(label: str, val: str, sub: str, accent_col) -> Table:
        t = Table(
            [
                [Paragraph(f"<font size='7.5' color='#64748B'><b>{escape(label.upper())}</b></font>", s_small)],
                [Paragraph(f"<font size='13' color='{accent_col}'><b>{escape(val)}</b></font>", s_small)],
                [Paragraph(f"<font size='7' color='#64748B'>{escape(sub)}</font>", s_small)],
            ],
            colWidths=[(usable_w - 9 * mm) / 4],
        )
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.6, BORDER),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.5, colors.HexColor(accent_col)),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        return t

    kpi_row = Table(
        [
            [
                _kpi_cell("3-Yr Opportunity", _fmt_money(run.total_opportunity_idr, run.currency), f"{len(run.whitespace_opportunities)} Solution Pillars", "#10B981"),
                _kpi_cell("Cost of Inaction", _fmt_money(run.cost_of_inaction_idr, run.currency), "3-Yr Status Quo Risk", "#E11D48"),
                _kpi_cell("Est. Payback", f"~{run.payback_months} Bulan", "Phased OpEx Model", "#2563EB"),
                _kpi_cell("Readiness / MEDDPICC", f"{run.readiness_score} / {med_score}", f"{len(run.evidence_map)} Verified Signals", "#0F172A"),
            ]
        ],
        colWidths=[(usable_w - 9 * mm) / 4] * 4,
    )
    kpi_row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    story.append(kpi_row)
    story.append(Spacer(1, 6 * mm))

    # Section 1: Executive Account Thesis
    story.append(Paragraph("1. Executive Account Thesis & Strategic Point-of-View", s_section))
    thesis_box = Table([[Paragraph(escape(run.executive_summary), s_body)]], colWidths=[usable_w])
    thesis_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), EMERALD_SOFT),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, EMERALD),
                ("LEFTPADDING", (0, 0), (-1, -1), 11),
                ("RIGHTPADDING", (0, 0), (-1, -1), 11),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    story.append(thesis_box)
    story.append(Spacer(1, 4 * mm))

    # Company Business Profile & Regulatory Pressures
    if run.company_profile:
        story.append(Paragraph("2. Account Business Footprint & Regulatory Drivers", s_section))
        prof_rows = [
            [Paragraph("<b>Business Model</b>", s_small_bold), Paragraph(escape(run.company_profile.business_model), s_small)],
            [
                Paragraph("<b>Strategic Priorities</b>", s_small_bold),
                Paragraph("<br/>".join(f"• {escape(p)}" for p in run.company_profile.strategic_priorities), s_small),
            ],
            [
                Paragraph("<b>Regulatory Drivers</b>", s_small_bold),
                Paragraph("<br/>".join(f"• {escape(r)}" for r in run.company_profile.regulatory_context), s_small),
            ],
            [Paragraph("<b>Recommended Wedge</b>", s_small_bold), Paragraph(escape(run.company_profile.recommended_wedge), s_small)],
        ]
        prof_tbl = Table(prof_rows, colWidths=[38 * mm, usable_w - 38 * mm])
        prof_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), BG_LIGHT),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(prof_tbl)

    # =========================================================================
    # PAGE 2: STRATEGIC SWOT 2x2 + VISUAL MEDDPICC SCORECARD BARS
    # =========================================================================
    story.append(PageBreak())
    if run.swot:
        story.append(Paragraph("3. Strategic Account SWOT Matrix", s_section))
        half_w = usable_w / 2.0
        swot_tbl = Table(
            [
                [
                    Paragraph("<b>STRENGTHS (Our Advantage)</b><br/>" + "<br/>".join(f"• {escape(x)}" for x in run.swot.strengths), s_small),
                    Paragraph("<b>WEAKNESSES (Gaps to Close)</b><br/>" + "<br/>".join(f"• {escape(x)}" for x in run.swot.weaknesses), s_small),
                ],
                [
                    Paragraph("<b>OPPORTUNITIES (Buying Triggers)</b><br/>" + "<br/>".join(f"• {escape(x)}" for x in run.swot.opportunities), s_small),
                    Paragraph("<b>THREATS (Competitive Risks)</b><br/>" + "<br/>".join(f"• {escape(x)}" for x in run.swot.threats), s_small),
                ],
            ],
            colWidths=[half_w, half_w],
        )
        swot_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, 0), EMERALD_SOFT),
                    ("BACKGROUND", (1, 0), (1, 0), AMBER_SOFT),
                    ("BACKGROUND", (0, 1), (0, 1), BLUE_SOFT),
                    ("BACKGROUND", (1, 1), (1, 1), ROSE_SOFT),
                    ("GRID", (0, 0), (-1, -1), 0.6, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        story.append(swot_tbl)
        story.append(Spacer(1, 5 * mm))

    if run.meddpicc:
        story.append(Paragraph(f"4. MEDDPICC Qualification Scorecard ({run.meddpicc.overall_score}/100 — {escape(run.meddpicc.qualification_tier)})", s_section))
        med_rows = [[Paragraph("<b>Dimension</b>", s_small_bold), Paragraph("<b>Score</b>", s_small_bold), Paragraph("<b>Verified Finding & Next Action</b>", s_small_bold)]]
        for d in run.meddpicc.dimensions:
            med_rows.append(
                [
                    Paragraph(f"<b>{escape(d.label)}</b><br/><font size='7' color='#64748B'>{escape(d.status)}</font>", s_small),
                    _score_bar(d.score),
                    Paragraph(f"{escape(d.finding)}<br/><font size='7.3' color='#047857'><i>Action: {escape(d.next_action)}</i></font>", s_small),
                ]
            )
        med_tbl = Table(med_rows, colWidths=[30 * mm, 55 * mm, usable_w - 85 * mm])
        med_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(med_tbl)

    # =========================================================================
    # PAGE 3: COMMERCIAL WHITE-SPACE SIZING & BUYING COMMITTEE MATRIX
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("5. Multi-Treatment Solution Architecture & 3-Year Commercial Sizing", s_section))
    comm_rows = [
        [
            Paragraph("<font color='white'><b>Treatment</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Proposed Enterprise Solution &amp; Sizing Basis</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Billing / Phase</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>3-Yr Value</b></font>", s_small_bold),
        ]
    ]
    for o in run.whitespace_opportunities:
        comm_rows.append(
            [
                Paragraph(f"<b>{escape(o.treatment)}</b><br/><font size='7' color='#64748B'>{escape(o.matched_sku)}</font>", s_small),
                Paragraph(f"<b>{escape(o.solution_name)}</b><br/><font size='7.3' color='#475569'>{escape(o.rationale)}</font>", s_small),
                Paragraph(f"{escape(o.billing_model)}<br/><font size='7' color='#047857'>{escape(o.phase)}</font>", s_small),
                Paragraph(f"<b>{escape(_fmt_money(o.deal_value_idr, run.currency))}</b>", s_small_bold),
            ]
        )
    comm_rows.append(
        [
            Paragraph("<b>TOTAL</b>", s_small_bold),
            Paragraph(f"<b>3-Year Indicative Enterprise Opportunity (vs Cost of Inaction {escape(_fmt_money(run.cost_of_inaction_idr, run.currency))})</b>", s_small_bold),
            Paragraph(f"<b>Payback ~{run.payback_months} bln</b>", s_small_bold),
            Paragraph(f"<font color='#047857'><b>{escape(_fmt_money(run.total_opportunity_idr, run.currency))}</b></font>", s_small_bold),
        ]
    )
    comm_tbl = Table(comm_rows, colWidths=[28 * mm, usable_w - 86 * mm, 30 * mm, 28 * mm])
    comm_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, BG_LIGHT]),
                ("BACKGROUND", (0, -1), (-1, -1), EMERALD_SOFT),
                ("GRID", (0, 0), (-1, -1), 0.45, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (3, 1), (3, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(comm_tbl)
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph("6. Enterprise Buying Committee & Stakeholder Engagement Matrix", s_section))
    bc_rows = [
        [
            Paragraph("<font color='white'><b>Stakeholder</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Key Pain Points</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Executive Value Hook &amp; Discovery Focus</b></font>", s_small_bold),
        ]
    ]
    for p in run.buying_committee:
        q_first = p.discovery_questions[0] if p.discovery_questions else ""
        bc_rows.append(
            [
                Paragraph(f"<b>{escape(p.role)}</b><br/><font size='7' color='#2563EB'>{escape(p.influence)}</font>", s_small),
                Paragraph("<br/>".join(f"• {escape(pt)}" for pt in p.pain_points[:2]), s_small),
                Paragraph(
                    f"<b>Hook:</b> {escape(p.value_hook)}<br/><font size='7.3' color='#475569'><i>Key Ask: &ldquo;{escape(q_first)}&rdquo;</i></font>",
                    s_small,
                ),
            ]
        )
    bc_tbl = Table(bc_rows, colWidths=[34 * mm, 56 * mm, usable_w - 90 * mm])
    bc_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(bc_tbl)

    # =========================================================================
    # PAGE 4: COMPETITOR BATTLECARD + RED-TEAM DEFENSE + 30-60-90 MAP + AUDIT
    # =========================================================================
    story.append(PageBreak())
    if run.battlecard:
        story.append(Paragraph(f"7. Incumbent Competitor Battlecard — Displacing {escape(run.battlecard.incumbent_name)}", s_section))
        half_w = usable_w / 2.0
        bc_card = Table(
            [
                [
                    Paragraph("<font color='white'><b>INCUMBENT VULNERABILITIES</b></font>", s_small_bold),
                    Paragraph("<font color='white'><b>OUR WINNING DISPLACEMENT PLAYS</b></font>", s_small_bold),
                ],
                [
                    Paragraph("<br/>".join(f"• {escape(v)}" for v in run.battlecard.incumbent_vulnerabilities), s_small),
                    Paragraph("<br/>".join(f"▸ {escape(pl)}" for pl in run.battlecard.displacement_plays), s_small),
                ],
            ],
            colWidths=[half_w, half_w],
        )
        bc_card.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, 0), ROSE),
                    ("BACKGROUND", (1, 0), (1, 0), EMERALD_DARK),
                    ("BACKGROUND", (0, 1), (0, 1), ROSE_SOFT),
                    ("BACKGROUND", (1, 1), (1, 1), EMERALD_SOFT),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        story.append(bc_card)
        story.append(Spacer(1, 4 * mm))

    if run.red_team_critiques:
        story.append(Paragraph("8. Red-Team Objection Defense & Landmine Questions", s_section))
        rt_rows = [
            [
                Paragraph("<font color='white'><b>Persona</b></font>", s_small_bold),
                Paragraph("<font color='white'><b>Expected Executive Objection</b></font>", s_small_bold),
                Paragraph("<font color='white'><b>Counter-Argument &amp; Landmine Question</b></font>", s_small_bold),
            ]
        ]
        for rt in run.red_team_critiques:
            rt_rows.append(
                [
                    Paragraph(f"<b>{escape(rt.persona)}</b><br/><font size='7' color='#E11D48'>{escape(rt.severity)}</font>", s_small),
                    Paragraph(escape(rt.challenge), s_small),
                    Paragraph(
                        f"<b>Defense:</b> {escape(rt.counter_argument)}<br/><font size='7.3' color='#D97706'><i>Trap Q: &ldquo;{escape(rt.landmine_question)}&rdquo;</i></font>",
                        s_small,
                    ),
                ]
            )
        rt_tbl = Table(rt_rows, colWidths=[28 * mm, 52 * mm, usable_w - 80 * mm])
        rt_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5.5),
                ]
            )
        )
        story.append(rt_tbl)
        story.append(Spacer(1, 5 * mm))

    if run.mutual_action_plan:
        story.append(Paragraph("9. 30-60-90 Day Mutual Action Plan (Joint Execution Roadmap)", s_section))
        map_rows = [
            [
                Paragraph("<font color='white'><b>Phase</b></font>", s_small_bold),
                Paragraph("<font color='white'><b>Milestone &amp; Owner</b></font>", s_small_bold),
                Paragraph("<font color='white'><b>Key Deliverable</b></font>", s_small_bold),
                Paragraph("<font color='white'><b>Success KPI</b></font>", s_small_bold),
            ]
        ]
        for m in run.mutual_action_plan:
            map_rows.append(
                [
                    Paragraph(f"<b>{escape(m.phase)}</b>", s_small_bold),
                    Paragraph(f"<b>{escape(m.milestone)}</b><br/><font size='7' color='#64748B'>{escape(m.owner)}</font>", s_small),
                    Paragraph(escape(m.deliverable), s_small),
                    Paragraph(f"<font color='#047857'>{escape(m.success_kpi)}</font>", s_small),
                ]
            )
        map_tbl = Table(map_rows, colWidths=[22 * mm, 44 * mm, usable_w - 110 * mm, 44 * mm])
        map_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5.5),
                ]
            )
        )
        story.append(map_tbl)
        story.append(Spacer(1, 5 * mm))

    # Governance Sign-off & Evidence Appendix
    gov_box = Table(
        [
            [
                Paragraph(
                    f"<b>HITL Governance &amp; Audit Sign-Off:</b> Run v{run.version} · Status: <b>{escape(run.status)}</b> · "
                    f"Red-Team Self-Revisions: {run.revision_count} · PII Guardrail Redacted: {run.pii_redacted_count} · "
                    f"Reviewer Note: {escape(run.reviewer_note or 'Pending/Standard Review')}",
                    s_small,
                )
            ]
        ],
        colWidths=[usable_w],
    )
    gov_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.6, EMERALD),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(gov_box)
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph("10. Verified Evidence Traceability Appendix", s_section))
    for eid, meta in list(run.evidence_map.items())[:10]:
        story.append(
            Paragraph(
                f"<b>[{escape(eid)}] ({escape(meta.get('badge', 'OSINT'))})</b> {escape(meta.get('title', ''))} — "
                f"<font color='#64748B'>{escape(meta.get('excerpt', '')[:160])}</font>",
                s_small,
            )
        )

    doc.build(story, onFirstPage=_draw_running_chrome, onLaterPages=_draw_running_chrome)
    return buf.getvalue()
