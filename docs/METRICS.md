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

## Cross-state border discontinuity

County **adjacency** is computed from shared boundary vertices in the us-atlas topology (`features.py`).
For each county we record its cross-state neighbors and `border_texture_gap` = its `law_texture_score`
minus the mean of its adjacent counties **in other states**. Adjacent same-state counties differ in law
texture by ~17 points on average; adjacent **cross-state** counties differ by ~24 — i.e., the state line
itself adds ~7 points of difference between otherwise-similar neighbors. The county panel surfaces this
("Across the state line") so you can compare a county directly to its cross-border neighbors. It is a
diagnostic, not a model feature (it uses neighbors' law texture, so it would leak into the mismatch model).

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

## Law–Demographic Mismatch (per-dimension fitted models)

Mismatch is a **regression residual** — actual minus model-predicted texture, in 0–100 score points.
A separate ridge OLS is fit **per dimension** (`law`, `housing`, `enforcement`, `morality`) on the
same ~36 standardized **exogenous** features (no law-side inputs → no leakage), so each county gets a
`mismatch_score` (law, the headline) plus `housing_mismatch` / `enforcement_mismatch` /
`morality_mismatch` that roll up the where-from. See `pipelines/.../model.py` + `features.py`.

```
predicted_dim = RidgeOLS(dim_texture ~ standardized features)
<dim>_mismatch = dim_texture − predicted_dim          (signed, ~−50…+50)
```

**Feature families** (all non-law): geography (log density, log population, land area, latitude);
economy/housing market (home value, income, rent burden, poverty, college, renter share, Gini);
composition (foreign-born, 65+, racial diversity index, Hispanic/Black share); rootedness & churn
(% born in-state, mover rate, in-migration from out-of-state, educational sorting); industry mix
(public-admin, tourism, ag/mining, FIRE, manufacturing shares); built form (single-family vs
multifamily share); politics (Dem margin, change, volatility, lean-vs-state); institutional/policy
(alcohol-control state, recreational-cannabis state, Census region).

**Regularization & validation.** Ridge λ on standardized features (intercept unpenalized), missing
imputed to the column mean. λ is **tuned by cross-validation**: with 36 features on ~365 counties,
heavy shrinkage (λ≈150) generalizes best — light ridge overfits (in-sample up, CV down). We report
three R²s in `metadata.json` → `mismatch_model.targets`:

| dimension | in-sample | 5-fold CV | leave-one-state-out |
| --- | --- | --- | --- |
| law | 0.24 | **0.16** | 0.07 |
| housing | 0.25 | **0.16** | 0.02 |
| enforcement | 0.15 | 0.06 | −0.04 |
| morality | 0.21 | 0.13 | −0.11 |

The honest read: demographics/geography explain ~16% of *housing*/*law* texture out-of-fold, less for
*enforcement*/*morality*, and **little transfers across state lines** (low/negative leave-one-state-out)
— local legal texture is heavily state-institutional. That gap is the point of the residual. Positive
⇒ more texture than the model predicts; negative ⇒ less. A residual, **not** a causal claim.
