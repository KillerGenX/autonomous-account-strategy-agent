"""Consulting-Grade 8-Slide 16:9 Executive Pitch Deck Exporter (.pptx) — v3.2.

Zero capsule corners, zero PowerPoint drop shadows, zero truncated text, and 3 native visuals/charts:
  Slide 1: Dark Executive Cover with Seller Company Branding & 3 KPI Cards
  Slide 2: Deep Corporate Profile & KYC Fact Sheet (adapts Client vs Internal Deal Desk)
  Slide 3: 2x2 Synthesized Business Findings & Triggers
  Slide 4: Business Impact & Native 3-Year Payback Comparison Chart
  Slide 5: Visual Connected Layered Architecture Diagram
  Slide 6: 3-Year Commercial Investment Table + Native Clean-Label Column Chart
  Slide 7: Why Partner With [My Company] (Client Mode) / Competitor Battlecard (Internal Mode)
  Slide 8: 90-Day Phased Implementation Roadmap
"""

from __future__ import annotations

import io

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from app.models.schemas import AccountRecord, AgentRunState, AudienceMode, PitchSlide

# Institutional Consulting Palette (McKinsey/BCG Neutral + Restrained Emerald)
NAVY = RGBColor(0x0F, 0x17, 0x2A)
NAVY_SOFT = RGBColor(0x1E, 0x29, 0x3B)
EMERALD = RGBColor(0x10, 0xB9, 0x81)
EMERALD_DARK = RGBColor(0x04, 0x78, 0x57)
EMERALD_SOFT = RGBColor(0xEC, 0xFD, 0xF5)
BLUE = RGBColor(0x25, 0x63, 0xEB)
ROSE = RGBColor(0xE1, 0x1D, 0x48)
AMBER = RGBColor(0xD9, 0x77, 0x06)
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)
TEXT_BODY = RGBColor(0x33, 0x41, 0x55)
TEXT_MUTED = RGBColor(0x64, 0x74, 0x8B)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)


def _trim(text: str, limit: int) -> str:
    clean = " ".join(str(text or "").split())
    if len(clean) <= limit:
        return clean
    cut = clean[: limit - 1].rsplit(" ", 1)[0]
    return (cut if len(cut) > limit * 0.6 else clean[: limit - 1]) + "…"


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_box(
    slide,
    left,
    top,
    width,
    height,
    fill_color: RGBColor,
    line_color: RGBColor | None = None,
    rounded: bool = False,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, left, top, width, height)
    shp.shadow.inherit = False
    if rounded and len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.04  # Crisp subtle architectural corner (NEVER giant capsule!)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if line_color is not None:
        shp.line.color.rgb = line_color
        shp.line.width = Pt(0.75)
    else:
        shp.line.fill.background()
    return shp


def _add_header_and_footer(
    slide,
    account: AccountRecord,
    run: AgentRunState,
    sdata: PitchSlide,
    total_slides: int,
    audience: AudienceMode = "client",
    title_override: str | None = None,
    subtitle_override: str | None = None,
) -> None:
    _add_box(slide, Inches(0), Inches(0), Inches(13.333), Inches(0.07), EMERALD)

    tb = slide.shapes.add_textbox(Inches(0.6), Inches(0.24), Inches(9.5), Inches(1.05))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    mode_tag = "Presentasi Klien" if audience == "client" else "Internal Deal Desk"
    p0.text = f"0{sdata.slide_number}  ·  {mode_tag}"
    p0.font.size = Pt(9.5)
    p0.font.bold = True
    p0.font.color.rgb = EMERALD_DARK

    p1 = tf.add_paragraph()
    p1.text = _trim(title_override or sdata.title, 78)
    p1.font.size = Pt(20)
    p1.font.bold = True
    p1.font.color.rgb = TEXT_DARK
    p1.space_before = Pt(2)

    p2 = tf.add_paragraph()
    p2.text = _trim(subtitle_override or sdata.subtitle, 118)
    p2.font.size = Pt(10.5)
    p2.font.color.rgb = TEXT_MUTED
    p2.space_before = Pt(2)

    if sdata.key_metric_value:
        pill = _add_box(slide, Inches(10.35), Inches(0.32), Inches(2.38), Inches(0.84), WHITE, BORDER, rounded=True)
        ptf = pill.text_frame
        ptf.word_wrap = True
        pp1 = ptf.paragraphs[0]
        pp1.alignment = PP_ALIGN.CENTER
        pp1.text = sdata.key_metric_label
        pp1.font.size = Pt(8.5)
        pp1.font.bold = True
        pp1.font.color.rgb = TEXT_MUTED
        pp2 = ptf.add_paragraph()
        pp2.alignment = PP_ALIGN.CENTER
        pp2.text = sdata.key_metric_value
        pp2.font.size = Pt(14)
        pp2.font.bold = True
        pp2.font.color.rgb = EMERALD_DARK

    _add_box(slide, Inches(0.6), Inches(1.34), Inches(12.13), Inches(0.015), BORDER)

    seller = run.seller_company_name or "Tim Enterprise Solution"
    conf = f"Disiapkan oleh {seller} untuk {account.company_name}" if audience == "client" else f"Internal Deal Desk — {seller}"
    ftr = slide.shapes.add_textbox(Inches(0.6), Inches(7.02), Inches(12.13), Inches(0.3))
    fp = ftr.text_frame.paragraphs[0]
    fp.text = f"{conf}  ·  Slide {sdata.slide_number} / {total_slides}"
    fp.font.size = Pt(8.5)
    fp.font.color.rgb = TEXT_MUTED


def _render_cover(slide, account: AccountRecord, run: AgentRunState, sdata: PitchSlide) -> None:
    _set_bg(slide, NAVY)
    _add_box(slide, Inches(0), Inches(0), Inches(13.333), Inches(0.1), EMERALD)
    _add_box(slide, Inches(8.85), Inches(0.1), Inches(4.483), Inches(7.4), NAVY_SOFT)

    seller_name = str(sdata.visual_data.get("seller_name") or run.seller_company_name or "Tim Enterprise Solution")
    seller_team = str(sdata.visual_data.get("seller_team") or "Enterprise Solution Architecture")

    tb = slide.shapes.add_textbox(Inches(0.8), Inches(1.05), Inches(7.55), Inches(4.5))
    tf = tb.text_frame
    tf.word_wrap = True
    p_tag = tf.paragraphs[0]
    p_tag.text = f"{seller_name.upper()}  ·  PROPOSAL STRATEGI v{run.version}"
    p_tag.font.size = Pt(10.5)
    p_tag.font.bold = True
    p_tag.font.color.rgb = EMERALD

    p_title = tf.add_paragraph()
    p_title.text = _trim(sdata.title, 65)
    p_title.space_before = Pt(14)
    p_title.font.size = Pt(32)
    p_title.font.bold = True
    p_title.font.color.rgb = WHITE

    p_sub = tf.add_paragraph()
    p_sub.text = _trim(sdata.subtitle, 110)
    p_sub.space_before = Pt(10)
    p_sub.font.size = Pt(14.5)
    p_sub.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    for idx, b in enumerate(sdata.bullets[:3]):
        pb = tf.add_paragraph()
        pb.text = f"▸  {_trim(b, 145)}"
        pb.space_before = Pt(14 if idx == 0 else 8)
        pb.font.size = Pt(11.5)
        pb.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    kpis = sdata.visual_data.get("cover_kpis") or [
        {"label": sdata.key_metric_label, "value": sdata.key_metric_value},
    ]
    for i, kpi in enumerate(kpis[:3]):
        top = Inches(1.5 + i * 1.65)
        card = _add_box(
            slide,
            Inches(9.3),
            top,
            Inches(3.55),
            Inches(1.32),
            NAVY,
            EMERALD if i == 0 else RGBColor(0x33, 0x41, 0x55),
            rounded=True,
        )
        ctf = card.text_frame
        ctf.word_wrap = True
        ctf.margin_left = Inches(0.22)
        ctf.margin_top = Inches(0.18)
        kp1 = ctf.paragraphs[0]
        kp1.text = str(kpi.get("label", ""))
        kp1.font.size = Pt(9.5)
        kp1.font.bold = True
        kp1.font.color.rgb = EMERALD if i == 0 else RGBColor(0x94, 0xA3, 0xB8)
        kp2 = ctf.add_paragraph()
        kp2.text = str(kpi.get("value", ""))
        kp2.space_before = Pt(5)
        kp2.font.size = Pt(21)
        kp2.font.bold = True
        kp2.font.color.rgb = WHITE

    ftr = slide.shapes.add_textbox(Inches(0.8), Inches(6.72), Inches(7.6), Inches(0.35))
    fp = ftr.text_frame.paragraphs[0]
    fp.text = f"Disiapkan khusus untuk Pimpinan {account.company_name}  ·  {seller_name} ({seller_team})"
    fp.font.size = Pt(9.5)
    fp.font.color.rgb = TEXT_MUTED


def _render_kyc_slide(slide, run: AgentRunState, sdata: PitchSlide, audience: AudienceMode) -> None:
    kyc = sdata.visual_data.get("kyc") or (run.kyc_profile.model_dump() if run.kyc_profile else {})
    view = sdata.visual_data.get("internal_view" if audience == "internal" else "client_view") or {}

    col_specs = [
        (
            "Identitas & Bisnis Inti",
            [
                ("Entitas Hukum", kyc.get("legal_entity", "-")),
                ("Kepemilikan", f"{kyc.get('ownership_status', '-')} ({kyc.get('stock_ticker', 'Private')})"),
                ("Bisnis Inti", kyc.get("core_business") or (run.company_profile.business_model if run.company_profile else "-")),
                ("Kantor Pusat", kyc.get("headquarters", "-")),
            ],
        ),
        (
            "Skala Operasi & Teknologi Saat Ini",
            [
                ("Skala Operasional", kyc.get("operational_scale", "-")),
                ("Jangkauan Wilayah", kyc.get("geographic_footprint", "-")),
                ("Teknologi Eksisting", ", ".join(kyc.get("installed_tech_stack", [])[:4]) or "Infrastruktur Enterprise"),
                ("Tantangan Utama", "; ".join(kyc.get("operational_challenges", [])[:2]) or "Konsolidasi SLA & keandalan jaringan"),
            ],
        ),
        (
            "Profil Kredit & Deal Desk (Internal)" if audience == "internal" else "Keselarasan & Prioritas Kemitraan",
            [
                ("Profil Kredit KYC", kyc.get("kyc_credit_risk", "Low Risk")),
                ("Estimasi Belanja IT", kyc.get("estimated_it_spend_tier", "-")),
                ("Rekomendasi TOP", kyc.get("recommended_payment_terms", "Net 30–45 Hari")),
                ("Siklus Anggaran", kyc.get("capex_cycle", "Q3–Q4 RKAP")),
            ]
            if audience == "internal"
            else [
                ("Siklus Perencanaan", kyc.get("capex_cycle", "Tahunan")),
                ("Standar & Regulasi", "; ".join(kyc.get("regulatory_mandates", [])[:2]) or "Standar Industri & UU PDP"),
                ("Skema Pembayaran", "Fleksibel Rupiah Bulanan (OpEx)"),
                ("Tata Kelola Layanan", "Satu Kontrak SLA & Dukungan Lokal 24x7"),
            ],
        ),
    ]

    col_w = 3.88
    gap = 0.24
    for i, (heading, rows) in enumerate(col_specs):
        left = Inches(0.6 + i * (col_w + gap))
        _add_box(slide, left, Inches(1.56), Inches(col_w), Inches(4.58), WHITE, BORDER, rounded=True)
        hdr = _add_box(slide, left, Inches(1.56), Inches(col_w), Inches(0.48), NAVY if i < 2 else EMERALD_DARK)
        hp = hdr.text_frame.paragraphs[0]
        hp.text = f"  {heading}"
        hp.font.size = Pt(10.5)
        hp.font.bold = True
        hp.font.color.rgb = WHITE

        tb = slide.shapes.add_textbox(left + Inches(0.18), Inches(2.14), Inches(col_w - 0.36), Inches(3.85))
        tf = tb.text_frame
        tf.word_wrap = True
        for r_idx, (lbl, val) in enumerate(rows):
            pl = tf.paragraphs[0] if r_idx == 0 else tf.add_paragraph()
            pl.text = str(lbl)
            pl.space_before = Pt(0 if r_idx == 0 else 7)
            pl.font.size = Pt(8.5)
            pl.font.bold = True
            pl.font.color.rgb = TEXT_MUTED

            pv = tf.add_paragraph()
            pv.text = _trim(str(val), 110)
            pv.space_before = Pt(1)
            pv.font.size = Pt(10)
            pv.font.color.rgb = TEXT_DARK

    bar = _add_box(slide, Inches(0.6), Inches(6.3), Inches(12.13), Inches(0.52), NAVY, rounded=True)
    btf = bar.text_frame
    btf.margin_left = Inches(0.22)
    bp = btf.paragraphs[0]
    bp.text = _trim(f"{view.get('footer_label', 'KESELARASAN')}:  {view.get('footer_note', '')}", 138)
    bp.font.size = Pt(10)
    bp.font.bold = True
    bp.font.color.rgb = EMERALD if audience == "internal" else WHITE


def _render_signals_grid(slide, sdata: PitchSlide) -> None:
    cards = sdata.visual_data.get("signal_cards") or []
    if not cards:
        cards = [{"id": f"E{i+1}", "badge": "Riset", "category": "TEMUAN", "title": _trim(b, 60), "excerpt": b} for i, b in enumerate(sdata.bullets[:4])]

    cat_colors = [EMERALD_DARK, BLUE, AMBER, NAVY]
    positions = [
        (Inches(0.6), Inches(1.58)),
        (Inches(6.78), Inches(1.58)),
        (Inches(0.6), Inches(3.92)),
        (Inches(6.78), Inches(3.92)),
    ]
    for i, c in enumerate(cards[:4]):
        left, top = positions[i]
        accent = cat_colors[i % len(cat_colors)]
        _add_box(slide, left, top, Inches(5.95), Inches(2.14), WHITE, BORDER, rounded=True)
        _add_box(slide, left, top, Inches(0.08), Inches(2.14), accent)

        tb = slide.shapes.add_textbox(left + Inches(0.24), top + Inches(0.14), Inches(5.5), Inches(1.88))
        tf = tb.text_frame
        tf.word_wrap = True
        p0 = tf.paragraphs[0]
        p0.text = f"[{c.get('id', f'E{i+1}')}]  {c.get('badge', 'Riset')}"
        p0.font.size = Pt(9)
        p0.font.bold = True
        p0.font.color.rgb = accent

        p1 = tf.add_paragraph()
        p1.text = _trim(str(c.get("title", "")), 84)
        p1.space_before = Pt(4)
        p1.font.size = Pt(12.5)
        p1.font.bold = True
        p1.font.color.rgb = TEXT_DARK

        p2 = tf.add_paragraph()
        p2.text = _trim(str(c.get("excerpt", "")), 185)
        p2.space_before = Pt(5)
        p2.font.size = Pt(10)
        p2.font.color.rgb = TEXT_BODY

    bar = _add_box(slide, Inches(0.6), Inches(6.28), Inches(12.13), Inches(0.52), NAVY, rounded=True)
    btf = bar.text_frame
    btf.margin_left = Inches(0.22)
    bp = btf.paragraphs[0]
    bp.text = "KESIMPULAN:  Modernisasi infrastruktur secara bertahap langsung menjawab kebutuhan efisiensi dan keandalan operasional di atas."
    bp.font.size = Pt(10.5)
    bp.font.bold = True
    bp.font.color.rgb = WHITE


def _render_before_after_with_chart(slide, run: AgentRunState, sdata: PitchSlide) -> None:
    """Slide 4: Left = Crisp Comparison (Today vs Target), Right = Native 3-Year Payback Comparison Chart!"""
    before = sdata.visual_data.get("before_items") or sdata.bullets[:3]
    after = sdata.visual_data.get("after_items") or sdata.bullets[1:4]
    series = sdata.visual_data.get("payback_series") or []
    unit_lbl = str(sdata.visual_data.get("unit_label") or ("Miliar IDR" if run.currency == "IDR" else "Juta USD"))

    # Left Top: Kondisi Saat Ini (Risiko)
    _add_box(slide, Inches(0.6), Inches(1.56), Inches(5.85), Inches(2.5), WHITE, BORDER, rounded=True)
    lh = _add_box(slide, Inches(0.6), Inches(1.56), Inches(5.85), Inches(0.44), ROSE)
    lh.text_frame.paragraphs[0].text = f"  KONDISI SAAT INI  ·  Risiko Penundaan ({sdata.key_metric_value})"
    lh.text_frame.paragraphs[0].font.size = Pt(10)
    lh.text_frame.paragraphs[0].font.bold = True
    lh.text_frame.paragraphs[0].font.color.rgb = WHITE

    ltb = slide.shapes.add_textbox(Inches(0.8), Inches(2.08), Inches(5.45), Inches(1.88))
    ltf = ltb.text_frame
    ltf.word_wrap = True
    for i, item in enumerate(before[:3]):
        p = ltf.paragraphs[0] if i == 0 else ltf.add_paragraph()
        p.text = f"•  {_trim(item, 125)}"
        p.space_after = Pt(6)
        p.font.size = Pt(10)
        p.font.color.rgb = TEXT_DARK

    # Left Bottom: Target Hasil Modernisasi
    _add_box(slide, Inches(0.6), Inches(4.24), Inches(5.85), Inches(2.54), WHITE, BORDER, rounded=True)
    rh = _add_box(slide, Inches(0.6), Inches(4.24), Inches(5.85), Inches(0.44), EMERALD_DARK)
    rh.text_frame.paragraphs[0].text = f"  TARGET HASIL  ·  Perkiraan Balik Modal ~{run.payback_months} Bulan"
    rh.text_frame.paragraphs[0].font.size = Pt(10)
    rh.text_frame.paragraphs[0].font.bold = True
    rh.text_frame.paragraphs[0].font.color.rgb = WHITE

    rtb = slide.shapes.add_textbox(Inches(0.8), Inches(4.76), Inches(5.45), Inches(1.92))
    rtf = rtb.text_frame
    rtf.word_wrap = True
    for i, item in enumerate(after[:3]):
        p = rtf.paragraphs[0] if i == 0 else rtf.add_paragraph()
        p.text = f"✓  {_trim(item, 125)}"
        p.space_after = Pt(6)
        p.font.size = Pt(10)
        p.font.color.rgb = TEXT_DARK

    # Right: Native 3-Year Payback / Value Chart
    _add_box(slide, Inches(6.7), Inches(1.56), Inches(6.03), Inches(5.22), WHITE, BORDER, rounded=True)
    if series:
        cd = CategoryChartData()
        cd.categories = [str(x["year"]) for x in series]
        cd.add_series(f"Akumulasi Risiko ({unit_lbl})", [float(x["risk_cost"]) for x in series])
        cd.add_series(f"Manfaat & Efisiensi ({unit_lbl})", [float(x["benefit"]) for x in series])
        chart = slide.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            Inches(6.9),
            Inches(1.78),
            Inches(5.63),
            Inches(4.78),
            cd,
        ).chart
        chart.has_legend = True
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.font.size = Pt(9.5)
        chart.chart_title.text_frame.text = f"Proyeksi 3 Tahun: Risiko vs Manfaat ({unit_lbl})"
        chart.chart_title.text_frame.paragraphs[0].font.size = Pt(12)
        chart.chart_title.text_frame.paragraphs[0].font.bold = True
        if len(chart.series) >= 2:
            chart.series[0].format.fill.solid()
            chart.series[0].format.fill.fore_color.rgb = ROSE
            chart.series[1].format.fill.solid()
            chart.series[1].format.fill.fore_color.rgb = EMERALD


def _render_architecture_diagram(slide, run: AgentRunState, sdata: PitchSlide) -> None:
    """Slide 5: Visual Connected Architecture Pillars + Governance Foundation Layer."""
    cols = sdata.visual_data.get("architecture_columns") or []
    seller = str(sdata.visual_data.get("seller_name") or run.seller_company_name or "Tim Enterprise Solution")
    n = max(1, min(4, len(cols)))
    gap = 0.28
    total_w = 12.13
    col_w = (total_w - gap * (n - 1)) / n
    hdr_colors = [EMERALD_DARK, BLUE, NAVY, AMBER]

    for i, col in enumerate(cols[:4]):
        left = Inches(0.6 + i * (col_w + gap))
        _add_box(slide, left, Inches(1.62), Inches(col_w), Inches(4.42), WHITE, BORDER, rounded=True)
        hdr = _add_box(slide, left, Inches(1.62), Inches(col_w), Inches(0.62), hdr_colors[i % len(hdr_colors)])
        htf = hdr.text_frame
        htf.word_wrap = True
        hp1 = htf.paragraphs[0]
        hp1.alignment = PP_ALIGN.CENTER
        hp1.text = str(col.get("short_label") or col.get("treatment", "")).upper()
        hp1.font.size = Pt(10.5)
        hp1.font.bold = True
        hp1.font.color.rgb = WHITE
        hp2 = htf.add_paragraph()
        hp2.alignment = PP_ALIGN.CENTER
        hp2.text = str(col.get("phase", ""))
        hp2.font.size = Pt(8.5)
        hp2.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

        tb = slide.shapes.add_textbox(left + Inches(0.16), Inches(2.38), Inches(col_w - 0.32), Inches(3.5))
        tf = tb.text_frame
        tf.word_wrap = True
        p1 = tf.paragraphs[0]
        p1.text = _trim(str(col.get("solution", "")), 72)
        p1.font.size = Pt(11.5)
        p1.font.bold = True
        p1.font.color.rgb = TEXT_DARK

        p2 = tf.add_paragraph()
        p2.text = str(col.get("value_str", ""))
        p2.space_before = Pt(8)
        p2.font.size = Pt(14)
        p2.font.bold = True
        p2.font.color.rgb = EMERALD_DARK

        p3 = tf.add_paragraph()
        p3.text = _trim(str(col.get("billing", "")), 38)
        p3.space_before = Pt(2)
        p3.font.size = Pt(8.5)
        p3.font.color.rgb = TEXT_MUTED

        p4 = tf.add_paragraph()
        p4.text = _trim(str(col.get("rationale", "")), 125)
        p4.space_before = Pt(8)
        p4.font.size = Pt(9.5)
        p4.font.color.rgb = TEXT_BODY

        # Connector chevron between architecture tiers
        if i < n - 1:
            arr_left = left + Inches(col_w + 0.04)
            arr = slide.shapes.add_textbox(arr_left, Inches(3.45), Inches(0.22), Inches(0.35))
            ap = arr.text_frame.paragraphs[0]
            ap.alignment = PP_ALIGN.CENTER
            ap.text = "→"
            ap.font.size = Pt(14)
            ap.font.bold = True
            ap.font.color.rgb = EMERALD_DARK

    gov = _add_box(slide, Inches(0.6), Inches(6.24), Inches(12.13), Inches(0.56), NAVY, rounded=True)
    gp = gov.text_frame.paragraphs[0]
    gp.alignment = PP_ALIGN.CENTER
    gp.text = f"TATA KELOLA TERPADU {seller.upper()}:  Satu Kontrak SLA 99.95%  ·  Dukungan Teknisi Lokal 24x7  ·  Pembayaran Rupiah"
    gp.font.size = Pt(10)
    gp.font.bold = True
    gp.font.color.rgb = EMERALD


def _render_commercial_dashboard(slide, run: AgentRunState, sdata: PitchSlide) -> None:
    """Slide 6: 3-KPI Strip + Clean Commercial Table + Native Column Chart (Zero Wrapped Axis Labels!)."""
    kpis = sdata.visual_data.get("kpi_strip") or [
        {"label": "Total 3 Tahun", "value": sdata.key_metric_value},
        {"label": "Pilar Solusi", "value": f"{len(run.whitespace_opportunities)} Pilar"},
        {"label": "Perkiraan Balik Modal", "value": f"~{run.payback_months} Bulan"},
    ]
    for i, k in enumerate(kpis[:3]):
        left = Inches(0.6 + i * 4.13)
        box = _add_box(
            slide,
            left,
            Inches(1.54),
            Inches(3.87),
            Inches(0.88),
            NAVY if i == 0 else WHITE,
            EMERALD if i == 0 else BORDER,
            rounded=True,
        )
        tf = box.text_frame
        tf.margin_left = Inches(0.2)
        p1 = tf.paragraphs[0]
        p1.text = str(k.get("label", ""))
        p1.font.size = Pt(8.5)
        p1.font.bold = True
        p1.font.color.rgb = EMERALD if i == 0 else TEXT_MUTED
        p2 = tf.add_paragraph()
        p2.text = str(k.get("value", ""))
        p2.font.size = Pt(17)
        p2.font.bold = True
        p2.font.color.rgb = WHITE if i == 0 else TEXT_DARK

    # Left: Crisp Structured Native Table (Instead of raw bullets!)
    opps = run.whitespace_opportunities[:5]
    rows_n = len(opps) + 1
    tbl_shape = slide.shapes.add_table(rows_n, 3, Inches(0.6), Inches(2.62), Inches(5.95), Inches(2.75))
    tbl = tbl_shape.table
    tbl.columns[0].width = Inches(1.55)
    tbl.columns[1].width = Inches(2.85)
    tbl.columns[2].width = Inches(1.55)
    headers = ["Kategori", "Skema & Satuan", "Nilai 3 Tahun"]
    for c_i, h in enumerate(headers):
        cell = tbl.cell(0, c_i)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        p = cell.text_frame.paragraphs[0]
        p.text = h
        p.font.size = Pt(9.5)
        p.font.bold = True
        p.font.color.rgb = WHITE
        if c_i == 2:
            p.alignment = PP_ALIGN.RIGHT

    short_map = {
        "Connectivity": "Konektivitas",
        "Hardware / CPE": "Perangkat",
        "ICT Service": "Layanan ICT",
        "Cloud & DC": "Cloud & DC",
        "License Software": "Lisensi",
    }
    for r_i, o in enumerate(opps, start=1):
        bg = WHITE if r_i % 2 == 1 else BG_LIGHT
        vals = [
            short_map.get(o.treatment, o.treatment),
            _trim(f"{o.unit_count:g} {o.unit_label} · {o.billing_model}", 44),
            f"Rp {o.deal_value_idr / 1_000_000_000:.2f} M" if run.currency == "IDR" else f"${o.deal_value_usd / 1000:.0f}K",
        ]
        for c_i, val in enumerate(vals):
            cell = tbl.cell(r_i, c_i)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            p = cell.text_frame.paragraphs[0]
            p.text = val
            p.font.size = Pt(9.5)
            p.font.bold = c_i in (0, 2)
            p.font.color.rgb = EMERALD_DARK if c_i == 2 else TEXT_DARK
            if c_i == 2:
                p.alignment = PP_ALIGN.RIGHT

    # Bottom Left: 3-Year Cashflow Schedule Strip
    cash = sdata.visual_data.get("yearly_cashflow") or []
    if cash:
        for i, y in enumerate(cash[:3]):
            c_left = Inches(0.6 + i * 2.02)
            cb = _add_box(slide, c_left, Inches(5.65), Inches(1.9), Inches(1.1), WHITE, BORDER, rounded=True)
            ctf = cb.text_frame
            ctf.word_wrap = True
            p1 = ctf.paragraphs[0]
            p1.alignment = PP_ALIGN.CENTER
            p1.text = str(y.get("year", ""))
            p1.font.size = Pt(8.5)
            p1.font.color.rgb = TEXT_MUTED
            p2 = ctf.add_paragraph()
            p2.alignment = PP_ALIGN.CENTER
            p2.text = str(y.get("value_str", ""))
            p2.space_before = Pt(4)
            p2.font.size = Pt(12.5)
            p2.font.bold = True
            p2.font.color.rgb = TEXT_DARK

    # Right: Native Styled Column Chart with Short Clean Labels (Zero Wrapped Letters!)
    _add_box(slide, Inches(6.78), Inches(2.62), Inches(5.95), Inches(4.13), WHITE, BORDER, rounded=True)
    bars = sdata.visual_data.get("chart_bars") or []
    if bars:
        chart_data = CategoryChartData()
        chart_data.categories = [short_map.get(str(b["label"]), str(b["label"]))[:14] for b in bars]
        unit = bars[0].get("unit", "Miliar IDR")
        chart_data.add_series(f"Nilai ({unit})", [float(b["value"]) for b in bars])
        chart = slide.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            Inches(6.95),
            Inches(2.8),
            Inches(5.6),
            Inches(3.8),
            chart_data,
        ).chart
        chart.has_legend = False
        chart.chart_title.text_frame.text = f"Komposisi Investasi 3 Tahun ({unit})"
        chart.chart_title.text_frame.paragraphs[0].font.size = Pt(11.5)
        chart.chart_title.text_frame.paragraphs[0].font.bold = True
        chart.category_axis.tick_labels.font.size = Pt(9.5)
        chart.value_axis.tick_labels.font.size = Pt(9)
        for s in chart.series:
            s.format.fill.solid()
            s.format.fill.fore_color.rgb = EMERALD


def _render_battlecard_slide(slide, sdata: PitchSlide, audience: AudienceMode = "client") -> None:
    """Slide 7: 100% Client-Safe Partner Value (Client Mode) vs Full Competitor Battlecard (Internal Mode)."""
    gaps = sdata.visual_data.get("incumbent_gaps") or []
    advs = (
        sdata.visual_data.get("internal_plays")
        if audience == "internal" and sdata.visual_data.get("internal_plays")
        else sdata.visual_data.get("our_advantages") or []
    )
    defenses = sdata.visual_data.get("defenses") or []
    view = sdata.visual_data.get("internal_view" if audience == "internal" else "client_view") or {}

    left_hdr = view.get("left_title") or (
        "Kelemahan Pendekatan Lama" if audience == "internal" else "Tantangan Pengelolaan Sistem Terpisah"
    )
    right_hdr = view.get("right_title") or (
        "Taktik Menang & Diferensiasi" if audience == "internal" else "Keunggulan Bermitra Bersama Kami"
    )
    prefix = view.get("strip_prefix") or ("Jawaban Keberatan" if audience == "internal" else "Jaminan Transisi")

    # Top Left
    _add_box(slide, Inches(0.6), Inches(1.56), Inches(5.92), Inches(2.92), WHITE, BORDER, rounded=True)
    lh = _add_box(slide, Inches(0.6), Inches(1.56), Inches(5.92), Inches(0.46), ROSE if audience == "internal" else NAVY)
    lh.text_frame.paragraphs[0].text = f"  {left_hdr}"
    lh.text_frame.paragraphs[0].font.size = Pt(10.5)
    lh.text_frame.paragraphs[0].font.bold = True
    lh.text_frame.paragraphs[0].font.color.rgb = WHITE

    ltb = slide.shapes.add_textbox(Inches(0.8), Inches(2.12), Inches(5.52), Inches(2.26))
    ltf = ltb.text_frame
    ltf.word_wrap = True
    for i, g in enumerate(gaps[:3]):
        p = ltf.paragraphs[0] if i == 0 else ltf.add_paragraph()
        p.text = f"•  {_trim(g, 130)}"
        p.space_after = Pt(8)
        p.font.size = Pt(10.5)
        p.font.color.rgb = TEXT_DARK

    # Top Right
    _add_box(slide, Inches(6.8), Inches(1.56), Inches(5.93), Inches(2.92), WHITE, BORDER, rounded=True)
    rh = _add_box(slide, Inches(6.8), Inches(1.56), Inches(5.93), Inches(0.46), EMERALD_DARK)
    rh.text_frame.paragraphs[0].text = f"  {right_hdr}"
    rh.text_frame.paragraphs[0].font.size = Pt(10.5)
    rh.text_frame.paragraphs[0].font.bold = True
    rh.text_frame.paragraphs[0].font.color.rgb = WHITE

    rtb = slide.shapes.add_textbox(Inches(7.0), Inches(2.12), Inches(5.52), Inches(2.26))
    rtf = rtb.text_frame
    rtf.word_wrap = True
    for i, a in enumerate(advs[:3]):
        p = rtf.paragraphs[0] if i == 0 else rtf.add_paragraph()
        p.text = f"✓  {_trim(a, 130)}"
        p.space_after = Pt(8)
        p.font.size = Pt(10.5)
        p.font.color.rgb = TEXT_DARK

    # Bottom 3-Column Guarantee / Objection Strip
    client_pillars = ["Kelancaran Teknis", "Kepastian Finansial", "Kepatuhan & Keamanan"]
    for i, d in enumerate(defenses[:3]):
        left = Inches(0.6 + i * 4.13)
        box = _add_box(slide, left, Inches(4.72), Inches(3.87), Inches(2.08), WHITE, BORDER, rounded=True)
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.18)
        tf.margin_right = Inches(0.18)
        tf.margin_top = Inches(0.14)
        p1 = tf.paragraphs[0]
        lbl = client_pillars[i % 3] if audience == "client" else str(d.get("persona", ""))
        p1.text = f"{prefix} · {lbl}"
        p1.font.size = Pt(9)
        p1.font.bold = True
        p1.font.color.rgb = EMERALD_DARK
        p2 = tf.add_paragraph()
        p2.text = _trim(str(d.get("defense", "")), 165)
        p2.space_before = Pt(6)
        p2.font.size = Pt(10)
        p2.font.color.rgb = TEXT_BODY


def _render_roadmap_timeline(slide, sdata: PitchSlide) -> None:
    phases = sdata.visual_data.get("roadmap_phases") or []
    colors_p = [EMERALD_DARK, BLUE, NAVY]

    for i, m in enumerate(phases[:3]):
        left = Inches(0.6 + i * 4.13)
        _add_box(slide, left, Inches(1.66), Inches(3.87), Inches(4.32), WHITE, BORDER, rounded=True)
        hdr = _add_box(slide, left, Inches(1.66), Inches(3.87), Inches(0.58), colors_p[i % 3])
        p1 = hdr.text_frame.paragraphs[0]
        p1.alignment = PP_ALIGN.CENTER
        p1.text = str(m.get("phase", f"Fase {i+1}")).upper()
        p1.font.size = Pt(12)
        p1.font.bold = True
        p1.font.color.rgb = WHITE

        tb = slide.shapes.add_textbox(left + Inches(0.2), Inches(2.4), Inches(3.47), Inches(3.4))
        tf = tb.text_frame
        tf.word_wrap = True
        pm = tf.paragraphs[0]
        pm.text = _trim(str(m.get("milestone", "")), 65)
        pm.font.size = Pt(12.5)
        pm.font.bold = True
        pm.font.color.rgb = TEXT_DARK

        po = tf.add_paragraph()
        po.text = f"PIC: {_trim(str(m.get('owner', '')), 50)}"
        po.space_before = Pt(6)
        po.font.size = Pt(9.5)
        po.font.bold = True
        po.font.color.rgb = EMERALD_DARK

        pd = tf.add_paragraph()
        pd.text = _trim(str(m.get("deliverable", "")), 145)
        pd.space_before = Pt(8)
        pd.font.size = Pt(10)
        pd.font.color.rgb = TEXT_BODY

        pk = tf.add_paragraph()
        pk.text = f"Target: {_trim(str(m.get('success_kpi', '')), 115)}"
        pk.space_before = Pt(8)
        pk.font.size = Pt(9.5)
        pk.font.bold = True
        pk.font.color.rgb = BLUE

    cta = _add_box(slide, Inches(0.6), Inches(6.22), Inches(12.13), Inches(0.58), NAVY, rounded=True)
    cp = cta.text_frame.paragraphs[0]
    cp.alignment = PP_ALIGN.CENTER
    cp.text = "LANGKAH BERIKUTNYA:  Jadwalkan Sesi Survei & Diskusi Teknis 25 Menit Minggu Depan untuk Memulai Uji Coba 30 Hari"
    cp.font.size = Pt(11)
    cp.font.bold = True
    cp.font.color.rgb = EMERALD


def export_pitch_deck_pptx(account: AccountRecord, run: AgentRunState, audience: AudienceMode = "client") -> bytes:
    """Render all 8 consulting slides with 3 native charts/diagrams into a 16:9 PowerPoint file."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]
    total = len(run.pitch_slides)

    for sdata in run.pitch_slides:
        slide = prs.slides.add_slide(blank)
        if sdata.layout == "cover":
            _render_cover(slide, account, run, sdata)
        else:
            _set_bg(slide, BG_LIGHT)
            view_meta = sdata.visual_data.get("internal_view" if audience == "internal" else "client_view") or {}
            _add_header_and_footer(
                slide,
                account,
                run,
                sdata,
                total,
                audience=audience,
                title_override=view_meta.get("title"),
                subtitle_override=view_meta.get("subtitle"),
            )
            if sdata.layout == "kyc":
                _render_kyc_slide(slide, run, sdata, audience=audience)
            elif sdata.layout == "signals":
                _render_signals_grid(slide, sdata)
            elif sdata.layout == "pain_coi":
                _render_before_after_with_chart(slide, run, sdata)
            elif sdata.layout == "architecture":
                _render_architecture_diagram(slide, run, sdata)
            elif sdata.layout == "commercial":
                _render_commercial_dashboard(slide, run, sdata)
            elif sdata.layout == "battlecard":
                _render_battlecard_slide(slide, sdata, audience=audience)
            elif sdata.layout == "roadmap":
                _render_roadmap_timeline(slide, sdata)

        if sdata.speaker_notes:
            slide.notes_slide.notes_text_frame.text = sdata.speaker_notes

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()
