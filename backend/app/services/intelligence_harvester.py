"""Multi-Source OSINT & Document Intake Engine.

Supports:
1. Live Free Web Search (DuckDuckGo HTML/Lite) + Google News RSS Feed harvesting
2. Safe Multi-URL Web Scraper (SSRF-protected against localhost/private networks)
3. Multi-Format Document Upload (PDF with page citations `[Hal. X]`, DOCX, XLSX/CSV, TXT/MD)
4. Raw Pasted Intelligence / Field Notes
5. Deterministic Signal Categorization & Watchlist Delta Detection
"""

from __future__ import annotations

import csv
import hashlib
import io
import ipaddress
import re
import socket
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

import httpx
from bs4 import BeautifulSoup
from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader

from app.core.config import get_settings
from app.models.schemas import SignalCategory, SignalItem, SignalSourceType

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

CATEGORY_KEYWORDS: list[tuple[SignalCategory, list[str]]] = [
    (
        "regulation",
        [
            "ojk", "pojk", "uu pdp", "pdp", "kominfo", "komdigi", "tkdn", "iso 27001",
            "bssn", "audit", "compliance", "regulasi", "kepatuhan", "data residency", "sovereign", "esg",
        ],
    ),
    (
        "financial",
        [
            "capex", "opex", "revenue", "pendapatan", "laba", "ebitda", "investasi",
            "anggaran", "budget", "billion", "triliun", "miliar", "ipo", "funding", "annual report", "margin",
        ],
    ),
    (
        "expansion",
        [
            "ekspansi", "cabang", "pabrik", "smelter", "gudang", "outlet", "rumah sakit",
            "akuisisi", "merger", "new site", "branch", "expansion", "growth", "regional", "pelabuhan",
        ],
    ),
    (
        "tech_stack",
        [
            "cloud", "aws", "azure", "gcp", "sd-wan", "mpls", "sap", "erp", "kubernetes",
            "data center", "drc", "soc", "siem", "zero trust", "ai", "gpu", "5g", "iot", "cybersecurity",
        ],
    ),
    (
        "leadership",
        [
            "cio", "cto", "ciso", "cfo", "direktur", "ceo", "vp ", "chief", "appointed",
            "pengangkatan", "manajemen baru", "board",
        ],
    ),
    (
        "competitor",
        [
            "telkom", "aws", "azure", "google cloud", "biznet", "lintasarta", "incumbent",
            "vendor lama", "kontrak habis", "renewal", "kompetitor", "migrasi",
        ],
    ),
]


def classify_signal(text: str) -> tuple[SignalCategory, float]:
    lower = text.lower()
    best_cat: SignalCategory = "pain_point"
    best_hits = 0
    for cat, keywords in CATEGORY_KEYWORDS:
        hits = sum(1 for kw in keywords if kw in lower)
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    confidence = min(0.96, 0.68 + best_hits * 0.07) if best_hits > 0 else 0.72
    return best_cat, round(confidence, 2)


def make_signal_id(account_id: str, title: str, excerpt: str) -> str:
    digest = hashlib.sha256(f"{account_id}|{title.strip().lower()}|{excerpt[:140].strip().lower()}".encode("utf-8")).hexdigest()
    return f"SIG-{digest[:8].upper()}"


def _is_safe_public_url(raw_url: str) -> tuple[bool, str]:
    try:
        parsed = urllib.parse.urlparse(raw_url.strip())
    except Exception:
        return False, "Invalid URL syntax"
    if parsed.scheme not in ("http", "https"):
        return False, "Only http/https URLs are allowed"
    host = (parsed.hostname or "").strip().lower()
    if not host or host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local"):
        return False, "Private/local hostnames are blocked by SSRF guardrail"
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False, "Target resolves to a non-public IP address"
    except socket.gaierror:
        # DNS may not resolve in offline CI; let httpx fail cleanly
        return True, ""
    except Exception:
        return False, "Unable to verify target IP safety"
    return True, ""


def _clean_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


_BOILERPLATE_PHRASES = (
    "tetap terhubung dengan berita terbaru",
    "pelajari lebih lanjut",
    "hubungi kami",
    "contact us",
    "privacy policy",
    "syarat dan ketentuan",
    "cookie policy",
    "pusat berita —",
    "beranda —",
    "all rights reserved",
)


def _is_low_signal_boilerplate(title: str, snippet: str) -> bool:
    comb = f"{title} {snippet}".lower()
    if len(snippet.strip()) < 45:
        return True
    if any(p in comb for p in _BOILERPLATE_PHRASES):
        return True
    low_title = title.strip().lower()
    if low_title.startswith(("beranda", "home ", "home-", "laporan —", "pusat berita", "tentang kami —", "about us —")):
        return True
    return False


def harvest_google_news_rss(query: str, account_id: str, max_results: int = 5) -> list[SignalItem]:
    """Fetch fresh business/enterprise news headlines via free Google News RSS."""
    timeout = get_settings().osint_timeout_seconds
    encoded = urllib.parse.quote_plus(query)
    rss_url = f"https://news.google.com/rss/search?q={encoded}&hl=id&gl=ID&ceid=ID:id"
    now = datetime.now(timezone.utc).isoformat()
    signals: list[SignalItem] = []

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            resp = client.get(rss_url)
        if resp.status_code != 200:
            return []
        root = ET.fromstring(resp.text)
        items = root.findall(".//item")[:max_results]
        for item in items:
            title = _clean_whitespace(item.findtext("title") or "News Trigger")
            link = _clean_whitespace(item.findtext("link") or rss_url)
            pub_date = _clean_whitespace(item.findtext("pubDate") or "")
            raw_desc = item.findtext("description") or ""
            desc = _clean_whitespace(BeautifulSoup(raw_desc, "html.parser").get_text(" "))
            excerpt = f"{title}. {desc[:320]}" if desc else title
            cat, conf = classify_signal(excerpt)
            signals.append(
                SignalItem(
                    signal_id=make_signal_id(account_id, title, excerpt),
                    account_id=account_id,
                    source_type="news_rss",
                    source_badge=f"News RSS · {pub_date[:16]}" if pub_date else "News RSS",
                    title=title[:180],
                    url_or_file=link,
                    page_ref=pub_date[:16],
                    excerpt=excerpt[:600],
                    category=cat,
                    confidence=conf,
                    is_delta=False,
                    created_at=now,
                )
            )
    except Exception:
        return []
    return signals


def harvest_duckduckgo_web(query: str, account_id: str, max_results: int = 5) -> list[SignalItem]:
    """Perform zero-key live web search via DuckDuckGo HTML endpoint."""
    timeout = get_settings().osint_timeout_seconds
    url = "https://html.duckduckgo.com/html/"
    now = datetime.now(timezone.utc).isoformat()
    signals: list[SignalItem] = []

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
            resp = client.post(url, data={"q": query})
        if resp.status_code != 200:
            return []
        soup = BeautifulSoup(resp.text, "html.parser")
        results = soup.select(".result")[: max_results * 2]
        for node in results:
            if len(signals) >= max_results:
                break
            title_el = node.select_one(".result__a")
            snippet_el = node.select_one(".result__snippet")
            if not title_el:
                continue
            title = _clean_whitespace(title_el.get_text(" "))
            href = str(title_el.get("href") or "")
            if "uddg=" in href:
                parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                href = parsed.get("uddg", [href])[0]
            snippet = _clean_whitespace(snippet_el.get_text(" ")) if snippet_el else title
            if not snippet or _is_low_signal_boilerplate(title, snippet):
                continue
            cat, conf = classify_signal(f"{title} {snippet}")
            signals.append(
                SignalItem(
                    signal_id=make_signal_id(account_id, title, snippet),
                    account_id=account_id,
                    source_type="web_search",
                    source_badge="Web OSINT",
                    title=title[:180],
                    url_or_file=href[:500],
                    page_ref="",
                    excerpt=snippet[:600],
                    category=cat,
                    confidence=conf,
                    is_delta=False,
                    created_at=now,
                )
            )
    except Exception:
        return []
    return signals


def harvest_web_and_news(
    company_name: str,
    industry: str,
    account_id: str,
    custom_query: str = "",
    max_results: int = 6,
    include_news_rss: bool = True,
) -> tuple[list[SignalItem], str]:
    """Combined free live OSINT harvester with safe network fallback."""
    query = custom_query.strip() or f"{company_name} transformasi digital ekspansi IT cloud"
    collected: list[SignalItem] = []

    if include_news_rss:
        collected.extend(harvest_google_news_rss(query, account_id, max_results=max(2, max_results // 2)))
    collected.extend(harvest_duckduckgo_web(query, account_id, max_results=max(2, max_results // 2)))

    # Deduplicate by signal_id
    dedup: dict[str, SignalItem] = {}
    for sig in collected:
        dedup[sig.signal_id] = sig
    unique = list(dedup.values())[:max_results]

    if unique:
        return unique, f"Live OSINT berhasil menarik {len(unique)} sinyal publik dari Web & News RSS."

    # Graceful offline/rate-limited synthetic industry baseline (clearly tagged!)
    now = datetime.now(timezone.utc).isoformat()
    fallback = _build_offline_industry_signals(company_name, industry, account_id, now)
    return (
        fallback,
        "Akses web publik terbatas/offline — menambahkan sinyal baseline industri terstruktur (silakan tambah URL atau upload Annual Report untuk bukti spesifik).",
    )


def _build_offline_industry_signals(company_name: str, industry: str, account_id: str, now: str) -> list[SignalItem]:
    ind = industry.lower()
    if any(k in ind for k in ("bank", "fin", "fsi", "asuransi")):
        items = [
            (
                "regulation",
                f"Kepatuhan POJK & UU PDP Data Residency di {company_name}",
                f"Sektor {industry} menghadapi kewajiban penempatan data sensitif nasabah di Data Center Tier-III/IV dalam negeri serta audit keamanan siber SOC 24x7.",
            ),
            (
                "tech_stack",
                f"Modernisasi Core Digital & Multi-Branch Connectivity {company_name}",
                "Peralihan dari MPLS legacy ke SD-WAN Hybrid dengan konektivitas redundant dan Sovereign Cloud/DRC untuk menjamin SLA 99.95%+.",
            ),
        ]
    elif any(k in ind for k in ("mining", "tambang", "energi", "migas", "oil")):
        items = [
            (
                "expansion",
                f"Konektivitas Site Remote & Industrial Telemetry {company_name}",
                f"Operasional {industry} membutuhkan konektivitas Private 5G / Satellite-Fiber hybrid di area pit/smelter untuk real-time fleet & safety monitoring.",
            ),
            (
                "financial",
                f"Efisiensi CapEx Infrastruktur & ESG Reporting {company_name}",
                "Fokus pengalihan belanja infrastruktur ke skema Managed Service (OpEx) dan digitalisasi pelaporan operasional & keselamatan kerja.",
            ),
        ]
    else:
        items = [
            (
                "expansion",
                f"Skalabilitas Jaringan Multi-Site & Digital Operations {company_name}",
                f"Perusahaan di sektor {industry} menuntut konektivitas antar cabang/fasilitas yang stabil, keamanan perimeter Zero Trust, dan visibilitas operasional real-time.",
            ),
            (
                "regulation",
                f"Kesiapan Kepatuhan UU PDP & Ketahanan Operasional {company_name}",
                "Kebutuhan perlindungan data pelanggan, Backup/DRC terukur, serta konsolidasi lisensi dan managed ICT untuk menekan downtime operasional.",
            ),
        ]

    out: list[SignalItem] = []
    for cat, title, excerpt in items:
        out.append(
            SignalItem(
                signal_id=make_signal_id(account_id, title, excerpt),
                account_id=account_id,
                source_type="web_search",
                source_badge="Industry Baseline",
                title=title,
                url_or_file="industry-baseline://synthetic",
                page_ref="Baseline",
                excerpt=excerpt,
                category=cat,  # type: ignore[arg-type]
                confidence=0.74,
                is_delta=False,
                created_at=now,
            )
        )
    return out


def scrape_urls(urls: list[str], account_id: str) -> tuple[list[SignalItem], list[dict[str, str]]]:
    """Fetch and extract clean enterprise signals from multiple public URLs."""
    timeout = get_settings().osint_timeout_seconds
    now = datetime.now(timezone.utc).isoformat()
    signals: list[SignalItem] = []
    errors: list[dict[str, str]] = []

    with httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
        for raw_url in urls:
            url = raw_url.strip()
            if not url:
                continue
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
            safe, reason = _is_safe_public_url(url)
            if not safe:
                errors.append({"url": url, "error": reason})
                continue
            try:
                resp = client.get(url)
                if resp.status_code >= 400:
                    errors.append({"url": url, "error": f"HTTP {resp.status_code}"})
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
                for tag in soup(["script", "style", "noscript", "svg", "footer", "nav"]):
                    tag.decompose()
                page_title = _clean_whitespace(soup.title.string) if soup.title and soup.title.string else urllib.parse.urlparse(url).netloc
                paragraphs = [
                    _clean_whitespace(p.get_text(" "))
                    for p in soup.find_all(["h1", "h2", "h3", "p", "li"])
                    if len(_clean_whitespace(p.get_text(" "))) >= 45
                ]
                joined = " ".join(paragraphs[:18])[:2400]
                if not joined:
                    joined = _clean_whitespace(soup.get_text(" "))[:1200]
                if len(joined) < 30:
                    errors.append({"url": url, "error": "No readable text extracted"})
                    continue

                # Split into up to 2 focused evidence signals per URL
                chunks = [joined[:650]]
                if len(joined) > 700:
                    chunks.append(joined[650:1300])
                host = urllib.parse.urlparse(url).netloc
                for idx, chunk in enumerate(chunks, start=1):
                    cat, conf = classify_signal(f"{page_title} {chunk}")
                    title = page_title if idx == 1 else f"{page_title} (Bagian {idx})"
                    signals.append(
                        SignalItem(
                            signal_id=make_signal_id(account_id, title, chunk),
                            account_id=account_id,
                            source_type="url_scrape",
                            source_badge=f"URL · {host}",
                            title=title[:180],
                            url_or_file=url,
                            page_ref=f"Section {idx}",
                            excerpt=chunk[:600],
                            category=cat,
                            confidence=conf,
                            is_delta=False,
                            created_at=now,
                        )
                    )
            except Exception as exc:
                errors.append({"url": url, "error": str(exc)[:180]})

    return signals, errors


def parse_uploaded_file(filename: str, content: bytes, account_id: str) -> list[SignalItem]:
    """Extract page-cited signals from PDF, DOCX, XLSX, CSV, TXT, or MD files."""
    lower = filename.lower()
    now = datetime.now(timezone.utc).isoformat()
    extracted_sections: list[tuple[str, str]] = []  # (page_ref, text)

    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        for i, page in enumerate(reader.pages[:30], start=1):
            txt = _clean_whitespace(page.extract_text() or "")
            if len(txt) >= 40:
                extracted_sections.append((f"Hal. {i}", txt))
    elif lower.endswith(".docx"):
        doc = DocxDocument(io.BytesIO(content))
        buf: list[str] = []
        sec = 1
        for p in doc.paragraphs:
            t = _clean_whitespace(p.text)
            if t:
                buf.append(t)
            if sum(len(x) for x in buf) >= 700:
                extracted_sections.append((f"Bagian {sec}", " ".join(buf)))
                buf = []
                sec += 1
        if buf:
            extracted_sections.append((f"Bagian {sec}", " ".join(buf)))
    elif lower.endswith(".xlsx"):
        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        for sheet in wb.sheetnames[:6]:
            ws = wb[sheet]
            rows_txt: list[str] = []
            for r_idx, row in enumerate(ws.iter_rows(values_only=True)):
                if r_idx >= 35:
                    break
                vals = [str(v).strip() for v in row if v is not None and str(v).strip()]
                if vals:
                    rows_txt.append(" | ".join(vals))
            if rows_txt:
                extracted_sections.append((f"Sheet: {sheet}", " ; ".join(rows_txt)[:1400]))
    elif lower.endswith(".csv"):
        text = content.decode("utf-8", errors="ignore")
        rows = list(csv.reader(io.StringIO(text)))[:40]
        joined = " ; ".join(" | ".join(c.strip() for c in r if c.strip()) for r in rows if any(r))
        if joined:
            extracted_sections.append(("CSV Table", joined[:1600]))
    else:
        text = _clean_whitespace(content.decode("utf-8", errors="ignore"))
        for idx in range(0, min(len(text), 4800), 800):
            chunk = text[idx : idx + 800]
            if len(chunk) >= 30:
                extracted_sections.append((f"Segmen {idx // 800 + 1}", chunk))

    # Prioritize highest-signal sections (up to 10 signals per uploaded document)
    scored: list[tuple[float, str, SignalCategory, str]] = []
    for ref, txt in extracted_sections:
        cat, conf = classify_signal(txt)
        scored.append((conf, ref, cat, txt))
    scored.sort(key=lambda x: x[0], reverse=True)

    signals: list[SignalItem] = []
    for conf, ref, cat, txt in scored[:10]:
        title = f"{filename} ({ref}) — {cat.replace('_', ' ').title()}"
        signals.append(
            SignalItem(
                signal_id=make_signal_id(account_id, title, txt),
                account_id=account_id,
                source_type="document",
                source_badge=f"Doc · {ref}",
                title=title[:180],
                url_or_file=filename,
                page_ref=ref,
                excerpt=txt[:620],
                category=cat,
                confidence=conf,
                is_delta=False,
                created_at=now,
            )
        )
    return signals


def parse_pasted_intel(
    title: str,
    content: str,
    account_id: str,
    source_type: SignalSourceType = "field_intel",
) -> list[SignalItem]:
    """Turn pasted meeting notes, emails, LinkedIn posts, or field intel into evidence signals."""
    now = datetime.now(timezone.utc).isoformat()
    blocks = [b.strip() for b in re.split(r"\n{2,}", content.strip()) if len(b.strip()) >= 15]
    if not blocks:
        blocks = [_clean_whitespace(content)]

    signals: list[SignalItem] = []
    for idx, block in enumerate(blocks[:8], start=1):
        clean = _clean_whitespace(block)
        cat, conf = classify_signal(clean)
        item_title = title if len(blocks) == 1 else f"{title} (#{idx})"
        badge = "Field Intel" if source_type == "field_intel" else "Pasted Doc"
        signals.append(
            SignalItem(
                signal_id=make_signal_id(account_id, item_title, clean),
                account_id=account_id,
                source_type=source_type,
                source_badge=badge,
                title=item_title[:180],
                url_or_file="manual-input",
                page_ref=f"Note #{idx}",
                excerpt=clean[:620],
                category=cat,
                confidence=max(conf, 0.86) if source_type == "field_intel" else conf,
                is_delta=False,
                created_at=now,
            )
        )
    return signals
