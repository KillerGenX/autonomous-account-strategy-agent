"""Consulting-Grade Strategic Account Plan PDF & Markdown Exporter (v3.2).

Upgrades:
- Zero forced half-empty pages (uses KeepTogether + clean visual flow across 3–4 dense executive pages).
- 2 Real Vector Financial Charts drawn directly with ReportLab graphics:
  1. 3-Year Investment Composition Bar Chart by Pillar
  2. 3-Year Cumulative Risk vs Benefit / Payback Grouped Bar Chart
- Deep Corporate KYC table + User's Own Company (`seller_company_name`) branding + Plain Indonesian business prose.
"""

from __future__ import annotations

import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.schemas import AccountRecord, AgentRunState, AudienceMode
from app.services.agent_graph import _fmt_money

NAVY = colors.HexColor("#0F172A")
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


def _score_bar(score: int, width: float = 40 * mm, height: float = 4.2 * mm) -> Drawing:
    d = Drawing(width + 12 * mm, height + 1 * mm)
    d.add(Rect(0, 0.5 * mm, width, height - 1 * mm, rx=2, ry=2, fillColor=colors.HexColor("#E2E8F0"), strokeWidth=0))
    fill_col = EMERALD if score >= 80 else (AMBER if score >= 62 else ROSE)
    fill_w = max(2 * mm, width * min(100, max(0, score)) / 100.0)
    d.add(Rect(0, 0.5 * mm, fill_w, height - 1 * mm, rx=2, ry=2, fillColor=fill_col, strokeWidth=0))
    d.add(String(width + 2 * mm, 1.0 * mm, f"{score}%", fontName="Helvetica-Bold", fontSize=7.5, fillColor=TEXT_DARK))
    return d


def _financial_charts_row(run: AgentRunState, total_w: float) -> Drawing:
    """Render 2 side-by-side vector financial charts (Investment Mix + 3-Yr Risk vs Benefit)."""
    chart_h = 46 * mm
    d = Drawing(total_w, chart_h)
    half_w = (total_w - 6 * mm) / 2.0

    # --- LEFT CHART: 3-Year Investment Composition by Solution Pillar ---
    d.add(Rect(0, 0, half_w, chart_h, rx=3, ry=3, fillColor=colors.white, strokeColor=BORDER, strokeWidth=0.6))
    d.add(String(4 * mm, chart_h - 6 * mm, "Komposisi Investasi 3 Tahun", fontName="Helvetica-Bold", fontSize=8.5, fillColor=NAVY))

    opps = run.whitespace_opportunities[:4]
    if opps:
        bar_cols = [EMERALD, BLUE, NAVY, AMBER]
        short_lbls = {
            "Connectivity": "Konektivitas",
            "Hardware / CPE": "Perangkat",
            "ICT Service": "Layanan ICT",
            "Cloud & DC": "Cloud & DC",
            "License Software": "Lisensi",
        }
        max_v = max((o.deal_value_idr for o in opps), default=1.0) or 1.0
        base_y = 10 * mm
        max_bar_h = 24 * mm
        slot_w = (half_w - 10 * mm) / max(1, len(opps))
        bar_w = min(13 * mm, slot_w * 0.55)
        d.add(Line(5 * mm, base_y, half_w - 5 * mm, base_y, strokeColor=BORDER, strokeWidth=0.5))

        for i, o in enumerate(opps):
            h = max(2.5 * mm, max_bar_h * (o.deal_value_idr / max_v))
            cx = 5 * mm + slot_w * i + (slot_w - bar_w) / 2.0
            d.add(Rect(cx, base_y, bar_w, h, rx=1.5, ry=1.5, fillColor=bar_cols[i % len(bar_cols)], strokeWidth=0))
            val_txt = f"{o.deal_value_idr / 1_000_000_000:.1f}M" if run.currency == "IDR" else f"${o.deal_value_usd / 1000:.0f}K"
            d.add(String(cx + bar_w / 2.0, base_y + h + 1.5 * mm, val_txt, fontName="Helvetica-Bold", fontSize=7, fillColor=TEXT_DARK, textAnchor="middle"))
            d.add(String(cx + bar_w / 2.0, 5.2 * mm, short_lbls.get(o.treatment, o.treatment)[:11], fontName="Helvetica", fontSize=6.8, fillColor=TEXT_MUTED, textAnchor="middle"))

    # --- RIGHT CHART: 3-Year Cumulative Risk vs Modernization Benefit ---
    rx0 = half_w + 6 * mm
    d.add(Rect(rx0, 0, half_w, chart_h, rx=3, ry=3, fillColor=colors.white, strokeColor=BORDER, strokeWidth=0.6))
    d.add(String(rx0 + 4 * mm, chart_h - 6 * mm, f"Proyeksi 3 Tahun: Risiko vs Manfaat (Payback ~{run.payback_months} bln)", fontName="Helvetica-Bold", fontSize=8.0, fillColor=NAVY))

    coi = max(1.0, run.cost_of_inaction_idr)
    tot = max(1.0, run.total_opportunity_idr)
    years = [
        ("Thn 1", coi * 0.34, coi * 0.30 + tot * 0.12),
        ("Thn 2", coi * 0.68, coi * 0.66 + tot * 0.25),
        ("Thn 3", coi * 1.00, coi * 1.05 + tot * 0.38),
    ]
    max_y = max(max(a, b) for _, a, b in years) or 1.0
    base_y = 11 * mm
    max_bar_h = 22 * mm
    d.add(Line(rx0 + 5 * mm, base_y, rx0 + half_w - 5 * mm, base_y, strokeColor=BORDER, strokeWidth=0.5))
    slot_w = (half_w - 10 * mm) / 3.0
    bw = 7.5 * mm

    for i, (ylbl, r_val, b_val) in enumerate(years):
        gx = rx0 + 5 * mm + slot_w * i + (slot_w - (bw * 2 + 1.5 * mm)) / 2.0
        hr = max(2 * mm, max_bar_h * (r_val / max_y))
        hb = max(2 * mm, max_bar_h * (b_val / max_y))
        d.add(Rect(gx, base_y, bw, hr, rx=1, ry=1, fillColor=ROSE, strokeWidth=0))
        d.add(Rect(gx + bw + 1.5 * mm, base_y, bw, hb, rx=1, ry=1, fillColor=EMERALD, strokeWidth=0))
        d.add(String(gx + bw + 0.75 * mm, 6.5 * mm, ylbl, fontName="Helvetica", fontSize=7, fillColor=TEXT_MUTED, textAnchor="middle"))

    # Mini Legend
    d.add(Rect(rx0 + 5 * mm, 2.2 * mm, 2.5 * mm, 2.5 * mm, fillColor=ROSE, strokeWidth=0))
    d.add(String(rx0 + 8.5 * mm, 2.4 * mm, "Risiko Penundaan", fontName="Helvetica", fontSize=6.5, fillColor=TEXT_MUTED))
    d.add(Rect(rx0 + 36 * mm, 2.2 * mm, 2.5 * mm, 2.5 * mm, fillColor=EMERALD, strokeWidth=0))
    d.add(String(rx0 + 39.5 * mm, 2.4 * mm, "Nilai Manfaat", fontName="Helvetica", fontSize=6.5, fillColor=TEXT_MUTED))

    return d


def export_account_brief_markdown(
    account: AccountRecord,
    run: AgentRunState,
    audience: AudienceMode = "internal",
) -> str:
    """Export complete Enterprise Strategic Account Plan as structured Markdown."""
    med_score = run.meddpicc.overall_score if run.meddpicc else run.readiness_score
    mode_lbl = "Internal Deal Desk" if audience == "internal" else "Ringkasan Eksekutif Klien"
    seller = run.seller_company_name or "Tim Enterprise Solution"
    lines = [
        f"# Enterprise Strategic Account Plan — {account.company_name}",
        f"- **Disiapkan Oleh:** {seller} | **Edisi:** {mode_lbl}",
        f"- **Industri:** {account.industry} | **Fokus:** {account.objective}",
        f"- **Run:** v{run.version} (`{run.status}`) | **Engine:** `{run.llm_provider_used}`",
        f"- **Estimasi Nilai 3 Tahun:** {_fmt_money(run.total_opportunity_idr, run.currency)} | **Risiko Penundaan:** {_fmt_money(run.cost_of_inaction_idr, run.currency)} | **Payback:** ~{run.payback_months} bln",
        f"- **Kesiapan:** {run.readiness_score}/100 | **MEDDPICC:** {med_score}/100",
        "",
        "## 1. Ringkasan Eksekutif",
        run.executive_summary,
    ]
    if run.kyc_profile:
        k = run.kyc_profile
        lines.extend(
            [
                "",
                "## 2. Profil Perusahaan & KYC",
                f"- **Entitas Hukum:** {k.legal_entity} ({k.ownership_status}{' · ' + k.stock_ticker if k.stock_ticker else ''})",
                f"- **Bisnis Inti:** {k.core_business or '-'}",
                f"- **Skala Operasional:** {k.operational_scale}",
                f"- **Lokasi & Jangkauan:** {k.headquarters} | {k.geographic_footprint}",
                f"- **Teknologi Saat Ini:** {', '.join(k.installed_tech_stack)}",
            ]
        )
        if audience == "internal":
            lines.extend(
                [
                    f"- **Estimasi Belanja IT:** {k.estimated_it_spend_tier}",
                    f"- **Profil Kredit KYC & TOP:** {k.kyc_credit_risk} — {k.recommended_payment_terms}",
                    f"- **Siklus Anggaran:** {k.capex_cycle}",
                ]
            )
    lines.extend(["", "## 3. Rancangan Solusi & Estimasi Komersial 3 Tahun"])
    for o in run.whitespace_opportunities:
        lines.append(
            f"- **{o.treatment} ({o.matched_sku}):** {o.solution_name} — {o.unit_count:g} {o.unit_label} ({o.billing_model}) = **{_fmt_money(o.deal_value_idr, run.currency)}**"
        )
    return "\n".join(lines)


def export_account_brief_pdf(
    account: AccountRecord,
    run: AgentRunState,
    audience: AudienceMode = "internal",
) -> bytes:
    """Render a Dense, Zero-Blank-Page Consulting Strategic Account Plan PDF with 2 Vector Charts."""
    buf = io.BytesIO()
    page_w, page_h = A4
    margin = 15 * mm
    usable_w = page_w - 2 * margin
    seller = run.seller_company_name or "Tim Enterprise Solution"

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=20 * mm,
        bottomMargin=16 * mm,
        title=f"Strategic Account Plan - {account.company_name}",
    )

    styles = getSampleStyleSheet()
    s_section = ParagraphStyle(
        "SectionHdr",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11.5,
        textColor=NAVY,
        spaceBefore=7,
        spaceAfter=4,
    )
    s_body = ParagraphStyle(
        "BodyClean",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.8,
        leading=12.8,
        textColor=TEXT_BODY,
    )
    s_small = ParagraphStyle(
        "SmallClean",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=10.6,
        textColor=TEXT_BODY,
    )
    s_small_bold = ParagraphStyle("SmallBold", parent=s_small, fontName="Helvetica-Bold", textColor=TEXT_DARK)
    s_white_h1 = ParagraphStyle(
        "WhiteH1", parent=styles["Title"], fontName="Helvetica-Bold", fontSize=19, leading=23, textColor=colors.white, alignment=0
    )
    s_white_sub = ParagraphStyle("WhiteSub", parent=styles["BodyText"], fontName="Helvetica", fontSize=9.5, leading=13, textColor=colors.HexColor("#CBD5E1"))
    s_emerald_tag = ParagraphStyle("EmTag", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=8, textColor=EMERALD)

    med_score = run.meddpicc.overall_score if run.meddpicc else run.readiness_score
    date_str = datetime.now().strftime("%d %B %Y")

    def _draw_chrome(canvas, doc_obj):
        canvas.saveState()
        if doc_obj.page > 1:
            canvas.setFillColor(EMERALD)
            canvas.rect(0, page_h - 3 * mm, page_w, 3 * mm, stroke=0, fill=1)
            canvas.setFont("Helvetica-Bold", 7.8)
            canvas.setFillColor(NAVY)
            canvas.drawString(margin, page_h - 11 * mm, f"RENCANA STRATEGIS AKUN  |  {account.company_name.upper()}")
            canvas.setFont("Helvetica", 7.8)
            canvas.setFillColor(TEXT_MUTED)
            canvas.drawRightString(page_w - margin, page_h - 11 * mm, f"{seller}  ·  v{run.version}")
            canvas.setStrokeColor(BORDER)
            canvas.setLineWidth(0.4)
            canvas.line(margin, page_h - 13 * mm, page_w - margin, page_h - 13 * mm)

        canvas.setStrokeColor(BORDER)
        canvas.setLineWidth(0.4)
        canvas.line(margin, 12 * mm, page_w - margin, 12 * mm)
        canvas.setFont("Helvetica", 7.3)
        canvas.setFillColor(TEXT_MUTED)
        ed = "Edisi Internal Deal Desk" if audience == "internal" else "Ringkasan Eksekutif Klien"
        canvas.drawString(margin, 8 * mm, f"{ed} — {seller} · {date_str}")
        canvas.setFont("Helvetica-Bold", 7.8)
        canvas.setFillColor(NAVY)
        canvas.drawRightString(page_w - margin, 8 * mm, f"Hal. {doc_obj.page}")
        canvas.restoreState()

    story = []

    # =========================================================================
    # COVER BANNER + 4 KPI CARDS + EXECUTIVE SUMMARY
    # =========================================================================
    cover_table = Table(
        [
            [Paragraph(f"{escape(seller.upper())}  ·  RENCANA STRATEGIS AKUN v{run.version}", s_emerald_tag)],
            [Paragraph(escape(account.company_name), s_white_h1)],
            [Paragraph(f"<b>Sektor:</b> {escape(account.industry)}   |   <b>Fokus Solusi:</b> {escape(account.objective)}", s_white_sub)],
            [Paragraph(f"<b>Mesin Analisis:</b> {escape(run.llm_provider_used)}   |   <b>Tanggal:</b> {date_str}", s_white_sub)],
        ],
        colWidths=[usable_w],
    )
    cover_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("LINEABOVE", (0, 0), (-1, 0), 3.5, EMERALD),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, 0), 12),
                ("BOTTOMPADDING", (0, -1), (-1, -1), 12),
                ("TOPPADDING", (0, 1), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -2), 2),
            ]
        )
    )
    story.append(cover_table)
    story.append(Spacer(1, 5 * mm))

    def _kpi_cell(label: str, val: str, sub: str, accent_hex: str) -> Table:
        t = Table(
            [
                [Paragraph(f"<font size='7' color='#64748B'><b>{escape(label)}</b></font>", s_small)],
                [Paragraph(f"<font size='12' color='{accent_hex}'><b>{escape(val)}</b></font>", s_small)],
                [Paragraph(f"<font size='6.8' color='#64748B'>{escape(sub)}</font>", s_small)],
            ],
            colWidths=[(usable_w - 9 * mm) / 4],
        )
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), BG_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.2, colors.HexColor(accent_hex)),
                    ("LEFTPADDING", (0, 0), (-1, -1), 7),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        return t

    kpi_row = Table(
        [
            [
                _kpi_cell("Estimasi Nilai 3 Thn", _fmt_money(run.total_opportunity_idr, run.currency), f"{len(run.whitespace_opportunities)} Pilar Solusi", "#047857"),
                _kpi_cell("Risiko Penundaan", _fmt_money(run.cost_of_inaction_idr, run.currency), "Potensi Biaya 3 Tahun", "#E11D48"),
                _kpi_cell("Perkiraan Payback", f"~{run.payback_months} Bulan", "Skema OpEx Bertahap", "#2563EB"),
                _kpi_cell("Skor Kesiapan", f"{run.readiness_score} / {med_score}", f"{len(run.evidence_map)} Sumber Bukti", "#0F172A"),
            ]
        ],
        colWidths=[(usable_w - 9 * mm) / 4] * 4,
    )
    kpi_row.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]))
    story.append(kpi_row)
    story.append(Spacer(1, 4.5 * mm))

    # Section 1: Ringkasan Eksekutif
    story.append(Paragraph("1. Ringkasan Eksekutif", s_section))
    thesis_box = Table([[Paragraph(escape(run.executive_summary), s_body)]], colWidths=[usable_w])
    thesis_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), EMERALD_SOFT),
                ("LINEBEFORE", (0, 0), (0, -1), 3, EMERALD),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(thesis_box)
    story.append(Spacer(1, 4 * mm))

    # Section 2: Profil Perusahaan & KYC Mendalam
    if run.kyc_profile:
        k = run.kyc_profile
        kyc_block = [
            Paragraph(
                "2. Profil Perusahaan & KYC (Deal Desk)" if audience == "internal" else "2. Profil Bisnis & Skala Operasional Klien",
                s_section,
            )
        ]
        kyc_rows = [
            [
                Paragraph("<b>Entitas Hukum</b>", s_small_bold),
                Paragraph(f"{escape(k.legal_entity)}<br/><font size='7' color='#64748B'>{escape(k.ownership_status)} {escape(k.stock_ticker)}</font>", s_small),
                Paragraph("<b>Kantor Pusat</b>", s_small_bold),
                Paragraph(escape(k.headquarters), s_small),
            ],
            [
                Paragraph("<b>Bisnis Inti</b>", s_small_bold),
                Paragraph(escape(k.core_business or (run.company_profile.business_model if run.company_profile else "-")), s_small),
                Paragraph("<b>Skala & Lokasi</b>", s_small_bold),
                Paragraph(f"{escape(k.operational_scale)}<br/><font size='7' color='#64748B'>{escape(k.geographic_footprint)}</font>", s_small),
            ],
            [
                Paragraph("<b>Teknologi Saat Ini</b>", s_small_bold),
                Paragraph(escape(", ".join(k.installed_tech_stack)), s_small),
                Paragraph("<b>Standar & Regulasi</b>", s_small_bold),
                Paragraph(escape("; ".join(k.regulatory_mandates[:3])), s_small),
            ],
        ]
        if audience == "internal":
            kyc_rows.append(
                [
                    Paragraph("<b>Profil Kredit & TOP</b>", s_small_bold),
                    Paragraph(f"<b>{escape(k.kyc_credit_risk)}</b><br/><font size='7' color='#047857'>{escape(k.recommended_payment_terms)}</font>", s_small),
                    Paragraph("<b>Belanja IT & Siklus</b>", s_small_bold),
                    Paragraph(f"{escape(k.estimated_it_spend_tier)}<br/><font size='7' color='#64748B'>{escape(k.capex_cycle)}</font>", s_small),
                ]
            )
        c_lbl = 26 * mm
        c_val = (usable_w - 2 * c_lbl) / 2.0
        kyc_tbl = Table(kyc_rows, colWidths=[c_lbl, c_val, c_lbl, c_val])
        kyc_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), BG_LIGHT),
                    ("BACKGROUND", (2, 0), (2, -1), BG_LIGHT),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        kyc_block.append(kyc_tbl)
        story.append(KeepTogether(kyc_block))
        story.append(Spacer(1, 4.5 * mm))

    # Section 3: GRAFIK FINANSIAL & RANCANGAN SOLUSI 3 TAHUN (No blank page!)
    story.append(
        KeepTogether(
            [
                Paragraph("3. Analisis Finansial & Rancangan Solusi 3 Tahun", s_section),
                _financial_charts_row(run, usable_w),
                Spacer(1, 3.5 * mm),
            ]
        )
    )

    comm_rows = [
        [
            Paragraph("<font color='white'><b>Kategori</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Solusi yang Diusulkan</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Satuan &amp; Skema</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Nilai 3 Tahun</b></font>", s_small_bold),
        ]
    ]
    for o in run.whitespace_opportunities:
        comm_rows.append(
            [
                Paragraph(f"<b>{escape(o.treatment)}</b><br/><font size='6.8' color='#64748B'>{escape(o.matched_sku)}</font>", s_small),
                Paragraph(f"<b>{escape(o.solution_name)}</b><br/><font size='7.2' color='#475569'>{escape(o.rationale)}</font>", s_small),
                Paragraph(f"{o.unit_count:g} {escape(o.unit_label)}<br/><font size='7' color='#047857'>{escape(o.billing_model)}</font>", s_small),
                Paragraph(f"<b>{escape(_fmt_money(o.deal_value_idr, run.currency))}</b>", s_small_bold),
            ]
        )
    comm_rows.append(
        [
            Paragraph("<b>TOTAL</b>", s_small_bold),
            Paragraph(f"<b>Estimasi Total 3 Tahun (vs Risiko Penundaan {escape(_fmt_money(run.cost_of_inaction_idr, run.currency))})</b>", s_small_bold),
            Paragraph(f"<b>Payback ~{run.payback_months} bln</b>", s_small_bold),
            Paragraph(f"<font color='#047857'><b>{escape(_fmt_money(run.total_opportunity_idr, run.currency))}</b></font>", s_small_bold),
        ]
    )
    comm_tbl = Table(comm_rows, colWidths=[26 * mm, usable_w - 84 * mm, 31 * mm, 27 * mm])
    comm_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, BG_LIGHT]),
                ("BACKGROUND", (0, -1), (-1, -1), EMERALD_SOFT),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (3, 1), (3, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(comm_tbl)
    story.append(Spacer(1, 4.5 * mm))

    # Section 4: SWOT Ringkas + Kualifikasi
    if run.swot:
        half_w = usable_w / 2.0
        swot_tbl = Table(
            [
                [
                    Paragraph("<b>Kekuatan Kita</b><br/>" + "<br/>".join(f"• {escape(x)}" for x in run.swot.strengths[:3]), s_small),
                    Paragraph("<b>Tantangan yang Perlu Diatasi</b><br/>" + "<br/>".join(f"• {escape(x)}" for x in run.swot.weaknesses[:3]), s_small),
                ],
                [
                    Paragraph("<b>Peluang Bisnis</b><br/>" + "<br/>".join(f"• {escape(x)}" for x in run.swot.opportunities[:3]), s_small),
                    Paragraph("<b>Risiko Kompetisi</b><br/>" + "<br/>".join(f"• {escape(x)}" for x in run.swot.threats[:3]), s_small),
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
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 6.5),
                ]
            )
        )
        story.append(KeepTogether([Paragraph("4. Analisis SWOT Strategis", s_section), swot_tbl, Spacer(1, 4 * mm)]))

    if run.meddpicc and audience == "internal":
        med_rows = [[Paragraph("<font color='white'><b>Dimensi</b></font>", s_small_bold), Paragraph("<font color='white'><b>Skor</b></font>", s_small_bold), Paragraph("<font color='white'><b>Langkah Selanjutnya</b></font>", s_small_bold)]]
        for d in run.meddpicc.dimensions:
            med_rows.append([Paragraph(f"<b>{escape(d.label)}</b>", s_small), _score_bar(d.score), Paragraph(escape(d.next_action), s_small)])
        med_tbl = Table(med_rows, colWidths=[30 * mm, 54 * mm, usable_w - 84 * mm])
        med_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("PADDING", (0, 0), (-1, -1), 4.5),
                ]
            )
        )
        story.append(KeepTogether([Paragraph(f"5. Kualifikasi Peluang — MEDDPICC ({run.meddpicc.overall_score}/100)", s_section), med_tbl, Spacer(1, 4 * mm)]))

    # Section 6: Pengambil Keputusan & Rencana 90 Hari
    bc_rows = [
        [
            Paragraph("<font color='white'><b>Peran</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Kendala Utama</b></font>", s_small_bold),
            Paragraph("<font color='white'><b>Pesan Utama &amp; Pertanyaan Diskusi</b></font>", s_small_bold),
        ]
    ]
    for p in run.buying_committee:
        q_first = p.discovery_questions[0] if p.discovery_questions else ""
        bc_rows.append(
            [
                Paragraph(f"<b>{escape(p.role)}</b><br/><font size='6.8' color='#2563EB'>{escape(p.influence)}</font>", s_small),
                Paragraph("<br/>".join(f"• {escape(pt)}" for pt in p.pain_points[:2]), s_small),
                Paragraph(f"{escape(p.value_hook)}<br/><font size='7' color='#475569'><i>Tanya: &ldquo;{escape(q_first)}&rdquo;</i></font>", s_small),
            ]
        )
    bc_tbl = Table(bc_rows, colWidths=[30 * mm, 56 * mm, usable_w - 86 * mm])
    bc_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(KeepTogether([Paragraph("6. Peta Pengambil Keputusan & Pendekatan", s_section), bc_tbl, Spacer(1, 4 * mm)]))

    if run.battlecard and audience == "internal":
        half_w = usable_w / 2.0
        b_tbl = Table(
            [
                [
                    Paragraph(f"<font color='white'><b>Kelemahan {escape(run.battlecard.incumbent_name[:35])}</b></font>", s_small_bold),
                    Paragraph(f"<font color='white'><b>Keunggulan {escape(seller[:35])}</b></font>", s_small_bold),
                ],
                [
                    Paragraph("<br/>".join(f"• {escape(v)}" for v in run.battlecard.incumbent_vulnerabilities[:3]), s_small),
                    Paragraph("<br/>".join(f"✓ {escape(pl)}" for pl in run.battlecard.displacement_plays[:3]), s_small),
                ],
            ],
            colWidths=[half_w, half_w],
        )
        b_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, 0), ROSE),
                    ("BACKGROUND", (1, 0), (1, 0), EMERALD_DARK),
                    ("BACKGROUND", (0, 1), (0, 1), ROSE_SOFT),
                    ("BACKGROUND", (1, 1), (1, 1), EMERALD_SOFT),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(KeepTogether([Paragraph("7. Posisi Kompetitif (Internal Deal Desk)", s_section), b_tbl, Spacer(1, 4 * mm)]))

    if run.mutual_action_plan:
        map_rows = [
            [
                Paragraph("<font color='white'><b>Fase</b></font>", s_small_bold),
                Paragraph("<font color='white'><b>Langkah &amp; PIC</b></font>", s_small_bold),
                Paragraph("<font color='white'><b>Hasil Konkret</b></font>", s_small_bold),
                Paragraph("<font color='white'><b>Target Keberhasilan</b></font>", s_small_bold),
            ]
        ]
        for m in run.mutual_action_plan:
            map_rows.append(
                [
                    Paragraph(f"<b>{escape(m.phase)}</b>", s_small_bold),
                    Paragraph(f"<b>{escape(m.milestone)}</b><br/><font size='6.8' color='#64748B'>{escape(m.owner)}</font>", s_small),
                    Paragraph(escape(m.deliverable), s_small),
                    Paragraph(f"<font color='#047857'>{escape(m.success_kpi)}</font>", s_small),
                ]
            )
        map_tbl = Table(map_rows, colWidths=[22 * mm, 42 * mm, usable_w - 106 * mm, 42 * mm])
        map_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        story.append(KeepTogether([Paragraph("8. Rencana Implementasi 90 Hari", s_section), map_tbl, Spacer(1, 4 * mm)]))

    # Compact Evidence Footnote (Never forces a near-empty final page!)
    if run.evidence_map:
        ev_items = [Paragraph("9. Sumber & Referensi Bukti", s_section)]
        for eid, meta in list(run.evidence_map.items())[:6]:
            ev_items.append(
                Paragraph(
                    f"<b>[{escape(eid)}] ({escape(meta.get('badge', 'Riset'))})</b> {escape(meta.get('title', ''))} — "
                    f"<font color='#64748B'>{escape(meta.get('excerpt', '')[:140])}</font>",
                    s_small,
                )
            )
        story.append(KeepTogether(ev_items))

    doc.build(story, onFirstPage=_draw_chrome, onLaterPages=_draw_chrome)
    return buf.getvalue()
