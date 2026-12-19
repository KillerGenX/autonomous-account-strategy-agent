"""Executive 7-Slide 16:9 Proactive POV Pitching Deck Exporter (.pptx)."""

from __future__ import annotations

import io

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from app.models.schemas import AccountRecord, AgentRunState

BG_DARK = RGBColor(0x12, 0x16, 0x19)
CARD_DARK = RGBColor(0x1C, 0x22, 0x28)
EMERALD = RGBColor(0x10, 0xB9, 0x81)
TEAL = RGBColor(0x0D, 0x94, 0x88)
TEXT_WHITE = RGBColor(0xF8, 0xFA, 0xFC)
TEXT_MUTED = RGBColor(0x94, 0xA3, 0xB8)
SLATE_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)
BORDER_GRAY = RGBColor(0xE2, 0xE8, 0xF0)


def _set_bg(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def export_pitch_deck_pptx(account: AccountRecord, run: AgentRunState) -> bytes:
    """Render an executive-grade 7-slide 16:9 PowerPoint Pitching Deck with native chart & speaker notes."""
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for slide_data in run.pitch_slides:
        slide = prs.slides.add_slide(blank)
        is_cover = slide_data.slide_number == 1
        _set_bg(slide, BG_DARK if is_cover else SLATE_LIGHT)

        # Top accent stripe
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
        bar.fill.solid()
        bar.fill.fore_color.rgb = EMERALD
        bar.line.fill.background()

        if is_cover:
            # Cover Tag
            tag = slide.shapes.add_textbox(Inches(0.8), Inches(1.1), Inches(8.0), Inches(0.4))
            tf_tag = tag.text_frame
            p_tag = tf_tag.paragraphs[0]
            p_tag.text = f"ACCOUNTPILOT · PROACTIVE EXECUTIVE POV · v{run.version}"
            p_tag.font.size = Pt(12)
            p_tag.font.bold = True
            p_tag.font.color.rgb = EMERALD

            # Main Title
            tb = slide.shapes.add_textbox(Inches(0.8), Inches(1.65), Inches(8.2), Inches(1.8))
            tf = tb.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.text = slide_data.title
            p.font.size = Pt(36)
            p.font.bold = True
            p.font.color.rgb = TEXT_WHITE

            sub = tf.add_paragraph()
            sub.text = slide_data.subtitle
            sub.space_before = Pt(10)
            sub.font.size = Pt(18)
            sub.font.color.rgb = TEXT_MUTED

            # Right KPI Metric Card
            kpi_card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(9.3), Inches(1.65), Inches(3.25), Inches(2.2))
            kpi_card.fill.solid()
            kpi_card.fill.fore_color.rgb = CARD_DARK
            kpi_card.line.color.rgb = EMERALD
            ktf = kpi_card.text_frame
            ktf.word_wrap = True
            kp1 = ktf.paragraphs[0]
            kp1.text = slide_data.key_metric_label.upper()
            kp1.font.size = Pt(11)
            kp1.font.bold = True
            kp1.font.color.rgb = TEXT_MUTED
            kp2 = ktf.add_paragraph()
            kp2.text = slide_data.key_metric_value
            kp2.space_before = Pt(12)
            kp2.font.size = Pt(24)
            kp2.font.bold = True
            kp2.font.color.rgb = EMERALD

            # Cover bullets
            bt = slide.shapes.add_textbox(Inches(0.8), Inches(4.25), Inches(11.6), Inches(2.2))
            btf = bt.text_frame
            btf.word_wrap = True
            for i, b in enumerate(slide_data.bullets):
                bp = btf.paragraphs[0] if i == 0 else btf.add_paragraph()
                bp.text = f"▸  {b}"
                bp.space_after = Pt(10)
                bp.font.size = Pt(15)
                bp.font.color.rgb = TEXT_WHITE
        else:
            # Header
            hdr = slide.shapes.add_textbox(Inches(0.75), Inches(0.45), Inches(9.2), Inches(1.1))
            htf = hdr.text_frame
            htf.word_wrap = True
            hp = htf.paragraphs[0]
            hp.text = f"0{slide_data.slide_number}  |  {slide_data.title}"
            hp.font.size = Pt(24)
            hp.font.bold = True
            hp.font.color.rgb = TEXT_DARK
            hs = htf.add_paragraph()
            hs.text = slide_data.subtitle
            hs.space_before = Pt(4)
            hs.font.size = Pt(13)
            hs.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

            # Right KPI Pill
            if slide_data.key_metric_value:
                pill = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(10.1), Inches(0.45), Inches(2.5), Inches(0.95))
                pill.fill.solid()
                pill.fill.fore_color.rgb = RGBColor(0xEC, 0xFD, 0xF5)
                pill.line.color.rgb = EMERALD
                ptf = pill.text_frame
                ptf.word_wrap = True
                pp1 = ptf.paragraphs[0]
                pp1.alignment = PP_ALIGN.CENTER
                pp1.text = slide_data.key_metric_label.upper()
                pp1.font.size = Pt(9)
                pp1.font.bold = True
                pp1.font.color.rgb = TEAL
                pp2 = ptf.add_paragraph()
                pp2.alignment = PP_ALIGN.CENTER
                pp2.text = slide_data.key_metric_value
                pp2.font.size = Pt(16)
                pp2.font.bold = True
                pp2.font.color.rgb = TEXT_DARK

            # Commercial Chart Slide (Slide 5) gets native Bar Chart on the right!
            has_chart = slide_data.layout == "commercial" and bool(slide_data.visual_data.get("chart_bars"))
            content_width = Inches(6.0) if has_chart else Inches(11.8)

            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.75), Inches(1.75), content_width, Inches(4.75))
            card.fill.solid()
            card.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            card.line.color.rgb = BORDER_GRAY
            ctf = card.text_frame
            ctf.word_wrap = True
            ctf.margin_left = Inches(0.35)
            ctf.margin_right = Inches(0.35)
            ctf.margin_top = Inches(0.3)

            for i, b in enumerate(slide_data.bullets):
                bp = ctf.paragraphs[0] if i == 0 else ctf.add_paragraph()
                bp.text = f"•  {b}"
                bp.space_after = Pt(14)
                bp.font.size = Pt(14 if has_chart else 15)
                bp.font.color.rgb = TEXT_DARK

            if has_chart:
                bars = slide_data.visual_data["chart_bars"]
                chart_data = CategoryChartData()
                chart_data.categories = [b["label"] for b in bars]
                unit = bars[0].get("unit", "Miliar IDR")
                chart_data.add_series(f"3-Yr Value ({unit})", [float(b["value"]) for b in bars])
                chart = slide.shapes.add_chart(
                    XL_CHART_TYPE.COLUMN_CLUSTERED,
                    Inches(7.05),
                    Inches(1.75),
                    Inches(5.55),
                    Inches(4.75),
                    chart_data,
                ).chart
                chart.has_legend = False
                chart.chart_title.text_frame.text = f"Indicative Sizing by Treatment ({unit})"
                for series in chart.series:
                    series.format.fill.solid()
                    series.format.fill.fore_color.rgb = EMERALD

        # Footer & Evidence Citation Bar
        ev_refs = ", ".join(slide_data.evidence_refs) if slide_data.evidence_refs else "Verified Account Strategy"
        ftr = slide.shapes.add_textbox(Inches(0.75), Inches(6.85), Inches(11.8), Inches(0.38))
        ftf = ftr.text_frame
        fp = ftf.paragraphs[0]
        fp.text = f"{account.company_name}  ·  Evidence Refs: {ev_refs}  ·  Confidential Executive Pitch  ·  Slide {slide_data.slide_number}/7"
        fp.font.size = Pt(10)
        fp.font.color.rgb = TEXT_MUTED

        if slide_data.speaker_notes:
            slide.notes_slide.notes_text_frame.text = slide_data.speaker_notes

    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()
