// Mirrors the pipeline export contract (see pipelines/src/civic_texture/export_frontend.py).

export type MetricKind = "score" | "share" | "mean" | "categorical" | "count" | "margin";

export interface MetricDef {
  key: string;
  label: string;
  kind: MetricKind;
  group: string;
  desc: string;
}

export interface ThemeDef {
  key: string;
  label: string;
  blurb: string;
  terms: string[];
}

export interface MetricStat {
  kind: MetricKind;
  domain?: [number, number];
  stops?: number[];
  diverging?: boolean;
  categories?: string[];
}

export interface Metadata {
  name: string;
  tagline: string;
  build_time: string;
  generated_with: string;
  metrics_source: "sample" | "full";
  mock: { demographics: boolean; elections: boolean; power: boolean };
  counts: {
    counties_with_data: number;
    counties_total: number;
    law_chunks_sampled: number;
    law_cards: number;
    unmatched_county_rows: number;
  };
  themes: ThemeDef[];
  metrics: MetricDef[];
  metric_stats: Record<string, MetricStat>;
  scatter_axes: { key: string; label: string }[];
  score_weights: Record<string, Record<string, number>>;
  mismatch_model?: {
    n: number;
    n_features: number;
    ridge: number;
    features: string[];
    targets: Record<
      string,
      {
        r2_insample: number | null;
        r2_cv5: number | null;
        r2_loso: number | null;
        rmse: number;
        coefficients: Record<string, number>;
      }
    >;
  } | null;
  political_shift_labels: string[];
  caveats: string[];
}

// One flat county record. Known fields are typed; everything is also indexable by key
// so metric selectors can read arbitrary numeric columns.
export interface CountyMetric {
  county_fips: string;
  county_name: string;
  state: string;
  law_count: number;
  substantive_law_count: number;
  law_texture_score: number;
  housing_texture_score: number;
  enforcement_texture_score: number;
  morality_texture_score: number;
  rule_without_voice_score: number;
  mismatch_score: number;
  mismatch_label: string;
  political_shift_label: string;
  dem_margin_2024: number;
  dem_margin_change_2012_2024: number;
  dem_margin_slope_2008_2024: number;
  renter_share: number;
  homeowner_share: number;
  college_attainment_rate: number;
  median_home_value: number;
  median_income: number;
  poverty_rate: number;
  foreign_born_share: number;
  population: number;
  total_population: number;
  voting_age_population: number;
  citizen_voting_age_population: number;
  cvap_share: number;
  turnout_rate: number;
  governed_vs_voting_gap: number;
  renter_representation_gap: number;
  minority_cvap_gap: number;
  white_share: number;
  black_share: number;
  hispanic_share: number;
  asian_share: number;
  under_18_share: number;
  over_65_share: number;
  // provenance
  demographics_real?: boolean;
  elections_real?: boolean;
  // border discontinuity
  is_border_county?: boolean;
  border_texture_gap?: number | null;
  border_demo_predicted?: number | null;
  border_state_effect?: number | null;
  cross_state_neighbors?: CrossStateNeighbor[];
  [key: string]: number | string | boolean | null | undefined | CrossStateNeighbor[];
}

export interface CrossStateNeighbor {
  county_fips: string;
  county_name: string;
  state: string;
  law_texture_score: number;
}

export interface LawCard {
  law_id: string;
  county_fips: string;
  state: string;
  county: string;
  city: string | null;
  header: string;
  excerpt: string;
  themes: string[];
  confidence: number;
  matched_terms: string[];
  opacity: number | null;
  paternalism: number | null;
  enforcement_discretion: number | null;
  problem_salience: number | null;
}

export interface DemMarginSeries {
  year: number;
  margin: number;
}
