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

## Law–Demographic Mismatch (fitted model)

Mismatch is a **regression residual** — actual minus model-predicted law texture, in 0–100 score
points (`pipelines/.../model.py`):

```
predicted = RidgeOLS(law_texture_score ~ standardized[
              log(population), median_income, median_home_value, college_attainment_rate,
              renter_share, poverty_rate, foreign_born_share, over_65_share,
              hispanic_share, black_share, dem_margin_2024, turnout_rate ])
mismatch_score = law_texture_score − predicted          (signed, ~−50…+50)
```

Ridge λ=1 on standardized features (intercept unpenalized); missing values imputed to the column
mean. Fit quality is reported in `metadata.json` → `mismatch_model` (R², RMSE, standardized
coefficients) and surfaced in the county panel. Current fit: **R² ≈ 0.19** — demographics/politics
explain only a fraction of legal texture, which is precisely why the residual is interesting.

Positive ⇒ more legal texture than the model predicts from a county's demographics + 2024 vote;
negative ⇒ less. It is a residual, **not** a causal claim. (Earlier builds used a heuristic
percentile-proxy; that is fully replaced.)
