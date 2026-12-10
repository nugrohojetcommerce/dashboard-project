from __future__ import annotations

from statistics import median
from typing import Any


# Benchmark constants
TARGET_CTR_PCT = 10.0
TARGET_CTOR_PCT = 4.0
CANCEL_ALERT_PCT = 15.0
CANCEL_WARN_PCT = 10.0
WATCH_TIME_HEALTHY_SEC = 45.0


def fmt_rp(val: float) -> str:
    abs_v = abs(val)
    if abs_v >= 1_000_000_000:
        return f"Rp {val / 1_000_000_000:.2f}B"
    if abs_v >= 1_000_000:
        return f"Rp {val / 1_000_000:.1f}M"
    if abs_v >= 1_000:
        return f"Rp {val / 1_000:.0f}K"
    return f"Rp {val:,.0f}"


def fmt_duration(sec: float) -> str:
    sec_int = max(0, int(round(sec or 0)))
    mins, rem = divmod(sec_int, 60)
    if mins > 0:
        return f"{mins}m {rem:02d}s"
    return f"{rem}s"


def classify_efficiency_verdict(gmv_per_hour: float, benchmark: float = 500_000.0) -> dict[str, str]:
    if gmv_per_hour >= benchmark * 1.4:
        return {"label": "High Efficiency", "label_en": "High Efficiency", "label_id": "Efisiensi Tinggi", "tone": "good"}
    if gmv_per_hour >= benchmark * 0.7:
        return {"label": "Moderate", "label_en": "Moderate", "label_id": "Moderat", "tone": "warn"}
    return {"label": "Needs Boost", "label_en": "Needs Boost", "label_id": "Perlu Dorongan", "tone": "bad"}


def classify_brand_quadrants(brands: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Classifies brands into 4 operational quadrants using median Live Hours (X)
    and median GMV/Hour (Y). Mutates each brand dict with bilingual quadrant, verdict, and mitigation.
    """
    active = [b for b in brands if (b.get("live_hours") or 0) > 0]
    if not active:
        return {
            "median_hours": 0.0,
            "median_gmv_per_hour": 0.0,
            "counts": {"star": 0, "hidden_gem": 0, "fatigue": 0, "needs_review": 0},
            "quadrant_notes": {},
        }

    med_hours = float(median([b["live_hours"] for b in active]))
    med_gmv_hr = float(median([b["gmv_per_hour"] for b in active]))

    counts = {"star": 0, "hidden_gem": 0, "fatigue": 0, "needs_review": 0}

    for b in brands:
        hrs = b.get("live_hours", 0.0)
        gmv_hr = b.get("gmv_per_hour", 0.0)
        cancel_pct = b.get("cancel_rate_pct", 0.0)
        gross_orders = b.get("gross_orders", 0)

        if hrs <= 0:
            q = "needs_review"
            label_en, label_id = "No Broadcast", "Belum Tayang"
            tone = "muted"
            mit_id = "Belum ada jam live pada periode ini — jadwalkan sesi uji coba."
            mit_en = "No live broadcast hours recorded in this period — schedule a pilot session."
        elif hrs >= med_hours and gmv_hr >= med_gmv_hr:
            q = "star"
            label_en, label_id = "Scale Up", "Scale Up"
            tone = "good"
            mit_id = "Pertahankan intensitas jam tayang, amankan stok hero SKU, dan dukung dengan live ads di peak hour."
            mit_en = "Maintain broadcast intensity, secure hero SKU stock, and support peak hours with live ads."
        elif hrs < med_hours and gmv_hr >= med_gmv_hr:
            q = "hidden_gem"
            label_en, label_id = "Hidden Gem", "Hidden Gem"
            tone = "info"
            mit_id = f"Efisiensi tinggi ({fmt_rp(gmv_hr)}/jam) dengan durasi baru {hrs:.1f}h — tambah +2–3 jam/hari untuk scale GMV."
            mit_en = f"High efficiency ({fmt_rp(gmv_hr)}/hr) with only {hrs:.1f}h streamed — add +2–3 hrs/day to scale GMV."
        elif hrs >= med_hours and gmv_hr < med_gmv_hr:
            q = "fatigue"
            label_en, label_id = "Over-broadcast", "Over-broadcast"
            tone = "warn"
            mit_id = "Durasi panjang tapi GMV/jam di bawah median — pangkas slot sepi, rotasi host, dan segarkan promo/bundle."
            mit_en = "Long hours but below-median GMV/hr — trim low-traffic slots, rotate hosts, and refresh promos/bundles."
        else:
            q = "needs_review"
            label_en, label_id = "Needs Review", "Perlu Evaluasi"
            tone = "bad"
            mit_id = "Evaluasi product-market fit di live, perbaiki hook 30 detik pertama, serta siapkan flash voucher eksklusif live."
            mit_en = "Review live product-market fit, tighten the opening 30-second hook, and prepare live-exclusive flash vouchers."

        if gross_orders >= 20 and cancel_pct > CANCEL_ALERT_PCT:
            mit_id = (
                f"Waspada cancel rate {cancel_pct:.1f}%! Audit order COD & verifikasi stok sebelum tambah traffic. "
                + mit_id
            )
            mit_en = (
                f"High cancel rate alert ({cancel_pct:.1f}%)! Audit COD orders & verify stock before adding traffic. "
                + mit_en
            )

        b["quadrant"] = q
        b["verdict_label"] = label_en
        b["verdict_label_en"] = label_en
        b["verdict_label_id"] = label_id
        b["verdict_tone"] = tone
        b["mitigation"] = mit_id
        b["mitigation_id"] = mit_id
        b["mitigation_en"] = mit_en
        if hrs > 0:
            counts[q] += 1

    return {
        "median_hours": round(med_hours, 2),
        "median_gmv_per_hour": round(med_gmv_hr, 2),
        "counts": counts,
        "quadrant_notes": {
            "star": {
                "title": "Stars / Scale Up",
                "title_en": "Stars / Scale Up",
                "title_id": "Stars / Scale Up",
                "desc": "Jam tinggi & GMV/Jam tinggi",
                "desc_id": "Jam tinggi & GMV/Jam tinggi",
                "desc_en": "High hours & high GMV/Hour",
                "mitigation": "Jaga konsistensi host utama, siapkan stok & bundling eksklusif.",
                "mitigation_id": "Jaga konsistensi host utama, siapkan stok & bundling eksklusif.",
                "mitigation_en": "Maintain core host consistency, safeguard stock & exclusive bundles.",
            },
            "hidden_gem": {
                "title": "Hidden Gems",
                "title_en": "Hidden Gems",
                "title_id": "Hidden Gems",
                "desc": "Jam rendah, tapi GMV/Jam tinggi",
                "desc_id": "Jam rendah, tapi GMV/Jam tinggi",
                "desc_en": "Low hours, high GMV/Hour",
                "mitigation": "Prioritas utama penambahan jam tayang & slot prime-time.",
                "mitigation_id": "Prioritas utama penambahan jam tayang & slot prime-time.",
                "mitigation_en": "Top priority for expanding airtime & prime-time slots.",
            },
            "fatigue": {
                "title": "Over-broadcast",
                "title_en": "Over-broadcast",
                "title_id": "Over-broadcast",
                "desc": "Jam tinggi, tapi GMV/Jam rendah",
                "desc_id": "Jam tinggi, tapi GMV/Jam rendah",
                "desc_en": "High hours, low GMV/Hour",
                "mitigation": "Trim jam sepi, evaluasi skrip & rotasi host agar tidak fatigue.",
                "mitigation_id": "Trim jam sepi, evaluasi skrip & rotasi host agar tidak fatigue.",
                "mitigation_en": "Trim off-peak slots, refine scripts & rotate hosts to avoid fatigue.",
            },
            "needs_review": {
                "title": "Needs Review",
                "title_en": "Needs Review",
                "title_id": "Perlu Evaluasi",
                "desc": "Jam rendah & GMV/Jam rendah",
                "desc_id": "Jam rendah & GMV/Jam rendah",
                "desc_en": "Low hours & low GMV/Hour",
                "mitigation": "Audit SKU keranjang kuning, thumbnail/hook, dan promo pancingan.",
                "mitigation_id": "Audit SKU keranjang kuning, thumbnail/hook, dan promo pancingan.",
                "mitigation_en": "Audit pinned basket SKUs, hook/thumbnails, and entry promos.",
            },
        },
    }


def build_executive_verdicts(
    kpi: dict[str, Any],
    platforms: list[dict[str, Any]],
    brands: list[dict[str, Any]],
    dow_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Generates up to 4 structured bilingual Verdict + Mitigation cards for Tab Summary."""
    cards: list[dict[str, Any]] = []

    if kpi.get("total_gmv", 0) <= 0 and kpi.get("total_hours", 0) <= 0:
        return [
            {
                "category": "No Data",
                "category_en": "No Data",
                "category_id": "Tidak Ada Data",
                "tone": "muted",
                "icon": "bi-info-circle",
                "title": "Belum Ada Aktivitas Livestream",
                "title_id": "Belum Ada Aktivitas Livestream",
                "title_en": "No Livestream Activity Yet",
                "verdict": "Tidak ditemukan sesi livestream pada kombinasi filter brand, platform, dan rentang tanggal yang dipilih.",
                "verdict_id": "Tidak ditemukan sesi livestream pada kombinasi filter brand, platform, dan rentang tanggal yang dipilih.",
                "verdict_en": "No livestream sessions found for the selected brand, platform, and date range combination.",
                "mitigation": "Perluas rentang tanggal atau reset filter platform/brand untuk melihat histori performa.",
                "mitigation_id": "Perluas rentang tanggal atau reset filter platform/brand untuk melihat histori performa.",
                "mitigation_en": "Expand the date range or reset platform/brand filters to view historical performance.",
            }
        ]

    # 1. Scale Opportunity (Hidden Gem or Top Star)
    hidden_gems = sorted(
        [b for b in brands if b.get("quadrant") == "hidden_gem"],
        key=lambda x: x.get("gmv_per_hour", 0),
        reverse=True,
    )
    stars = sorted(
        [b for b in brands if b.get("quadrant") == "star"],
        key=lambda x: x.get("gmv", 0),
        reverse=True,
    )
    if hidden_gems:
        gem = hidden_gems[0]
        v_id = (
            f"{gem['brand']} mencetak {fmt_rp(gem['gmv_per_hour'])}/jam (GPM {fmt_rp(gem['gpm'])}) "
            f"meski baru tayang {gem['live_hours']:.1f} jam."
        )
        v_en = (
            f"{gem['brand']} delivers {fmt_rp(gem['gmv_per_hour'])}/hr (GPM {fmt_rp(gem['gpm'])}) "
            f"with only {gem['live_hours']:.1f} broadcast hours."
        )
        m_id = (
            f"Tambah +2–3 jam live/hari pada slot prime-time untuk {gem['brand']} dan alokasikan "
            f"co-host agar volume GMV naik tanpa menurunkan efisiensi."
        )
        m_en = (
            f"Add +2–3 prime-time live hours/day for {gem['brand']} and assign a co-host "
            f"to scale GMV volume without diluting hourly efficiency."
        )
        cards.append(
            {
                "category": "Scale Opportunity",
                "category_en": "Scale Opportunity",
                "category_id": "Peluang Scale Up",
                "tone": "good",
                "icon": "bi-rocket-takeoff",
                "title": f"Hidden Gem: {gem['brand']}",
                "title_en": f"Hidden Gem: {gem['brand']}",
                "title_id": f"Hidden Gem: {gem['brand']}",
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
                "target_brand": gem["brand"],
            }
        )
    elif stars:
        top = stars[0]
        v_id = (
            f"{top['brand']} menyumbang {top['gmv_share_pct']:.1f}% total Live GMV ({fmt_rp(top['gmv'])}) "
            f"dengan efisiensi {fmt_rp(top['gmv_per_hour'])}/jam."
        )
        v_en = (
            f"{top['brand']} contributes {top['gmv_share_pct']:.1f}% of total Live GMV ({fmt_rp(top['gmv'])}) "
            f"at {fmt_rp(top['gmv_per_hour'])}/hr efficiency."
        )
        m_id = (
            f"Replikasi struktur rundown, pacing flash drop, dan bundling SKU dari "
            f"{top['brand']} sebagai playbook ke brand tier-2."
        )
        m_en = (
            f"Replicate {top['brand']}'s rundown structure, flash-drop pacing, and SKU bundling "
            f"as a playbook for tier-2 brands."
        )
        cards.append(
            {
                "category": "Core Growth Driver",
                "category_en": "Core Growth Driver",
                "category_id": "Motor Pertumbuhan Utama",
                "tone": "good",
                "icon": "bi-trophy",
                "title": f"Top Performer: {top['brand']}",
                "title_en": f"Top Performer: {top['brand']}",
                "title_id": f"Top Performer: {top['brand']}",
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
                "target_brand": top["brand"],
            }
        )

    # 2. Channel / Platform Efficiency Verdict
    plat_map = {p["platform"]: p for p in platforms if p.get("live_hours", 0) > 0}
    if "Shopee" in plat_map and "TikTok" in plat_map:
        sh = plat_map["Shopee"]
        tt = plat_map["TikTok"]
        leader = sh if sh["gmv_per_hour"] >= tt["gmv_per_hour"] else tt
        lagger = tt if leader is sh else sh
        diff_pct = (
            ((leader["gmv_per_hour"] - lagger["gmv_per_hour"]) / lagger["gmv_per_hour"] * 100)
            if lagger["gmv_per_hour"] > 0
            else 0.0
        )
        t_id = f"{leader['platform']} Unggul +{diff_pct:.0f}% GMV/Jam"
        t_en = f"{leader['platform']} Leads +{diff_pct:.0f}% GMV/Hr"
        v_id = (
            f"{leader['platform']} mencatat {fmt_rp(leader['gmv_per_hour'])}/jam (GPM {fmt_rp(leader['gpm'])}) "
            f"vs {lagger['platform']} di {fmt_rp(lagger['gmv_per_hour'])}/jam."
        )
        v_en = (
            f"{leader['platform']} achieves {fmt_rp(leader['gmv_per_hour'])}/hr (GPM {fmt_rp(leader['gpm'])}) "
            f"vs {lagger['platform']} at {fmt_rp(lagger['gmv_per_hour'])}/hr."
        )
        m_id = (
            f"Di {lagger['platform']}, audit jam tayang sepi (trim slot GMV/jam terendah), "
            f"pertajam voucher live eksklusif, dan uji format visual/hook baru."
        )
        m_en = (
            f"On {lagger['platform']}, audit off-peak hours (trim lowest GMV/hr slots), "
            f"sharpen live-exclusive vouchers, and test fresh visual hooks."
        )
        cards.append(
            {
                "category": "Channel Efficiency",
                "category_en": "Channel Efficiency",
                "category_id": "Efisiensi Channel",
                "tone": "info" if diff_pct < 40 else "warn",
                "icon": "bi-columns-gap",
                "title": t_id,
                "title_id": t_id,
                "title_en": t_en,
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
            }
        )
    elif plat_map:
        only = next(iter(plat_map.values()))
        t_id = f"Fokus {only['platform']} Live"
        t_en = f"{only['platform']} Live Focus"
        v_id = (
            f"{only['platform']} menghasilkan {fmt_rp(only['gmv'])} dalam {only['live_hours']:.1f} jam "
            f"({fmt_rp(only['gmv_per_hour'])}/jam • GPM {fmt_rp(only['gpm'])})."
        )
        v_en = (
            f"{only['platform']} generated {fmt_rp(only['gmv'])} over {only['live_hours']:.1f} hours "
            f"({fmt_rp(only['gmv_per_hour'])}/hr • GPM {fmt_rp(only['gpm'])})."
        )
        m_id = "Bandingkan performa lintas platform dengan mengaktifkan 'All Platforms' untuk melihat potensi cross-channel."
        m_en = "Enable 'All Platforms' to compare cross-channel efficiency and uncover expansion upside."
        cards.append(
            {
                "category": "Platform Focus",
                "category_en": "Platform Focus",
                "category_id": "Fokus Platform",
                "tone": "info",
                "icon": "bi-broadcast",
                "title": t_id,
                "title_id": t_id,
                "title_en": t_en,
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
            }
        )

    # 3. Order Leakage & Fulfillment Verdict
    cancel_pct = kpi.get("cancel_rate_pct", 0.0)
    gross_orders = kpi.get("gross_orders", 0)
    leaky_brands = sorted(
        [b for b in brands if b.get("gross_orders", 0) >= 20 and b.get("cancel_rate_pct", 0) > CANCEL_WARN_PCT],
        key=lambda x: x.get("cancel_rate_pct", 0),
        reverse=True,
    )
    if gross_orders > 0 and (cancel_pct > CANCEL_ALERT_PCT or (leaky_brands and leaky_brands[0]["cancel_rate_pct"] > CANCEL_ALERT_PCT)):
        worst = leaky_brands[0] if leaky_brands else None
        if worst and cancel_pct <= CANCEL_ALERT_PCT:
            t_id = f"Leakage Alert: {worst['brand']} ({worst['cancel_rate_pct']:.1f}%)"
            t_en = t_id
            v_id = (
                f"Cancel rate portofolio {cancel_pct:.1f}% masih terkendali, namun {worst['brand']} "
                f"mencapai {worst['cancel_rate_pct']:.1f}% ({worst['gross_orders'] - worst['net_orders']:,} order batal)."
            )
            v_en = (
                f"Portfolio cancel rate ({cancel_pct:.1f}%) is controlled, but {worst['brand']} "
                f"hit {worst['cancel_rate_pct']:.1f}% ({worst['gross_orders'] - worst['net_orders']:,} cancelled orders)."
            )
            target_b = worst["brand"]
        else:
            t_id = f"Kebocoran Cancel ({cancel_pct:.1f}%)"
            t_en = f"Cancellation Leakage ({cancel_pct:.1f}%)"
            v_id = (
                f"Cancel rate portofolio tinggi di {cancel_pct:.1f}% "
                f"({kpi['gross_orders'] - kpi['net_orders']:,} dari {gross_orders:,} gross orders gagal jadi net)."
            )
            v_en = (
                f"Portfolio cancel rate is elevated at {cancel_pct:.1f}% "
                f"({kpi['gross_orders'] - kpi['net_orders']:,} of {gross_orders:,} gross orders failed to realize)."
            )
            target_b = worst["brand"] if worst else None
        m_id = (
            "Audit proporsi pembayaran COD & over-claiming saat flash sale, aktifkan auto-chat reminder bayar, "
            "dan pastikan stok varian terlaris sinkron sebelum live dimulai."
        )
        m_en = (
            "Audit COD payment mix & flash-sale over-claiming, enable payment reminder auto-chats, "
            "and sync top-variant stock levels before going live."
        )
        cards.append(
            {
                "category": "Order Leakage Alert",
                "category_en": "Order Leakage Alert",
                "category_id": "Peringatan Kebocoran Order",
                "tone": "bad",
                "icon": "bi-exclamation-triangle",
                "title": t_id,
                "title_id": t_id,
                "title_en": t_en,
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
                "target_brand": target_b,
            }
        )
    else:
        t_id = f"Fulfillment Sehat ({kpi.get('net_order_rate_pct', 0):.1f}% Net)"
        t_en = f"Healthy Fulfillment ({kpi.get('net_order_rate_pct', 0):.1f}% Net)"
        v_id = (
            f"{kpi.get('net_orders', 0):,} net orders dari {gross_orders:,} gross orders "
            f"(AOV {fmt_rp(kpi.get('aov', 0))} • {kpi.get('upt', 0):.2f} items/order)."
        )
        v_en = (
            f"{kpi.get('net_orders', 0):,} net orders out of {gross_orders:,} gross orders "
            f"(AOV {fmt_rp(kpi.get('aov', 0))} • {kpi.get('upt', 0):.2f} items/order)."
        )
        m_id = (
            "Kualitas order terjaga — dorong kenaikan AOV dengan paket bundling 2-in-1 / minimum spend voucher selama live."
            if cancel_pct <= CANCEL_WARN_PCT
            else "Cancel rate mendekati batas 15% — mulai pantau order COD dan akurasi klaim promo host."
        )
        m_en = (
            "Order quality is solid — lift AOV via 2-in-1 bundles or minimum-spend live vouchers."
            if cancel_pct <= CANCEL_WARN_PCT
            else "Cancel rate is approaching 15% — monitor COD orders and host promo accuracy."
        )
        cards.append(
            {
                "category": "Order Quality",
                "category_en": "Order Quality",
                "category_id": "Kualitas Order",
                "tone": "good" if cancel_pct <= CANCEL_WARN_PCT else "warn",
                "icon": "bi-shield-check",
                "title": t_id,
                "title_id": t_id,
                "title_en": t_en,
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
            }
        )

    # 4. Funnel Bottleneck & Audience Stickiness Verdict
    ctr = kpi.get("weighted_ctr_pct", 0.0)
    ctor = kpi.get("weighted_ctor_pct", 0.0)
    watch_sec = kpi.get("avg_watch_sec", 0.0)

    if ctr >= TARGET_CTR_PCT and ctor < TARGET_CTOR_PCT:
        v_id = (
            f"CTR kuat di {ctr:.2f}% (target ≥ {TARGET_CTR_PCT:.0f}%), tetapi CTOR masih {ctor:.2f}% "
            f"(di bawah target {TARGET_CTOR_PCT:.0f}%)."
        )
        v_en = (
            f"Strong CTR at {ctr:.2f}% (target ≥ {TARGET_CTR_PCT:.0f}%), but CTOR lags at {ctor:.2f}% "
            f"(below {TARGET_CTOR_PCT:.0f}% target)."
        )
        m_id = (
            "Audiens tertarik klik keranjang tapi ragu checkout — perkuat urgency (countdown voucher/stok terbatas), "
            "jelaskan detail varian/harga lebih cepat, dan cek ongkir/voucher toko."
        )
        m_en = (
            "Viewers click the basket but hesitate to checkout — add urgency (countdown vouchers/limited stock), "
            "clarify pricing & variants faster, and check store shipping vouchers."
        )
        cards.append(
            {
                "category": "Funnel Bottleneck",
                "category_en": "Funnel Bottleneck",
                "category_id": "Hambatan Funnel",
                "tone": "warn",
                "icon": "bi-funnel",
                "title": "Klik Tinggi, Closing Masih Lemah",
                "title_id": "Klik Tinggi, Closing Masih Lemah",
                "title_en": "High Clicks, Weak Checkout Closing",
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
            }
        )
    elif ctr < TARGET_CTR_PCT:
        v_id = (
            f"Weighted CTR {ctr:.2f}% (target ≥ {TARGET_CTR_PCT:.0f}%) dengan rata-rata watch time "
            f"{fmt_duration(watch_sec)}."
        )
        v_en = (
            f"Weighted CTR is {ctr:.2f}% (target ≥ {TARGET_CTR_PCT:.0f}%) with average watch time of "
            f"{fmt_duration(watch_sec)}."
        )
        m_id = (
            "Perbaiki visual display produk di kamera, lakukan pin-product lebih sering setiap 3–5 menit, "
            "dan perkuat call-to-action ke etalase keranjang kuning."
        )
        m_en = (
            "Upgrade on-camera product staging, re-pin hero items every 3–5 minutes, "
            "and sharpen explicit basket CTAs."
        )
        cards.append(
            {
                "category": "Funnel Bottleneck",
                "category_en": "Funnel Bottleneck",
                "category_id": "Hambatan Funnel",
                "tone": "warn",
                "icon": "bi-cursor",
                "title": "Product Click (CTR) Di Bawah Benchmark",
                "title_id": "Product Click (CTR) Di Bawah Benchmark",
                "title_en": "Product Click (CTR) Below Benchmark",
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
            }
        )
    else:
        best_dow = max((d for d in dow_rows if d.get("avg_hours", 0) > 0), key=lambda x: x.get("gmv_per_hour", 0), default=None)
        dow_hint_id = (
            f" Hari paling efisien adalah {best_dow['day_name']} ({fmt_rp(best_dow['gmv_per_hour'])}/jam)."
            if best_dow
            else ""
        )
        dow_hint_en = (
            f" Most efficient day is {best_dow.get('day_name_en') or best_dow['day_name']} ({fmt_rp(best_dow['gmv_per_hour'])}/hr)."
            if best_dow
            else ""
        )
        v_id = f"CTR ({ctr:.2f}%) & CTOR ({ctor:.2f}%) di atas target dengan watch time {fmt_duration(watch_sec)}.{dow_hint_id}"
        v_en = f"CTR ({ctr:.2f}%) & CTOR ({ctor:.2f}%) exceed benchmarks with {fmt_duration(watch_sec)} watch time.{dow_hint_en}"
        m_id = (
            "Konversi organik sudah solid — saatnya suntik traffic lewat Live Ads / GMV Max "
            "di jam & hari puncak untuk memaksimalkan volume GMV."
        )
        m_en = (
            "Organic conversion is strong — inject paid traffic via Live Ads / GMV Max "
            "during peak hours and days to maximize GMV scale."
        )
        cards.append(
            {
                "category": "Funnel Healthy",
                "category_en": "Funnel Healthy",
                "category_id": "Funnel Sehat",
                "tone": "good",
                "icon": "bi-graph-up-arrow",
                "title": "Funnel Siap Di-Scale Traffic",
                "title_id": "Funnel Siap Di-Scale Traffic",
                "title_en": "Funnel Ready for Traffic Scaling",
                "verdict": v_id,
                "verdict_id": v_id,
                "verdict_en": v_en,
                "mitigation": m_id,
                "mitigation_id": m_id,
                "mitigation_en": m_en,
            }
        )

    return cards


def diagnose_creators(
    creators: list[dict[str, Any]],
    period_days: int,
) -> dict[str, Any]:
    """
    Assigns bilingual diagnostic tag, verdict summary, and a 3-point actionable mitigation playbook
    to each creator, and computes Pareto concentration risk.
    """
    active = [c for c in creators if (c.get("live_hours") or 0) > 0]
    if not active:
        return {
            "medians": {},
            "diag_counts": {
                "all": len(creators),
                "top_performer": 0,
                "scale_candidate": 0,
                "hook_issue": 0,
                "closing_issue": 0,
                "low_monetization": 0,
                "needs_coaching": 0,
            },
            "pareto": {
                "top3_share_pct": 0.0,
                "top5_share_pct": 0.0,
                "top3_names": [],
                "risk_label": "No Data",
                "risk_label_en": "No Data",
                "risk_label_id": "Tidak Ada Data",
                "risk_tone": "muted",
                "verdict": "Belum ada aktivitas creator pada periode terpilih.",
                "verdict_id": "Belum ada aktivitas creator pada periode terpilih.",
                "verdict_en": "No creator activity recorded for the selected period.",
                "mitigation": "Perluas rentang tanggal atau reset filter.",
                "mitigation_id": "Perluas rentang tanggal atau reset filter.",
                "mitigation_en": "Expand the date range or reset filters.",
            },
        }

    med_gmv_hr = float(median([c["gmv_per_hour"] for c in active]))
    med_gpm = float(median([c["gpm"] for c in active]))
    med_hours = float(median([c["live_hours"] for c in active]))
    med_views = float(median([c["views"] for c in active]))
    med_eng = float(median([c["engagement_rate_pct"] for c in active]))

    diag_counts = {
        "all": len(creators),
        "top_performer": 0,
        "scale_candidate": 0,
        "hook_issue": 0,
        "closing_issue": 0,
        "low_monetization": 0,
        "needs_coaching": 0,
    }

    for c in creators:
        hrs = c.get("live_hours", 0.0)
        gmv_hr = c.get("gmv_per_hour", 0.0)
        gpm = c.get("gpm", 0.0)
        ctr = c.get("ctr_pct", 0.0)
        ctor = c.get("ctor_pct", 0.0)
        views = c.get("views", 0)
        watch_sec = c.get("avg_watch_sec", 0.0)
        eng = c.get("engagement_rate_pct", 0.0)
        active_days = c.get("active_days", 0)
        cancel_pct = c.get("cancel_rate_pct", 0.0)
        gross_orders = c.get("gross_orders", 0)

        low_utilization = (hrs < med_hours * 0.85) or (period_days >= 5 and active_days <= period_days * 0.6)

        if hrs > 0 and (gmv_hr >= med_gmv_hr or gpm >= med_gpm) and low_utilization:
            tag = "scale_candidate"
            label_en, label_id = "Scale Candidate", "Kandidat Scale Up"
            tone = "info"
            target_days = min(period_days, max(active_days + 2, int(round(period_days * 0.85))))
            v_id = (
                f"Efisiensi sangat baik ({fmt_rp(gmv_hr)}/jam • GPM {fmt_rp(gpm)}), namun baru aktif "
                f"{active_days}/{period_days} hari ({hrs:.1f} jam)."
            )
            v_en = (
                f"Strong efficiency ({fmt_rp(gmv_hr)}/hr • GPM {fmt_rp(gpm)}), but only active "
                f"{active_days}/{period_days} days ({hrs:.1f}h)."
            )
            mits_id = [
                f"Tambah frekuensi tayang dari {active_days} hari menjadi minimal {target_days} hari pada periode berikutnya.",
                "Jadwalkan akun ini di slot prime-time (12:00–14:00 & 19:00–22:00) dengan stok SKU hero penuh.",
                "Pertimbangkan dukungan Live Ads ringan untuk menguji batas skala traffic.",
            ]
            mits_en = [
                f"Increase streaming cadence from {active_days} days to at least {target_days} days next period.",
                "Schedule this account in prime-time slots (12:00–14:00 & 19:00–22:00) with full hero SKU stock.",
                "Test light Live Ads support to explore traffic scaling ceiling.",
            ]
        elif ctr >= TARGET_CTR_PCT and ctor < TARGET_CTOR_PCT:
            tag = "closing_issue"
            label_en, label_id = "Closing Issue", "Kendala Closing"
            tone = "warn"
            v_id = f"Minat klik produk tinggi (CTR {ctr:.2f}%), tapi konversi checkout rendah (CTOR {ctor:.2f}% < {TARGET_CTOR_PCT:.0f}%)."
            v_en = f"High product click interest (CTR {ctr:.2f}%), but checkout conversion lags (CTOR {ctor:.2f}% < {TARGET_CTOR_PCT:.0f}%)."
            mits_id = [
                "Latih host mempercepat skrip closing & teknik urgency (countdown voucher/batas stok) saat penonton klik etalase.",
                "Review daya saing harga, ketersediaan ukuran/varian populer, dan voucher live khusus keranjang kuning.",
                "Pasang banner promo/benefit utama yang selalu terlihat di frame agar keraguan pembeli cepat terjawab.",
            ]
            mits_en = [
                "Coach host on tighter closing scripts & urgency cues (voucher countdown / limited stock) when viewers click the basket.",
                "Review price competitiveness, popular variant availability, and basket-exclusive live vouchers.",
                "Keep a clear promo/value banner visible on screen to answer buyer objections instantly.",
            ]
        elif views >= med_views * 0.65 and (ctr < TARGET_CTR_PCT or watch_sec < 35.0):
            tag = "hook_issue"
            label_en, label_id = "Hook / Product Issue", "Kendala Hook / Produk"
            tone = "warn"
            v_id = f"Traffic masuk cukup ({views:,} views), tetapi retensi/klik lemah (Watch Time {fmt_duration(watch_sec)}, CTR {ctr:.2f}%)."
            v_en = f"Decent traffic volume ({views:,} views), but weak retention/clicks (Watch Time {fmt_duration(watch_sec)}, CTR {ctr:.2f}%)."
            mits_id = [
                "Perbaiki 30 detik hook visual & demo produk langsung (tunjukkan before/after atau manfaat utama, bukan sekadar ngobrol).",
                "Pin produk hero secara bergantian tiap 3–5 menit dan arahkan CTA eksplisit ke nomor etalase.",
                "Evaluasi pencahayaan, framing produk close-up, dan kualitas audio studio.",
            ]
            mits_en = [
                "Upgrade the opening 30-second visual hook & live product demo (show real benefits/before-after immediately).",
                "Rotate pinned hero SKUs every 3–5 minutes with explicit basket-number CTAs.",
                "Audit studio lighting, close-up product framing, and audio clarity.",
            ]
        elif eng >= med_eng and gpm < med_gpm * 0.75 and gmv_hr < med_gmv_hr:
            tag = "low_monetization"
            label_en, label_id = "Low Monetization", "Monetisasi Rendah"
            tone = "warn"
            v_id = f"Interaksi penonton ramai (Engagement {eng:.1f}%), tapi monetisasi masih tertinggal (GPM {fmt_rp(gpm)} vs median {fmt_rp(med_gpm)})."
            v_en = f"High audience engagement ({eng:.1f}%), yet monetization lags (GPM {fmt_rp(gpm)} vs median {fmt_rp(med_gpm)})."
            mits_id = [
                "Ubah interaksi komentar/Q&A menjadi jembatan hard-selling langsung ke keranjang kuning.",
                "Susun ulang urutan etalase: taruh produk high-conversion / entry-price di posisi 1–3 untuk memancing checkout pertama.",
                "Sisipkan flash drop / giveaway bersyarat checkout agar engagement berubah jadi transaksi.",
            ]
            mits_en = [
                "Bridge Q&A comments directly into basket CTAs and hard-selling transitions.",
                "Reorder the basket: place high-conversion / entry-price hero SKUs in slots 1–3 to trigger first checkouts.",
                "Add checkout-gated flash drops or giveaways to convert engagement into transactions.",
            ]
        elif gmv_hr >= med_gmv_hr and ctr >= TARGET_CTR_PCT and ctor >= TARGET_CTOR_PCT:
            tag = "top_performer"
            label_en, label_id = "Top Performer", "Top Performer"
            tone = "good"
            v_id = f"Performa unggul menyeluruh: {fmt_rp(gmv_hr)}/jam, GPM {fmt_rp(gpm)}, CTR {ctr:.2f}%, CTOR {ctor:.2f}%."
            v_en = f"All-around standout performance: {fmt_rp(gmv_hr)}/hr, GPM {fmt_rp(gpm)}, CTR {ctr:.2f}%, CTOR {ctor:.2f}%."
            mits_id = [
                "Jadikan rekaman live akun ini sebagai benchmark pelatihan host lain.",
                "Jaga stamina host dengan rotasi co-host agar konsistensi performa tidak turun.",
                "Maksimalkan AOV lewat bundling eksklusif & upsell produk pelengkap saat traffic puncak.",
            ]
            mits_en = [
                "Use this account's live recordings as a training benchmark for other hosts.",
                "Protect host stamina with co-host rotations to preserve consistent conversion.",
                "Grow AOV via exclusive bundles & complementary product upsells during traffic peaks.",
            ]
        else:
            tag = "needs_coaching"
            label_en, label_id = "Needs Coaching", "Perlu Coaching"
            tone = "bad"
            v_id = f"Efisiensi ({fmt_rp(gmv_hr)}/jam) & GPM ({fmt_rp(gpm)}) masih di bawah median portofolio."
            v_en = f"Efficiency ({fmt_rp(gmv_hr)}/hr) & GPM ({fmt_rp(gpm)}) trail the portfolio median."
            mits_id = [
                "Lakukan audit rekaman sesi terakhir bersama lead Social Commerce (cek tempo bicara, demo produk, & frekuensi CTA).",
                "Uji perubahan jadwal tayang ke hari/jam dengan performa terbaik di brand terkait.",
                "Gunakan produk pancingan (traffic driver) berharga terjangkau di 15 menit awal untuk memicu algoritma.",
            ]
            mits_en = [
                "Audit recent session recordings with the Social Commerce lead (check pacing, demos & CTA cadence).",
                "Shift broadcast slots to the brand's highest-performing days and hours.",
                "Lead the first 15 minutes with an accessible traffic-driver SKU to warm up the algorithm.",
            ]

        if gross_orders >= 15 and cancel_pct > CANCEL_ALERT_PCT:
            mits_id.append(
                f"Prioritas tambahan: Cancel rate akun ini mencapai {cancel_pct:.1f}% — review klaim promo host & transaksi COD."
            )
            mits_en.append(
                f"Additional priority: Account cancel rate hit {cancel_pct:.1f}% — review host promo claims & COD orders."
            )

        c["diag_tag"] = tag
        c["diag_label"] = label_en
        c["diag_label_en"] = label_en
        c["diag_label_id"] = label_id
        c["diag_tone"] = tone
        c["diag_verdict"] = v_id
        c["diag_verdict_id"] = v_id
        c["diag_verdict_en"] = v_en
        c["mitigations"] = mits_id
        c["mitigations_id"] = mits_id
        c["mitigations_en"] = mits_en
        diag_counts[tag] += 1

    # Pareto / Concentration Risk (80/20)
    sorted_by_gmv = sorted(creators, key=lambda x: x.get("gmv", 0), reverse=True)
    total_gmv = sum(c.get("gmv", 0) for c in sorted_by_gmv)
    top3 = sorted_by_gmv[:3]
    top5 = sorted_by_gmv[:5]
    top3_share = (sum(c["gmv"] for c in top3) / total_gmv * 100) if total_gmv > 0 else 0.0
    top5_share = (sum(c["gmv"] for c in top5) / total_gmv * 100) if total_gmv > 0 else 0.0

    cum = 0.0
    creators_for_80 = 0
    for c in sorted_by_gmv:
        if total_gmv <= 0:
            break
        cum += c["gmv"]
        creators_for_80 += 1
        if cum / total_gmv >= 0.8:
            break

    if len(sorted_by_gmv) <= 3:
        r_en, r_id = "Small Portfolio", "Portofolio Kecil"
        risk_tone = "info"
        pv_id = f"Saat ini hanya terdapat {len(sorted_by_gmv)} akun aktif dalam filter terpilih."
        pv_en = f"Currently only {len(sorted_by_gmv)} active accounts appear under the selected filters."
        pm_id = "Pertimbangkan menambah akun pendamping / affiliate live untuk memperluas jangkauan."
        pm_en = "Consider adding backup or affiliate live accounts to broaden reach."
    elif top3_share >= 70.0:
        r_en, r_id = "High Dependency Risk", "Risiko Ketergantungan Tinggi"
        risk_tone = "bad"
        pv_id = (
            f"Top 3 akun menyumbang {top3_share:.1f}% dari total Live GMV ({creators_for_80} akun = 80% GMV). "
            f"Risiko tinggi jika salah satu akun terkena pelanggaran/shadowban."
        )
        pv_en = (
            f"Top 3 accounts generate {top3_share:.1f}% of total Live GMV ({creators_for_80} accounts = 80% GMV). "
            f"High risk if any top account faces violations or shadowbans."
        )
        pm_id = "Segera kembangkan akun tier-2 (terutama kategori Scale Candidate) & siapkan jadwal rotasi backup account."
        pm_en = "Rapidly grow tier-2 accounts (especially Scale Candidates) & set up a backup account rotation schedule."
    elif top3_share >= 50.0:
        r_en, r_id = "Moderate Concentration", "Konsentrasi Moderat"
        risk_tone = "warn"
        pv_id = f"Top 3 akun menyumbang {top3_share:.1f}% total Live GMV ({creators_for_80} dari {len(sorted_by_gmv)} akun = 80% GMV)."
        pv_en = f"Top 3 accounts generate {top3_share:.1f}% of Live GMV ({creators_for_80} of {len(sorted_by_gmv)} accounts = 80% GMV)."
        pm_id = "Mulai tambah jam tayang & dukungan promo pada creator peringkat 4–8 agar kontribusi lebih merata."
        pm_en = "Expand airtime & promo backing for rank 4–8 creators to diversify contribution."
    else:
        r_en, r_id = "Healthy Diversification", "Diversifikasi Sehat"
        risk_tone = "good"
        pv_id = f"Distribusi GMV sehat: Top 3 akun menyumbang {top3_share:.1f}% total GMV ({creators_for_80} dari {len(sorted_by_gmv)} akun = 80% GMV)."
        pv_en = f"Healthy GMV distribution: Top 3 accounts make up {top3_share:.1f}% of total GMV ({creators_for_80} of {len(sorted_by_gmv)} accounts = 80% GMV)."
        pm_id = "Pertahankan sebaran portofolio akun dan fokus pada peningkatan GPM rata-rata di seluruh akun."
        pm_en = "Maintain balanced account diversification and focus on lifting average GPM across all hosts."

    return {
        "medians": {
            "gmv_per_hour": round(med_gmv_hr, 2),
            "gpm": round(med_gpm, 2),
            "live_hours": round(med_hours, 2),
            "views": round(med_views, 2),
            "engagement_rate_pct": round(med_eng, 2),
        },
        "diag_counts": diag_counts,
        "pareto": {
            "top3_share_pct": round(top3_share, 1),
            "top5_share_pct": round(top5_share, 1),
            "creators_for_80": creators_for_80,
            "total_creators": len(sorted_by_gmv),
            "top3_breakdown": [
                {
                    "creator_name": c["creator_name"],
                    "brand": c["brand"],
                    "platform": c["platform"],
                    "gmv": c["gmv"],
                    "share_pct": round((c["gmv"] / total_gmv * 100) if total_gmv > 0 else 0.0, 1),
                }
                for c in top3
            ],
            "risk_label": r_en,
            "risk_label_en": r_en,
            "risk_label_id": r_id,
            "risk_tone": risk_tone,
            "verdict": pv_id,
            "verdict_id": pv_id,
            "verdict_en": pv_en,
            "mitigation": pm_id,
            "mitigation_id": pm_id,
            "mitigation_en": pm_en,
        },
    }
