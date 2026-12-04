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
        return {"label": "High Efficiency", "tone": "good"}
    if gmv_per_hour >= benchmark * 0.7:
        return {"label": "Moderate", "tone": "warn"}
    return {"label": "Needs Boost", "tone": "bad"}


def classify_brand_quadrants(brands: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Classifies brands into 4 operational quadrants using median Live Hours (X)
    and median GMV/Hour (Y). Mutates each brand dict with quadrant, verdict, and mitigation.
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
            label = "No Broadcast"
            tone = "muted"
            mitigation = "Belum ada jam live pada periode ini — jadwalkan sesi uji coba."
        elif hrs >= med_hours and gmv_hr >= med_gmv_hr:
            q = "star"
            label = "Scale Up"
            tone = "good"
            mitigation = "Pertahankan intensitas jam tayang, amankan stok hero SKU, dan dukung dengan live ads di peak hour."
        elif hrs < med_hours and gmv_hr >= med_gmv_hr:
            q = "hidden_gem"
            label = "Hidden Gem"
            tone = "info"
            mitigation = f"Efisiensi tinggi ({fmt_rp(gmv_hr)}/jam) dengan durasi baru {hrs:.1f}h — tambah +2–3 jam/hari untuk scale GMV."
        elif hrs >= med_hours and gmv_hr < med_gmv_hr:
            q = "fatigue"
            label = "Over-broadcast"
            tone = "warn"
            mitigation = "Durasi panjang tapi GMV/jam di bawah median — pangkas slot sepi, rotasi host, dan segarkan promo/bundle."
        else:
            q = "needs_review"
            label = "Needs Review"
            tone = "bad"
            mitigation = "Evaluasi product-market fit di live, perbaiki hook 30 detik pertama, serta siapkan flash voucher eksklusif live."

        # Override warning badge if severe cancellation leakage exists
        if gross_orders >= 20 and cancel_pct > CANCEL_ALERT_PCT:
            mitigation = (
                f"Waspada cancel rate {cancel_pct:.1f}%! Audit order COD & verifikasi stok sebelum tambah traffic. "
                + mitigation
            )

        b["quadrant"] = q
        b["verdict_label"] = label
        b["verdict_tone"] = tone
        b["mitigation"] = mitigation
        if hrs > 0:
            counts[q] += 1

    return {
        "median_hours": round(med_hours, 2),
        "median_gmv_per_hour": round(med_gmv_hr, 2),
        "counts": counts,
        "quadrant_notes": {
            "star": {
                "title": "Stars / Scale Up",
                "desc": "Jam tinggi & GMV/Jam tinggi",
                "mitigation": "Jaga konsistensi host utama, siapkan stok & bundling eksklusif.",
            },
            "hidden_gem": {
                "title": "Hidden Gems",
                "desc": "Jam rendah, tapi GMV/Jam tinggi",
                "mitigation": "Prioritas utama penambahan jam tayang & slot prime-time.",
            },
            "fatigue": {
                "title": "Over-broadcast",
                "desc": "Jam tinggi, tapi GMV/Jam rendah",
                "mitigation": "Trim jam sepi, evaluasi skrip & rotasi host agar tidak fatigue.",
            },
            "needs_review": {
                "title": "Needs Review",
                "desc": "Jam rendah & GMV/Jam rendah",
                "mitigation": "Audit SKU keranjang kuning, thumbnail/hook, dan promo pancingan.",
            },
        },
    }


def build_executive_verdicts(
    kpi: dict[str, Any],
    platforms: list[dict[str, Any]],
    brands: list[dict[str, Any]],
    dow_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Generates 4 structured narrative Verdict + Mitigation cards for Tab Summary."""
    cards: list[dict[str, Any]] = []

    if kpi.get("total_gmv", 0) <= 0 and kpi.get("total_hours", 0) <= 0:
        return [
            {
                "category": "No Data",
                "tone": "muted",
                "icon": "bi-info-circle",
                "title": "Belum Ada Aktivitas Livestream",
                "verdict": "Tidak ditemukan sesi livestream pada kombinasi filter brand, platform, dan rentang tanggal yang dipilih.",
                "mitigation": "Perluas rentang tanggal atau reset filter platform/brand untuk melihat histori performa.",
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
        cards.append(
            {
                "category": "Scale Opportunity",
                "tone": "good",
                "icon": "bi-rocket-takeoff",
                "title": f"Hidden Gem: {gem['brand']}",
                "verdict": (
                    f"{gem['brand']} mencetak {fmt_rp(gem['gmv_per_hour'])}/jam (GPM {fmt_rp(gem['gpm'])}) "
                    f"meski baru tayang {gem['live_hours']:.1f} jam."
                ),
                "mitigation": (
                    f"Tambah +2–3 jam live/hari pada slot prime-time untuk {gem['brand']} dan alokasikan "
                    f"co-host agar volume GMV naik tanpa menurunkan efisiensi."
                ),
                "target_brand": gem["brand"],
            }
        )
    elif stars:
        top = stars[0]
        cards.append(
            {
                "category": "Core Growth Driver",
                "tone": "good",
                "icon": "bi-trophy",
                "title": f"Top Performer: {top['brand']}",
                "verdict": (
                    f"{top['brand']} menyumbang {top['gmv_share_pct']:.1f}% total Live GMV ({fmt_rp(top['gmv'])}) "
                    f"dengan efisiensi {fmt_rp(top['gmv_per_hour'])}/jam."
                ),
                "mitigation": (
                    "Replikasi struktur rundown, pacing flash drop, dan bundling SKU dari "
                    f"{top['brand']} sebagai playbook ke brand tier-2."
                ),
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
        cards.append(
            {
                "category": "Channel Efficiency",
                "tone": "info" if diff_pct < 40 else "warn",
                "icon": "bi-columns-gap",
                "title": f"{leader['platform']} Unggul +{diff_pct:.0f}% GMV/Jam",
                "verdict": (
                    f"{leader['platform']} mencatat {fmt_rp(leader['gmv_per_hour'])}/jam (GPM {fmt_rp(leader['gpm'])}) "
                    f"vs {lagger['platform']} di {fmt_rp(lagger['gmv_per_hour'])}/jam."
                ),
                "mitigation": (
                    f"Di {lagger['platform']}, audit jam tayang sepi (trim slot GMV/jam terendah), "
                    f"pertajam voucher live eksklusif, dan uji format visual/hook baru."
                ),
            }
        )
    elif plat_map:
        only = next(iter(plat_map.values()))
        cards.append(
            {
                "category": "Platform Focus",
                "tone": "info",
                "icon": "bi-broadcast",
                "title": f"Fokus {only['platform']} Live",
                "verdict": (
                    f"{only['platform']} menghasilkan {fmt_rp(only['gmv'])} dalam {only['live_hours']:.1f} jam "
                    f"({fmt_rp(only['gmv_per_hour'])}/jam • GPM {fmt_rp(only['gpm'])})."
                ),
                "mitigation": "Bandingkan performa lintas platform dengan mengaktifkan 'All Platforms' untuk melihat potensi cross-channel.",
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
            title_txt = f"Leakage Alert: {worst['brand']} ({worst['cancel_rate_pct']:.1f}%)"
            verdict_txt = (
                f"Cancel rate portofolio {cancel_pct:.1f}% masih terkendali, namun {worst['brand']} "
                f"mencapai {worst['cancel_rate_pct']:.1f}% ({worst['gross_orders'] - worst['net_orders']:,} order batal)."
            )
            target_b = worst["brand"]
        else:
            title_txt = f"Cancellation Leakage ({cancel_pct:.1f}%)"
            verdict_txt = (
                f"Cancel rate portofolio tinggi di {cancel_pct:.1f}% "
                f"({kpi['gross_orders'] - kpi['net_orders']:,} dari {gross_orders:,} gross orders gagal jadi net)."
            )
            target_b = worst["brand"] if worst else None
        cards.append(
            {
                "category": "Order Leakage Alert",
                "tone": "bad",
                "icon": "bi-exclamation-triangle",
                "title": title_txt,
                "verdict": verdict_txt,
                "mitigation": (
                    "Audit proporsi pembayaran COD & over-claiming saat flash sale, aktifkan auto-chat reminder bayar, "
                    "dan pastikan stok varian terlaris sinkron sebelum live dimulai."
                ),
                "target_brand": target_b,
            }
        )
    else:
        cards.append(
            {
                "category": "Order Quality",
                "tone": "good" if cancel_pct <= CANCEL_WARN_PCT else "warn",
                "icon": "bi-shield-check",
                "title": f"Fulfillment Sehat ({kpi.get('net_order_rate_pct', 0):.1f}% Net)",
                "verdict": (
                    f"{kpi.get('net_orders', 0):,} net orders dari {gross_orders:,} gross orders "
                    f"(AOV {fmt_rp(kpi.get('aov', 0))} • {kpi.get('upt', 0):.2f} items/order)."
                ),
                "mitigation": (
                    "Kualitas order terjaga — dorong kenaikan AOV dengan paket bundling 2-in-1 / minimum spend voucher selama live."
                    if cancel_pct <= CANCEL_WARN_PCT
                    else "Cancel rate mendekati batas 15% — mulai pantau order COD dan akurasi klaim promo host."
                ),
            }
        )

    # 4. Funnel Bottleneck & Audience Stickiness Verdict
    ctr = kpi.get("weighted_ctr_pct", 0.0)
    ctor = kpi.get("weighted_ctor_pct", 0.0)
    watch_sec = kpi.get("avg_watch_sec", 0.0)

    if ctr >= TARGET_CTR_PCT and ctor < TARGET_CTOR_PCT:
        cards.append(
            {
                "category": "Funnel Bottleneck",
                "tone": "warn",
                "icon": "bi-funnel",
                "title": "Klik Tinggi, Closing Masih Lemah",
                "verdict": (
                    f"CTR kuat di {ctr:.2f}% (target ≥ {TARGET_CTR_PCT:.0f}%), tetapi CTOR masih {ctor:.2f}% "
                    f"(di bawah target {TARGET_CTOR_PCT:.0f}%)."
                ),
                "mitigation": (
                    "Audiens tertarik klik keranjang tapi ragu checkout — perkuat urgency (countdown voucher/stok terbatas), "
                    "jelaskan detail varian/harga lebih cepat, dan cek ongkir/voucher toko."
                ),
            }
        )
    elif ctr < TARGET_CTR_PCT:
        cards.append(
            {
                "category": "Funnel Bottleneck",
                "tone": "warn",
                "icon": "bi-cursor",
                "title": "Product Click (CTR) Di Bawah Benchmark",
                "verdict": (
                    f"Weighted CTR {ctr:.2f}% (target ≥ {TARGET_CTR_PCT:.0f}%) dengan rata-rata watch time "
                    f"{fmt_duration(watch_sec)}."
                ),
                "mitigation": (
                    "Perbaiki visual display produk di kamera, lakukan pin-product lebih sering setiap 3–5 menit, "
                    "dan perkuat call-to-action ke etalase keranjang kuning."
                ),
            }
        )
    else:
        # Both CTR and CTOR are on target -> highlight peak day or traffic scaling
        best_dow = max((d for d in dow_rows if d.get("avg_hours", 0) > 0), key=lambda x: x.get("gmv_per_hour", 0), default=None)
        dow_hint = (
            f" Hari paling efisien adalah {best_dow['day_name']} ({fmt_rp(best_dow['gmv_per_hour'])}/jam)."
            if best_dow
            else ""
        )
        cards.append(
            {
                "category": "Funnel Healthy",
                "tone": "good",
                "icon": "bi-graph-up-arrow",
                "title": "Funnel Siap Di-Scale Traffic",
                "verdict": (
                    f"CTR ({ctr:.2f}%) & CTOR ({ctor:.2f}%) di atas target dengan watch time {fmt_duration(watch_sec)}.{dow_hint}"
                ),
                "mitigation": (
                    "Konversi organik sudah solid — saatnya suntik traffic lewat Live Ads / GMV Max "
                    "di jam & hari puncak untuk memaksimalkan volume GMV."
                ),
            }
        )

    return cards


def diagnose_creators(
    creators: list[dict[str, Any]],
    period_days: int,
) -> dict[str, Any]:
    """
    Assigns diagnostic tag, verdict summary, and a 3-point actionable mitigation playbook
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
                "risk_tone": "muted",
                "verdict": "Belum ada aktivitas creator pada periode terpilih.",
                "mitigation": "Perluas rentang tanggal atau reset filter.",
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
            label = "Scale Candidate"
            tone = "info"
            verdict = (
                f"Efisiensi sangat baik ({fmt_rp(gmv_hr)}/jam • GPM {fmt_rp(gpm)}), namun baru aktif "
                f"{active_days}/{period_days} hari ({hrs:.1f} jam)."
            )
            mitigations = [
                f"Tambah frekuensi tayang dari {active_days} hari menjadi minimal {min(period_days, max(active_days + 2, int(round(period_days * 0.85))))} hari pada periode berikutnya.",
                "Jadwalkan akun ini di slot prime-time (12:00–14:00 & 19:00–22:00) dengan stok SKU hero penuh.",
                "Pertimbangkan dukungan Live Ads ringan untuk menguji batas skala traffic.",
            ]
        elif ctr >= TARGET_CTR_PCT and ctor < TARGET_CTOR_PCT:
            tag = "closing_issue"
            label = "Closing Issue"
            tone = "warn"
            verdict = (
                f"Minat klik produk tinggi (CTR {ctr:.2f}%), tapi konversi checkout rendah (CTOR {ctor:.2f}% < {TARGET_CTOR_PCT:.0f}%)."
            )
            mitigations = [
                "Latih host mempercepat skrip closing & teknik urgency (countdown voucher/batas stok) saat penonton klik etalase.",
                "Review daya saing harga, ketersediaan ukuran/varian populer, dan voucher live khusus keranjang kuning.",
                "Pasang banner promo/benefit utama yang selalu terlihat di frame agar keraguan pembeli cepat terjawab.",
            ]
        elif views >= med_views * 0.65 and (ctr < TARGET_CTR_PCT or watch_sec < 35.0):
            tag = "hook_issue"
            label = "Hook / Product Issue"
            tone = "warn"
            verdict = (
                f"Traffic masuk cukup ({views:,} views), tetapi retensi/klik lemah "
                f"(Watch Time {fmt_duration(watch_sec)}, CTR {ctr:.2f}%)."
            )
            mitigations = [
                "Perbaiki 30 detik hook visual & demo produk langsung (tunjukkan before/after atau manfaat utama, bukan sekadar ngobrol).",
                "Pin produk hero secara bergantian tiap 3–5 menit dan arahkan CTA eksplisit ke nomor etalase.",
                "Evaluasi pencahayaan, framing produk close-up, dan kualitas audio studio.",
            ]
        elif eng >= med_eng and gpm < med_gpm * 0.75 and gmv_hr < med_gmv_hr:
            tag = "low_monetization"
            label = "Low Monetization"
            tone = "warn"
            verdict = (
                f"Interaksi penonton ramai (Engagement {eng:.1f}%), tapi monetisasi masih tertinggal "
                f"(GPM {fmt_rp(gpm)} vs median {fmt_rp(med_gpm)})."
            )
            mitigations = [
                "Ubah interaksi komentar/Q&A menjadi jembatan hard-selling langsung ke keranjang kuning.",
                "Susun ulang urutan etalase: taruh produk high-conversion / entry-price di posisi 1–3 untuk memancing checkout pertama.",
                "Sisipkan flash drop / giveaway bersyarat checkout agar engagement berubah jadi transaksi.",
            ]
        elif gmv_hr >= med_gmv_hr and ctr >= TARGET_CTR_PCT and ctor >= TARGET_CTOR_PCT:
            tag = "top_performer"
            label = "Top Performer"
            tone = "good"
            verdict = (
                f"Performa unggul menyeluruh: {fmt_rp(gmv_hr)}/jam, GPM {fmt_rp(gpm)}, CTR {ctr:.2f}%, CTOR {ctor:.2f}%."
            )
            mitigations = [
                "Jadikan rekaman live akun ini sebagai benchmark pelatihan host lain.",
                "Jaga stamina host dengan rotasi co-host agar konsistensi performa tidak turun.",
                "Maksimalkan AOV lewat bundling eksklusif & upsell produk pelengkap saat traffic puncak.",
            ]
        else:
            tag = "needs_coaching"
            label = "Needs Coaching"
            tone = "bad"
            verdict = (
                f"Efisiensi ({fmt_rp(gmv_hr)}/jam) & GPM ({fmt_rp(gpm)}) masih di bawah median portofolio."
            )
            mitigations = [
                "Lakukan audit rekaman sesi terakhir bersama lead Social Commerce (cek tempo bicara, demo produk, & frekuensi CTA).",
                "Uji perubahan jadwal tayang ke hari/jam dengan performa terbaik di brand terkait.",
                "Gunakan produk pancingan (traffic driver) berharga terjangkau di 15 menit awal untuk memicu algoritma.",
            ]

        if gross_orders >= 15 and cancel_pct > CANCEL_ALERT_PCT:
            mitigations.append(
                f"Prioritas tambahan: Cancel rate akun ini mencapai {cancel_pct:.1f}% — review klaim promo host & transaksi COD."
            )

        c["diag_tag"] = tag
        c["diag_label"] = label
        c["diag_tone"] = tone
        c["diag_verdict"] = verdict
        c["mitigations"] = mitigations
        diag_counts[tag] += 1

    # Pareto / Concentration Risk (80/20)
    sorted_by_gmv = sorted(creators, key=lambda x: x.get("gmv", 0), reverse=True)
    total_gmv = sum(c.get("gmv", 0) for c in sorted_by_gmv)
    top3 = sorted_by_gmv[:3]
    top5 = sorted_by_gmv[:5]
    top3_share = (sum(c["gmv"] for c in top3) / total_gmv * 100) if total_gmv > 0 else 0.0
    top5_share = (sum(c["gmv"] for c in top5) / total_gmv * 100) if total_gmv > 0 else 0.0

    # How many creators make up 80% of GMV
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
        risk_label = "Small Portfolio"
        risk_tone = "info"
        p_verdict = f"Saat ini hanya terdapat {len(sorted_by_gmv)} akun aktif dalam filter terpilih."
        p_mitigation = "Pertimbangkan menambah akun pendamping / affiliate live untuk memperluas jangkauan."
    elif top3_share >= 70.0:
        risk_label = "High Dependency Risk"
        risk_tone = "bad"
        p_verdict = (
            f"Top 3 akun menyumbang {top3_share:.1f}% dari total Live GMV ({creators_for_80} akun = 80% GMV). "
            f"Risiko tinggi jika salah satu akun terkena pelanggaran/shadowban."
        )
        p_mitigation = (
            "Segera kembangkan akun tier-2 (terutama kategori Scale Candidate) & siapkan jadwal rotasi backup account."
        )
    elif top3_share >= 50.0:
        risk_label = "Moderate Concentration"
        risk_tone = "warn"
        p_verdict = (
            f"Top 3 akun menyumbang {top3_share:.1f}% total Live GMV ({creators_for_80} dari {len(sorted_by_gmv)} akun = 80% GMV)."
        )
        p_mitigation = (
            "Mulai tambah jam tayang & dukungan promo pada creator peringkat 4–8 agar kontribusi lebih merata."
        )
    else:
        risk_label = "Healthy Diversification"
        risk_tone = "good"
        p_verdict = (
            f"Distribusi GMV sehat: Top 3 akun menyumbang {top3_share:.1f}% total GMV "
            f"({creators_for_80} dari {len(sorted_by_gmv)} akun = 80% GMV)."
        )
        p_mitigation = "Pertahankan sebaran portofolio akun dan fokus pada peningkatan GPM rata-rata di seluruh akun."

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
            "risk_label": risk_label,
            "risk_tone": risk_tone,
            "verdict": p_verdict,
            "mitigation": p_mitigation,
        },
    }
