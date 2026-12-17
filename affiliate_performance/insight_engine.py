from __future__ import annotations

from statistics import median
from typing import Any


# Affiliate operational benchmarks
ROI_EXCELLENT = 20.0       # >= 20x GMV per Rp1 commission (<= 5% CPS)
ROI_HEALTHY = 12.0         # >= 12x GMV per Rp1 commission (<= 8.3% CPS)
REFUND_ALERT_PCT = 15.0    # >= 15% refund rate triggers alert
REFUND_WARN_PCT = 10.0     # >= 10% refund rate triggers watch
NEW_BUYER_STRONG_PCT = 45.0


def fmt_rp(val: float) -> str:
    abs_v = abs(val or 0.0)
    if abs_v >= 1_000_000_000:
        return f"Rp {val / 1_000_000_000:.2f}B"
    if abs_v >= 1_000_000:
        return f"Rp {val / 1_000_000:.1f}M"
    if abs_v >= 1_000:
        return f"Rp {val / 1_000:.0f}K"
    return f"Rp {val:,.0f}"


def classify_roi_verdict(roi: float) -> dict[str, str]:
    if roi >= ROI_EXCELLENT:
        return {"label": "High ROI", "label_en": "High ROI", "label_id": "ROI Tinggi", "tone": "good"}
    if roi >= ROI_HEALTHY:
        return {"label": "Healthy", "label_en": "Healthy", "label_id": "Sehat", "tone": "info"}
    if roi > 0:
        return {"label": "Tight Margin", "label_en": "Tight Margin", "label_id": "Margin Ketat", "tone": "warn"}
    return {"label": "No Data", "label_en": "No Data", "label_id": "Tidak Ada Data", "tone": "muted"}


def classify_brand_quadrants(brands: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Classifies brands into 4 operational quadrants using median Affiliate GMV (X)
    and median Affiliate ROI (Y). Mutates each brand dict with bilingual verdict & mitigation.
    """
    active = [b for b in brands if (b.get("gmv") or 0) > 0 and (b.get("roi") or 0) > 0]
    if not active:
        return {
            "median_gmv": 0.0,
            "median_roi": 0.0,
            "counts": {"star": 0, "efficient_gem": 0, "high_cost": 0, "needs_activation": 0},
            "quadrant_notes": {},
        }

    med_gmv = float(median([b["gmv"] for b in active]))
    med_roi = float(median([b["roi"] for b in active]))
    counts = {"star": 0, "efficient_gem": 0, "high_cost": 0, "needs_activation": 0}

    for b in brands:
        gmv = float(b.get("gmv") or 0.0)
        roi = float(b.get("roi") or 0.0)
        cps_pct = float(b.get("cps_pct") or 0.0)
        refund_pct = float(b.get("refund_rate_pct") or 0.0)

        if gmv <= 0:
            q = "needs_activation"
            label_en, label_id = "Inactive", "Belum Aktif"
            tone = "muted"
            mit_id = "Belum ada penjualan affiliate pada periode ini — buka Open Collab dan kirim sample ke micro-creator."
            mit_en = "No affiliate sales recorded in this period — activate Open Collab and seed samples to micro-creators."
        elif gmv >= med_gmv and roi >= med_roi:
            q = "star"
            label_en, label_id = "Scale Star", "Scale Star"
            tone = "good"
            mit_id = (
                f"Skala besar ({fmt_rp(gmv)}) dengan ROI unggul ({roi:.1f}x • CPS {cps_pct:.1f}%) — "
                f"kunci top affiliates dengan Target Collab eksklusif & jaga stok hero SKU."
            )
            mit_en = (
                f"Strong scale ({fmt_rp(gmv)}) at superior ROI ({roi:.1f}x • {cps_pct:.1f}% CPS) — "
                f"lock in top affiliates with exclusive Target Collabs and safeguard hero SKU inventory."
            )
        elif gmv < med_gmv and roi >= med_roi:
            q = "efficient_gem"
            label_en, label_id = "Efficient Gem", "Efficient Gem"
            tone = "info"
            mit_id = (
                f"ROI sangat efisien ({roi:.1f}x • CPS {cps_pct:.1f}%) tapi volume baru {fmt_rp(gmv)} — "
                f"perbanyak rekrutmen creator baru & dorong Open Collab + sample seeding."
            )
            mit_en = (
                f"Highly efficient ROI ({roi:.1f}x • {cps_pct:.1f}% CPS) with modest volume ({fmt_rp(gmv)}) — "
                f"expand creator recruitment and accelerate Open Collab + sample seeding."
            )
        elif gmv >= med_gmv and roi < med_roi:
            q = "high_cost"
            label_en, label_id = "High-Cost Volume", "Biaya Komisi Tinggi"
            tone = "warn"
            mit_id = (
                f"GMV besar ({fmt_rp(gmv)}) namun ROI di bawah median ({roi:.1f}x • CPS {cps_pct:.1f}%) — "
                f"audit tier komisi Target Collab dan geser sebagian SKU ke rate berjenjang."
            )
            mit_en = (
                f"High GMV ({fmt_rp(gmv)}) but below-median ROI ({roi:.1f}x • {cps_pct:.1f}% CPS) — "
                f"audit Target Collab commission tiers and shift SKUs toward tiered commission rates."
            )
        else:
            q = "needs_activation"
            label_en, label_id = "Needs Activation", "Perlu Aktivasi"
            tone = "bad"
            mit_id = (
                f"Skala ({fmt_rp(gmv)}) dan ROI ({roi:.1f}x) masih di bawah median — "
                f"evaluasi daya saing harga, persentase komisi entry-SKU, dan kirim sample ke creator kategori relevan."
            )
            mit_en = (
                f"Both scale ({fmt_rp(gmv)}) and ROI ({roi:.1f}x) trail median — "
                f"review price competitiveness, entry-SKU commission rates, and seed samples to category-fit creators."
            )

        if refund_pct >= REFUND_ALERT_PCT and gmv > 0:
            mit_id = f"Waspada refund rate TikTok {refund_pct:.1f}%! Audit klaim konten affiliate. " + mit_id
            mit_en = f"Alert: TikTok refund rate hit {refund_pct:.1f}%! Audit affiliate content claims. " + mit_en

        b["quadrant"] = q
        b["verdict_label"] = label_en
        b["verdict_label_en"] = label_en
        b["verdict_label_id"] = label_id
        b["verdict_tone"] = tone
        b["mitigation_id"] = mit_id
        b["mitigation_en"] = mit_en
        if gmv > 0:
            counts[q] += 1

    return {
        "median_gmv": round(med_gmv, 2),
        "median_roi": round(med_roi, 2),
        "counts": counts,
        "quadrant_notes": {
            "star": {
                "title_en": "Scale Stars",
                "title_id": "Scale Stars",
                "desc_en": "High GMV & High ROI",
                "desc_id": "GMV tinggi & ROI tinggi",
                "mitigation_en": "Retain top affiliates, secure hero stock & run campaign boosts.",
                "mitigation_id": "Pertahankan top affiliates, amankan stok hero & jalankan boost kampanye.",
            },
            "efficient_gem": {
                "title_en": "Efficient Gems",
                "title_id": "Efficient Gems",
                "desc_en": "Lower GMV, High ROI",
                "desc_id": "GMV kecil, tapi ROI tinggi",
                "mitigation_en": "Top priority for creator recruitment, seeding & Open Collab expansion.",
                "mitigation_id": "Prioritas utama rekrutmen creator, seeding sample & ekspansi Open Collab.",
            },
            "high_cost": {
                "title_en": "High-Cost Volume",
                "title_id": "Biaya Komisi Tinggi",
                "desc_en": "High GMV, Lower ROI",
                "desc_id": "GMV tinggi, tapi ROI rendah",
                "mitigation_en": "Review Target Collab rates & rebalance commission tiers.",
                "mitigation_id": "Audit rate Target Collab & seimbangkan kembali tier komisi.",
            },
            "needs_activation": {
                "title_en": "Needs Activation",
                "title_id": "Perlu Aktivasi",
                "desc_en": "Lower GMV & Lower ROI",
                "desc_id": "GMV rendah & ROI rendah",
                "mitigation_en": "Refresh hero product offer, commission hook & creator brief.",
                "mitigation_id": "Segarkan penawaran hero SKU, daya tarik komisi & brief creator.",
            },
        },
    }


def build_executive_verdicts(
    kpi: dict[str, Any],
    platform_split: list[dict[str, Any]],
    tiktok_mech: dict[str, Any],
    shopee_mech: dict[str, Any],
    brands: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Generates up to 4 structured bilingual Editorial Graphic Verdict + Mitigation cards for Tab 1 Summary."""
    if (kpi.get("total_gmv") or 0) <= 0:
        return [
            {
                "category_en": "No Data",
                "category_id": "Tidak Ada Data",
                "tone": "muted",
                "card_tone": "charcoal",
                "highlight": "Rp 0",
                "subtitle_en": "No Affiliate Activity Found",
                "subtitle_id": "Belum Ada Aktivitas Affiliate",
                "title_en": "No Affiliate Activity Found",
                "title_id": "Belum Ada Aktivitas Affiliate",
                "verdict_en": "No affiliate transactions found for the active brand, platform, and date range filters.",
                "verdict_id": "Tidak ditemukan transaksi affiliate pada kombinasi filter brand, platform, dan tanggal yang dipilih.",
                "mitigation_en": "Expand the date window or reset brand/platform filters to inspect historical performance.",
                "mitigation_id": "Perluas rentang tanggal atau reset filter brand/platform untuk melihat histori performa.",
                "cta_action": "reset",
                "cta_target": "",
                "cta_label_en": "Reset Filters",
                "cta_label_id": "Reset Filter",
            }
        ]

    cards: list[dict[str, Any]] = []

    # 1. Channel ROI & Commission Efficiency
    plat_map = {p["platform"]: p for p in platform_split if (p.get("gmv") or 0) > 0}
    if "Shopee" in plat_map and "TikTok" in plat_map:
        sh, tt = plat_map["Shopee"], plat_map["TikTok"]
        leader = sh if sh["roi"] >= tt["roi"] else tt
        other = tt if leader is sh else sh
        roi_gap = leader["roi"] - other["roi"]
        cards.append(
            {
                "category_en": "Commission Efficiency",
                "category_id": "Efisiensi Komisi",
                "tone": "good" if kpi["roi"] >= ROI_HEALTHY else "warn",
                "card_tone": "default",
                "highlight": f"{leader['roi']:.1f}x ROI",
                "subtitle_en": f"{leader['platform']} leads by +{roi_gap:.1f}x vs {other['platform']}",
                "subtitle_id": f"{leader['platform']} unggul +{roi_gap:.1f}x vs {other['platform']}",
                "title_en": f"{leader['platform']} Leads Efficiency ({leader['roi']:.1f}x ROI)",
                "title_id": f"{leader['platform']} Lebih Efisien (ROI {leader['roi']:.1f}x)",
                "verdict_en": (
                    f"{leader['platform']} returns {leader['roi']:.1f}x ROI (CPS {leader['cps_pct']:.2f}%) vs "
                    f"{other['platform']} at {other['roi']:.1f}x (CPS {other['cps_pct']:.2f}%)."
                ),
                "verdict_id": (
                    f"{leader['platform']} mencetak ROI {leader['roi']:.1f}x (CPS {leader['cps_pct']:.2f}%) vs "
                    f"{other['platform']} di {other['roi']:.1f}x (CPS {other['cps_pct']:.2f}%)."
                ),
                "mitigation_en": (
                    f"Benchmark {other['platform']}'s high-commission SKUs and reallocate extra budget toward "
                    f"{leader['platform']} or high-ROI Open Collab creators."
                ),
                "mitigation_id": (
                    f"Audit SKU berkomisi tinggi di {other['platform']} dan arahkan porsi rekrutmen lebih besar ke "
                    f"{leader['platform']} atau creator Open Collab ber-ROI tinggi."
                ),
                "cta_action": "scroll",
                "cta_target": "#afPlatformCards",
                "cta_label_en": "Compare Platforms",
                "cta_label_id": "Bandingkan Platform",
            }
        )
    else:
        only = next(iter(plat_map.values())) if plat_map else {"platform": "Affiliate", "roi": kpi["roi"], "cps_pct": kpi["cps_pct"], "gmv": kpi["total_gmv"]}
        cards.append(
            {
                "category_en": "Commission Efficiency",
                "category_id": "Efisiensi Komisi",
                "tone": "good" if only["roi"] >= ROI_HEALTHY else "warn",
                "card_tone": "default",
                "highlight": f"{only['roi']:.1f}x ROI",
                "subtitle_en": f"{only['platform']} · CPS {only['cps_pct']:.2f}%",
                "subtitle_id": f"{only['platform']} · CPS {only['cps_pct']:.2f}%",
                "title_en": f"{only['platform']} ROI at {only['roi']:.1f}x (CPS {only['cps_pct']:.2f}%)",
                "title_id": f"ROI {only['platform']} di {only['roi']:.1f}x (CPS {only['cps_pct']:.2f}%)",
                "verdict_en": f"Every Rp 1 in affiliate commission generated Rp {only['roi']:.1f} in GMV across {fmt_rp(only['gmv'])}.",
                "verdict_id": f"Setiap Rp 1 komisi affiliate menghasilkan Rp {only['roi']:.1f} GMV dari total {fmt_rp(only['gmv'])}.",
                "mitigation_en": "Switch platform filter to 'All' to benchmark cross-channel ROI between Shopee and TikTok.",
                "mitigation_id": "Pilih filter platform 'All' untuk membandingkan efisiensi ROI lintas Shopee dan TikTok.",
                "cta_action": "scroll",
                "cta_target": "#afPlatformCards",
                "cta_label_en": "Platform Economics",
                "cta_label_id": "Ekonomi Platform",
            }
        )

    # 2. Scale Opportunity (Efficient Gem or Scale Star)
    gems = sorted([b for b in brands if b.get("quadrant") == "efficient_gem"], key=lambda x: x["roi"], reverse=True)
    stars = sorted([b for b in brands if b.get("quadrant") == "star"], key=lambda x: x["gmv"], reverse=True)
    if gems:
        gem = gems[0]
        cards.append(
            {
                "category_en": "Scale Opportunity",
                "category_id": "Peluang Scale Up",
                "tone": "good",
                "card_tone": "warm",
                "highlight": gem["brand"],
                "subtitle_en": f"Efficient Gem · {gem['roi']:.1f}x ROI ({fmt_rp(gem['gmv'])})",
                "subtitle_id": f"Efficient Gem · ROI {gem['roi']:.1f}x ({fmt_rp(gem['gmv'])})",
                "title_en": f"Efficient Gem: {gem['brand']} ({gem['roi']:.1f}x ROI)",
                "title_id": f"Efficient Gem: {gem['brand']} (ROI {gem['roi']:.1f}x)",
                "verdict_en": (
                    f"{gem['brand']} achieves {gem['roi']:.1f}x ROI (CPS {gem['cps_pct']:.2f}%) with "
                    f"{gem['selling_affiliates']:,} selling affiliates generating {fmt_rp(gem['gmv'])}."
                ),
                "verdict_id": (
                    f"{gem['brand']} mencatat ROI {gem['roi']:.1f}x (CPS {gem['cps_pct']:.2f}%) dari "
                    f"{gem['selling_affiliates']:,} selling affiliates dengan total {fmt_rp(gem['gmv'])}."
                ),
                "mitigation_en": f"Expand creator recruitment & sample seeding for {gem['brand']} — high margin leaves room to scale volume.",
                "mitigation_id": f"Perluas rekrutmen creator & seeding sample untuk {gem['brand']} — margin komisi masih sangat lega untuk scale volume.",
                "target_brand": gem["brand"],
                "cta_action": "drill_brand",
                "cta_target": gem["brand"],
                "cta_label_en": f"Drill {gem['brand']}",
                "cta_label_id": f"Bedah {gem['brand']}",
            }
        )
    elif stars:
        top = stars[0]
        cards.append(
            {
                "category_en": "Core Growth Driver",
                "category_id": "Motor Pertumbuhan Utama",
                "tone": "good",
                "card_tone": "warm",
                "highlight": top["brand"],
                "subtitle_en": f"{top['gmv_share_pct']:.1f}% Share · {top['roi']:.1f}x ROI",
                "subtitle_id": f"{top['gmv_share_pct']:.1f}% Share · ROI {top['roi']:.1f}x",
                "title_en": f"Top Scale Star: {top['brand']}",
                "title_id": f"Top Scale Star: {top['brand']}",
                "verdict_en": f"{top['brand']} contributes {top['gmv_share_pct']:.1f}% of affiliate GMV ({fmt_rp(top['gmv'])}) at {top['roi']:.1f}x ROI.",
                "verdict_id": f"{top['brand']} menyumbang {top['gmv_share_pct']:.1f}% total GMV affiliate ({fmt_rp(top['gmv'])}) pada ROI {top['roi']:.1f}x.",
                "mitigation_en": f"Replicate {top['brand']}'s commission structure and creator seeding brief to tier-2 brands.",
                "mitigation_id": f"Replikasi struktur komisi dan brief seeding creator milik {top['brand']} ke brand tier-2.",
                "target_brand": top["brand"],
                "cta_action": "drill_brand",
                "cta_target": top["brand"],
                "cta_label_en": f"Drill {top['brand']}",
                "cta_label_id": f"Bedah {top['brand']}",
            }
        )

    # 3. Content & Collab Lever (TikTok) OR Shopee Click CVR
    if tiktok_mech.get("has_data"):
        fmt_items = [
            ("Video", tiktok_mech["video_gmv"], tiktok_mech["video_share_pct"]),
            ("Live", tiktok_mech["live_gmv"], tiktok_mech["live_share_pct"]),
            ("Showcase", tiktok_mech["other_gmv"], tiktok_mech["other_share_pct"]),
        ]
        top_fmt = max(fmt_items, key=lambda x: x[1])
        open_roi = tiktok_mech["open_roi"]
        target_roi = tiktok_mech["target_roi"]
        open_sh = tiktok_mech["open_share_pct"]
        target_sh = tiktok_mech["target_share_pct"]
        cards.append(
            {
                "category_en": "TikTok Format & Collab",
                "category_id": "Format & Collab TikTok",
                "tone": "info",
                "card_tone": "deep",
                "highlight": f"{top_fmt[2]:.1f}% {top_fmt[0]}",
                "subtitle_en": f"Open Collab {open_sh:.0f}% ({open_roi:.1f}x) vs Target {target_sh:.0f}% ({target_roi:.1f}x)",
                "subtitle_id": f"Open Collab {open_sh:.0f}% ({open_roi:.1f}x) vs Target {target_sh:.0f}% ({target_roi:.1f}x)",
                "title_en": f"{top_fmt[0]} Drives {top_fmt[2]:.1f}% of TikTok GMV",
                "title_id": f"{top_fmt[0]} Sumbang {top_fmt[2]:.1f}% GMV TikTok",
                "verdict_en": (
                    f"{top_fmt[0]} leads TikTok affiliate revenue ({fmt_rp(top_fmt[1])}). "
                    f"Open Collab holds {open_sh:.1f}% share ({open_roi:.1f}x ROI) vs Target at {target_sh:.1f}% ({target_roi:.1f}x ROI)."
                ),
                "verdict_id": (
                    f"Format {top_fmt[0]} memimpin omzet affiliate TikTok ({fmt_rp(top_fmt[1])}). "
                    f"Open Collab memegang {open_sh:.1f}% share (ROI {open_roi:.1f}x) vs Target {target_sh:.1f}% (ROI {target_roi:.1f}x)."
                ),
                "mitigation_en": (
                    "Convert consistent high-ROI Open Collab creators into Target Collabs with exclusive bundles, "
                    "and double down on top-performing content formats."
                ),
                "mitigation_id": (
                    "Konversi creator Open Collab ber-ROI tinggi menjadi Target Collab dengan paket eksklusif, "
                    "dan perkuat format konten dengan konversi tertinggi."
                ),
                "cta_action": "scroll",
                "cta_target": "#afTikTokContent",
                "cta_label_en": "TikTok Mechanics",
                "cta_label_id": "Mekanisme TikTok",
            }
        )
    elif shopee_mech.get("has_data"):
        cvr = shopee_mech["click_to_order_cvr_pct"]
        rpc = shopee_mech["revenue_per_click"]
        cards.append(
            {
                "category_en": "Shopee Click Funnel",
                "category_id": "Funnel Klik Shopee",
                "tone": "info",
                "card_tone": "deep",
                "highlight": f"{cvr:.2f}% CVR",
                "subtitle_en": f"{fmt_rp(rpc)} / click · {shopee_mech['clicks']:,} clicks",
                "subtitle_id": f"{fmt_rp(rpc)} / klik · {shopee_mech['clicks']:,} klik",
                "title_en": f"Click-to-Order CVR {cvr:.2f}% ({fmt_rp(rpc)}/click)",
                "title_id": f"CVR Klik-ke-Order {cvr:.2f}% ({fmt_rp(rpc)}/klik)",
                "verdict_en": f"{shopee_mech['clicks']:,} affiliate clicks generated {shopee_mech['orders']:,} orders on Shopee.",
                "verdict_id": f"{shopee_mech['clicks']:,} klik affiliate menghasilkan {shopee_mech['orders']:,} order di Shopee.",
                "mitigation_en": "Pair top-click affiliates with store vouchers and sharpened hero PDP banners to lift click-to-order conversion.",
                "mitigation_id": "Dukung affiliate dengan klik tertinggi menggunakan voucher toko dan optimasi halaman produk hero untuk menaikkan CVR.",
                "cta_action": "scroll",
                "cta_target": "#afShopeeContent",
                "cta_label_en": "Shopee Mechanics",
                "cta_label_id": "Mekanisme Shopee",
            }
        )

    # 4. Refund Quality Alert (TikTok) OR New Buyer Acquisition (Shopee)
    tt_refund = float(tiktok_mech.get("refund_rate_pct") or 0.0)
    sh_new_rate = float(shopee_mech.get("new_buyer_rate_pct") or 0.0)
    if tiktok_mech.get("has_data") and tt_refund >= REFUND_WARN_PCT:
        cards.append(
            {
                "category_en": "Refund Leakage Alert",
                "category_id": "Peringatan Refund",
                "tone": "bad" if tt_refund >= REFUND_ALERT_PCT else "warn",
                "card_tone": "alert" if tt_refund >= REFUND_ALERT_PCT else "warm",
                "highlight": f"{tt_refund:.1f}% Refund",
                "subtitle_en": f"{fmt_rp(tiktok_mech['refunded_gmv'])} refunded on TikTok",
                "subtitle_id": f"{fmt_rp(tiktok_mech['refunded_gmv'])} direfund di TikTok",
                "title_en": f"TikTok Refund Rate at {tt_refund:.1f}% ({fmt_rp(tiktok_mech['refunded_gmv'])})",
                "title_id": f"Refund Rate TikTok {tt_refund:.1f}% ({fmt_rp(tiktok_mech['refunded_gmv'])})",
                "verdict_en": (
                    f"{tiktok_mech['items_refunded']:,} items refunded ({fmt_rp(tiktok_mech['refunded_gmv'])}), "
                    f"reducing realized Net Affiliate GMV to {fmt_rp(tiktok_mech['net_gmv'])}."
                ),
                "verdict_id": (
                    f"{tiktok_mech['items_refunded']:,} item direfund ({fmt_rp(tiktok_mech['refunded_gmv'])}), "
                    f"menekan Net Affiliate GMV aktual menjadi {fmt_rp(tiktok_mech['net_gmv'])}."
                ),
                "mitigation_en": "Audit 'High Refund Risk' creators to review product claims, COD returns, and variant clarity.",
                "mitigation_id": "Audit creator di segmen 'High Refund Risk' untuk mengecek klaim konten, retur COD, dan akurasi varian.",
                "cta_action": "jump_segment",
                "cta_target": "high_refund",
                "cta_label_en": "Inspect Refund Risk",
                "cta_label_id": "Cek Risiko Refund",
            }
        )
    elif shopee_mech.get("has_data"):
        cards.append(
            {
                "category_en": "New Buyer Acquisition",
                "category_id": "Akuisisi Pembeli Baru",
                "tone": "good" if sh_new_rate >= NEW_BUYER_STRONG_PCT else "info",
                "card_tone": "default",
                "highlight": f"{sh_new_rate:.1f}% New",
                "subtitle_en": f"{shopee_mech['new_buyers']:,} new Shopee buyers acquired",
                "subtitle_id": f"{shopee_mech['new_buyers']:,} pembeli baru Shopee",
                "title_en": f"Shopee New Buyer Share: {sh_new_rate:.1f}%",
                "title_id": f"Porsi Pembeli Baru Shopee: {sh_new_rate:.1f}%",
                "verdict_en": (
                    f"{shopee_mech['new_buyers']:,} of {shopee_mech['total_buyers']:,} Shopee affiliate buyers are first-time store buyers "
                    f"(CVR {shopee_mech['click_to_order_cvr_pct']:.2f}% from {shopee_mech['clicks']:,} clicks)."
                ),
                "verdict_id": (
                    f"{shopee_mech['new_buyers']:,} dari {shopee_mech['total_buyers']:,} pembeli affiliate Shopee adalah pembeli baru toko "
                    f"(CVR {shopee_mech['click_to_order_cvr_pct']:.2f}% dari {shopee_mech['clicks']:,} klik)."
                ),
                "mitigation_en": "Incentivize Shopee 'New-Buyer Hunter' affiliates with first-purchase vouchers to sustain acquisition.",
                "mitigation_id": "Berikan insentif khusus ke affiliate 'New-Buyer Hunter' di Shopee dengan voucher pembelian pertama untuk menjaga akuisisi.",
                "cta_action": "jump_segment",
                "cta_target": "new_buyer_hunter",
                "cta_label_en": "View New-Buyer Hunters",
                "cta_label_id": "Lihat Pemburu Pembeli Baru",
            }
        )
    elif tiktok_mech.get("has_data"):
        cards.append(
            {
                "category_en": "Activation Upside",
                "category_id": "Peluang Aktivasi",
                "tone": "good",
                "card_tone": "default",
                "highlight": f"{tiktok_mech['active_rate_pct']:.1f}% Active",
                "subtitle_en": f"Refund healthy ({tt_refund:.1f}%) · CTR {tiktok_mech['ctr_pct']:.2f}%",
                "subtitle_id": f"Refund sehat ({tt_refund:.1f}%) · CTR {tiktok_mech['ctr_pct']:.2f}%",
                "title_en": f"Refund Controlled ({tt_refund:.1f}%) · CTR {tiktok_mech['ctr_pct']:.2f}%",
                "title_id": f"Refund Terkendali ({tt_refund:.1f}%) · CTR {tiktok_mech['ctr_pct']:.2f}%",
                "verdict_en": (
                    f"TikTok refund rate is healthy at {tt_refund:.1f}% across {tiktok_mech['product_impressions']:,} product impressions; "
                    f"only {tiktok_mech['active_rate_pct']:.1f}% of creator universe converted to sales."
                ),
                "verdict_id": (
                    f"Refund rate TikTok sehat di {tt_refund:.1f}% dari {tiktok_mech['product_impressions']:,} impresi produk; "
                    f"baru {tiktok_mech['active_rate_pct']:.1f}% dari total universe creator yang pecah telur."
                ),
                "mitigation_en": "Activate 'High Reach, Zero Sales' creators already generating product impressions with hero sample drops.",
                "mitigation_id": "Aktifkan creator 'High Reach, Zero Sales' yang sudah mencetak impresi produk lewat seeding sample hero.",
                "cta_action": "jump_segment",
                "cta_target": "zero_sales_reach",
                "cta_label_en": "Hunt Idle Creators",
                "cta_label_id": "Cari Creator Potensial",
            }
        )

    return cards[:4]


def build_pareto_verdict(
    top3_share: float,
    top10_share: float,
    top20_share: float,
    selling_count: int,
) -> dict[str, Any]:
    if selling_count <= 0:
        return {
            "risk_label_en": "No Data",
            "risk_label_id": "Tidak Ada Data",
            "risk_tone": "muted",
            "verdict_en": "No selling affiliates recorded in the selected period.",
            "verdict_id": "Belum ada affiliate bertransaksi pada periode terpilih.",
            "mitigation_en": "Expand the date window or reset filters.",
            "mitigation_id": "Perluas rentang tanggal atau reset filter.",
        }

    if top10_share >= 65.0:
        return {
            "risk_label_en": "High Concentration",
            "risk_label_id": "Konsentrasi Tinggi",
            "risk_tone": "bad",
            "verdict_en": f"Top 10 creators control {top10_share:.1f}% of total affiliate GMV (Top 3: {top3_share:.1f}%) out of {selling_count:,} sellers.",
            "verdict_id": f"Top 10 creator menguasai {top10_share:.1f}% total GMV affiliate (Top 3: {top3_share:.1f}%) dari {selling_count:,} creator aktif.",
            "mitigation_en": "High churn exposure — lock top 10 with retention incentives while seeding 50+ micro-affiliates to diversify revenue.",
            "mitigation_id": "Risiko ketergantungan tinggi — kunci Top 10 lewat insentif retensi sambil seeding 50+ micro-affiliate untuk diversifikasi omzet.",
        }
    if top10_share >= 40.0:
        return {
            "risk_label_en": "Moderate Concentration",
            "risk_label_id": "Konsentrasi Moderat",
            "risk_tone": "warn",
            "verdict_en": f"Top 10 creators contribute {top10_share:.1f}% of GMV (Top 20: {top20_share:.1f}%) across {selling_count:,} active sellers.",
            "verdict_id": f"Top 10 creator menyumbang {top10_share:.1f}% GMV (Top 20: {top20_share:.1f}%) dari {selling_count:,} creator aktif.",
            "mitigation_en": "Balanced core — focus on upgrading 'Rising Gems' (rank 11–50) to strengthen mid-tier revenue stability.",
            "mitigation_id": "Struktur cukup seimbang — fokus upgrade segmen 'Rising Gems' (peringkat 11–50) untuk memperkuat lapisan menengah.",
        }
    return {
        "risk_label_en": "Well Diversified",
        "risk_label_id": "Tersebar Sehat",
        "risk_tone": "good",
        "verdict_en": f"Healthy long-tail distribution: Top 10 creators account for only {top10_share:.1f}% of GMV across {selling_count:,} sellers.",
        "verdict_id": f"Distribusi long-tail sehat: Top 10 creator hanya menyumbang {top10_share:.1f}% GMV dari {selling_count:,} creator aktif.",
        "mitigation_en": "Keep Open Collab engine running while cherry-picking highest-ROI creators into exclusive Target Collabs.",
        "mitigation_id": "Pertahankan mesin Open Collab sembari memilih creator ber-ROI tertinggi untuk naik kelas ke Target Collab.",
    }


def diagnose_single_creator(
    c: dict[str, Any],
    med_gmv: float,
    med_roi: float,
    period_days: int,
) -> dict[str, Any]:
    """Assigns a diagnostic tag, bilingual verdict, and 3-point actionable mitigation playbook to a creator."""
    gmv = float(c.get("gmv") or 0.0)
    roi = float(c.get("roi") or 0.0)
    cps_pct = float(c.get("cps_pct") or 0.0)
    orders = int(c.get("orders") or 0)
    active_days = int(c.get("active_days") or 0)
    refund_pct = float(c.get("refund_rate_pct") or 0.0)
    new_buyer_pct = float(c.get("new_buyer_rate_pct") or 0.0)
    impressions = int(c.get("product_impressions") or 0)
    brand_count = int(c.get("brand_count") or 1)
    platform = c.get("platform") or ""
    open_gmv = float(c.get("open_collab_gmv") or 0.0)
    target_gmv = float(c.get("target_collab_gmv") or 0.0)

    if gmv <= 0:
        tag = "zero_sales_reach"
        label_en, label_id, tone = "High Reach, Zero Sales", "Impresi Tinggi, 0 Sales", "warn"
        v_en = f"Generated {impressions:,} product impressions without converting a sale yet."
        v_id = f"Mencetak {impressions:,} impresi produk namun belum menghasilkan penjualan."
        mits_en = [
            "Send a hero SKU sample with a concise hook/angle brief tailored to this creator's audience.",
            "Check if pinned showcase items are out-of-stock or priced uncompetitively vs category peers.",
            "Offer a short-term commission booster or creator-exclusive voucher to trigger first conversion.",
        ]
        mits_id = [
            "Kirim sample hero SKU lengkap dengan brief hook/angle singkat sesuai audiens creator.",
            "Periksa apakah produk di etalase creator kehabisan stok atau kurang kompetitif secara harga.",
            "Berikan booster komisi sementara atau voucher eksklusif untuk memicu konversi pertama.",
        ]
    elif platform == "TikTok" and orders >= 5 and refund_pct >= REFUND_ALERT_PCT:
        tag = "high_refund"
        label_en, label_id, tone = "High Refund Risk", "Risiko Refund Tinggi", "bad"
        v_en = f"Refund rate hit {refund_pct:.1f}% ({fmt_rp(c.get('refunded_gmv', 0))}) across {orders:,} orders — erodes net affiliate ROI."
        v_id = f"Refund rate mencapai {refund_pct:.1f}% ({fmt_rp(c.get('refunded_gmv', 0))}) dari {orders:,} order — menggerus net ROI."
        mits_en = [
            "Review this creator's recent video/live scripts for exaggerated claims or mismatched variant demos.",
            "Verify SKU packaging, sizing clarity, and COD order cancellation spikes on promoted items.",
            "Pause Target Collab rate escalation until refund rate normalizes below 10%.",
        ]
        mits_id = [
            "Review konten video/live terakhir creator ini untuk mengecek potensi over-claim atau salah demo varian.",
            "Verifikasi kejelasan ukuran/varian di halaman produk serta lonjakan retur COD pada SKU yang dipromosikan.",
            "Tahan kenaikan komisi Target Collab hingga refund rate kembali normal di bawah 10%.",
        ]
    elif gmv >= med_gmv and roi >= ROI_HEALTHY:
        tag = "power_affiliate"
        label_en, label_id, tone = "Power Affiliate", "Power Affiliate", "good"
        v_en = f"Top-tier generator ({fmt_rp(gmv)}) at strong {roi:.1f}x ROI (CPS {cps_pct:.2f}%), active {active_days}/{period_days} days."
        v_id = f"Kontributor utama ({fmt_rp(gmv)}) dengan ROI kuat {roi:.1f}x (CPS {cps_pct:.2f}%), aktif {active_days}/{period_days} hari."
        mits_en = [
            "Prioritize early access to new launches, hero bundles, and Double Date / Payday campaign slots.",
            "Introduce cross-brand seeding across sibling Jetcommerce brands in similar categories." if brand_count == 1 else f"Already active across {brand_count} brands — nurture as a multi-brand ambassador.",
            "Lock in consistent cadence with volume-tiered bonuses rather than flat upfront fees.",
        ]
        mits_id = [
            "Prioritaskan akses awal produk baru, paket bundling hero, dan slot kampanye Double Date / Payday.",
            "Perkenalkan seeding lintas brand ke brand Jetcommerce lain yang se-kategori." if brand_count == 1 else f"Sudah aktif di {brand_count} brand — jaga sebagai partner multi-brand strategis.",
            "Kunci konsistensi performa dengan bonus berjenjang berbasis target GMV.",
        ]
    elif roi >= max(med_roi, ROI_HEALTHY) and (active_days <= max(2, int(period_days * 0.4)) or (platform == "TikTok" and open_gmv > target_gmv)):
        tag = "rising_gem"
        label_en, label_id, tone = "Rising Gem", "Kandidat Upgrade", "info"
        v_en = f"High ROI ({roi:.1f}x • CPS {cps_pct:.2f}%) with upside to scale — active only {active_days}/{period_days} days."
        v_id = f"ROI tinggi ({roi:.1f}x • CPS {cps_pct:.2f}%) dengan ruang scale besar — baru aktif {active_days}/{period_days} hari."
        mits_en = [
            "Reach out to upgrade from Open Collab to a structured Target Collab with dedicated sample drops.",
            "Share top-converting SKU list and best-performing hooks from category winners.",
            "Set a bi-weekly posting cadence goal to turn sporadic wins into steady monthly GMV.",
        ]
        mits_id = [
            "Hubungi creator untuk upgrade dari Open Collab ke Target Collab dengan pengiriman sample rutin.",
            "Bagikan daftar hero SKU dengan konversi tertinggi dan referensi angle konten pemenang.",
            "Susun jadwal konten rutin agar transaksi sporadis berubah jadi GMV bulanan yang stabil.",
        ]
    elif platform == "Shopee" and orders >= 3 and new_buyer_pct >= NEW_BUYER_STRONG_PCT:
        tag = "new_buyer_hunter"
        label_en, label_id, tone = "New-Buyer Hunter", "Pemburu Pembeli Baru", "good"
        v_en = f"{new_buyer_pct:.1f}% of buyers ({c.get('new_buyers', 0):,}) are first-time store customers at {roi:.1f}x ROI."
        v_id = f"{new_buyer_pct:.1f}% pembeli ({c.get('new_buyers', 0):,}) merupakan pembeli baru toko dengan ROI {roi:.1f}x."
        mits_en = [
            "Supply starter-pack / trial-size SKUs that convert first-time buyers effortlessly.",
            "Pair with Shopee New Follower / First-Order vouchers to amplify conversion.",
            "Track repeat-purchase value to justify competitive acquisition commission tiers.",
        ]
        mits_id = [
            "Sediakan SKU starter-pack / ukuran trial yang mudah dibeli oleh pelanggan baru.",
            "Padukan dengan voucher Pembeli Baru / Follower Baru di Shopee untuk mendongkrak konversi.",
            "Pantau nilai repeat-order untuk menjustifikasi tier komisi akuisisi yang kompetitif.",
        ]
    elif gmv >= med_gmv and roi < ROI_HEALTHY and roi > 0:
        tag = "low_roi"
        label_en, label_id, tone = "High Commission", "Komisi Tinggi", "warn"
        v_en = f"Drives volume ({fmt_rp(gmv)}) but ROI is tight at {roi:.1f}x (CPS {cps_pct:.2f}%)."
        v_id = f"Volume penjualan tinggi ({fmt_rp(gmv)}) namun ROI ketat di {roi:.1f}x (CPS {cps_pct:.2f}%)."
        mits_en = [
            "Audit whether Target Collab commission rate is over-indexed relative to net margin.",
            "Steer creator toward higher-margin bundles or higher-AOV hero SKUs.",
            "Replace high flat commission rates with GMV-milestone bonus tiers.",
        ]
        mits_id = [
            "Audit apakah rate komisi Target Collab terlalu tinggi dibanding margin bersih SKU.",
            "Arahkan creator mempromosikan paket bundling atau hero SKU dengan AOV & margin lebih tebal.",
            "Ganti rate komisi tinggi yang flat dengan skema bonus berbasis target milestone GMV.",
        ]
    else:
        tag = "steady_contributor"
        label_en, label_id, tone = "Steady Seller", "Kontributor Stabil", "muted"
        v_en = f"Consistent contributor ({fmt_rp(gmv)} • {orders:,} orders • {roi:.1f}x ROI) across {active_days} active days."
        v_id = f"Kontributor stabil ({fmt_rp(gmv)} • {orders:,} order • ROI {roi:.1f}x) dalam {active_days} hari aktif."
        mits_en = [
            "Keep included in monthly product updates and seasonal Double Date / Payday campaign blasts.",
            "Test higher-AOV hero SKU recommendations to lift average order value.",
            "Monitor upward momentum for potential promotion into Target Collab.",
        ]
        mits_id = [
            "Pertahankan dalam daftar update produk bulanan dan campaign blast Double Date / Payday.",
            "Rekomendasikan SKU hero dengan AOV lebih tinggi untuk mendongkrak nilai transaksi.",
            "Pantau tren pertumbuhan untuk potensi promosi ke program Target Collab.",
        ]

    return {
        "diag_tag": tag,
        "diag_label_en": label_en,
        "diag_label_id": label_id,
        "diag_tone": tone,
        "diag_verdict_en": v_en,
        "diag_verdict_id": v_id,
        "mitigations_en": mits_en,
        "mitigations_id": mits_id,
    }
