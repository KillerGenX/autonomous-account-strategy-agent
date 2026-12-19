"""Consulting-Grade 7-Slide 16:9 Executive POV Pitching Deck Exporter (.pptx).

Zero generic bullet boxes — every slide uses a distinct consulting layout:
  Slide 1: Dark Navy Executive Cover with Emerald Accent Panel & 3 KPI Tiles
  Slide 2: 2x2 Verified Signal Intelligence Grid + Bottom Executive Implication Strip
  Slide 3: Split Before (Status Quo / Cost of Inaction) vs. After (Target Impact) Comparison
  Slide 4: Multi-Column Phased Solution Architecture Cards + Single-SLA Governance Bar
  Slide 5: 3-KPI Executive Strip + Commercial Sizing Table + Native Styled Column Chart
  Slide 6: Two-Column Competitor Battlecard + 3-Column C-Level Objection Defense Strip
  Slide 7: 3-Phase Horizontal 30-60-90 Day Timeline + Executive Call-to-Action Footer
"""

from __future__ import annotations

import io

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from app.models.schemas import AccountRecord, AgentRunState, PitchSlide

# Executive Palette
NAVY = RGBColor(0x0F, 0x17, 0x2A)
NAVY_CARD = RGBColor(0x1E, 0x29, 0x3B)
EMERALD = RGBColor(0x10, 0xB9, 0x81)
EMERALD_DARK = RGBColor(0x04, 0x78, 0x57)
EMERALD_SOFT = RGBColor(0xEC, 0xFD, 0xF5)
BLUE = RGBColor(0x25, 0x63, 0xEB)
BLUE_SOFT = RGBColor(0xEF, 0xF6, 0xFF)
ROSE = RGBColor(0xE1, 0x1D, 0x48)
ROSE_SOFT = RGBColor(0xFF, 0xF1, 0xF2)
AMBER = RGBColor(0xD9, 0x77, 0x06)
AMBER_SOFT = RGBColor(0xFF, 0xFB, 0xEB)
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)
TEXT_BODY = RGBColor(0x33, 0x41, 0x55)
TEXT_MUTED = RGBColor(0x64, 0x74, 0x8B)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_rect(slide, left, top, width, height, fill_color: RGBColor, line_color: RGBColor | None = None, rounded=True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, left, top, width, height)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill_color
    if line_color is not None:
        shp.line.color.rgb = line_color
        shp.line.width = Pt(1.0)
    else:
        shp.line.fill.background()
    return shp


def _add_header_and_footer(slide, account: AccountRecord, sdata: PitchSlide, total_slides: int) -> None:
    # Top Emerald bar
    _add_rect(slide, Inches(0), Inches(0), Inches(13.333), Inches(0.1), EMERALD, rounded=False)

    # Category pill & Title
    tb = slide.shapes.add_textbox(Inches(0.65), Inches(0.32), Inches(9.4), Inches(1.05))
    tf = tb.text_frame
    tf.word_wrap = True
    p0 = tf.paragraphs[0]
    p0.text = f"0{sdata.slide_number}  ·  {sdata.layout.replace('_', ' ').upper()}"
    p0.font.size = Pt(10)
    p0.font.bold = True
    p0.font.color.rgb = EMERALD_DARK

    p1 = tf.add_paragraph()
    p1.text = sdata.title
    p1.font.size = Pt(22)
    p1.font.bold = True
    p1.font.color.rgb = TEXT_DARK
    p1.space_before = Pt(2)

    p2 = tf.add_paragraph()
    p2.text = sdata.subtitle
    p2.font.size = Pt(11.5)
    p2.font.color.rgb = TEXT_MUTED
    p2.space_before = Pt(2)

    # Right Metric Pill
    if sdata.key_metric_value:
        pill = _add_rect(slide, Inches(10.35), Inches(0.38), Inches(2.35), Inches(0.88), EMERALD_SOFT, EMERALD)
        ptf = pill.text_frame
        ptf.word_wrap = True
        pp1 = ptf.paragraphs[0]
        pp1.alignment = PP_ALIGN.CENTER
        pp1.text = sdata.key_metric_label.upper()
        pp1.font.size = Pt(8.5)
        pp1.font.bold = True
        pp1.font.color.rgb = EMERALD_DARK
        pp2 = ptf.add_paragraph()
        pp2.alignment = PP_ALIGN.CENTER
        pp2.text = sdata.key_metric_value
        pp2.font.size = Pt(15)
        pp2.font.bold = True
        pp2.font.color.rgb = TEXT_DARK

    # Thin divider
    _add_rect(slide, Inches(0.65), Inches(1.42), Inches(12.05), Inches(0.02), BORDER, rounded=False)

    # Footer
    ev_refs = ", ".join(sdata.evidence_refs) if sdata.evidence_refs else "Verified Enterprise Account Strategy"
    ftr = slide.shapes.add_textbox(Inches(0.65), Inches(6.98), Inches(12.05), Inches(0.32))
    fp = ftr.text_frame.paragraphs[0]
    fp.text = f"{account.company_name}  ·  Confidential Executive Pitch  ·  Evidence: {ev_refs}  ·  Slide {sdata.slide_number}/{total_slides}"
    fp.font.size = Pt(9)
    fp.font.color.rgb = TEXT_MUTED


def _render_cover(slide, account: AccountRecord, run: AgentRunState, sdata: PitchSlide) -> None:
    _set_bg(slide, NAVY)
    _add_rect(slide, Inches(0), Inches(0), Inches(13.333), Inches(0.14), EMERALD, rounded=False)
    # Right dark panel
    _add_rect(slide, Inches(8.85), Inches(0.14), Inches(4.483), Inches(7.36), NAVY_CARD, rounded=False)

    # Left Content
    tb = slide.shapes.add_textbox(Inches(0.8), Inches(1.1), Inches(7.6), Inches(4.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p_tag = tf.paragraphs[0]
    p_tag.text = f"PROACTIVE EXECUTIVE POINT-OF-VIEW  ·  ACCOUNT PLAN v{run.version}"
    p_tag.font.size = Pt(11)
    p_tag.font.bold = True
    p_tag.font.color.rgb = EMERALD

    p_title = tf.add_paragraph()
    p_title.text = sdata.title
    p_title.space_before = Pt(14)
    p_title.font.size = Pt(34)
    p_title.font.bold = True
    p_title.font.color.rgb = WHITE

    p_sub = tf.add_paragraph()
    p_sub.text = sdata.subtitle
    p_sub.space_before = Pt(12)
    p_sub.font.size = Pt(16)
    p_sub.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    # Executive Summary Blurb
    for idx, b in enumerate(sdata.bullets[:3]):
        pb = tf.add_paragraph()
        pb.text = f"▸  {b}"
        pb.space_before = Pt(14 if idx == 0 else 8)
        pb.font.size = Pt(12.5)
        pb.font.color.rgb = RGBColor(0x94, 0xA3, 0xB8)

    # Right 3 Stacked KPI Tiles
    kpis = sdata.visual_data.get("cover_kpis") or [
        {"label": sdata.key_metric_label, "value": sdata.key_metric_value},
        {"label": "Agent Readiness", "value": f"{run.readiness_score}/100"},
        {"label": "Verified Evidence", "value": f"{len(run.evidence_map)} Signals"},
    ]
    for i, kpi in enumerate(kpis[:3]):
        top = Inches(1.45 + i * 1.72)
        card = _add_rect(slide, Inches(9.3), top, Inches(3.55), Inches(1.42), NAVY, EMERALD if i == 0 else RGBColor(0x33, 0x41, 0x55))
        ctf = card.text_frame
        ctf.word_wrap = True
        ctf.margin_left = Inches(0.22)
        ctf.margin_top = Inches(0.18)
        kp1 = ctf.paragraphs[0]
        kp1.text = str(kpi.get("label", "")).upper()
        kp1.font.size = Pt(9.5)
        kp1.font.bold = True
        kp1.font.color.rgb = EMERALD if i == 0 else RGBColor(0x94, 0xA3, 0xB8)
        kp2 = ctf.add_paragraph()
        kp2.text = str(kpi.get("value", ""))
        kp2.space_before = Pt(6)
        kp2.font.size = Pt(22)
        kp2.font.bold = True
        kp2.font.color.rgb = WHITE

    # Bottom confidential line
    ftr = slide.shapes.add_textbox(Inches(0.8), Inches(6.75), Inches(7.5), Inches(0.35))
    fp = ftr.text_frame.paragraphs[0]
    fp.text = f"Prepared exclusively for {account.company_name} Leadership  ·  Enterprise Solution Architecture Team"
    fp.font.size = Pt(10)
    fp.font.color.rgb = TEXT_MUTED


def _render_signals_grid(slide, sdata: PitchSlide) -> None:
    cards = sdata.visual_data.get("signal_cards") or []
    if not cards:
        cards = [{"id": f"E{i+1}", "badge": "OSINT", "category": "SIGNAL", "title": b[:60], "excerpt": b} for i, b in enumerate(sdata.bullets[:4])]

    cat_colors = [EMERALD, BLUE, AMBER, ROSE]
    positions = [
        (Inches(0.65), Inches(1.65)),
        (Inches(6.80), Inches(1.65)),
        (Inches(0.65), Inches(4.0)),
        (Inches(6.80), Inches(4.0)),
    ]
    for i, c in enumerate(cards[:4]):
        left, top = positions[i]
        accent = cat_colors[i % len(cat_colors)]
        card = _add_rect(slide, left, top, Inches(5.88), Inches(2.12), WHITE, BORDER)
        # Left colored accent strip
        _add_rect(slide, left, top, Inches(0.1), Inches(2.12), accent, rounded=False)

        tb = slide.shapes.add_textbox(left + Inches(0.24), top + Inches(0.14), Inches(5.45), Inches(1.85))
        tf = tb.text_frame
        tf.word_wrap = True
        p0 = tf.paragraphs[0]
        p0.text = f"[{c.get('id', f'E{i+1}')}]  {str(c.get('category', 'SIGNAL')).upper()}  ·  {c.get('badge', 'OSINT')}"
        p0.font.size = Pt(9)
        p0.font.bold = True
        p0.font.color.rgb = accent

        p1 = tf.add_paragraph()
        p1.text = str(c.get("title", ""))[:88]
        p1.space_before = Pt(4)
        p1.font.size = Pt(13)
        p1.font.bold = True
        p1.font.color.rgb = TEXT_DARK

        p2 = tf.add_paragraph()
        p2.text = str(c.get("excerpt", ""))[:190]
        p2.space_before = Pt(5)
        p2.font.size = Pt(10.5)
        p2.font.color.rgb = TEXT_BODY

    # Bottom Executive Takeaway Ribbon
    bar = _add_rect(slide, Inches(0.65), Inches(6.28), Inches(12.03), Inches(0.55), NAVY)
    btf = bar.text_frame
    btf.margin_left = Inches(0.22)
    bp = btf.paragraphs[0]
    bp.text = "SO WHAT?  Setiap sinyal di atas mengarah pada kebutuhan konsolidasi infrastruktur yang lebih gesit, patuh regulasi, & terukur secara OpEx."
    bp.font.size = Pt(11)
    bp.font.bold = True
    bp.font.color.rgb = WHITE


def _render_before_after(slide, sdata: PitchSlide) -> None:
    before = sdata.visual_data.get("before_items") or sdata.bullets[:3]
    after = sdata.visual_data.get("after_items") or sdata.bullets[1:4]

    # Left Card: Current Status Quo (Rose)
    _add_rect(slide, Inches(0.65), Inches(1.68), Inches(5.7), Inches(5.05), ROSE_SOFT, ROSE)
    lh = _add_rect(slide, Inches(0.65), Inches(1.68), Inches(5.7), Inches(0.62), ROSE, rounded=False)
    lp = lh.text_frame.paragraphs[0]
    lp.text = f"  STATUS QUO  ·  Cost of Inaction ({sdata.key_metric_value})"
    lp.font.size = Pt(12.5)
    lp.font.bold = True
    lp.font.color.rgb = WHITE

    ltb = slide.shapes.add_textbox(Inches(0.9), Inches(2.48), Inches(5.2), Inches(4.0))
    ltf = ltb.text_frame
    ltf.word_wrap = True
    for i, item in enumerate(before[:4]):
        p = ltf.paragraphs[0] if i == 0 else ltf.add_paragraph()
        p.text = f"✕   {item}"
        p.space_after = Pt(14)
        p.font.size = Pt(13)
        p.font.color.rgb = TEXT_DARK

    # Center Arrow Pill
    arr = _add_rect(slide, Inches(6.48), Inches(3.85), Inches(0.4), Inches(0.7), NAVY)
    ap = arr.text_frame.paragraphs[0]
    ap.alignment = PP_ALIGN.CENTER
    ap.text = "→"
    ap.font.size = Pt(18)
    ap.font.bold = True
    ap.font.color.rgb = EMERALD

    # Right Card: Target Architecture Impact (Emerald)
    _add_rect(slide, Inches(7.0), Inches(1.68), Inches(5.68), Inches(5.05), EMERALD_SOFT, EMERALD)
    rh = _add_rect(slide, Inches(7.0), Inches(1.68), Inches(5.68), Inches(0.62), EMERALD_DARK, rounded=False)
    rp = rh.text_frame.paragraphs[0]
    rp.text = "  TARGET FUTURE STATE  ·  Measurable Business Value"
    rp.font.size = Pt(12.5)
    rp.font.bold = True
    rp.font.color.rgb = WHITE

    rtb = slide.shapes.add_textbox(Inches(7.25), Inches(2.48), Inches(5.2), Inches(4.0))
    rtf = rtb.text_frame
    rtf.word_wrap = True
    for i, item in enumerate(after[:4]):
        p = rtf.paragraphs[0] if i == 0 else rtf.add_paragraph()
        p.text = f"✓   {item}"
        p.space_after = Pt(14)
        p.font.size = Pt(13)
        p.font.color.rgb = TEXT_DARK


def _render_architecture_columns(slide, sdata: PitchSlide) -> None:
    cols = sdata.visual_data.get("architecture_columns") or []
    n = max(1, min(4, len(cols)))
    gap = 0.22
    total_w = 12.03
    col_w = (total_w - gap * (n - 1)) / n
    hdr_colors = [EMERALD_DARK, BLUE, NAVY, AMBER]

    for i, col in enumerate(cols[:4]):
        left = Inches(0.65 + i * (col_w + gap))
        _add_rect(slide, left, Inches(1.68), Inches(col_w), Inches(4.35), WHITE, BORDER)
        hdr = _add_rect(slide, left, Inches(1.68), Inches(col_w), Inches(0.66), hdr_colors[i % len(hdr_colors)], rounded=False)
        htf = hdr.text_frame
        htf.word_wrap = True
        hp1 = htf.paragraphs[0]
        hp1.alignment = PP_ALIGN.CENTER
        hp1.text = str(col.get("treatment", "")).upper()
        hp1.font.size = Pt(11)
        hp1.font.bold = True
        hp1.font.color.rgb = WHITE
        hp2 = htf.add_paragraph()
        hp2.alignment = PP_ALIGN.CENTER
        hp2.text = str(col.get("phase", ""))
        hp2.font.size = Pt(8.5)
        hp2.font.color.rgb = RGBColor(0xE2, 0xE8, 0xF0)

        tb = slide.shapes.add_textbox(left + Inches(0.16), Inches(2.48), Inches(col_w - 0.32), Inches(3.4))
        tf = tb.text_frame
        tf.word_wrap = True
        p1 = tf.paragraphs[0]
        p1.text = str(col.get("solution", ""))
        p1.font.size = Pt(12.5)
        p1.font.bold = True
        p1.font.color.rgb = TEXT_DARK

        p2 = tf.add_paragraph()
        p2.text = str(col.get("value_str", ""))
        p2.space_before = Pt(8)
        p2.font.size = Pt(15)
        p2.font.bold = True
        p2.font.color.rgb = EMERALD_DARK

        p3 = tf.add_paragraph()
        p3.text = f"{col.get('sku', '')} · {col.get('billing', '')}"
        p3.space_before = Pt(3)
        p3.font.size = Pt(8.5)
        p3.font.color.rgb = TEXT_MUTED

        p4 = tf.add_paragraph()
        p4.text = str(col.get("rationale", ""))[:155]
        p4.space_before = Pt(8)
        p4.font.size = Pt(10)
        p4.font.color.rgb = TEXT_BODY

    # Bottom Governance Bar
    gov = _add_rect(slide, Inches(0.65), Inches(6.22), Inches(12.03), Inches(0.58), NAVY)
    gp = gov.text_frame.paragraphs[0]
    gp.alignment = PP_ALIGN.CENTER
    gp.text = "UNIFIED GOVERNANCE:  Single Master Service Agreement (MSA)  ·  End-to-End SLA 99.95%+  ·  24x7 Local Engineer Support  ·  100% Rupiah Billing"
    gp.font.size = Pt(10.5)
    gp.font.bold = True
    gp.font.color.rgb = EMERALD


def _render_commercial_dashboard(slide, run: AgentRunState, sdata: PitchSlide) -> None:
    kpis = sdata.visual_data.get("kpi_strip") or [
        {"label": "3-Yr Total Opportunity", "value": sdata.key_metric_value},
        {"label": "Solution Pillars", "value": f"{len(run.whitespace_opportunities)} Treatments"},
        {"label": "Target Payback", "value": f"~{run.payback_months} Bulan"},
    ]
    for i, k in enumerate(kpis[:3]):
        left = Inches(0.65 + i * 4.1)
        box = _add_rect(slide, left, Inches(1.62), Inches(3.83), Inches(0.95), NAVY if i == 0 else WHITE, EMERALD if i == 0 else BORDER)
        tf = box.text_frame
        tf.margin_left = Inches(0.2)
        p1 = tf.paragraphs[0]
        p1.text = str(k.get("label", "")).upper()
        p1.font.size = Pt(8.5)
        p1.font.bold = True
        p1.font.color.rgb = EMERALD if i == 0 else TEXT_MUTED
        p2 = tf.add_paragraph()
        p2.text = str(k.get("value", ""))
        p2.font.size = Pt(18)
        p2.font.bold = True
        p2.font.color.rgb = WHITE if i == 0 else TEXT_DARK

    # Left: Compact Commercial Breakdown Card
    card = _add_rect(slide, Inches(0.65), Inches(2.75), Inches(5.9), Inches(4.0), WHITE, BORDER)
    ctf = card.text_frame
    ctf.word_wrap = True
    ctf.margin_left = Inches(0.25)
    ctf.margin_right = Inches(0.25)
    ctf.margin_top = Inches(0.2)
    ch = ctf.paragraphs[0]
    ch.text = "BREAKDOWN KOMERSIAL PER TREATMENT (36 BULAN)"
    ch.font.size = Pt(10)
    ch.font.bold = True
    ch.font.color.rgb = EMERALD_DARK
    ch.space_after = Pt(10)

    for b in sdata.bullets[:5]:
        bp = ctf.add_paragraph()
        bp.text = f"▸  {b}"
        bp.space_after = Pt(10)
        bp.font.size = Pt(11.5)
        bp.font.color.rgb = TEXT_DARK

    # Right: Native Styled Bar Chart
    bars = sdata.visual_data.get("chart_bars") or []
    if bars:
        chart_data = CategoryChartData()
        chart_data.categories = [b["label"] for b in bars]
        unit = bars[0].get("unit", "Miliar IDR")
        chart_data.add_series(f"3-Yr Value ({unit})", [float(b["value"]) for b in bars])
        chart = slide.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED,
            Inches(6.8),
            Inches(2.75),
            Inches(5.88),
            Inches(4.0),
            chart_data,
        ).chart
        chart.has_legend = False
        chart.chart_title.text_frame.text = f"3-Year Commercial Mix ({unit})"
        for series in chart.series:
            series.format.fill.solid()
            series.format.fill.fore_color.rgb = EMERALD


def _render_battlecard_slide(slide, sdata: PitchSlide) -> None:
    inc_name = str(sdata.visual_data.get("incumbent_name", "Incumbent"))
    gaps = sdata.visual_data.get("incumbent_gaps") or []
    advs = sdata.visual_data.get("our_advantages") or []
    defenses = sdata.visual_data.get("defenses") or []

    # Top Left: Incumbent Gaps
    _add_rect(slide, Inches(0.65), Inches(1.62), Inches(5.88), Inches(2.95), ROSE_SOFT, ROSE)
    lh = _add_rect(slide, Inches(0.65), Inches(1.62), Inches(5.88), Inches(0.48), ROSE, rounded=False)
    lh.text_frame.paragraphs[0].text = f"  LIMITATIONS OF {inc_name.upper()[:34]}"
    lh.text_frame.paragraphs[0].font.size = Pt(10.5)
    lh.text_frame.paragraphs[0].font.bold = True
    lh.text_frame.paragraphs[0].font.color.rgb = WHITE

    ltb = slide.shapes.add_textbox(Inches(0.85), Inches(2.2), Inches(5.48), Inches(2.25))
    ltf = ltb.text_frame
    ltf.word_wrap = True
    for i, g in enumerate(gaps[:3]):
        p = ltf.paragraphs[0] if i == 0 else ltf.add_paragraph()
        p.text = f"•  {g}"
        p.space_after = Pt(8)
        p.font.size = Pt(11.5)
        p.font.color.rgb = TEXT_DARK

    # Top Right: Our Advantages
    _add_rect(slide, Inches(6.8), Inches(1.62), Inches(5.88), Inches(2.95), EMERALD_SOFT, EMERALD)
    rh = _add_rect(slide, Inches(6.8), Inches(1.62), Inches(5.88), Inches(0.48), EMERALD_DARK, rounded=False)
    rh.text_frame.paragraphs[0].text = "  OUR DIFFERENTIATION & DISPLACEMENT ADVANTAGE"
    rh.text_frame.paragraphs[0].font.size = Pt(10.5)
    rh.text_frame.paragraphs[0].font.bold = True
    rh.text_frame.paragraphs[0].font.color.rgb = WHITE

    rtb = slide.shapes.add_textbox(Inches(7.0), Inches(2.2), Inches(5.48), Inches(2.25))
    rtf = rtb.text_frame
    rtf.word_wrap = True
    for i, a in enumerate(advs[:3]):
        p = rtf.paragraphs[0] if i == 0 else rtf.add_paragraph()
        p.text = f"✓  {a}"
        p.space_after = Pt(8)
        p.font.size = Pt(11.5)
        p.font.color.rgb = TEXT_DARK

    # Bottom 3-Column Red-Team Objection Defense Strip
    for i, d in enumerate(defenses[:3]):
        left = Inches(0.65 + i * 4.1)
        box = _add_rect(slide, left, Inches(4.78), Inches(3.83), Inches(2.0), WHITE, BORDER)
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.18)
        tf.margin_right = Inches(0.18)
        tf.margin_top = Inches(0.14)
        p1 = tf.paragraphs[0]
        p1.text = f"RED-TEAM DEFENSE · {str(d.get('persona', '')).upper()}"
        p1.font.size = Pt(8.5)
        p1.font.bold = True
        p1.font.color.rgb = BLUE
        p2 = tf.add_paragraph()
        p2.text = str(d.get("defense", ""))[:175]
        p2.space_before = Pt(5)
        p2.font.size = Pt(10)
        p2.font.color.rgb = TEXT_BODY


def _render_roadmap_timeline(slide, sdata: PitchSlide) -> None:
    phases = sdata.visual_data.get("roadmap_phases") or []
    colors_p = [EMERALD_DARK, BLUE, NAVY]

    for i, m in enumerate(phases[:3]):
        left = Inches(0.65 + i * 4.1)
        _add_rect(slide, left, Inches(1.75), Inches(3.83), Inches(4.15), WHITE, BORDER)
        hdr = _add_rect(slide, left, Inches(1.75), Inches(3.83), Inches(0.68), colors_p[i % 3], rounded=False)
        htf = hdr.text_frame
        p1 = htf.paragraphs[0]
        p1.alignment = PP_ALIGN.CENTER
        p1.text = str(m.get("phase", f"Phase {i+1}")).upper()
        p1.font.size = Pt(13)
        p1.font.bold = True
        p1.font.color.rgb = WHITE

        tb = slide.shapes.add_textbox(left + Inches(0.2), Inches(2.58), Inches(3.43), Inches(3.15))
        tf = tb.text_frame
        tf.word_wrap = True
        pm = tf.paragraphs[0]
        pm.text = str(m.get("milestone", ""))
        pm.font.size = Pt(13)
        pm.font.bold = True
        pm.font.color.rgb = TEXT_DARK

        po = tf.add_paragraph()
        po.text = f"Owner: {m.get('owner', '')}"
        po.space_before = Pt(6)
        po.font.size = Pt(9.5)
        po.font.bold = True
        po.font.color.rgb = EMERALD_DARK

        pd = tf.add_paragraph()
        pd.text = f"Deliverable: {m.get('deliverable', '')}"
        pd.space_before = Pt(8)
        pd.font.size = Pt(10.5)
        pd.font.color.rgb = TEXT_BODY

        pk = tf.add_paragraph()
        pk.text = f"Success KPI: {m.get('success_kpi', '')}"
        pk.space_before = Pt(8)
        pk.font.size = Pt(10)
        pk.font.bold = True
        pk.font.color.rgb = BLUE

    # Bottom Executive CTA Banner
    cta = _add_rect(slide, Inches(0.65), Inches(6.12), Inches(12.03), Inches(0.66), NAVY)
    cp = cta.text_frame.paragraphs[0]
    cp.alignment = PP_ALIGN.CENTER
    cp.text = "NEXT STEP:  Sepakati Sesi 25-Menit Technical Discovery Workshop Minggu Depan untuk Memulai 30-Day Zero-Risk Pilot"
    cp.font.size = Pt(12)
    cp.font.bold = True
    cp.font.color.rgb = EMERALD


def export_pitch_deck_pptx(account: AccountRecord, run: AgentRunState) -> bytes:
    """Render all 7 visually distinct consulting slides into a 16:9 PowerPoint file."""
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
            _add_header_and_footer(slide, account, sdata, total)
            if sdata.layout == "signals":
                _render_signals_grid(slide, sdata)
            elif sdata.layout == "pain_coi":
                _render_before_after(slide, sdata)
            elif sdata.layout == "architecture":
                _render_architecture_columns(slide, sdata)
            elif sdata.layout == "commercial":
                _render_commercial_dashboard(slide, run, sdata)
            elif sdata.layout == "battlecard":
                _render_battlecard_slide(slide, sdata)
            elif sdata.layout == "roadmap":
                _render_roadmap_timeline(slide, sdata)

        if sdata.speaker_notes:
            slide.notes_slide.notes_text_frame.text = sdata.speaker_notes

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()
