/* The look of the heat report and the gas use. */
export const REPORT = `
.reportTiles { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,13rem),1fr)); gap:var(--space-2); }
.reportHeading { display:flex; align-items:baseline; justify-content:space-between; gap:var(--space-2); flex-wrap:wrap; margin-bottom:var(--space-3); }
.reportHeading h2 { margin:0; }
.estimateBadge { color:var(--muted); border:var(--line); border-radius:20px; padding:2px 8px; }
.reportMetric { border:var(--line); border-radius:var(--round-small); display:grid; align-content:start; gap:var(--space-1); padding:var(--space-3); min-width:0; overflow-wrap:anywhere; }
.reportMetric b { font-size:clamp(1.18rem,4.2cqw,1.55rem); font-weight:650; line-height:1.2; }
.reportSecondary { font-size:var(--font); }
.lossCost { display:block; font-weight:500; margin-top:var(--space-1); }
.forecast { margin-top: var(--space-3); padding: var(--space-3); border-radius: var(--round-small); background: var(--tint); }
.gasCard { display:grid; gap:var(--space-2); align-content:start; }
.gasCard h2 { margin:0; }
.gasProjection { display:flex; flex-direction:column; gap:var(--space-2); }
.gasProjection h2,.gasProjection p { margin:0; }
.forecastKpis { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); grid-auto-rows:1fr; gap:var(--space-2); flex:1; }
.forecastKpi { display:grid; align-content:center; gap:var(--space-1); border:var(--line); border-radius:var(--round-small); padding:var(--space-3); min-width:0; overflow-wrap:anywhere; }
.gasProjection .forecastKpi .statVal { margin:0; font-size:clamp(1.3rem,3.4cqw,1.75rem); font-weight:650; line-height:1.25; }
.forecastDayKeys { display:flex; flex-wrap:wrap; justify-content:space-between; gap:var(--space-2); }
.forecastRecordedKey::before,.forecastModeledKey::before { content:''; display:inline-block; width:.8em;height:.8em;border-radius:2px;margin-right:5px;background:var(--main); }
.forecastModeledKey::before { background:repeating-linear-gradient(120deg,var(--main) 0 2px,transparent 2px 4px);border:1px solid var(--main); }
.gasHeadline { display:grid; gap:var(--space-1); margin-block:var(--space-2); }
.gasHeadline p { margin:0; }
.gasContributions { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:var(--space-2); }
.gasContribution { border:var(--line); border-radius:var(--round-small); display:grid; gap:var(--space-1); padding:var(--space-3); min-width:0; overflow-wrap:anywhere; align-content:start; }
.gasContribution b { font-size:var(--font-large); font-weight:500; }
.gasFavourable { color:color-mix(in srgb,var(--good) 45%,var(--text)); }
.gasUnfavourable { color:var(--bad-text); }
.gasSplit { border-top:var(--line); padding-top:var(--space-3); display:grid; gap:var(--space-3); }
.gasSplitHead { display:flex; flex-wrap:wrap; justify-content:space-between; align-items:baseline; gap:var(--space-2); }
.gasSplitHead h3 { margin:0; }
.gasSplitValues { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:var(--space-2); }
.gasSplitValue { display:grid; gap:var(--space-1); align-content:start; min-width:0; padding:var(--space-3); border:var(--line); border-radius:var(--round-small); }
.gasSplitValue b { font-size:clamp(1.3rem,3.4cqw,1.75rem); font-weight:650; line-height:1.2; }
.gasHeatKey::before,.gasWaterKey::before { content:''; display:inline-block; width:.7em; height:.7em; border-radius:2px; margin-right:5px; background:var(--heat); }
.gasWaterKey::before { background:var(--main); }
.gasShareBar { display:flex; width:100%; height:14px; border-radius:5px; overflow:hidden; }
.gasHeatSegment { background:var(--heat); }
.gasWaterSegment { background:var(--main); }

.gasHint { display: grid; gap: var(--space-3); justify-items: start; }
`;
