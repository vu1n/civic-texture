"""Single source of truth for themes, metrics, score weights, and FIPS lookups.

These are exported to ``apps/web/public/data/metadata.json`` so the frontend renders the
layer selector, scatter axes, legends, and law-card themes without hardcoding any of it.
"""
from __future__ import annotations

# --------------------------------------------------------------------------------------
# Themes: transparent keyword/regex weak-labels. Terms are matched case-insensitively with
# a left word-boundary (so inflections like "fines"/"fined" match, "define" does not).
# --------------------------------------------------------------------------------------
THEMES: list[dict] = [
    {
        "key": "zoning",
        "label": "Zoning",
        "blurb": "Land-use, lot, and dimensional controls.",
        "terms": [
            "zoning", "setback", "variance", "conditional use", "special use permit",
            "minimum lot", "lot size", "floor area ratio", "height limit",
            "parking requirement", "off-street parking", "nonconforming use",
            "rezoning", "site plan", "subdivision",
        ],
    },
    {
        "key": "housing_friction",
        "label": "Housing Friction",
        "blurb": "Rules that constrain who can build or live where.",
        "terms": [
            "accessory dwelling unit", "ADU", "boarding house", "rooming house",
            "short-term rental", "vacation rental", "occupancy limit", "single-family",
            "manufactured home", "mobile home", "multi-family", "duplex", "density",
            "parking minimum",
        ],
    },
    {
        "key": "public_order",
        "label": "Public Order",
        "blurb": "Conduct, presence, and use of public space.",
        "terms": [
            "loitering", "curfew", "camping", "sleeping", "begging", "panhandling",
            "public nuisance", "noise", "disorderly", "vagrancy", "obstruction",
            "sidewalk", "park hours",
        ],
    },
    {
        "key": "morality_vice",
        "label": "Morality / Vice",
        "blurb": "Adult, intoxicant, and morality regulation.",
        "terms": [
            "adult entertainment", "sexually oriented business", "nudity", "obscene",
            "lewd", "indecent", "gambling", "liquor", "alcoholic beverage", "cannabis",
            "marijuana", "massage establishment", "escort", "cabaret",
        ],
    },
    {
        "key": "business_permits",
        "label": "Business Permits",
        "blurb": "Licensing, permitting, and revocation language.",
        "terms": [
            "business license", "permit required", "application fee", "inspection required",
            "revocation", "suspension", "certificate of occupancy", "vendor permit",
            "peddler", "solicitor", "itinerant merchant",
        ],
    },
    {
        "key": "fines_penalties",
        "label": "Fines / Penalties",
        "blurb": "Sanctions, citations, and accumulating liability.",
        "terms": [
            "fine", "penalty", "misdemeanor", "infraction", "imprisonment", "jail",
            "civil penalty", "administrative citation", "lien", "abatement", "forfeiture",
            "each day shall constitute a separate offense",
        ],
    },
    {
        "key": "official_discretion",
        "label": "Official Discretion",
        "blurb": "Open-ended authority granted to officials.",
        "terms": [
            "in the opinion of", "at the discretion of", "may deny", "may revoke",
            "deemed necessary", "satisfactory to", "reasonable judgment", "public welfare",
            "good moral character", "character of the neighborhood",
        ],
    },
    {
        "key": "zombie_archaic",
        "label": "Zombie / Archaic",
        "blurb": "Text flag only — not a claim of enforceability.",
        "terms": [
            "sodomy", "fornication", "cohabitation", "vagrancy", "morals", "lewdness",
            "indecent exposure", "common drunkard", "fortune telling", "beggar", "tramp",
        ],
    },
]

THEME_KEYS: list[str] = [t["key"] for t in THEMES]

# --------------------------------------------------------------------------------------
# LOCUS chunk scores we aggregate (already z-scored upstream).
# --------------------------------------------------------------------------------------
LOCUS_SCORES = ["opacity", "paternalism", "enforcement_discretion", "problem_salience"]

# --------------------------------------------------------------------------------------
# Composite score weights. Each entry: component-percentile key -> weight (sum ≈ 1.0).
# Component keys: "<locusscore>_pct" or "<theme>_share_pct".
# --------------------------------------------------------------------------------------
SCORE_WEIGHTS: dict[str, dict[str, float]] = {
    "law_texture_score": {
        "opacity_pct": 0.20,
        "enforcement_discretion_pct": 0.20,
        "paternalism_pct": 0.15,
        "public_order_share_pct": 0.15,
        "fines_penalties_share_pct": 0.10,
        "business_permits_share_pct": 0.10,
        "housing_friction_share_pct": 0.10,
    },
    "housing_texture_score": {
        "zoning_share_pct": 0.30,
        "housing_friction_share_pct": 0.25,
        "opacity_pct": 0.20,  # MVP proxy for "opacity within zoning/housing laws"
        "business_permits_share_pct": 0.15,
        "official_discretion_share_pct": 0.10,
    },
    "enforcement_texture_score": {
        "enforcement_discretion_pct": 0.30,
        "fines_penalties_share_pct": 0.25,
        "public_order_share_pct": 0.20,
        "problem_salience_pct": 0.15,
        "official_discretion_share_pct": 0.10,
    },
    "morality_texture_score": {
        "morality_vice_share_pct": 0.40,
        "paternalism_pct": 0.25,
        "public_order_share_pct": 0.15,
        "zombie_archaic_share_pct": 0.10,
        "problem_salience_pct": 0.10,
    },
}

# Rule-Without-Voice weights (components mix demographic + texture percentiles).
RULE_WITHOUT_VOICE_WEIGHTS: dict[str, float] = {
    "governed_vs_voting_gap_pct": 0.25,
    "renter_share_pct": 0.20,
    "minority_cvap_gap_pct": 0.15,
    "enforcement_texture_pct": 0.20,
    "housing_texture_pct": 0.20,
}

# --------------------------------------------------------------------------------------
# Metric registry — drives map layers, scatter axes, and legends in the frontend.
# kind: score (0-100) | share (0-1) | mean (z-score) | categorical | count | margin
# group: how it's organized in pickers.
# --------------------------------------------------------------------------------------
METRICS: list[dict] = [
    {"key": "law_texture_score", "label": "Law Texture", "kind": "score", "group": "Texture",
     "desc": "Composite of opacity, enforcement discretion, paternalism, and burden-heavy theme shares."},
    {"key": "housing_texture_score", "label": "Housing Texture", "kind": "score", "group": "Texture",
     "desc": "Zoning + housing-friction + permit/discretion language intensity."},
    {"key": "enforcement_texture_score", "label": "Enforcement Texture", "kind": "score", "group": "Texture",
     "desc": "Enforcement discretion, fines/penalties, and public-order share."},
    {"key": "morality_texture_score", "label": "Morality Texture", "kind": "score", "group": "Texture",
     "desc": "Morality/vice share, paternalism, and archaic-language flags."},
    {"key": "mean_opacity", "label": "Opacity", "kind": "mean", "group": "LOCUS",
     "desc": "Mean LOCUS opacity (z-score) of sampled chunks."},
    {"key": "mean_paternalism", "label": "Paternalism", "kind": "mean", "group": "LOCUS",
     "desc": "Mean LOCUS paternalism (z-score)."},
    {"key": "mean_enforcement_discretion", "label": "Enforcement Discretion", "kind": "mean", "group": "LOCUS",
     "desc": "Mean LOCUS enforcement-discretion (z-score)."},
    {"key": "public_order_share", "label": "Public Order Share", "kind": "share", "group": "Themes",
     "desc": "Share of substantive chunks flagged public-order."},
    {"key": "zoning_share", "label": "Zoning Share", "kind": "share", "group": "Themes",
     "desc": "Share of substantive chunks flagged zoning."},
    {"key": "morality_vice_share", "label": "Morality/Vice Share", "kind": "share", "group": "Themes",
     "desc": "Share of substantive chunks flagged morality/vice."},
    {"key": "political_shift_label", "label": "Political Shift", "kind": "categorical", "group": "Politics",
     "desc": "County presidential-margin trend label, 2008–2024."},
    {"key": "dem_margin_2024", "label": "Dem Margin 2024", "kind": "margin", "group": "Politics",
     "desc": "Democratic minus Republican county vote margin, 2024 (percentage points)."},
    {"key": "rule_without_voice_score", "label": "Rule Without Voice", "kind": "score", "group": "Power",
     "desc": "Governed-vs-voting gap, renter share, minority CVAP gap, and burden texture (ACS-derived)."},
    {"key": "mismatch_score", "label": "Mismatch Score", "kind": "margin", "group": "Power",
     "desc": "Actual minus model-predicted law texture (OLS on ACS demographics + 2024 vote)."},
]

# Numeric metrics usable as scatter axes (excludes categorical).
SCATTER_AXES = [m["key"] for m in METRICS if m["kind"] != "categorical"] + [
    "renter_share", "college_attainment_rate", "median_home_value", "median_income",
    "poverty_rate", "foreign_born_share", "population", "law_count",
    "dem_margin_change_2012_2024",
]

POLITICAL_SHIFT_LABELS = [
    "blue_stable", "red_stable", "blue_shifting", "red_shifting", "swing", "mixed", "low_data",
]

# --------------------------------------------------------------------------------------
# FIPS lookups.
# --------------------------------------------------------------------------------------
STATE_FIPS_TO_ABBR: dict[str, str] = {
    "01": "al", "02": "ak", "04": "az", "05": "ar", "06": "ca", "08": "co", "09": "ct",
    "10": "de", "11": "dc", "12": "fl", "13": "ga", "15": "hi", "16": "id", "17": "il",
    "18": "in", "19": "ia", "20": "ks", "21": "ky", "22": "la", "23": "me", "24": "md",
    "25": "ma", "26": "mi", "27": "mn", "28": "ms", "29": "mo", "30": "mt", "31": "ne",
    "32": "nv", "33": "nh", "34": "nj", "35": "nm", "36": "ny", "37": "nc", "38": "nd",
    "39": "oh", "40": "ok", "41": "or", "42": "pa", "44": "ri", "45": "sc", "46": "sd",
    "47": "tn", "48": "tx", "49": "ut", "50": "vt", "51": "va", "53": "wa", "54": "wv",
    "55": "wi", "56": "wy",
}
ABBR_TO_NAME: dict[str, str] = {
    "al": "Alabama", "ak": "Alaska", "az": "Arizona", "ar": "Arkansas", "ca": "California",
    "co": "Colorado", "ct": "Connecticut", "de": "Delaware", "dc": "District of Columbia",
    "fl": "Florida", "ga": "Georgia", "hi": "Hawaii", "id": "Idaho", "il": "Illinois",
    "in": "Indiana", "ia": "Iowa", "ks": "Kansas", "ky": "Kentucky", "la": "Louisiana",
    "me": "Maine", "md": "Maryland", "ma": "Massachusetts", "mi": "Michigan",
    "mn": "Minnesota", "ms": "Mississippi", "mo": "Missouri", "mt": "Montana",
    "ne": "Nebraska", "nv": "Nevada", "nh": "New Hampshire", "nj": "New Jersey",
    "nm": "New Mexico", "ny": "New York", "nc": "North Carolina", "nd": "North Dakota",
    "oh": "Ohio", "ok": "Oklahoma", "or": "Oregon", "pa": "Pennsylvania",
    "ri": "Rhode Island", "sc": "South Carolina", "sd": "South Dakota", "tn": "Tennessee",
    "tx": "Texas", "ut": "Utah", "vt": "Vermont", "va": "Virginia", "wa": "Washington",
    "wv": "West Virginia", "wi": "Wisconsin", "wy": "Wyoming",
}

CAVEATS: list[str] = [
    "Civic Texture analyzes public legal text and public demographic/election data.",
    "Classifier results are probabilistic and may be wrong.",
    "A law appearing in a local code does not mean it is currently enforceable.",
    "Some laws may be obsolete, preempted, unconstitutional, superseded, or inapplicable to a given person or parcel.",
    "County-level harmonization is approximate. A county may contain many municipalities with different laws.",
    "In this build, demographic, election, and representation metrics are mock/synthetic placeholders.",
    "This site is for exploration, journalism, and research. It is not legal advice.",
]
