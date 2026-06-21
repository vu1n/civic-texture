"use client";

import { useMemo } from "react";
import type { AppData } from "@/lib/data";
import type { CountyMetric, LawCard } from "@/lib/types";
import { colorForValue, formatMetric, kfmt, POLITICAL_LABELS } from "@/lib/metrics";
import { useStore } from "@/lib/store";
import { C, FONT } from "@/lib/theme";

const YEARS = [2008, 2012, 2016, 2020, 2024];

export default function CountyPanel({ data }: { data: AppData }) {
  const selectedFips = useStore((s) => s.selectedFips);
  const setSelected = useStore((s) => s.setSelected);
  const rec = selectedFips ? data.metricsByFips.get(selectedFips) : null;

  const themeLabels = useMemo(() => {
    const m: Record<string, string> = {};
    for (const t of data.meta.themes) m[t.key] = t.label;
    return m;
  }, [data.meta.themes]);

  const cards = useMemo(() => {
    if (!rec) return [];
    return data.cards
      .filter((c) => c.county_fips === rec.county_fips)
      .sort((a, b) => b.confidence - a.confidence)
      .slice(0, 4);
  }, [data.cards, rec]);

  const topThemes = useMemo(() => {
    if (!rec) return [];
    const arr = data.meta.themes
      .map((t) => ({ key: t.key, label: t.label, share: (rec[`${t.key}_share`] as number) ?? 0 }))
      .sort((a, b) => b.share - a.share)
      .slice(0, 5);
    return arr;
  }, [data.meta.themes, rec]);

  // "Why" decomposition: split the cross-state law-texture gap into the part demographics predict
  // vs the residual "state effect" (= self.mismatch − neighbor.mismatch averaged).
  const borderDecomp = useMemo(() => {
    const neigh = (rec?.cross_state_neighbors ?? [])
      .map((n) => data.metricsByFips.get(n.county_fips))
      .filter((n): n is CountyMetric => !!n && typeof n.expected_law_texture_score === "number");
    if (!rec || neigh.length === 0 || typeof rec.expected_law_texture_score !== "number") return null;
    const mean = (xs: number[]) => xs.reduce((a, b) => a + b, 0) / xs.length;
    const actual = mean(neigh.map((n) => rec.law_texture_score - n.law_texture_score));
    const predicted = mean(neigh.map((n) => (rec.expected_law_texture_score as number) - (n.expected_law_texture_score as number)));
    return { actual, predicted, state: actual - predicted };
  }, [rec, data]);

  if (!rec) {
    return (
      <aside style={asideStyle}>
        <div style={{ padding: 24, fontFamily: FONT.sans, fontSize: 13, color: C.muted }}>
          Select a county on the map to see its civic texture.
        </div>
      </aside>
    );
  }

  const mockDemo = data.meta.mock?.demographics;
  const mockElect = data.meta.mock?.elections;
  // Some counties (CT planning-region geographies, certain AK boroughs) have no upstream
  // demographics/elections — left null, not fabricated. Render honest "no data" for them.
  const hasDemo = rec.demographics_real !== false && typeof rec.population === "number";
  const hasElect = rec.elections_real !== false && typeof rec.dem_margin_2024 === "number";
  const lawModel = data.meta.mismatch_model?.targets?.law_texture_score;
  const mm = rec.mismatch_score;
  const mmColor = colorForValue(data.metrics, "mismatch_score", mm);
  const mmBg = mm > 5 ? "#fbeef3" : mm < -5 ? "#e9f4f1" : "#f1f2f7";
  const mmDesc =
    mm > 5
      ? "More legal texture than its demographics & politics predict"
      : mm < -5
        ? "Less legal texture than its demographics & politics predict"
        : "About as much texture as its demographics predict";

  const dem24 = rec.dem_margin_2024;
  const trendColor = dem24 > 8 ? C.blue : dem24 < -8 ? C.red : "#7a7f9c";
  const maxThemeShare = Math.max(0.0001, ...topThemes.map((t) => t.share));

  return (
    <aside style={asideStyle} className="scroll-thin">
      <div style={{ padding: "22px 22px 30px" }}>
        <div>
          <div style={{ fontFamily: FONT.display, fontSize: 21, fontWeight: 700, color: C.navy, lineHeight: 1.15 }}>
            {rec.county_name}
          </div>
          <div style={{ fontFamily: FONT.mono, fontSize: 11, color: C.muted, marginTop: 4 }}>
            {rec.state} · FIPS {rec.county_fips} · {rec.law_count} law chunks (sampled)
          </div>
        </div>

        {/* mismatch hero */}
        {typeof mm === "number" ? (
          <div style={{ marginTop: 16, background: mmBg, borderRadius: 12, padding: "16px 18px" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
              <div style={{ fontFamily: FONT.display, fontSize: 44, lineHeight: 1, fontWeight: 700, color: mmColor }}>
                {formatMetric("mismatch_score", mm)}
              </div>
              <div>
                <div style={{ fontFamily: FONT.display, fontSize: 11, fontWeight: 600, letterSpacing: "0.05em", textTransform: "uppercase", color: mmColor }}>
                  Mismatch Score
                </div>
                <div style={{ fontFamily: FONT.sans, fontSize: 12, color: C.inkSoft, marginTop: 2, maxWidth: 230 }}>{mmDesc}</div>
              </div>
            </div>
            <div style={{ fontFamily: FONT.sans, fontSize: 11, color: C.muted, marginTop: 10 }}>
              Actual {Math.round(rec.law_texture_score)} vs model-predicted{" "}
              {typeof rec.expected_law_texture_score === "number" ? Math.round(rec.expected_law_texture_score) : "—"} law texture.
              {lawModel?.r2_cv5 != null && (
                <> Ridge OLS, {data.meta.mismatch_model?.n_features} features, {data.meta.mismatch_model?.targets && Object.keys(data.meta.mismatch_model.targets).length}-dimension; CV&nbsp;R²&nbsp;{lawModel.r2_cv5}.</>
              )}
            </div>
          </div>
        ) : (
          <div style={{ marginTop: 16, background: "#f1f2f7", borderRadius: 12, padding: "14px 16px", fontFamily: FONT.sans, fontSize: 12, color: C.inkSoft }}>
            <strong style={{ color: C.navy }}>Mismatch not modeled.</strong> No county-level ACS demographics
            upstream for this geography (e.g. Connecticut planning regions, some Alaska boroughs), so it's
            excluded from the model — law texture below is still real.
          </div>
        )}

        {/* texture bars — score + per-dimension mismatch (actual vs model) */}
        <Section
          title="Legal texture profile"
          aside={<span style={{ fontFamily: FONT.mono, fontSize: 9, color: C.faint }}>score · vs&nbsp;model</span>}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: 9 }}>
            {[
              { label: "Law texture", score: rec.law_texture_score, mm: rec.mismatch_score },
              { label: "Housing", score: rec.housing_texture_score, mm: rec.housing_mismatch },
              { label: "Enforcement", score: rec.enforcement_texture_score, mm: rec.enforcement_mismatch },
              { label: "Morality / vice", score: rec.morality_texture_score, mm: rec.morality_mismatch },
            ].map((d) => (
              <div key={d.label} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ fontFamily: FONT.sans, fontSize: 12, color: C.inkSoft, width: 96 }}>{d.label}</span>
                <div style={{ flex: 1, height: 7, background: "#eceef3", borderRadius: 4 }}>
                  <div style={{ width: `${d.score}%`, height: "100%", background: C.purple, borderRadius: 4 }} />
                </div>
                <span style={{ fontFamily: FONT.display, fontSize: 12, fontWeight: 600, color: C.navy, width: 22, textAlign: "right" }}>
                  {Math.round(d.score as number)}
                </span>
                <MismatchChip mm={d.mm as number | undefined} />
              </div>
            ))}
          </div>
        </Section>

        {/* cross-state border discontinuity */}
        {rec.is_border_county && (rec.cross_state_neighbors?.length ?? 0) > 0 && (
          <Section
            title="Across the state line"
            aside={<MismatchChip mm={rec.border_texture_gap as number | undefined} />}
          >
            <div style={{ fontFamily: FONT.sans, fontSize: 11, color: C.muted, marginBottom: 9 }}>
              {rec.county_name} vs adjacent counties in other states — similar geography, different state law.
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
              <BorderRow label={`${rec.county_name}, ${rec.state}`} score={rec.law_texture_score} self />
              {rec.cross_state_neighbors!.map((n) => (
                <BorderRow
                  key={n.county_fips}
                  label={`${n.county_name}, ${n.state}`}
                  score={n.law_texture_score}
                  onClick={() => setSelected(n.county_fips)}
                />
              ))}
            </div>
            {borderDecomp && <WhySeam d={borderDecomp} />}
          </Section>
        )}

        {/* political trend */}
        <Section
          title="Presidential trend 2008–2024"
          aside={
            hasElect ? (
              <span style={{ fontFamily: FONT.sans, fontSize: 11, fontWeight: 600, color: trendColor }}>
                {POLITICAL_LABELS[rec.political_shift_label] ?? rec.political_shift_label}
              </span>
            ) : null
          }
        >
          {hasElect ? (
            <>
              <Sparkbars rec={rec} />
              <div style={{ fontFamily: FONT.sans, fontSize: 10, color: C.faint, marginTop: 4 }}>
                Democratic two-party vote share each cycle{mockElect ? <em> (synthetic in this build)</em> : " — county presidential returns"}.
              </div>
            </>
          ) : (
            <div style={{ fontFamily: FONT.sans, fontSize: 12, color: C.muted }}>
              No county-level presidential returns for this geography (e.g. Alaska reports by state-house district, not borough).
            </div>
          )}
        </Section>

        {/* representation */}
        {hasDemo && typeof rec.rule_without_voice_score === "number" && (
          <div style={{ marginTop: 22, border: `1px solid ${C.purpleSoft}`, borderRadius: 12, padding: 16 }}>
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
              <span style={{ fontFamily: FONT.display, fontSize: 12, fontWeight: 600, color: C.purple }}>Rule Without Voice</span>
              <span style={{ fontFamily: FONT.display, fontSize: 22, fontWeight: 700, color: C.purple }}>
                {Math.round(rec.rule_without_voice_score)}
              </span>
            </div>
            <div style={{ height: 7, background: C.purpleSoft, borderRadius: 4, marginTop: 8 }}>
              <div style={{ width: `${rec.rule_without_voice_score}%`, height: "100%", background: C.purple, borderRadius: 4 }} />
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 5, marginTop: 12 }}>
              <KV k="Governed-vs-voting gap" v={formatMetric("governed_vs_voting_gap", rec.governed_vs_voting_gap)} />
              <KV k="Renter share" v={formatMetric("renter_share", rec.renter_share)} />
              <KV k="Enforcement texture" v={Math.round(rec.enforcement_texture_score)} />
            </div>
            <div style={{ fontFamily: FONT.sans, fontSize: 10, color: C.faint, marginTop: 10, lineHeight: 1.45 }}>
              Representation gap, not a judgment of residents.{" "}
              {mockDemo
                ? "Mock demographic & election inputs in this build."
                : "ACS 5-year + 2008–2024 returns; CVAP from ACS citizenship-by-age."}
            </div>
          </div>
        )}

        {/* demographics */}
        <Section title="Who lives here">
          {hasDemo ? (
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 1, background: "#eceef3", borderRadius: 9, overflow: "hidden" }}>
              {(
                [
                  ["Population", kfmt(rec.population)],
                  ["Median income", "$" + kfmt(rec.median_income)],
                  ["Poverty", formatMetric("poverty_rate", rec.poverty_rate)],
                  ["College", formatMetric("college_attainment_rate", rec.college_attainment_rate)],
                  ["Renters", formatMetric("renter_share", rec.renter_share)],
                  ["Median home", "$" + kfmt(rec.median_home_value)],
                ] as [string, string][]
              ).map(([k, v]) => (
                <div key={k} style={{ background: "#fff", padding: "10px 12px" }}>
                  <div style={{ fontFamily: FONT.mono, fontSize: 9, letterSpacing: "0.04em", textTransform: "uppercase", color: "#9298b4" }}>{k}</div>
                  <div style={{ fontFamily: FONT.display, fontSize: 15, fontWeight: 600, color: C.navy, marginTop: 2 }}>{v}</div>
                </div>
              ))}
            </div>
          ) : (
            <div style={{ fontFamily: FONT.sans, fontSize: 12, color: C.muted }}>
              No ACS 5-year county data for this geography (Connecticut moved to planning-region
              geographies in 2022; some Alaska boroughs use deprecated FIPS).
            </div>
          )}
        </Section>

        {/* top themes */}
        <Section title="Top law themes">
          <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
            {topThemes.map((t) => (
              <div key={t.key} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ fontFamily: FONT.sans, fontSize: 11, color: C.inkSoft, width: 120 }}>{t.label}</span>
                <div style={{ flex: 1, height: 6, background: "#f0eef8", borderRadius: 3 }}>
                  <div style={{ width: `${Math.round((t.share / maxThemeShare) * 100)}%`, height: "100%", background: C.purpleMid, borderRadius: 3 }} />
                </div>
                <span style={{ fontFamily: FONT.mono, fontSize: 10, color: C.muted, width: 34, textAlign: "right" }}>
                  {Math.round(t.share * 100)}%
                </span>
              </div>
            ))}
          </div>
        </Section>

        {/* flagged laws */}
        <Section title="Flagged ordinance snippets">
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {cards.length === 0 && (
              <div style={{ fontFamily: FONT.sans, fontSize: 12, color: C.muted }}>No theme-flagged snippets in the sample for this county.</div>
            )}
            {cards.map((card) => (
              <FlaggedCard key={card.law_id} card={card} themeLabels={themeLabels} />
            ))}
          </div>
        </Section>
      </div>
    </aside>
  );
}

const asideStyle: React.CSSProperties = {
  flex: "none",
  width: 420,
  background: C.surface,
  borderLeft: `1px solid ${C.line}`,
  overflowY: "auto",
};

function Section({ title, aside, children }: { title: string; aside?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div style={{ marginTop: 22 }}>
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginBottom: 10 }}>
        <span style={{ fontFamily: FONT.display, fontSize: 12, fontWeight: 600, color: C.navy }}>{title}</span>
        {aside}
      </div>
      {children}
    </div>
  );
}

function WhySeam({ d }: { d: { actual: number; predicted: number; state: number } }) {
  const sgn = (v: number) => (v > 0 ? "+" : "") + Math.round(v);
  const total = Math.abs(d.predicted) + Math.abs(d.state) || 1;
  const demoPct = (Math.abs(d.predicted) / total) * 100;
  return (
    <div style={{ marginTop: 11, paddingTop: 9, borderTop: `1px solid ${C.lineSoft}` }}>
      <div style={{ fontFamily: FONT.sans, fontSize: 11, color: C.inkSoft, lineHeight: 1.5 }}>
        Of the <b style={{ color: C.navy }}>{sgn(d.actual)}</b> avg gap, demographics predict{" "}
        <b style={{ color: C.purple }}>{sgn(d.predicted)}</b>; the <b style={{ color: C.magenta }}>state line</b> accounts
        for <b style={{ color: C.magenta }}>{sgn(d.state)}</b>.
      </div>
      <div style={{ display: "flex", height: 7, borderRadius: 4, overflow: "hidden", marginTop: 7, background: C.lineSoft }}>
        <div style={{ width: `${demoPct}%`, background: C.purple }} title={`demographics ${sgn(d.predicted)}`} />
        <div style={{ width: `${100 - demoPct}%`, background: C.magenta }} title={`state effect ${sgn(d.state)}`} />
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 3 }}>
        <span style={{ fontFamily: FONT.mono, fontSize: 9, color: C.purple }}>demographics</span>
        <span style={{ fontFamily: FONT.mono, fontSize: 9, color: C.magenta }}>state effect</span>
      </div>
    </div>
  );
}

function BorderRow({
  label,
  score,
  self,
  onClick,
}: {
  label: string;
  score: number;
  self?: boolean;
  onClick?: () => void;
}) {
  return (
    <div
      onClick={onClick}
      style={{ display: "flex", alignItems: "center", gap: 10, cursor: onClick ? "pointer" : "default" }}
    >
      <span style={{ fontFamily: FONT.sans, fontSize: 11, color: self ? C.navy : C.inkSoft, fontWeight: self ? 600 : 400, width: 150, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
        {label}
      </span>
      <div style={{ flex: 1, height: 6, background: "#eceef3", borderRadius: 3 }}>
        <div style={{ width: `${score}%`, height: "100%", background: self ? C.navy : C.purpleMid, borderRadius: 3 }} />
      </div>
      <span style={{ fontFamily: FONT.display, fontSize: 11, fontWeight: 600, color: self ? C.navy : C.inkSoft, width: 22, textAlign: "right" }}>
        {Math.round(score)}
      </span>
    </div>
  );
}

function MismatchChip({ mm }: { mm: number | undefined }) {
  if (typeof mm !== "number") return <span style={{ width: 36 }} />;
  const color = mm >= 10 ? C.magenta : mm <= -10 ? C.teal : C.faint;
  return (
    <span
      title="actual − model-predicted"
      style={{ fontFamily: FONT.mono, fontSize: 10, fontWeight: 500, color, width: 36, textAlign: "right" }}
    >
      {mm > 0 ? "+" : ""}
      {Math.round(mm)}
    </span>
  );
}

function KV({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div style={{ display: "flex", justifyContent: "space-between", fontFamily: FONT.sans, fontSize: 12, color: C.inkSoft }}>
      <span>{k}</span>
      <span style={{ color: C.navy, fontWeight: 500 }}>{v}</span>
    </div>
  );
}

function Sparkbars({ rec }: { rec: CountyMetric }) {
  const bars = YEARS.map((y) => {
    const margin = (rec[`dem_margin_${y}`] as number) ?? 0;
    const share = Math.max(28, Math.min(72, 50 + margin / 2));
    const h = ((share - 30) / 40) * 48 + 6;
    return { year: y, h, color: share >= 50 ? C.blue : C.red };
  });
  return (
    <>
      <div style={{ display: "flex", alignItems: "flex-end", gap: 5, height: 56 }}>
        {bars.map((b) => (
          <div key={b.year} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "flex-end", height: "100%" }}>
            <div style={{ width: "100%", height: `${b.h}px`, background: b.color, borderRadius: "3px 3px 0 0" }} />
          </div>
        ))}
      </div>
      <div style={{ display: "flex", gap: 5, marginTop: 4 }}>
        {bars.map((b) => (
          <span key={b.year} style={{ flex: 1, textAlign: "center", fontFamily: FONT.mono, fontSize: 8, color: C.faint }}>
            {b.year}
          </span>
        ))}
      </div>
    </>
  );
}

function FlaggedCard({ card, themeLabels }: { card: LawCard; themeLabels: Record<string, string> }) {
  const z = (v: number | null) => (v === null || v === undefined ? "—" : v.toFixed(2));
  return (
    <div style={{ border: `1px solid ${C.line2}`, borderRadius: 10, padding: 13 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8, flexWrap: "wrap" }}>
        {card.themes.slice(0, 2).map((t) => (
          <span key={t} style={{ fontFamily: FONT.display, fontSize: 10, fontWeight: 600, color: C.magenta, background: C.magentaSoft, padding: "2px 9px", borderRadius: 20 }}>
            {themeLabels[t] ?? t}
          </span>
        ))}
        <span style={{ fontFamily: FONT.mono, fontSize: 10, color: "#9298b4" }}>conf {card.confidence.toFixed(2)}</span>
      </div>
      {card.header && (
        <div style={{ fontFamily: FONT.display, fontSize: 11, fontWeight: 600, color: C.inkSoft, marginBottom: 5 }}>{card.header}</div>
      )}
      <div style={{ fontFamily: FONT.sans, fontSize: 13, lineHeight: 1.55, color: "#3c4054" }}>{card.excerpt}</div>
      <div style={{ display: "flex", gap: 5, flexWrap: "wrap", marginTop: 9 }}>
        {card.matched_terms.slice(0, 4).map((m) => (
          <span key={m} style={{ fontFamily: FONT.mono, fontSize: 9, color: C.slate, background: "#f1f2f7", padding: "2px 7px", borderRadius: 4 }}>
            {m}
          </span>
        ))}
      </div>
      <div style={{ display: "flex", gap: 14, marginTop: 10, paddingTop: 9, borderTop: `1px solid ${C.lineSoft}` }}>
        <ZStat label="opacity" v={z(card.opacity)} />
        <ZStat label="discretion" v={z(card.enforcement_discretion)} />
        <ZStat label="paternalism" v={z(card.paternalism)} />
      </div>
      <div style={{ fontFamily: FONT.sans, fontSize: 10, color: C.faint, marginTop: 8 }}>Text match · not a finding of enforceability.</div>
    </div>
  );
}

function ZStat({ label, v }: { label: string; v: string }) {
  return (
    <div>
      <span style={{ fontFamily: FONT.mono, fontSize: 9, color: "#9298b4" }}>{label} </span>
      <span style={{ fontFamily: FONT.display, fontSize: 11, fontWeight: 600, color: C.navy }}>{v}</span>
    </div>
  );
}
