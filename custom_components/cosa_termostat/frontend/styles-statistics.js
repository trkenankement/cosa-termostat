/* The look of the statistics: periods, columns and their table. */
export const STATISTICS = `
.calendarNavigation { display:grid; grid-template-columns:var(--touch) minmax(0,1fr) var(--touch); gap:var(--space-2); align-items:center; width:min(100%,480px); margin-inline:auto; }
.periodChoices { justify-content:center; }
.calendarNavigation button { padding: 0; min-width: 0; font-size: 1.5rem; }
.calendarRange { text-align: center; overflow-wrap: anywhere; }
.calendarRange small { display: block; font-size: var(--font-small); }
.periodChoices button { min-width: var(--touch); }
.statColumns { display: grid; gap: var(--space-3); min-width: 0; }
.statColumns > * { min-width: 0; }
.statSummary { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); }
.statSummaryTile { display: grid; gap: var(--space-2); min-width: 0; overflow-wrap: anywhere; }
.statSummaryTile .muted { font-size:var(--font-small); color:var(--muted); }
.statSummaryTile .statVal { font-size:clamp(1.18rem,4.5cqw,1.65rem); font-weight:650; line-height:1.2; }
@container page (min-width: 900px) {
  .statSummary { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .statColumns { grid-template-columns: repeat(2, minmax(0, 1fr)); align-items: stretch; }
  .statColumns > section { align-content:start; }
}
.demandTop { width:100%; display:grid; gap:var(--space-3); align-items:center; }
@container page (min-width:900px) {
  .demandTop { grid-template-columns:minmax(0,1fr) minmax(0,1fr); }
  .statHero .chart { height:150px; }
  .statHero .column i { max-width:54px; }
  .comfort { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:var(--space-5); align-items:center; }
}
.demandMetric { display:grid; gap:var(--space-1); padding:var(--space-2); min-width:0; border:var(--line); border-radius:var(--round-small); overflow-wrap:anywhere; }
.stackedHistory { width:100%; min-width:0; display:grid; gap:var(--space-2); margin-top:var(--space-2); }
.stackedHistory h3 { margin:0; font-size:var(--font-title); }

.tempGrid { stroke:var(--divider-color,rgba(0,0,0,.12)); stroke-width:1; vector-effect:non-scaling-stroke; }
.chartSelection { fill:var(--tint); }
.chartCursor { stroke:var(--main); stroke-width:1; stroke-dasharray:3 3; vector-effect:non-scaling-stroke; }
.roomTrace,.targetTrace { stroke-width:1.65; vector-effect:non-scaling-stroke; }
.roomTrace { stroke:var(--main); fill:var(--main); }
.targetTrace { stroke:var(--text); fill:var(--text); stroke-dasharray:4 3; }
.sharedDates { margin-left:3.2rem; margin-right:3.2rem; position:relative; min-height:1.55em; }
.sharedDates > span { position:absolute; top:0; transform:translateX(-50%); width:max-content; text-align:center; white-space:nowrap; color:var(--muted); font-size:.75rem; }
.combinedHistory { display:grid; gap:var(--space-1); min-width:0; }
.combinedPlot { display:grid; grid-template-columns:3.2rem minmax(0,1fr) 3.2rem; grid-template-rows:minmax(0,1fr); min-width:0; min-height:0; height:230px; }
.combinedAxis { position:relative; color:var(--muted); min-height:0; height:100%; }
.combinedAxis span { position:absolute; transform:translateY(-50%); white-space:nowrap; }
.leftAxis span { right:var(--space-2); }
.rightAxis span { left:var(--space-2); }
.combinedCanvas { position:relative; min-width:0; min-height:0; height:100%; overflow:hidden; }
.combinedCanvas svg { position:absolute; inset:0; display:block; width:100%; height:100%; }
.combinedHitArea { position:absolute; inset:0; display:flex; }
.combinedHit { flex:1 1 0; min-width:0; height:100%; cursor:pointer; background:transparent !important; touch-action:pan-y; }
.combinedHit[aria-selected=true]::before { display:none; }
.combinedHitArea:focus-visible { outline:2px solid var(--main); outline-offset:2px; }
.demandBar { fill:var(--heat); opacity:.84; }
.pointMarker { stroke-dasharray:none; stroke-linecap:round; vector-effect:non-scaling-stroke; }
.partialBar { opacity:.5; }
.demandZero { stroke:var(--heat); stroke-width:2; vector-effect:non-scaling-stroke; }
.missingMark { stroke:var(--muted); stroke-dasharray:2 2; stroke-width:1; vector-effect:non-scaling-stroke; }
.demandLabel::before { content:''; display:inline-block; width:18px; vertical-align:middle; margin-inline-end:5px; border-block-start:4px solid var(--heat); }
@container page (min-width:900px) { .combinedPlot { height:300px; } }
.chartLegend { display:flex; gap:var(--space-3); flex-wrap:wrap; justify-content:flex-end; }

.roomLabel,.targetLabel { color:var(--text); }
.flowGuidance { margin-block: var(--space-3); padding: var(--space-3); border: var(--line); border-radius: var(--round-small); }
.gasSplit { margin-block: var(--space-3); }
.gasProjection .statVal { margin-top: var(--space-3); }
.gasProjection .dayCoverage { background: var(--tint); }
.dayCoverage { display: flex; height: 8px; border-radius: 4px; overflow: hidden; margin-block: var(--space-3); }
.dayCoverage span:first-child { background: var(--main); }
.dayCoverage span:last-child { background: repeating-linear-gradient(120deg, var(--main) 0 2px, transparent 2px 5px); }
.statSummaryTile:first-child { border-inline-start:4px solid var(--heat); }
.statSummaryTile:last-child { border-inline-end:4px solid var(--heat); }
.runSummary { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:var(--space-2); margin:var(--space-3) 0; }
.runSummaryMetric { border:var(--line); border-radius:var(--round-small); padding:var(--space-2); display:grid; gap:var(--space-1); min-width:0; overflow-wrap:anywhere; }
.runSummaryMetric b { font-size:var(--font-title); }
.recentRuns { list-style:none; margin:var(--space-1) 0; padding:0; }
.runHeader { display:none; }
.runItem { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); column-gap:var(--space-3); row-gap:var(--space-2); align-items:baseline; padding:var(--space-3) 0; }
.runItem + .runItem { border-top:var(--line); }
.runItem > div { display:grid; gap:var(--space-1); min-width:0; overflow-wrap:anywhere; }
.runItem b { font-weight:500; }
.runWhen b,.runDuration b { font-weight:600; }
.runDuration,.runDelta { text-align:end; }
.runDuration b { font-size:var(--font-title); }
.runHeading { display:flex; align-items:baseline; flex-wrap:wrap; gap:var(--space-2); justify-content:space-between; }
.runHeading h2 { margin:0; }
.durationTrack { height:6px; border-radius:6px; overflow:hidden; background:color-mix(in srgb,var(--heat) 13%,var(--card)); }
.durationTrack span { display:block; height:100%; border-radius:inherit; background:var(--heat); }
.runLabel { color:var(--muted); }
@container page (max-width:739px) {
  .runItem { padding-block:var(--space-2); row-gap:var(--space-1); }
  .runWhen .runLabel,.runDuration .runLabel { position:absolute; width:1px; height:1px; clip-path:inset(50%); overflow:hidden; white-space:nowrap; }
}
@container page (min-width:740px) {
  .runHeader,.runItem { display:grid; grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) minmax(0,1.15fr) minmax(0,.65fr); gap:var(--space-3); align-items:center; }
  .runHeader { padding:var(--space-2) 0; border-bottom:var(--line); }
  .runItem { padding-block:var(--space-3); }
  .runItem .runLabel { display:none; }
  .runDuration,.runDelta { text-align:start; }
}
.roomLabel::before, .targetLabel::before { content: ''; display: inline-block; width: 18px; vertical-align: middle; margin-inline-end: 5px; border-block-start: 2px solid var(--main); }
.targetLabel::before { border-block-start: 2px dashed var(--text); }
.statHero { display:grid; gap:var(--space-2); justify-items:start; align-content:start; }
.efficiencyGrid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:var(--space-2); }
.efficiencyMetric { display:grid; align-content:start; gap:var(--space-1); border:var(--line); border-radius:var(--round-small); padding:var(--space-3); overflow-wrap:anywhere; min-width:0; }
.behaviorGrid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:var(--space-2); }
.behaviorMetric { display:grid; align-content:start; gap:var(--space-1); padding:var(--space-3); min-width:0; border:var(--line); border-radius:var(--round-small); overflow-wrap:anywhere; }
.behaviorMetric b { font-size:clamp(1.18rem,4.2cqw,1.55rem); line-height:1.2; font-weight:650; }
.behaviorMetric b.behaviorMissing { font-size:var(--font); color:var(--muted); }
@container page (max-width:899px) { .behaviorGrid.withAccuracy .behaviorMetric:last-child { grid-column:1/-1; } }
@container page (min-width:900px) { .behaviorGrid.withAccuracy { grid-template-columns:repeat(3,minmax(0,1fr)); } }
.efficiencyMetric b { font-size:clamp(1.15rem,4.2cqw,1.55rem); font-weight:650; line-height:1.2; }
@container page (min-width:900px) { .efficiencyGrid { grid-template-columns:repeat(4,minmax(0,1fr)); } }
.statHero h2 { margin: 0; }
.verdict { font-size: var(--font-title); font-weight: 500; }

.chart { position:relative; width:100%; height:116px; margin:var(--space-2) 0; }
.gridLine { position: absolute; left: 3.2rem; right: 0; border-top: var(--line); }
.gridLine span {
  position: absolute;
  right: calc(100% + var(--space-2));
  transform: translateY(-50%);
  font-size: 0.75rem;
  color: var(--muted);
  white-space: nowrap;
}
.columnsArea { position: absolute; inset: 0 0 0 3.2rem; display: flex; }
.column { position: relative; flex: 1 1 0; min-width: 0; display: flex; align-items: flex-end; justify-content: center; }
.column i { width: calc(100% - 2px); max-width: 24px; min-height: 0; border-radius: 4px 4px 0 0; background: var(--heat); }
.column.running i { opacity: 0.55; }
.column[aria-selected=true] { background:var(--tint); }
.column[aria-selected=true]::before { content:''; position:absolute; top:0; bottom:0; left:50%; border-left:1px dashed var(--main); pointer-events:none; }
.column i { position:relative; }
.column[aria-selected=true] i { outline:1px solid var(--heat); }
.column { cursor:pointer; }
.emptyBar { color:var(--muted); font-size:.75rem; }
.columnName {
  position: absolute;
  top: calc(100% + 4px);
  left: 50%;
  transform: translateX(-50%);
  font-size: 0.75rem;
  color: var(--muted);
  white-space: nowrap;
}
.partly { display: block; color: var(--muted); }
.chartTip {
  position: absolute;
  top: 0;
  z-index: 1;
  display: grid;
  padding: var(--space-2) var(--space-3);
  border: var(--line);
  border-radius: var(--space-2);
  background: var(--card);
  box-shadow: 0 2px 10px rgb(0 0 0 / 0.22);
  font-size: var(--font-small);
  pointer-events: none;
}
.chartTip b { font-size: var(--font); }
/* Very large letters on a small phone: the table keeps to the page instead of widening it. */
table { width: 100%; border-collapse: collapse; font-size: min(var(--font), 6cqw); }
th, td { padding: 9px 4px; border-top: var(--line); text-align: right; font-weight: 400; }
thead th { border-top: 0; font-size: min(var(--font-small), 5.4cqw); color: var(--muted); }
tr > :first-child { text-align: left; }

.segments {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: 1fr;
  overflow: hidden;
  border: 1px solid var(--edge);
  border-radius: var(--round-small);
}
.segments button { min-width: 0; padding-inline: var(--space-1); border: 0; border-radius: 0; }
.segments button + button { border-left: var(--line); }
.segments button:focus-visible { outline-offset: -3px; }
.comfort .small { margin: var(--space-3) 0 var(--space-2); }

.chartTooltip { position:absolute; z-index:3; pointer-events:none; width:min(12rem,100%); box-sizing:border-box; top:8px; left:clamp(min(6rem,50%),var(--point),calc(100% - min(6rem,50%))); transform:translateX(-50%); display:grid; gap:4px; padding:8px 10px; background:var(--card); border:var(--line); border-radius:var(--round-small); box-shadow:0 3px 12px rgba(0,0,0,.16); font-size:var(--font-small); }
.tooltipDate { color:var(--text); margin-block-end:3px; }
.tooltipMetric { display:flex; align-items:baseline; justify-content:space-between; gap:8px; }
.tooltipMetric span::before { content:''; display:inline-block; width:7px; height:7px; border-radius:50%; margin-inline-end:5px; vertical-align:middle; background:var(--muted); }
.tooltipMetric .tooltipDemand::before { background:var(--heat); }
.tooltipMetric .tooltipRoom::before { background:var(--main); }
.tooltipMetric .tooltipTarget::before { background:var(--text); }

.gasCard .gasSplit { margin-block:0 var(--space-3); }
.gasCard .gasHeadline { padding-block-start:var(--space-3); border-block-start:var(--line); }
.runSummaryMetric b { font-size:clamp(1.18rem,3.2cqw,1.55rem); line-height:1.15; font-weight:650; }
.runSummaryMetric .small { font-size:var(--font-small); color:var(--muted); }
.runWhen b,.runRoom b,.runDelta b { font-variant-numeric:tabular-nums; }
.runDuration b { font-weight:650; font-variant-numeric:tabular-nums; }
.runRoom b { font-weight:550; }
.runItem .durationTrack { height:7px; }

.efficiencyGrid,.behaviorGrid,.reportTiles { gap:var(--space-2); align-items:stretch; }
.efficiencyMetric,.behaviorMetric,.reportMetric { padding:var(--space-3); border:1px solid color-mix(in srgb,var(--edge) 62%,transparent); background:color-mix(in srgb,var(--text) 3%,var(--card)); border-radius:var(--round-small); display:grid; align-content:start; gap:7px; min-width:0; }
.kpiLabel { display:flex; align-items:flex-start; gap:6px; font-weight:550; color:var(--muted); line-height:1.3; }
.kpiLabel .glyph { flex:none; width:17px; height:17px; color:var(--muted); }
.efficiencyMetric b,.behaviorMetric b,.reportMetric b { font-size:clamp(1.18rem,4.2cqw,1.62rem); font-weight:650; font-variant-numeric:tabular-nums; line-height:1.16; }
.behaviorMetric b.behaviorMissing { font-size:var(--font); font-weight:600; }
.efficiencyMetric > .small:last-child,.behaviorMetric > .small:last-child,.reportMetric > .small:last-child { line-height:1.4; }
.reportMetric .reportSecondary { font-size:var(--font-small); color:var(--muted); font-weight:550; }
@container page (min-width:900px) { .kpiLabel { min-height:2.5em; } }

.compactDemandTop { display:flex; justify-content:flex-end; width:100%; }
.compactDemandMetric { display:grid; gap:3px; padding:var(--space-2) var(--space-3); min-width:min(100%,13rem); }
.demandRatio,.demandAverage { display:flex; align-items:baseline; justify-content:space-between; gap:var(--space-2); }
.demandRatio b { font-size:var(--font-title); font-weight:650; }
.demandAverage b { font-size:var(--font-title); font-weight:650; }
@container page (max-width:899px) { .efficiencyMetric .kpiLabel { min-height:2.6em; } }

.gasSplitSecondary { font-weight:600; color:var(--muted); }
.gasCard .gasSplit { margin-block:0; }

.combinedAxis.leftAxis span { color:color-mix(in srgb,var(--heat) 72%,var(--text)); }
.combinedAxis.rightAxis span { color:var(--link); }

.compactDemandTop { display:grid; grid-template-columns:minmax(0,1fr) auto; align-items:center; justify-content:initial; gap:var(--space-2); }
.compactDemandTop h2 { font-size:clamp(1.1rem,3.8cqw,1.35rem); line-height:1.2; font-weight:600; margin:0; overflow-wrap:anywhere; }
.compactDemandMetric { min-width:0; width:min(100%,15rem); }
@container page (max-width:480px) {
  .compactDemandTop { grid-template-columns:minmax(0,1fr) minmax(0,1.35fr); gap:var(--space-2); }
  .compactDemandMetric { padding:var(--space-2); width:auto; }
  .demandRatio,.demandAverage { gap:4px; }
  .demandRatio b,.demandAverage b { font-size:var(--font); line-height:1.2; white-space:nowrap; }
}

.gasProjection .forecastKpis { flex:initial; }
.gasProjection .gasSplit { margin-block:var(--space-3) 0; }



.smartGasCard { gap:var(--space-3); }
.smartGasTiles { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:var(--space-2); }
.smartGasTile { background:color-mix(in srgb,var(--text) 2%,var(--card)); border:var(--line); border-radius:var(--round-small); padding:var(--space-3); display:grid; gap:var(--space-1); min-width:0; align-content:start; overflow-wrap:anywhere; }
.smartGasTile b { font-size:clamp(1.2rem,3.5cqw,1.6rem); font-weight:650; line-height:1.2; font-variant-numeric:tabular-nums; }
.smartWeatherCaveat { color:var(--muted); margin:0; }

.smartGasCard { display:flex; flex-direction:column; gap:var(--space-2); }
.smartGasHead { display:flex; justify-content:space-between; align-items:baseline; gap:var(--space-2); min-width:0; }
.smartGasHead h2 { margin:0; }
.smartGasBadge { display:flex; gap:5px; align-items:baseline; white-space:nowrap; font-weight:600; }
.smartGasBadge b { font-size:var(--font-title); font-weight:700; }
.smartGasBadge .small { color:inherit; }
.smartGasBasis { margin:0; }
.smartGasCard .smartGasTiles { flex:initial; grid-auto-rows:1fr; }
.smartGasCard .smartGasTile { background:var(--card); padding:var(--space-3); align-content:center; gap:var(--space-1); }
.smartGasCard .smartGasTile .statVal { margin:0; font-size:clamp(1.3rem,3.4cqw,1.75rem); font-weight:650; line-height:1.25; }
.smartWeatherCaveat { margin:0; font-size:var(--font-small); color:var(--muted); line-height:1.2; }
@container page (max-width:480px) { .smartGasHead { flex-wrap:wrap; } }


.alternativeGasGrid #stats-efficiency { display:flex; flex-direction:column; gap:var(--space-3); }
.alternativeGasGrid #stats-efficiency .efficiencyGrid { grid-template-columns:repeat(2,minmax(0,1fr)); flex:1; grid-auto-rows:1fr; }
.alternativeGasGrid #stats-efficiency .efficiencyMetric { align-content:center; }
.smartGasCard .smartGasStrip { grid-template-columns:repeat(2,minmax(0,1fr)); }
.smartGasCard .smartGasStrip .smartGasTile:nth-child(n+3) .statVal { font-size:clamp(1.15rem,3.1cqw,1.4rem); }
@container page (min-width:900px) {
  .smartGasCard .smartGasStrip { grid-template-columns:repeat(4,minmax(0,1fr)); }
  .alternativeGasGrid #stats-efficiency .kpiLabel { min-height:0; }
}

.statsStickyFilter { background:var(--back); border-block-start:var(--line); }
.statsStickyFilter .periods { max-width:1080px; margin-inline:auto; padding:var(--space-3) var(--space-4); gap:var(--space-2); max-height:min(52vh,380px); overflow:auto; }
.statsStickyFilter .periods > .surface { padding:var(--space-3); }
@media (max-width:600px) { .statsStickyFilter .periods { padding:var(--space-2) var(--space-3); } }

.customRangeBar { grid-template-columns:minmax(0,1fr) auto; }
.customRangeBar .calendarRange { min-width:0; }
.customRangeBar button { font-size:var(--font-small); padding-inline:var(--space-2); }
.combinedHitArea,.combinedHit { touch-action:pan-y; }
@media(max-width:600px){
  .statsStickyFilter { position:relative; }
  .statsStickyFilter .periods { grid-template-columns:minmax(0,.76fr) minmax(0,1.24fr); align-items:center; overflow:visible; max-height:none; gap:var(--space-2); }
  .statsStickyFilter .periods > label.field { min-width:0; gap:0; }
  .statsStickyFilter .periods > label.field select { font-size:var(--font); }
  .statsStickyFilter .calendarNavigation { grid-template-columns:var(--touch) minmax(0,1fr) var(--touch); gap:2px; }
  .statsStickyFilter .calendarRange { font-size:var(--font-small); overflow-wrap:normal; line-height:1.25; }
  .statsStickyFilter .customRangeBar { grid-template-columns:minmax(0,1fr) auto; }
  .statsStickyFilter .dateRangeEditor { position:absolute; z-index:4; top:100%; left:var(--space-3); right:var(--space-3); max-height:min(42dvh,280px); overflow:auto; box-shadow:0 6px 20px rgba(0,0,0,.22); background:var(--card); }
}
@media(max-width:360px){
  .statsStickyFilter .dateRangeEditor .pair { grid-template-columns:minmax(0,1fr); }
  .compactDemandTop { grid-template-columns:minmax(0,1fr); }
  .compactDemandMetric { width:100%; min-width:0; }
  .statsStickyFilter .calendarRange,.statsStickyFilter .calendarRange .muted { overflow-wrap:anywhere; white-space:normal; }
}
`;
