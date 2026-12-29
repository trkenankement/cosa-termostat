/* Estimated efficiency and savings; the method is described in docs/verim-ve-tasarruf.md. */
import { h } from './dom.js';
import { glyph } from './icons.js';

const HARDLY = 0.5; // percent of the gas: not worth touching the boiler
const isNumber = value => typeof value === 'number' && Number.isFinite(value);

export function efficiencyCard(panel, estimate) {
  const { t: { efficiency, unit }, format } = panel;
  const card = (...content) => h('section.surface', { id: 'stats-efficiency' }, h('div.reportHeading', null, h('h2', null, efficiency.heading), h('span.small.estimateBadge', null, efficiency.estimateBadge)), content);
  const reason=estimate?.available?null:({outdoor_history:efficiency.needsOutdoor,no_heating:efficiency.noHeating}[estimate?.reason]??efficiency.none);
  estimate=estimate??{};
  const percent = value => format.percent(value, 1);
  const missing = panel.t.statistics.behaviorUnknown;
  const sign = value => isNumber(value) && Math.abs(value) >= .05 ? (value > 0 ? 'gasFavourable' : 'gasUnfavourable') : null;
  const tile = (icon, name, value, note, sign, title) => h('div.efficiencyMetric', { title },
    h('span.kpiLabel.small', null, glyph(icon), h('span',null,name)), h('b', { class: sign ?? '' }, value), note && h('span.small', null, note));
  const flow = estimate.flow ?? {};
  const flowValue = isNumber(flow.saving) ? (flow.saving < -.05 ? '−' : '')+percent(Math.abs(flow.saving))
    : isNumber(flow.efficiency_recommended) ? percent(flow.efficiency_recommended) : missing;
  const flowNote = isNumber(flow.saving)
    ? Math.abs(flow.saving) < HARDLY ? efficiency.flowNoChange
      : flow.saving < 0 ? efficiency.flowExtra : efficiency.flowLess
    : isNumber(flow.efficiency_recommended) ? efficiency.recommended : efficiency.flowUnknown;
  return card(
    reason&&h('p.small',null,reason),
    estimate.preliminary && h('p.small', null, efficiency.preliminary(format.number(estimate.hours, unit.hours, 0))),
    h('div.efficiencyGrid', null,
      tile('wind',efficiency.coolerShort, isNumber(estimate.per_kelvin) ? percent(estimate.per_kelvin) : missing, efficiency.coolerShortNote, sign(estimate.per_kelvin)),
      tile('calendar',efficiency.scheduleShort, isNumber(estimate.schedule) ? percent(estimate.schedule) : missing,
        isNumber(estimate.schedule_reference) ? efficiency.scheduleShortNote(format.celsius(estimate.schedule_reference)) : efficiency.scheduleShortUnknown, sign(estimate.schedule)),
      tile('refresh',efficiency.cyclingShort, isNumber(estimate.cycling_loss) ? (estimate.cycling_loss>0?'−':'')+format.percent(estimate.cycling_loss,1) : missing, isNumber(estimate.cycling_loss) ? efficiency.cyclingExample(format.number(estimate.cycling_loss,'',1),format.percent(90),format.percent(90-estimate.cycling_loss,1)) : efficiency.cyclingShortNote, sign(-estimate.cycling_loss), efficiency.cyclingTooltip),
      tile('gear',efficiency.flowHeading, flowValue, flowNote, sign(flow.saving))),
    isNumber(flow.current) && isNumber(flow.recommended) && h('p.small', null, efficiency.flowValues, ': ', format.celsius(flow.current), ' / ', format.celsius(flow.recommended)));
}
