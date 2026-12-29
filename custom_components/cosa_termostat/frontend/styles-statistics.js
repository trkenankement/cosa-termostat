/* The look of the statistics: periods, columns and their table. */
export const STATISTICS = `
.calendarNavigation { display: grid; grid-template-columns: var(--touch) minmax(0, 1fr) var(--touch); gap: var(--space-2); align-items: center; max-width: 480px; }
.calendarNavigation button { padding: 0; min-width: 0; font-size: 1.5rem; }
.calendarRange { text-align: center; overflow-wrap: anywhere; }
.calendarRange small { display: block; font-size: var(--font-small); }
.periodChoices button { min-width: var(--touch); }
.statColumns { display: grid; gap: var(--space-3); min-width: 0; }
.statColumns > * { min-width: 0; }
.statSummary { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-2); }
.statSummaryTile { display: grid; gap: var(--space-2); min-width: 0; overflow-wrap: anywhere; }
.statSummaryTile .statVal { font-size: var(--font-title); }
@container page (min-width: 900px) {
  .statSummary { grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .statColumns { grid-template-columns: repeat(2, minmax(0, 1fr)); align-items: start; }
}
.temperatureHistory { width: 100%; min-width: 0; }
.temperaturePlot { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: var(--space-2); align-items: stretch; }
.temperaturePlot svg { width: 100%; max-height: 180px; }
.temperatureDates { grid-column: 2; display: flex; justify-content: space-between; }
.temperatureAxis { display: flex; flex-direction: column; justify-content: space-between; }
.roomTrace, .targetTrace { stroke-width: 1.5; vector-effect: non-scaling-stroke; }
.roomTrace { stroke: var(--text); fill: var(--text); }
.targetTrace { stroke: var(--heat); fill: var(--heat); stroke-dasharray: 4 3; }
.roomLabel { color: var(--text); }
.targetLabel { color: var(--text); }
.flowGuidance { margin-block: var(--space-3); padding: var(--space-3); border: var(--line); border-radius: var(--round-small); }
.gasSplit { margin-block: var(--space-3); }
.gasProjection .statVal { margin-top: var(--space-3); }
.gasProjection .dayCoverage { background: var(--tint); }
.dayCoverage { display: flex; height: 8px; border-radius: 4px; overflow: hidden; margin-block: var(--space-3); }
.dayCoverage span:first-child { background: var(--main); }
.dayCoverage span:last-child { background: repeating-linear-gradient(120deg, var(--main) 0 2px, transparent 2px 5px); }
.statSummaryTile:first-child { border-inline-start: 4px solid var(--heat); }
.recentRuns { list-style: none; margin: var(--space-2) 0; padding: 0; }
.runItem {
  display: grid;
  grid-template-columns: minmax(0, 1.65fr) minmax(0, 1fr);
  align-items: center;
  gap: var(--space-2) var(--space-3);
  padding-block: var(--space-3);
}
.runItem + .runItem { border-top: var(--line); }
.runItem > div { display: grid; gap: var(--space-1); min-width: 0; overflow-wrap: anywhere; }
.runDuration, .runTarget { text-align: end; }
.runDuration b { font-size: var(--font-title); }
.durationTrack { height: 5px; border-radius: 4px; overflow: hidden; background: color-mix(in srgb, var(--heat) 14%, var(--card)); }
.durationTrack span { display: block; height: 100%; border-radius: inherit; background: var(--heat); }
@container page (min-width: 740px) {
  .runItem { grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr) minmax(0, 1.15fr) minmax(0, 0.55fr); column-gap: var(--space-5); }
  .runDuration { grid-template-columns: auto 1fr; align-items: baseline; text-align: start; }
  .runDuration b { text-align: end; }
  .durationTrack { grid-column: 1 / -1; }
}
.roomLabel::before, .targetLabel::before { content: ''; display: inline-block; width: 18px; vertical-align: middle; margin-inline-end: 5px; border-block-start: 2px solid var(--text); }
.targetLabel::before { border-block-start: 2px dashed var(--heat); }
.statHero { display: grid; gap: var(--space-2); justify-items: start; }
.statHero h2 { margin: 0; }
.verdict { font-size: var(--font-title); font-weight: 500; }

.chart { position: relative; width: 100%; height: 190px; margin: var(--space-3) 0 1.6rem; }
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
.column[aria-selected=true] { background: color-mix(in srgb, var(--text) 9%, transparent); }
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
`;
