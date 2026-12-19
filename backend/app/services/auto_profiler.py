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
from app.models.schemas import CompanyProfile, KycProfile, SellerCompanyProfile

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
                '"likely_incumbent": "1 short phrase (max 80 chars) naming the likely existing IT/Telco/Cloud incumbent", '
                '"recommended_wedge": "1 concise solution title (max 120 chars) for the first executive discussion", '
                '"search_queries": ["3 targeted Google/News search queries to research this company IT & expansion triggers"]}'
            )
            parsed, _ = llm.generate_json(sys_prompt, usr_prompt, user_creds=user_creds)
            if parsed and isinstance(parsed.get("company_name"), str) and isinstance(parsed.get("business_model"), str):
                try:
                    return CompanyProfile(
                        company_name=str(parsed.get("company_name") or company_name).strip()[:160],
                        inferred_industry=str(parsed.get("inferred_industry") or matched_industry).strip()[:120],
                        business_model=str(parsed.get("business_model") or deterministic.business_model).strip()[:600],
                        strategic_priorities=[str(x).strip() for x in (parsed.get("strategic_priorities") or deterministic.strategic_priorities)][:4],
                        regulatory_context=[str(x).strip() for x in (parsed.get("regulatory_context") or deterministic.regulatory_context)][:4],
                        likely_incumbent=str(parsed.get("likely_incumbent") or deterministic.likely_incumbent).strip()[:180],
                        recommended_wedge=str(parsed.get("recommended_wedge") or wedge).strip()[:220],
                        search_queries=[str(x).strip() for x in (parsed.get("search_queries") or queries)][:3],
                    )
                except Exception:
                    pass

    return deterministic


# ==============================================================================
# ENTERPRISE KYC & CORPORATE INTELLIGENCE ENGINE (v3.0)
# ==============================================================================
KNOWN_ENTITY_KYC: list[tuple[tuple[str, ...], dict[str, Any]]] = [
    (
        ("bank mandiri", "mandiri"),
        {
            "legal_entity": "PT Bank Mandiri (Persero) Tbk",
            "ownership_status": "BUMN · IDX Listed (State-Owned Tier-1 Bank)",
            "stock_ticker": "IDX: BMRI",
            "headquarters": "Plaza Mandiri, Jl. Jend. Gatot Subroto, Jakarta Selatan",
            "operational_scale": "2.200+ Cabang · 39.000+ Karyawan · KBMI 4",
            "geographic_footprint": "Nasional (38 Provinsi) + 7 Kantor Cabang Luar Negeri",
            "estimated_it_spend_tier": "Tier-1 Strategic (> Rp 2,5 Triliun / thn)",
            "kyc_credit_risk": "Low Risk",
            "recommended_payment_terms": "Net 30–45 Days · Standard BUMN/Enterprise MSA (e-Procurement)",
            "npwp_nib_compliance_note": "Entitas BUMN Tbk terverifikasi PKP, NIB OSS, & tata kelola pengadaan LKPP/internal.",
            "capex_cycle": "Q3–Q4 RKAP Budgeting · Q1–Q2 Tender & Rollout",
            "installed_tech_stack": ["Core Banking (Livin'/Kopra)", "Multi-Cloud Hybrid", "MPLS Multi-Carrier", "Enterprise SIEM/SOC", "SAP Finance"],
            "key_executives": ["Direktur Information Technology", "Direktur Keuangan & Strategi (CFO)", "SEVP CISO & Risk", "SVP Procurement & IT Vendor Mgmt"],
        },
    ),
    (
        ("bank bri", "rakyat indonesia", "bri"),
        {
            "legal_entity": "PT Bank Rakyat Indonesia (Persero) Tbk",
            "ownership_status": "BUMN · IDX Listed (KBMI 4)",
            "stock_ticker": "IDX: BBRI",
            "headquarters": "BRI Tower, Jl. Jend. Sudirman, Jakarta Pusat",
            "operational_scale": "7.500+ Unit/Cabang · 100.000+ Pekerja · BRILink Nasional",
            "geographic_footprint": "Seluruh Wilayah RI hingga Kecamatan/Desa + Regional Hubs",
            "estimated_it_spend_tier": "Tier-1 Strategic (> Rp 3,0 Triliun / thn)",
            "kyc_credit_risk": "Low Risk",
            "recommended_payment_terms": "Net 30–45 Days · Standard Enterprise MSA",
            "npwp_nib_compliance_note": "Entitas BUMN Tbk terverifikasi PKP & audit kepatuhan OJK/BPK.",
            "capex_cycle": "Q3–Q4 RKAP · Q1 Execution",
            "installed_tech_stack": ["BRISat & MPLS/SD-WAN", "BRImo Microservices", "Hybrid Tier-IV DC", "Managed Cyber Defense"],
            "key_executives": ["Direktur Digital & TI", "Direktur Keuangan", "SEVP Information Security", "VP Procurement"],
        },
    ),
    (
        ("bank bca", "central asia", "bca"),
        {
            "legal_entity": "PT Bank Central Asia Tbk",
            "ownership_status": "Private National Conglomerate · IDX Listed (KBMI 4)",
            "stock_ticker": "IDX: BBCA",
            "headquarters": "Menara BCA, Grand Indonesia, Jakarta Pusat",
            "operational_scale": "1.250+ Cabang · 27.000+ Karyawan · 30+ Juta Nasabah",
            "geographic_footprint": "Nasional (Kota Tier 1–3) + Multi-Region Active-Active DC",
            "estimated_it_spend_tier": "Tier-1 Strategic (> Rp 2,5 Triliun / thn)",
            "kyc_credit_risk": "Low Risk",
            "recommended_payment_terms": "Net 30 Days · Strict SLA Credit MSA",
            "npwp_nib_compliance_note": "Entitas Tbk swasta Tier-1 terverifikasi PKP & ISO 27001/POJK.",
            "capex_cycle": "Annual Tech Roadmap Review Q3 · Rolling Agile Procurement",
            "installed_tech_stack": ["High-Availability Mainframe/Core", "Private Cloud & DRC", "Redundant Fiber Backbone", "Zero Trust SOC"],
            "key_executives": ["Direktur TI & Operasional", "Direktur Keuangan", "EVP Enterprise Security", "VP Vendor Management"],
        },
    ),
    (
        ("april", "rge", "riau andalan"),
        {
            "legal_entity": "PT Riau Andalan Pulp and Paper (APRIL Group / RGE)",
            "ownership_status": "Private Global Conglomerate (Royal Golden Eagle Group)",
            "stock_ticker": "Private (RGE Group)",
            "headquarters": "Pangkalan Kerinci, Riau & Kantor Representatif Jakarta",
            "core_business": "Produsen pulp & kertas terintegrasi (PaperOne) serta serat viscose dengan rantai pasok hutan tanaman industri, pabrik raksasa di Riau, dan ekspor ke 70+ negara.",
            "operational_scale": "Integrated Mill & Estate · 9.000+ Karyawan · Kapasitas 2,8 Juta Ton Pulp & 1,15 Juta Ton Kertas/thn",
            "geographic_footprint": "Kompleks Pabrik Pangkalan Kerinci, Pelabuhan Buatan, Estate Riau & Ekspor Global",
            "estimated_it_spend_tier": "Tier-1 Industrial (Rp 250–600 Miliar / thn)",
            "kyc_credit_risk": "Low Risk",
            "recommended_payment_terms": "Net 45 Days · Kontrak MSA Grup (Mendukung Skema OpEx)",
            "npwp_nib_compliance_note": "Entitas industri besar terverifikasi NIB OSS, PKP, & standar audit keberlanjutan APRIL2030.",
            "capex_cycle": "Q4 Persetujuan CapEx Tahunan Pabrik · Q1–Q3 Implementasi Lapangan",
            "installed_tech_stack": ["SAP S/4HANA ERP", "Jaringan SCADA/OT Pabrik", "Wi-Fi Industri & Radio Trunking", "CCTV Keselamatan & Telemetri Armada"],
            "key_executives": ["CIO / Kepala TI Grup", "Direktur Operasional Pabrik (Mill Ops)", "VP Keuangan / Controller", "Kepala Pengadaan Korporasi"],
            "operational_challenges": [
                "Area pabrik dan perkebunan sangat luas sehingga jaringan Wi-Fi dan radio lama sering mengalami blank-spot.",
                "Kebutuhan pemantauan alat berat, sensor pabrik (OT), dan kamera keselamatan K3 secara real-time 24 jam.",
                "Target efisiensi energi dan pelaporan keberlanjutan APRIL2030 membutuhkan data lapangan yang akurat.",
            ],
        },
    ),
    (
        ("siloam",),
        {
            "legal_entity": "PT Siloam International Hospitals Tbk",
            "ownership_status": "Private Healthcare Group · IDX Listed",
            "stock_ticker": "IDX: SILO",
            "headquarters": "Karawaci, Tangerang, Banten",
            "operational_scale": "41+ Rumah Sakit · 15.000+ Tenaga Medis & Staf",
            "geographic_footprint": "23+ Kota di Seluruh Indonesia (Jawa, Sumatera, Kalimantan, Sulawesi, Bali, NTT)",
            "estimated_it_spend_tier": "Tier-1 Healthcare (Rp 180–350 Miliar / thn)",
            "kyc_credit_risk": "Low Risk",
            "recommended_payment_terms": "Net 30–45 Days · Multi-Site Managed OpEx MSA",
            "npwp_nib_compliance_note": "Entitas Tbk terverifikasi PKP, NIB RS, & kepatuhan SATUSEHAT Kemenkes / UU PDP.",
            "capex_cycle": "Q4 Budget Lock · Q1–Q2 Multi-Hospital Digital Rollout",
            "installed_tech_stack": ["Hospital SIMRS / EMR", "Radiology PACS Storage", "Multi-ISP Branch Links", "Backup & Anti-Ransomware"],
            "key_executives": ["Chief Information & Digital Officer", "Chief Financial Officer", "Head of Clinical IT & Security", "VP Central Procurement"],
        },
    ),
    (
        ("pertamina",),
        {
            "legal_entity": "PT Pertamina (Persero) & Subholding",
            "ownership_status": "BUMN Strategis Nasional (100% Negara)",
            "stock_ticker": "State-Owned (BUMN)",
            "headquarters": "Graha Pertamina, Jl. Medan Merdeka Timur, Jakarta Pusat",
            "operational_scale": "6 Subholding · Ratusan Kilang, Terminal BBM, Blok Hulu & 7.000+ SPBU",
            "geographic_footprint": "Nasional (Onshore/Offshore) + Aset Hulu Internasional",
            "estimated_it_spend_tier": "Tier-1 National (> Rp 2,0 Triliun / thn)",
            "kyc_credit_risk": "Low Risk",
            "recommended_payment_terms": "Net 45–60 Days · BUMN Subholding MSA & TKDN Audit",
            "npwp_nib_compliance_note": "BUMN Strategis — wajib kepatuhan TKDN, BSSN IIV, PKP, & registrasi Vendor MyPertamina/CIVD.",
            "capex_cycle": "Q3–Q4 RKAP · Q1–Q2 Pengadaan Berjenjang",
            "installed_tech_stack": ["SAP Enterprise & SCADA Migas", "Hybrid VSAT/Fiber/Private LTE", "Sovereign Data Center", "CSIRT / Managed SOC"],
            "key_executives": ["VP Enterprise IT / Subholding CIO", "Direktur Keuangan Subholding", "VP HSSE & Cyber Resilience", "VP SCM / Procurement"],
        },
    ),
    (
        ("bank nusantara",),
        {
            "legal_entity": "PT Bank Nusantara Digital Tbk (Synthetic Demo)",
            "ownership_status": "Public National Bank · IDX Listed (Synthetic KBMI 3)",
            "stock_ticker": "IDX: BNDI (Demo)",
            "headquarters": "Kawasan SCBD, Jakarta Selatan",
            "operational_scale": "180 Cabang · 6.400 Karyawan · 8,5 Juta Nasabah Digital",
            "geographic_footprint": "Nasional (26 Provinsi) + 2 Regional Data Center Jabodetabek/Surabaya",
            "estimated_it_spend_tier": "Tier-1 FSI (Rp 420 Miliar / thn)",
            "kyc_credit_risk": "Low Risk",
            "recommended_payment_terms": "Net 30–45 Days · Standard Enterprise MSA (OpEx MRC)",
            "npwp_nib_compliance_note": "Entitas perbankan Tbk terverifikasi PKP, NIB OSS, & diawasi OJK (POJK & UU PDP).",
            "capex_cycle": "Q3–Q4 RKAP · Q1 Modernisasi Core & Cabang",
            "installed_tech_stack": ["Core Banking Tier-III", "Legacy MPLS 180 Cabang", "Public Cloud Dev/Test", "On-Premises SIEM"],
            "key_executives": ["Chief Information Officer (CIO)", "Chief Financial Officer (CFO)", "Chief Information Security Officer (CISO)", "VP IT Procurement"],
        },
    ),
    (
        ("borneo energi",),
        {
            "legal_entity": "PT Borneo Energi Mineral Tbk (Synthetic Demo)",
            "ownership_status": "Private Mining Group · IDX Listed (Synthetic)",
            "stock_ticker": "IDX: BEMR (Demo)",
            "headquarters": "Jakarta Selatan · Site Operasional Kalimantan Timur",
            "operational_scale": "4 Pit Tambang + 2 Smelter · 4.800 Karyawan & Kontraktor",
            "geographic_footprint": "Kalimantan Timur (Kutai & Balikpapan Jetty) + HQ Jakarta",
            "estimated_it_spend_tier": "Upper Mid-Enterprise (Rp 160–280 Miliar / thn)",
            "kyc_credit_risk": "Low Risk",
            "recommended_payment_terms": "Net 45 Days · Managed Connectivity & Site SLA MSA",
            "npwp_nib_compliance_note": "Entitas pertambangan Tbk terverifikasi IUP/OSS, PKP, & standar pelaporan ESG global.",
            "capex_cycle": "Q4 Annual Mine Plan CapEx · Q1–Q2 Site Infrastructure",
            "installed_tech_stack": ["Satellite VSAT Legacy", "Fleet Dispatching & OT Sensors", "On-Premises ERP", "Remote Site CCTV"],
            "key_executives": ["VP Operations & Mine Tech", "Chief Financial Officer", "Head of IT Infrastructure", "VP Supply Chain & Procurement"],
        },
    ),
]


def infer_kyc_profile(
    profile: CompanyProfile,
    signals: list[dict[str, Any]],
    sites_estimate: int,
    is_tier1: bool,
    execution_mode: str = "free_python",
    user_creds: dict[str, str] | None = None,
    output_language: str = "id",
) -> KycProfile:
    """Build a deep Enterprise KYC & Corporate Intelligence Fact Sheet (Live AI runs FIRST when enabled!)."""
    kyc, _, _ = research_deep_kyc_and_signals(
        profile=profile,
        signals=signals,
        sites_estimate=sites_estimate,
        is_tier1=is_tier1,
        execution_mode=execution_mode,
        user_creds=user_creds,
        output_language=output_language,
    )
    return kyc


def research_deep_kyc_and_signals(
    profile: CompanyProfile,
    signals: list[dict[str, Any]],
    sites_estimate: int,
    is_tier1: bool,
    execution_mode: str = "free_python",
    user_creds: dict[str, str] | None = None,
    output_language: str = "id",
    db_context: str = "",
    strict_live: bool = False,
) -> tuple[KycProfile, list[dict[str, str]], dict[str, Any]]:
    """Run Live AI + Google Search Grounding FIRST for deep corporate KYC & verified strategic signals."""
    cname = profile.company_name
    low_name = cname.lower()

    # Build deterministic baseline (used ONLY as safe fallback if Free Mode or Live AI unavailable)
    deterministic_kyc: KycProfile | None = None
    for aliases, meta in KNOWN_ENTITY_KYC:
        if any(_has_keyword(low_name, a) or a in low_name for a in aliases):
            deterministic_kyc = KycProfile(
                **meta,
                regulatory_mandates=list(profile.regulatory_context)[:4],
            )
            break

    if deterministic_kyc is None:
        ind = profile.inferred_industry.lower()
        is_public = "tbk" in low_name or "persero" in low_name
        legal = cname if any(cname.lower().startswith(p) for p in ("pt ", "cv ", "rs ", "bank ", "kementerian ", "perum ")) else f"PT {cname}"
        if is_public and "tbk" not in legal.lower():
            legal = f"{legal} Tbk"

        ownership = (
            "BUMN / Entitas Publik"
            if ("persero" in low_name or "public" in ind or "bumn" in ind)
            else ("Perusahaan Terbuka (Tbk / BEI)" if is_public else ("Grup Korporasi Besar" if is_tier1 else "Perusahaan Enterprise Swasta"))
        )
        ticker = "Tercatat di BEI (IDX)" if is_public else "Perusahaan Tertutup (Non-Tbk)"

        if any(k in ind for k in ("bank", "fin")):
            hq = "Jakarta (Kawasan Keuangan Sudirman / SCBD)"
            scale_txt = f"~{sites_estimate}+ Kantor Cabang & Layanan Digital"
            geo = "Nasional (Multi-Regional) + Data Center Utama & Cadangan"
            it_tier = "Tier-1 Perbankan (Rp 250–800 Miliar / thn)" if is_tier1 else "Menengah (Rp 60–180 Miliar / thn)"
            stack = ["Core Banking", "Jaringan MPLS Cabang", "Hybrid Cloud / DRC", "Sistem Keamanan Siber"]
            capex = "Q3–Q4 Penyusunan RKAP · Q1–Q2 Eksekusi"
        elif any(k in ind for k in ("mining", "energi", "oil")):
            hq = "Jakarta · Lokasi Operasional Kalimantan / Sulawesi / Sumatera"
            scale_txt = f"{sites_estimate} Lokasi Tambang / Kilang / Smelter"
            geo = "Site Tambang Remote + Pelabuhan + Kantor Pusat Jakarta"
            it_tier = "Tier-1 Energi/Tambang (Rp 200–500 Miliar / thn)" if is_tier1 else "Menengah (Rp 50–150 Miliar / thn)"
            stack = ["VSAT / Radio Lama", "Sensor Alat Berat & SCADA", "ERP Korporasi (SAP)", "CCTV & Keselamatan Site"]
            capex = "Q4 Persetujuan CapEx Tahunan · Q1 Mobilisasi"
        elif any(k in ind for k in ("manufactur", "pulp", "industrial")):
            hq = "Kawasan Industri & Kantor Pusat Jakarta"
            scale_txt = f"{sites_estimate} Pabrik / Plant & Pusat Distribusi"
            geo = "Multi-Pabrik Domestik & Rantai Pasok Regional"
            it_tier = "Tier-1 Manufaktur (Rp 120–350 Miliar / thn)" if is_tier1 else "Menengah (Rp 35–100 Miliar / thn)"
            stack = ["ERP Manufaktur (SAP)", "Wi-Fi Industri & Jaringan Pabrik", "Sistem Gudang & Produksi", "Server Lokal"]
            capex = "Q4 Anggaran Tahunan Pabrik · Q1–Q3 Modernisasi"
        elif any(k in ind for k in ("health", "hospital")):
            hq = "Jabodetabek · Jaringan Rumah Sakit"
            scale_txt = f"{sites_estimate} Rumah Sakit / Klinik Terintegrasi"
            geo = "Multi-Kota di Indonesia"
            it_tier = "Enterprise Kesehatan (Rp 80–220 Miliar / thn)" if is_tier1 else "Regional (Rp 25–75 Miliar / thn)"
            stack = ["SIMRS / Rekam Medis Elektronik", "Penyimpanan Radiologi PACS", "Jaringan Antar-RS", "Backup Data Pasien"]
            capex = "Q4 RBA Tahunan · Q1 Implementasi"
        else:
            hq = "Jakarta (Pusat Bisnis Nasional)"
            scale_txt = f"~{sites_estimate}+ Lokasi Operasional & Cabang"
            geo = "Multi-Lokasi Nasional (Indonesia)"
            it_tier = "Enterprise Besar (Rp 150–400 Miliar / thn)" if is_tier1 else "Enterprise Menengah (Rp 30–100 Miliar / thn)"
            stack = ["ERP & Kolaborasi", "Jaringan Antar-Kantor", "Cloud / Server Lokal", "Firewall & Keamanan Data"]
            capex = "Q3–Q4 Anggaran Tahunan · Q1 Pengadaan"

        risk_rating: str = "Low Risk" if (is_public or is_tier1) else "Moderate Risk"
        payment_terms = (
            "Net 30–45 Hari · Kontrak Berlangganan Standar Korporasi"
            if risk_rating == "Low Risk"
            else "Net 30 Hari · Uang Muka / Garansi untuk Perangkat"
        )
        deterministic_kyc = KycProfile(
            legal_entity=legal,
            ownership_status=ownership,
            stock_ticker=ticker,
            headquarters=hq,
            core_business=profile.business_model,
            operational_scale=scale_txt,
            geographic_footprint=geo,
            estimated_it_spend_tier=it_tier,
            kyc_credit_risk=risk_rating,  # type: ignore[arg-type]
            recommended_payment_terms=payment_terms,
            npwp_nib_compliance_note=f"Perlu verifikasi NIB OSS, NPWP PKP, & akta perusahaan sebelum tanda tangan kontrak ({len(signals)} referensi terindeks).",
            capex_cycle=capex,
            installed_tech_stack=stack,
            key_executives=["Direktur TI / CIO", "Direktur Keuangan / CFO", "Kepala Keamanan & Operasional", "Kepala Pengadaan"],
            regulatory_mandates=list(profile.regulatory_context)[:4],
            operational_challenges=list(profile.strategic_priorities)[:3],
        )

    # LIVE BYOK AI RESEARCH FIRST (with Gemini Google Search Grounding + ALL DB Context for real up-to-date facts!)
    llm_meta: dict[str, Any] = {}
    if execution_mode == "live_byok":
        llm = LiveLLMClient()
        if not llm.is_live_ready(user_creds):
            if strict_live:
                raise RuntimeError("API Key BYOK belum tersimpan di tab API Keys. Tambahkan API Key Anda untuk menjalankan Riset AI Penuh.")
        else:
            lang_txt = (
                "Bahasa Indonesia bisnis yang sangat jelas, lugas, sederhana, dan langsung ke inti — hindari istilah konsultan yang berbelit-belit"
                if output_language == "id"
                else "Clear, direct executive English without buzzwords"
            )
            sig_snippet = "\n".join(
                f"- ({s.get('source_type', 'intel')}) {s.get('title', '')}: {str(s.get('excerpt', ''))[:240]}"
                for s in signals[:8]
            )
            sys_prompt = (
                "Kamu adalah Principal Enterprise Solution Architect & Analis Korporasi di Indonesia. "
                f"Riset perusahaan target secara akurat menggunakan pencarian web terbaru dan seluruh bahan dokumen/database yang diberikan. "
                f"Jawab HANYA dalam JSON valid menggunakan {lang_txt}."
            )
            usr_prompt = (
                f"Perusahaan Target: {cname}\n"
                f"Industri Awal: {profile.inferred_industry}\n"
                f"Fokus Solusi yang Dicari: {profile.recommended_wedge}\n\n"
                + (f"=== DATA & DOKUMEN KLIEN YANG SUDAH DIINPUT USER ===\n{sig_snippet}\n\n" if sig_snippet else "")
                + (f"=== MEMORI DATABASE & RIWAYAT PEMBELAJARAN ===\n{db_context[:2600]}\n\n" if db_context else "")
                + "Gunakan pencarian web terbaru + seluruh bahan di atas untuk menyusun profil KYC korporasi yang MENDALAM, NYATA, dan SPESIFIK "
                "untuk perusahaan ini (JANGAN generik!), serta 4 temuan/sinyal bisnis terbaru yang konkret (ekspansi pabrik/cabang, proyek digital/IT, target efisiensi, atau regulasi).\n"
                "Jawab HANYA dalam format JSON persis seperti berikut:\n"
                "{\n"
                '  "legal_entity": "Nama PT resmi lengkap & grup induknya",\n'
                '  "ownership_status": "Status kepemilikan (BUMN / Tbk / Grup Swasta / PMA) & pemegang saham utama",\n'
                '  "stock_ticker": "Kode saham IDX atau Private",\n'
                '  "headquarters": "Lokasi kantor pusat & lokasi operasi utama",\n'
                '  "core_business": "2 kalimat lugas tentang bisnis inti, produk utama, dan sumber pendapatan perusahaan ini",\n'
                '  "operational_scale": "Angka skala operasi nyata (jumlah pabrik/cabang, kapasitas produksi/aset, jumlah karyawan)",\n'
                '  "geographic_footprint": "Sebaran wilayah operasi di Indonesia & internasional",\n'
                '  "estimated_it_spend_tier": "Estimasi skala belanja IT tahunan dalam Rupiah yang realistis",\n'
                '  "kyc_credit_risk": "Low Risk | Moderate Risk | High Scrutiny",\n'
                '  "recommended_payment_terms": "Rekomendasi termin pembayaran (misal Net 30-45 Hari)",\n'
                '  "npwp_nib_compliance_note": "Catatan kesiapan legal/pengadaan/TKDN/kepatuhan sektor ini",\n'
                '  "capex_cycle": "Siklus penganggaran tahunan perusahaan",\n'
                '  "installed_tech_stack": ["4-5 teknologi IT/OT yang diketahui atau umum dipakai perusahaan ini"],\n'
                '  "key_executives": ["4 jabatan pengambil keputusan kunci di perusahaan ini"],\n'
                '  "regulatory_mandates": ["3 regulasi nyata yang mengikat bisnis perusahaan ini"],\n'
                '  "operational_challenges": ["3 tantangan operasional/IT nyata yang paling dirasakan perusahaan ini"],\n'
                '  "key_signals": [\n'
                '    {"title": "Judul temuan bisnis konkret (bukan menu website)", "excerpt": "2 kalimat fakta konkret & dampaknya ke kebutuhan IT/jaringan", "category": "expansion|financial|regulation|tech_stack|pain_point"}\n'
                '  ]\n'
                "}"
            )
            if strict_live:
                parsed, meta = llm.generate_json_strict(
                    sys_prompt,
                    usr_prompt,
                    user_creds=user_creds,
                    use_web_search=True,
                    max_tokens=4096,
                    temperature=0.25,
                )
            else:
                parsed, meta = llm.generate_json(
                    sys_prompt,
                    usr_prompt,
                    user_creds=user_creds,
                    use_web_search=True,
                    max_tokens=4096,
                )
            llm_meta = meta
            if parsed and isinstance(parsed.get("legal_entity"), str) and parsed.get("headquarters"):
                rk = str(parsed.get("kyc_credit_risk") or deterministic_kyc.kyc_credit_risk)
                if rk not in ("Low Risk", "Moderate Risk", "High Scrutiny"):
                    rk = "Moderate Risk"
                kyc_live = KycProfile(
                    legal_entity=str(parsed.get("legal_entity") or cname),
                    ownership_status=str(parsed.get("ownership_status") or "Perusahaan Enterprise"),
                    stock_ticker=str(parsed.get("stock_ticker") or "Private"),
                    headquarters=str(parsed.get("headquarters") or "Indonesia"),
                    core_business=str(parsed.get("core_business") or ""),
                    operational_scale=str(parsed.get("operational_scale") or ""),
                    geographic_footprint=str(parsed.get("geographic_footprint") or ""),
                    estimated_it_spend_tier=str(parsed.get("estimated_it_spend_tier") or ""),
                    kyc_credit_risk=rk,  # type: ignore[arg-type]
                    recommended_payment_terms=str(parsed.get("recommended_payment_terms") or "Net 30-45 Hari"),
                    npwp_nib_compliance_note=str(parsed.get("npwp_nib_compliance_note") or ""),
                    capex_cycle=str(parsed.get("capex_cycle") or "Q4 Annual CapEx Approval"),
                    installed_tech_stack=[str(x) for x in (parsed.get("installed_tech_stack") or [])][:5],
                    key_executives=[str(x) for x in (parsed.get("key_executives") or [])][:4],
                    regulatory_mandates=[str(x) for x in (parsed.get("regulatory_mandates") or [])][:4],
                    operational_challenges=[str(x) for x in (parsed.get("operational_challenges") or [])][:4],
                )
                raw_sigs = parsed.get("key_signals")
                live_sigs: list[dict[str, str]] = []
                if isinstance(raw_sigs, list):
                    for item in raw_sigs[:4]:
                        if isinstance(item, dict) and item.get("title") and item.get("excerpt"):
                            live_sigs.append(
                                {
                                    "title": str(item["title"])[:140],
                                    "excerpt": str(item["excerpt"])[:320],
                                    "category": str(item.get("category") or "expansion"),
                                }
                            )
                return kyc_live, live_sigs, llm_meta
            if strict_live:
                raise RuntimeError("Live AI tidak mengembalikan data KYC yang lengkap. Silakan coba lagi atau periksa model di API Keys.")

    return deterministic_kyc, [], llm_meta


def research_seller_company(
    company_name: str,
    website_url: str = "",
    notes: str = "",
    user_creds: dict[str, str] | None = None,
) -> dict[str, Any]:
    """AI Auto-Research for `My Company`: user types their employer's name -> AI fills profile + starter SKUs."""
    cname = company_name.strip()
    llm = LiveLLMClient()
    if not llm.is_live_ready(user_creds):
        raise RuntimeError("Tambahkan API Key Anda di tab API Keys terlebih dahulu untuk menggunakan AI Auto-Research.")

    sys_prompt = (
        "Kamu adalah Principal Enterprise Solution Architect di Indonesia. "
        "Riset perusahaan tempat pengguna bekerja menggunakan pencarian web terbaru dan pengetahuan mendalam B2B Indonesia. "
        "Susun profil perusahaan yang akurat, lugas, dalam Bahasa Indonesia bisnis yang jelas (tanpa jargon berlebihan), "
        "serta sarankan 5 produk/layanan enterprise B2B unggulan yang paling relevan dengan perusahaan tersebut lengkap dengan estimasi harga pasar B2B Indonesia yang wajar dalam Rupiah. "
        "Jawab HANYA dalam JSON valid."
    )
    usr_prompt = (
        f"Nama Perusahaan Tempat Bekerja: {cname}\n"
        f"Website (opsional): {website_url.strip() or 'Cari otomatis di web'}\n"
        f"Catatan Tambahan User (opsional): {notes.strip() or 'Tidak ada'}\n\n"
        "Kembalikan JSON persis seperti struktur ini:\n"
        "{\n"
        '  "company_name": "Nama resmi perusahaan",\n'
        '  "business_unit": "Nama divisi/unit B2B Enterprise utama (misal: Enterprise Solutions & ICT / B2B Digital Services)",\n'
        '  "tagline": "1 kalimat jelas posisi nilai perusahaan untuk klien korporasi",\n'
        '  "certifications_sla": "Ringkasan sertifikasi & SLA utama (misal: ISO 27001, Tier-III/IV DC, SLA 99.95%)",\n'
        '  "presenter_team": "Nama tim presentasi yang natural (misal: Tim Enterprise Solution [Nama Perusahaan])",\n'
        '  "core_offerings": ["5-6 lini produk & layanan B2B utama yang benar-benar dijual perusahaan ini"],\n'
        '  "key_differentiators": ["4 keunggulan kompetitif nyata mengapa korporasi memilih perusahaan ini"],\n'
        '  "suggested_catalog": [\n'
        '    {\n'
        '      "service_id": "Kode SKU ringkas (misal: SKU-CONN-01)",\n'
        '      "name": "Nama produk/layanan B2B konkret perusahaan ini",\n'
        '      "treatment": "Connectivity | Cloud & DC | ICT Service | License Software | Hardware / CPE",\n'
        '      "billing_model": "OTC+MRC | MRC | ARC | One-Time",\n'
        '      "uom": "Satuan wajar (misal: Site / Bulan, Klaster / Bulan, Mbps / Bulan, Tenant / Bulan, Unit)",\n'
        '      "otc_idr": 25000000,\n'
        '      "mrc_idr": 15000000,\n'
        '      "margin_pct": 38,\n'
        '      "notes": "1 kalimat cakupan layanan & target industri"\n'
        '    }\n'
        '  ]\n'
        "}"
    )
    parsed, meta = llm.generate_json_strict(
        sys_prompt,
        usr_prompt,
        user_creds=user_creds,
        use_web_search=True,
        max_tokens=4096,
        temperature=0.25,
    )

    profile = SellerCompanyProfile(
        company_name=str(parsed.get("company_name") or cname).strip(),
        business_unit=str(parsed.get("business_unit") or "Enterprise Solutions").strip(),
        tagline=str(parsed.get("tagline") or "").strip(),
        core_offerings=[str(x).strip() for x in (parsed.get("core_offerings") or []) if str(x).strip()][:10],
        key_differentiators=[str(x).strip() for x in (parsed.get("key_differentiators") or []) if str(x).strip()][:8],
        certifications_sla=str(parsed.get("certifications_sla") or "ISO 27001 · SLA 99.95%").strip(),
        presenter_team=str(parsed.get("presenter_team") or f"Tim Enterprise Solution {cname}").strip(),
    )

    valid_treatments = {"Connectivity", "Cloud & DC", "ICT Service", "License Software", "Hardware / CPE"}
    suggested_catalog: list[dict[str, Any]] = []
    for idx, item in enumerate((parsed.get("suggested_catalog") or [])[:8], start=1):
        if not isinstance(item, dict) or not item.get("name"):
            continue
        tr = str(item.get("treatment") or "ICT Service")
        if tr not in valid_treatments:
            tr = "ICT Service"
        suggested_catalog.append(
            {
                "service_id": str(item.get("service_id") or f"SKU-{tr[:3].upper()}-0{idx}")[:24],
                "name": str(item["name"])[:140],
                "treatment": tr,
                "billing_model": str(item.get("billing_model") or "OTC+MRC")[:20],
                "uom": str(item.get("uom") or "Unit / Bulan")[:40],
                "otc_idr": max(0.0, float(item.get("otc_idr") or 0)),
                "mrc_idr": max(0.0, float(item.get("mrc_idr") or 0)),
                "margin_pct": max(5.0, min(85.0, float(item.get("margin_pct") or 38))),
                "notes": str(item.get("notes") or "")[:200],
            }
        )

    return {
        "seller_profile": profile.model_dump(),
        "suggested_catalog": suggested_catalog,
        "model_used": f"{meta.get('provider', 'byok')}:{meta.get('model', 'live')}",
        "grounded_search": bool(meta.get("grounded_search")),
        "grounding_sources": meta.get("grounding_sources") or [],
    }
