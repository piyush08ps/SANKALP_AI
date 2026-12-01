"""
Explainable Preventive Recommendation Engine.
Translates root-cause clusters, geospatial hotspots, and predictive surge alerts
into actionable, department-specific preventive interventions.

GOVERNANCE INVARIANT:
All recommendations are strictly ADVISORY (`advisory_only=True`, `human_approval_req=True`).
This engine NEVER recommends punitive/disciplinary action against officers or citizens.
"""

from __future__ import annotations

from typing import Dict, List

# Domain-grounded preventive playbooks mapped by department + keyword signals
PREVENTIVE_PLAYBOOKS: Dict[str, List[Dict]] = {
    "ENERGY": [
        {
            "match_terms": {"transformer", "ट्रांसफार्मर", "overload", "irrigation", "सिंचाई", "jala"},
            "title": "Preventive Distribution Transformer Load-Balancing & Buffer Stock Deployment",
            "action": (
                "Conduct thermal load audit on 25 KVA feeders in hotspot blocks, upgrade overloaded units "
                "to 63 KVA before peak irrigation hours, and pre-position 3 spare mobile transformers at block sub-station."
            ),
            "expected_reduction_pct": 38.0,
        },
        {
            "match_terms": {"bill", "बिल", "meter", "मीटर", "average", "estimated"},
            "title": "Doorstep Spot-Billing Verification & Auto-Correction Camp",
            "action": (
                "Deploy feeder-level meter reading verification drive for accounts flagged with consecutive "
                "estimated bills and hold weekly billing reconciliation camps at Panchayat Bhavan."
            ),
            "expected_reduction_pct": 32.0,
        },
    ],
    "PHE": [
        {
            "match_terms": {"pipeline", "पाइपलाइन", "contaminated", "ganda", "गंदा", "handpump", "हैंडपंप"},
            "title": "Jal Jeevan Mission Joint-Leakage Repair & Chlorination Preventive Drive",
            "action": (
                "Dispatch mobile PHE technical team for pressure-testing ruptured joints, replace worn handpump "
                "riser pipes/cylinders in cluster wards, and run FTK water quality + chlorination testing."
            ),
            "expected_reduction_pct": 44.0,
        },
        {
            "match_terms": {"tank", "टंकी", "tanki", "starter", "motor"},
            "title": "Overhead Tank Pump Starter Maintenance & Backup Telemetry",
            "action": (
                "Install surge-protected auto-starters on overhead tank borewells and assign block-level "
                "preventive electrician roster to cut restoration turnaround under 24 hours."
            ),
            "expected_reduction_pct": 35.0,
        },
    ],
    "REVENUE": [
        {
            "match_terms": {"namantaran", "नामांतरण", "khasra", "खसरा", "patwari", "पटवारी", "seemankan", "सीमांकन"},
            "title": "Tehsil-Level RCMS Mutation & Seemankan Disposal Camp",
            "action": (
                "Organize scheduled cluster-level Revenue Lok Adalat / Patwari halka camp to batch-verify "
                "pending undisputed Namantaran & Seemankan applications with SMS status updates."
            ),
            "expected_reduction_pct": 34.0,
        },
    ],
    "PANCHAYAT": [
        {
            "match_terms": {"mgnrega", "मनरेगा", "wage", "मजदूरी", "awas", "आवास"},
            "title": "Block-Level MGNREGA FTO & PM-Awas Geotagging Clearance Sprint",
            "action": (
                "Audit pending FTO rejections (bank/NPCI mismatch) at Janpad Panchayat level and complete "
                "pending PM-Awas geo-tagged stage inspections via Panchayat Secretary camp."
            ),
            "expected_reduction_pct": 31.0,
        },
        {
            "match_terms": {"drain", "नाली", "nali", "safai", "सफाई", "waterlogging"},
            "title": "Pre-Monsoon Village Drain Desilting & Vector-Control Roster",
            "action": (
                "Schedule Gram Panchayat sanitation desilting drive along choked main road drains and "
                "coordinate Swachh Bharat Mission waste cart routing."
            ),
            "expected_reduction_pct": 29.0,
        },
    ],
    "AGRICULTURE": [
        {
            "match_terms": {"urea", "यूरिया", "khad", "खाद", "fertilizer", "shortage", "कमी"},
            "title": "Cooperative Society Urea/DAP Buffer Pre-Positioning & Token Queue System",
            "action": (
                "Reallocate district MARKFED buffer rakes to high-demand cooperative societies in surging blocks "
                "and publish daily society-wise stock & POS token slots to avoid queuing."
            ),
            "expected_reduction_pct": 42.0,
        },
        {
            "match_terms": {"bima", "बीमा", "kisan", "किसान", "ekyc"},
            "title": "Village CSC Farmer eKYC & Land-Seeding Reconciliation Desk",
            "action": (
                "Co-locate Agriculture + Revenue + CSC operators at Gram Panchayat for 3-day eKYC & bank "
                "Aadhaar seeding camps to unblock stalled Fasal Bima and PM-KISAN DBT."
            ),
            "expected_reduction_pct": 36.0,
        },
    ],
    "URBAN": [
        {
            "match_terms": {"street", "स्ट्रीट", "garbage", "कचरा", "kachra", "cattle", "मवेशियों"},
            "title": "Ward-Wise Preventive LED Maintenance & Civic Sanitation Beat Optimization",
            "action": (
                "Assign preventive ward-beat LED replacement van and GPS-tracked waste collection audit "
                "for repeat complaint wards; schedule morning cattle-catcher squad on arterial markets."
            ),
            "expected_reduction_pct": 30.0,
        },
    ],
    "HEALTH": [
        {
            "match_terms": {"doctor", "डॉक्टर", "medicine", "दवाइयां", "stockout", "chc"},
            "title": "CHC Rotational Doctor Roster & Essential Drug Buffer Replenishment",
            "action": (
                "Review district CMHO rotational duty coverage for night/emergency shifts and trigger "
                "automated essential medicine buffer restocking at high-footfall CHCs."
            ),
            "expected_reduction_pct": 33.0,
        },
    ],
    "SOCIAL_JUSTICE": [
        {
            "match_terms": {"pension", "पेंशन", "npci", "समग्र", "samagra", "aadhaar"},
            "title": "Samagra-NPCI Aadhaar Seeding & Pension Unblocking Camp",
            "action": (
                "Run Joint Lead-Bank + Janpad Panchayat Aadhaar-NPCI DBT seeding camp for beneficiaries "
                "whose Samagra ID failed validation, proactively preventing repeat pension complaints."
            ),
            "expected_reduction_pct": 46.0,
        },
    ],
}


def generate_recommendations(
    clusters: List[Dict],
    hotspots: List[Dict],
    alerts: List[Dict],
) -> List[Dict]:
    """Generate explainable, human-oversight-required preventive recommendations."""
    recommendations: List[Dict] = []
    seen_keys = set()
    rec_seq = 1

    hotspot_by_key = {(h["district_name"], h["department_code"]): h for h in hotspots}
    alert_by_key = {(a["district_name"], a["department_code"]): a for a in alerts}

    # Priority 1: Clusters reinforced by Alerts or Critical/High Hotspots
    for c in clusters:
        dept = c["department_code"]
        dist = c["primary_district"]
        key = (dist, dept)
        if key in seen_keys:
            continue

        kws_set = set(" ".join(c.get("top_keywords", [])).lower().split())
        playbooks = PREVENTIVE_PLAYBOOKS.get(dept, [])
        chosen = None
        for pb in playbooks:
            if kws_set.intersection(pb["match_terms"]):
                chosen = pb
                break
        if chosen is None and playbooks:
            chosen = playbooks[0]
        if chosen is None:
            continue

        hs = hotspot_by_key.get(key)
        al = alert_by_key.get(key)

        confidence = 0.68
        if hs and hs["hotspot_tier"] in ("CRITICAL", "HIGH"):
            confidence += 0.14
        if al:
            confidence += 0.12
        if c["repeat_rate"] >= 0.35:
            confidence += 0.05
        confidence = round(min(0.96, confidence), 2)

        evidence = {
            "cluster_id": c["cluster_id"],
            "cluster_volume": c["grievance_count"],
            "repeat_rate_pct": round(c["repeat_rate"] * 100, 1),
            "top_bilingual_keywords": c["top_keywords"][:5],
            "hotspot_block": hs["block_name"] if hs else "District-wide",
            "hotspot_gi_star_z": hs["gi_star_zscore"] if hs else None,
            "predictive_alert_id": al["alert_id"] if al else None,
            "predictive_growth_pct": al["growth_pct"] if al else None,
            "explainability_note": (
                f"Triggered by Root-Cause Cluster #{c['cluster_id']} ({c['grievance_count']} cases, "
                f"{c['repeat_rate']*100:.1f}% repeat rate)"
                + (f" + {hs['hotspot_tier']} hotspot in {hs['block_name']} (Gi* Z={hs['gi_star_zscore']})" if hs else "")
                + (f" + {al['alert_severity']} surge alert (+{al['growth_pct']}%)" if al else "")
                + "."
            ),
        }

        recommendations.append({
            "recommendation_id": f"REC-2026-{rec_seq:03d}",
            "cluster_id": c["cluster_id"],
            "district_name": dist,
            "block_name": hs["block_name"] if hs else None,
            "department_code": dept,
            "title": chosen["title"],
            "recommended_action": chosen["action"],
            "target_root_cause": c["root_cause_summary"],
            "evidence_summary": evidence,
            "expected_reduction_pct": chosen["expected_reduction_pct"],
            "confidence_score": confidence,
            "advisory_only": True,
            "human_approval_req": True,
            "status": "PENDING_REVIEW",
        })
        seen_keys.add(key)
        rec_seq += 1

    # Priority 2: Any predictive alert whose (district, dept) wasn't already covered
    for al in alerts:
        key = (al["district_name"], al["department_code"])
        if key in seen_keys:
            continue
        playbooks = PREVENTIVE_PLAYBOOKS.get(al["department_code"], [])
        if not playbooks:
            continue
        chosen = playbooks[0]
        hs = hotspot_by_key.get(key)
        recommendations.append({
            "recommendation_id": f"REC-2026-{rec_seq:03d}",
            "cluster_id": None,
            "district_name": al["district_name"],
            "block_name": hs["block_name"] if hs else None,
            "department_code": al["department_code"],
            "title": chosen["title"],
            "recommended_action": chosen["action"],
            "target_root_cause": al["rationale"],
            "evidence_summary": {
                "cluster_id": None,
                "predictive_alert_id": al["alert_id"],
                "predictive_growth_pct": al["growth_pct"],
                "hotspot_block": hs["block_name"] if hs else "District-wide",
                "hotspot_gi_star_z": hs["gi_star_zscore"] if hs else None,
                "explainability_note": f"Proactively triggered by {al['alert_severity']} surge alert {al['alert_id']} ({al['rationale']}).",
            },
            "expected_reduction_pct": chosen["expected_reduction_pct"],
            "confidence_score": 0.84,
            "advisory_only": True,
            "human_approval_req": True,
            "status": "PENDING_REVIEW",
        })
        seen_keys.add(key)
        rec_seq += 1

    recommendations.sort(key=lambda r: r["confidence_score"], reverse=True)
    return recommendations
