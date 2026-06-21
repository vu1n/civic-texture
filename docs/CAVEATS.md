# Caveats

Civic Texture analyzes **public legal text** and **public demographic/election data**. It is an
exploration, journalism, and research tool — **not legal advice**, and not a determination of what
is enforceable anywhere.

## What the classifiers actually do

The theme classifiers are **transparent keyword + regex matchers**, used as *weak labels*. A theme
flag means **the text matched a pattern**, not that a place "bans" or "enforces" anything. Read every
flag as one of:

- "Text match found"
- "Appears in local code"
- "Potential zombie/obsolete law"
- "Classifier flagged this section"
- "Needs legal review"

Classifier results are probabilistic and **may be wrong** (false positives and false negatives).

## A law in a code is not a law in force

A section appearing in a local code does **not** mean it is currently enforceable. Laws may be
**obsolete, preempted, unconstitutional, superseded, repealed, or inapplicable** to a given person or
parcel. This is especially true for the **Zombie / Archaic** theme, which is a *text flag only* and
must never be read as "this is enforced."

## County harmonization is approximate

LOCUS is a **county-harmonized access layer**. It does **not** determine the controlling legal
authority for every parcel, person, or business. A single county can contain **many municipalities**
with different — sometimes conflicting — laws. We aggregate to the county only to make the data
mappable.

## Sampling bias (MVP `build_sample`)

The sample pipeline pulls law chunks via the HuggingFace rows API in **contiguous slices**. Because a
jurisdiction's code is ordered by title/chapter, a slice over-represents whatever section it lands in.
Per-county **theme shares from the sample are therefore noisy**; treat them as indicative, not exact.
`build_all` reads the full dataset and does not have this bias. Sampled metrics are labeled as such in
the UI (`metrics_source: "sample"`).

## Demographics & elections

Demographics are **real ACS 5-year estimates** (via the keyless CensusReporter API) and elections are
**real county presidential returns 2008–2024** (tonmcg). Voting-age and citizen-voting-age population
come from ACS table **B05003** (sex × age × citizenship); turnout is real 2024 votes ÷ VAP.

Two honest limits: (1) **CVAP** here is the ACS-derived proxy, not the Census Bureau's special CVAP
tabulation, so representation metrics are estimates; (2) **mismatch** is a fitted-model residual
(ridge OLS of law texture on real demographics + 2024 vote, R² ≈ 0.19) — interpretable, but a
residual, not a causal claim. The `metadata.json`
`mock` flags report whether a given build fell back to synthetic data (it does only if the ACS/election
fetch fails); when real, the flags are `false` and the UI copy updates accordingly.

## Language & framing rules

This product ranks and compares **legal text, governing systems, representation structures, policy
burdens, and the mismatch between residents and rule-makers** — never people or communities.

- Do **not** describe communities pejoratively.
- Do **not** imply that demographic groups *cause* laws.
- Use "mismatch," "representation gap," and "policy burden" — never "bad population" or "problem area."

> Laws have texture. Power has texture. Civic life has texture. Make that texture visible.
