"""Agent 0 — AI Auto-Profiler: thinks first from a single minimal user prompt!

Given just `"Bank Mandiri"` or `"April Asia — Private LTE"` or `"RS Siloam"`, automatically infers:
  - Clean Company Name & Optional User Focus
  - Industry Vertical & Indonesian Enterprise Business Model
  - Regulatory Drivers (POJK, UU PDP, TKDN, Kemenkes, ESG, Minerba)
  - Most Likely Incumbent Competitors
  - Recommended Entry Wedge Objective
  - 3 Multi-Angle Live OSINT Search Queries
"""

from __future__ import annotations

import re
from typing import Any

from app.core.llm_provider import LiveLLMClient
from app.models.schemas import CompanyProfile

# Domain intelligence across 8 major Indonesian B2B enterprise verticals
VERTICAL_PROFILES: dict[str, dict[str, Any]] = {
    "Banking & Financial Services": {
        "keywords": ("bank", "mandiri", "bri", "bca", "bni", "btn", "bsi", "cimb", "danamon", "permata", "ocbc", "asuransi", "insurance", "finance", "multifinance", "fintech", "sekuritas", "pegadaian"),
        "business_model": "Lembaga jasa keuangan & perbankan multi-cabang dengan transaksi digital bervolume tinggi, core banking mission-critical, dan eksposur risiko siber & kepatuhan ketat.",
        "regulatory": ["POJK Tata Kelola TI & Ketahanan Siber Perbankan", "UU No. 27/2022 Pelindungan Data Pribadi (UU PDP)", "Mandat Data Residency & Active-Active DRC Tier-III/IV"],
        "incumbent": "Global Hyperscaler (AWS/Azure) & Legacy MPLS Telco",
        "wedge": "Modernisasi Sovereign Cloud DRC (UU PDP), SD-WAN Multi-Cabang & Managed SOC 24x7",
        "priorities": [
            "Menjaga SLA 99.99% transaksi mobile/digital banking & failover DRC < 5 menit",
            "Menekan biaya jaringan MPLS cabang & eksposur kurs USD/egress cloud asing",
            "Memenuhi audit ketahanan siber OJK & BSSN dengan visibilitas SOC 24x7",
        ],
    },
    "Manufacturing & Pulp/Industrial": {
        "keywords": ("april", "app ", "sinarmas", "pulp", "paper", "pabrik", "manufacturing", "otomotif", "astra", "toyota", "honda", "semen", "indocement", "pupuk", "krakatau", "steel", "kimia", "chandra asri", "textile", "industrial", "plant", "mill"),
        "business_model": "Operasional manufaktur / pabrik berskala besar (multi-plant & estate) yang mengandalkan stabilitas jaringan OT/IT, otomasi lini produksi, keselamatan kerja, dan rantai pasok real-time.",
        "regulatory": ["Standar Keselamatan Kerja Industri (K3) & Zero-Incident Plant", "Pelaporan Keberlanjutan & Emisi ESG Global", "Kepatuhan TKDN & Isolasi Jaringan OT/IT (IEC 62443 / ISO 27001)"],
        "incumbent": "Legacy Industrial Wi-Fi / Radio Trunking & On-Premises SI",
        "wedge": "Private LTE / 5G Standalone Area Pabrik, Industrial Rugged CPE & OT Telemetry",
        "priorities": [
            "Menghilangkan dead-zone konektivitas di area pabrik/estate melalui Private LTE/5G",
            "Menghubungkan sensor OT, CCTV AI Safety, & armada logistik pabrik secara real-time",
            "Transisi belanja infrastruktur perangkat keras ke skema Managed Service OpEx",
        ],
    },
    "Mining & Energy": {
        "keywords": ("tambang", "mining", "energi", "energy", "pertamina", "pln", "adaro", "antam", "freeport", "vale", "bukit asam", "timah", "medco", "borneo", "smelter", "batubara", "nikel", "migas", "oil", "gas", "geothermal"),
        "business_model": "Operasional eksplorasi, tambang terbuka/bawah tanah, kilang, dan smelter di lokasi remote yang menuntut telemetri alat berat real-time, keselamatan operasional, dan konektivitas tahan cuaca.",
        "regulatory": ["Regulasi Keselamatan Pertambangan (Minerba / ESDM)", "Mandat Pelaporan ESG & Jejak Karbon Investor Global", "UU PDP & Keamanan Infrastruktur Informasi Vital (IIV BSSN)"],
        "incumbent": "Satellite VSAT Legacy Provider & On-Premises ERP Integrator",
        "wedge": "Private 5G/LTE Site Remote, Hybrid Fiber-Satellite Redundancy & Industrial Telemetry Cloud",
        "priorities": [
            "Menekan biaya downtime hauling/smelter akibat gangguan link satelit legacy",
            "Otomasi pemantauan armada, fatigue detection, dan telemetri IoT di area pit",
            "Integrasi data produksi lapangan secara aman ke ERP dan dashboard ESG pusat",
        ],
    },
    "Healthcare & Hospitals": {
        "keywords": ("rumah sakit", "rs ", "hospital", "siloam", "hermina", "mitra keluarga", "mayapada", "prodia", "kimia farma", "kalbe", "bio farma", "kesehatan", "healthcare", "klinik", "pharma"),
        "business_model": "Jaringan layanan kesehatan & rumah sakit multi-lokasi yang mengoperasikan Rekam Medis Elektronik (EMR/SIMRS), pencitraan PACS berkapasitas besar, dan proteksi ketat data pasien.",
        "regulatory": ["Permenkes Rekam Medis Elektronik & Integrasi SATUSEHAT", "UU PDP Data Pribadi Spesifik (Kesehatan)", "Standar Akreditasi RS & Ketahanan Ransomware 24x7"],
        "incumbent": "On-Premises Hospital Server & Regional ISP",
        "wedge": "Sovereign Healthcare Cloud & Backup Anti-Ransomware, SD-WAN Antar-RS & Managed SOC",
        "priorities": [
            "Menjamin ketersediaan SIMRS/EMR 24x7 dan proteksi anti-ransomware untuk data pasien",
            "Konektivitas cepat antar cabang rumah sakit untuk radiologi/PACS dan telemedicine",
            "Kepatuhan penuh penyimpanan data medis di Data Center dalam negeri",
        ],
    },
    "Logistics, Port & Supply Chain": {
        "keywords": ("logistik", "logistics", "pelindo", "garuda", "kai", "kereta", "angkasa pura", "jne", "j&t", "sicepat", "pos indonesia", "maritim", "pelabuhan", "port", "shipping", "samudera", "cargo", "warehouse", "gudang"),
        "business_model": "Jaringan distribusi, pelabuhan, gudang, dan armada multi-regional yang membutuhkan pelacakan real-time, SLA pengiriman tinggi, dan konektivitas hub yang tidak pernah putus.",
        "regulatory": ["Integrasi National Logistics Ecosystem (NLE) & Bea Cukai", "Keamanan Infrastruktur Transportasi & ISO 27001", "UU PDP Perlindungan Data Pengirim & Pelanggan"],
        "incumbent": "Multi-ISP Fragmented Connectivity & Legacy WMS Vendor",
        "wedge": "Managed SD-WAN Multi-Hub/Gudang, Private Cellular Terminal/Port & Fleet IoT Analytics",
        "priorities": [
            "Visibilitas real-time kontainer, gudang, dan armada di seluruh hub nasional",
            "Konsolidasi puluhan kontrak ISP regional ke satu SLA SD-WAN terkelola",
            "Otomasi operasional terminal/gudang berbasis IoT dan komputer visi",
        ],
    },
    "Retail, FMCG & Consumer": {
        "keywords": ("retail", "alfamart", "indomaret", "map ", "mitra adiperkasa", "matahari", "ramayana", "indofood", "unilever", "mayora", "wings", "garudafood", "fmcg", "mall", "supermarket", "ecommerce"),
        "business_model": "Bisnis ritel & barang konsumsi dengan ratusan hingga ribuan gerai/distributor yang bergantung pada ketersediaan POS/omnichannel, analitik persediaan, dan efisiensi biaya per outlet.",
        "regulatory": ["UU PDP Perlindungan Data Member & Loyalty Program", "Standar Keamanan Pembayaran (PCI-DSS)", "Kepatuhan Integrasi Pajak & Supply Chain Digital"],
        "incumbent": "Fragmented Broadband/MPLS ISP & Public Cloud Point Solutions",
        "wedge": "Zero-Touch Managed SD-WAN Ribuan Outlet, Omnichannel Cloud & Customer Data Governance",
        "priorities": [
            "Menjaga transaksi POS & QRIS tetap aktif 99.95% dengan failover seluler otomatis",
            "Deploy cabang/gerai baru dalam hitungan hari (Zero-Touch Provisioning)",
            "Analitik permintaan omnichannel & keamanan data pelanggan sesuai UU PDP",
        ],
    },
    "Public Sector & BUMN": {
        "keywords": ("kementerian", "pemprov", "pemda", "bumn", "bpjs", "bappenas", "komdigi", "djp", "pajak", "beacukai", "polri", "tni", "universitas", "pemerintah", "gov", "publik"),
        "business_model": "Instansi pemerintahan & layanan publik nasional yang mengelola data warga negara bervolume masif dengan kewajiban kedaulatan data domestik, audit BPK/BSSN, dan standar TKDN tinggi.",
        "regulatory": ["SPBE (Sistem Pemerintahan Berbasis Elektronik)", "UU PDP & Standar Keamanan BSSN / CSIRT", "Kewajiban TKDN & Tata Kelola Pengadaan Transparan"],
        "incumbent": "Legacy On-Premises Data Center & Traditional System Integrator",
        "wedge": "Sovereign Government Cloud (Tier-III/IV Domestik), Managed CSIRT/SOC 24x7 & Dedicated Backbone",
        "priorities": [
            "Kedaulatan data 100% di dalam wilayah RI dengan sertifikasi keamanan BSSN",
            "Skalabilitas layanan publik digital saat lonjakan trafik nasional",
            "Struktur pengadaan transparan dengan pemisahan layanan & lisensi yang auditable",
        ],
    },
}

DEFAULT_VERTICAL: dict[str, Any] = {
    "business_model": "Perusahaan enterprise multi-lokasi di Indonesia yang tengah mempercepat modernisasi infrastruktur digital, efisiensi OpEx, dan penguatan ketahanan siber.",
    "regulatory": ["UU No. 27/2022 Pelindungan Data Pribadi (UU PDP)", "Standar Manajemen Keamanan Informasi ISO 27001", "Tata Kelola Risiko Operasional & Business Continuity (DRC)"],
    "incumbent": "Global Hyperscaler & Legacy Connectivity Provider",
    "wedge": "Managed SD-WAN Multi-Site, Sovereign Hybrid Cloud & Managed SOC 24x7",
    "priorities": [
        "Konsolidasi vendor jaringan, cloud, dan keamanan di bawah Single-SLA",
        "Prediktabilitas biaya IT dalam Rupiah (OpEx) dan efisiensi TCO 3 tahun",
        "Peningkatan ketahanan operasional & kepatuhan regulasi data domestik",
    ],
}


def split_target_prompt(raw_prompt: str) -> tuple[str, str]:
    """Extract clean company name & optional inline focus hint from a 1-box prompt.

    Examples:
      - "April Asia — Private LTE" -> ("April Asia", "Private LTE")
      - "Bank Mandiri: Sovereign Cloud & SOC" -> ("Bank Mandiri", "Sovereign Cloud & SOC")
      - "PT Pertamina" -> ("PT Pertamina", "")
    """
    text = re.sub(r"\s+", " ", raw_prompt.strip())
    for sep in (" — ", " - ", " : ", ": ", " | ", " untuk ", " for "):
        if sep in text:
            left, right = text.split(sep, 1)
            if len(left.strip()) >= 2 and len(right.strip()) >= 2:
                return left.strip(), right.strip()
    return text, ""


def _has_keyword(text: str, kw: str) -> bool:
    clean = kw.strip()
    if not clean:
        return False
    return bool(re.search(rf"\b{re.escape(clean)}\b", text, re.IGNORECASE))


def infer_company_profile(
    target_prompt: str,
    notes: str = "",
    execution_mode: str = "free_python",
    user_creds: dict[str, str] | None = None,
    output_language: str = "id",
    industry_override: str = "",
) -> CompanyProfile:
    """Think first: infer industry, business model, incumbent, entry wedge & 3 OSINT queries."""
    company_name, focus_hint = split_target_prompt(target_prompt)
    combined = f"{company_name} {focus_hint} {notes} {industry_override}".lower()

    matched_industry = "Enterprise & Digital Services"
    profile_data = DEFAULT_VERTICAL

    # 1. If user already specified an explicit industry, match its vertical profile directly first
    if industry_override and industry_override != "Auto-Detect by AI":
        low_ov = industry_override.lower()
        for ind_name, meta in VERTICAL_PROFILES.items():
            if low_ov in ind_name.lower() or ind_name.lower().split("&")[0].strip() in low_ov or any(
                _has_keyword(low_ov, kw) for kw in meta["keywords"]
            ):
                matched_industry = industry_override
                profile_data = meta
                break
        if profile_data is DEFAULT_VERTICAL:
            matched_industry = industry_override

    # 2. Otherwise auto-detect vertical from company name & focus using whole-word boundaries
    if profile_data is DEFAULT_VERTICAL:
        for ind_name, meta in VERTICAL_PROFILES.items():
            if any(_has_keyword(combined, kw) for kw in meta["keywords"]):
                matched_industry = ind_name
                profile_data = meta
                break

    # Refine entry wedge if user gave a specific focus like "Private LTE"
    wedge = focus_hint if focus_hint else profile_data["wedge"]
    if any(k in combined for k in ("private lte", "private 5g", "lte", "5g")):
        if matched_industry == "Enterprise & Digital Services":
            matched_industry = "Manufacturing & Pulp/Industrial"
            profile_data = VERTICAL_PROFILES[matched_industry]
        wedge = f"{focus_hint} — Private Cellular Core+RAN, Industrial CPE & Managed Ops" if focus_hint else profile_data["wedge"]

    # Build 3 distinct high-signal OSINT search queries tailored to the company
    queries = [
        f'"{company_name}" transformasi digital IT cloud infrastruktur',
        f'"{company_name}" ekspansi investasi pabrik cabang capex terbaru',
        f'"{company_name}" {focus_hint or matched_industry.split("&")[0].strip()} teknologi keamanan siber',
    ]

    deterministic = CompanyProfile(
        company_name=company_name,
        inferred_industry=matched_industry,
        business_model=profile_data["business_model"],
        strategic_priorities=list(profile_data["priorities"]),
        regulatory_context=list(profile_data["regulatory"]),
        likely_incumbent=profile_data["incumbent"],
        recommended_wedge=wedge,
        search_queries=queries,
    )

    # Optional Live BYOK AI Auto-Profiling (deep company-specific context!)
    if execution_mode == "live_byok":
        llm = LiveLLMClient()
        if llm.is_live_ready(user_creds):
            lang_txt = "Bahasa Indonesia profesional tingkat Direksi" if output_language == "id" else "Executive English"
            sys_prompt = (
                "You are a Principal Enterprise Solution Architect in Indonesia. "
                f"Given a target company name, output a sharp, factual enterprise profile in strict JSON using {lang_txt}."
            )
            usr_prompt = (
                f"Target Prompt: {target_prompt}\n"
                f"Additional Notes: {notes or 'None'}\n\n"
                "Return JSON with exact keys:\n"
                '{"company_name": "official clean company name", '
                '"inferred_industry": "one of Banking & Financial Services | Manufacturing & Pulp/Industrial | Mining & Energy | Healthcare & Hospitals | Logistics, Port & Supply Chain | Retail, FMCG & Consumer | Public Sector & BUMN | Telecom & Digital Enterprise", '
                '"business_model": "2 crisp sentences describing this exact company business model & operational footprint", '
                '"strategic_priorities": ["3 concrete strategic priorities of this company"], '
                '"regulatory_context": ["2-3 specific regulations impacting this company in Indonesia"], '
                '"likely_incumbent": "most likely existing IT/Telco/Cloud incumbent competitor", '
                '"recommended_wedge": "sharpest proactive entry solution wedge for first C-level meeting", '
                '"search_queries": ["3 targeted Google/News search queries to research this company IT & expansion triggers"]}'
            )
            parsed, _ = llm.generate_json(sys_prompt, usr_prompt, user_creds=user_creds)
            if parsed and isinstance(parsed.get("company_name"), str) and isinstance(parsed.get("business_model"), str):
                try:
                    return CompanyProfile(
                        company_name=str(parsed.get("company_name") or company_name),
                        inferred_industry=str(parsed.get("inferred_industry") or matched_industry),
                        business_model=str(parsed.get("business_model") or deterministic.business_model),
                        strategic_priorities=[str(x) for x in (parsed.get("strategic_priorities") or deterministic.strategic_priorities)][:4],
                        regulatory_context=[str(x) for x in (parsed.get("regulatory_context") or deterministic.regulatory_context)][:4],
                        likely_incumbent=str(parsed.get("likely_incumbent") or deterministic.likely_incumbent),
                        recommended_wedge=str(parsed.get("recommended_wedge") or wedge),
                        search_queries=[str(x) for x in (parsed.get("search_queries") or queries)][:3],
                    )
                except Exception:
                    pass

    return deterministic
