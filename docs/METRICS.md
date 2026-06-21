# Metrics

All composite scores are built from **percentiles computed across the counties present in the build**
(0–1), combined with fixed weights, then scaled to **0–100**. Because they are relative, a score of 70
means "70-ish percentile of this build's counties," not an absolute quantity.

> Single source of truth: weights and definitions live in `pipelines/src/civic_texture/schemas.py`
> (`METRICS`, `THEMES`) and are emitted to `apps/web/public/data/metadata.json`. The frontend reads
> them from there — it does not hardcode metric lists.

## LOCUS component aggregates (per county)

`mean_opacity`, `mean_paternalism`, `mean_enforcement_discretion`, `mean_problem_salience` — simple
means of the (already z-scored) LOCUS chunk scores. `law_count`, `substantive_law_count`.

## Theme shares (per county)

For each of the 8 themes: `share = flagged_substantive_chunks / substantive_chunks`. Themes and their
keyword lists are in `THEMES`.

## Composite texture scores (0–100)

```
law_texture_score        = 0.20·opacity_pct + 0.20·enforcement_discretion_pct + 0.15·paternalism_pct
                         + 0.15·public_order_share_pct + 0.10·fines_penalties_share_pct
                         + 0.10·business_permit_share_pct + 0.10·housing_friction_share_pct

housing_texture_score    = 0.30·zoning_share_pct + 0.25·housing_friction_share_pct + 0.20·opacity_pct
                         + 0.15·business_permit_share_pct + 0.10·official_discretion_share_pct

enforcement_texture_score= 0.30·enforcement_discretion_pct + 0.25·fines_penalties_share_pct
                         + 0.20·public_order_share_pct + 0.15·problem_salience_pct
                         + 0.10·official_discretion_share_pct

morality_texture_score   = 0.40·morality_vice_share_pct + 0.25·paternalism_pct + 0.15·public_order_share_pct
                         + 0.10·zombie_archaic_share_pct + 0.10·problem_salience_pct
```

(Housing's "opacity within zoning/housing laws" term is approximated by overall opacity percentile in
the MVP.)

## Political shift (real county returns 2008–2024)

```
dem_margin            = Dem two-party share − Rep two-party share   (percentage points)
change_2012_2024      = dem_margin_2024 − dem_margin_2012
```

Labels: `blue_stable` (margin>10, |change|<5), `red_stable` (margin<−10, |change|<5),
`blue_shifting` (change≥10), `red_shifting` (change≤−10), `swing` (|margin|<5), else `mixed`.

## Rule Without Voice (real ACS-derived inputs)

```
governed_vs_voting_gap = 1 − citizen_voting_age_population / total_population   (VAP fallback ⇒ low confidence)

rule_without_voice_score = 0.25·governed_vs_voting_gap_pct + 0.20·renter_share_pct
                         + 0.15·minority_cvap_gap_pct + 0.20·enforcement_texture_pct
                         + 0.20·housing_texture_pct
```

## Law–Demographic Mismatch

MVP uses a **percentile residual** against a demographic/political proxy expectation, not a regression:

```
expected_proxy_score = weighted_blend(home_value_pct, college_pct, renter_pct, density_pct, …)
mismatch_score       = percentile(actual_law_texture_score) − percentile(expected_proxy_score)   (×100, signed)
```

Positive ⇒ more legal texture than similar counties; negative ⇒ less. Future work replaces the proxy
with a fitted model. The proxy now rides on **real ACS demographics**, so mismatch is interpretable
(positive ⇒ more legal texture than a county's wealth/education/tenure/size/poverty profile predicts),
but it remains a heuristic residual, not a causal claim.
