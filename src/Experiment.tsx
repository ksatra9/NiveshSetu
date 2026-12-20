import { useRef, type PointerEvent } from 'react';
import { copy, fill, type Language } from './content.ts';
import { LAST_STEP, rupees, SCENARIOS, snapshot, START_PRICE, UNIT_COUNT, type Scenario } from './finance.ts';
import { useTimeline } from './timeline.ts';
import { Icon, Ticket } from './ui.tsx';

export type ExperimentState = { scenario: Scenario; position: number; settled: number; seen: boolean };
export const initialExperiment: ExperimentState = { scenario: 'fall', position: 0, settled: 0, seen: false };

export function Experiment({ language, state, update, completed, onNext, fresh, unitDefinition }: {
  language: Language; state: ExperimentState; update: (patch: Partial<ExperimentState>) => void;
  completed: (scenario: Scenario) => void; onNext: () => void; fresh: boolean; unitDefinition: string;
}) {
  const t = copy[language];
  const { scenario, position, settled, seen } = state;
  const timeline = useTimeline(position, (value) => update({ position: value }), (step) => {
    update({ settled: step, seen: seen || step === LAST_STEP });
    if (step === LAST_STEP && settled !== LAST_STEP) completed(scenario);
  });
  const pointer = useRef<number | null>(null);
  const { unitPrice, total, change, percent } = snapshot(scenario, position);
  const settledSnapshot = snapshot(scenario, settled);
  const moved = change !== 0;
  const down = change < 0;
  const equation = (price: number, value: number) => fill(t.equation, { count: UNIT_COUNT, price: rupees(price), total: rupees(value) });
  const changeLabel = moved ? fill(down ? t.down : t.up, { amount: `${down ? '−' : '+'}${rupees(Math.abs(change))}`, percent: Math.abs(percent) }) : fill(t.level, { total: rupees(total) });
  const explanation = moved ? fill(down ? t.still : t.more, { count: UNIT_COUNT, price: rupees(Math.abs(unitPrice - START_PRICE)) }) : fill(t.atStart, { count: UNIT_COUNT, price: rupees(unitPrice) });

  function pointerPosition(event: PointerEvent<HTMLInputElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    return (event.clientX - box.left) / box.width * LAST_STEP;
  }

  return <>
    <h1>{t.experimentTitle}</h1>
    <p className="lede">{fresh ? `${t.fresh} ` : ''}{unitDefinition}</p>
    <fieldset className="scenario-picker"><legend>{t.scenario}</legend><div className="segments">
      {(Object.keys(SCENARIOS) as Scenario[]).map((key) => <button type="button" key={key} aria-pressed={key === scenario} onClick={() => {
        if (scenario === key) return;
        timeline.move(0);
        update({ scenario: key, position: 0, settled: 0, seen: false });
      }}>{t.scenarioNames[key]}</button>)}
    </div></fieldset>
    <Ticket language={language} price={unitPrice}>
      <strong className="equation" data-testid="equation">{equation(unitPrice, total)}</strong>
      <span className={`change ${moved ? down ? 'decline' : 'increase' : ''}`}>{changeLabel}</span>
    </Ticket>
    <div className="sr-only" aria-live="polite" aria-atomic="true">{t.scenarioNames[scenario]}. {t.timeLabels[settled]}. {equation(settledSnapshot.unitPrice, settledSnapshot.total)}.</div>
    <div className="timeline">
      <div className="track" aria-hidden="true"><span className="track-current" style={{ width: `${position / LAST_STEP * 100}%` }} />{t.timeLabels.map((label) => <i key={label} />)}<b style={{ left: `${position / LAST_STEP * 100}%` }} /></div>
      <input type="range" min="0" max={LAST_STEP} step="any" value={position} aria-label={t.timeline}
        aria-valuetext={`${t.timeLabels[settled]}. ${equation(settledSnapshot.unitPrice, settledSnapshot.total)}`}
        onChange={(event) => { if (pointer.current === null) timeline.settle(Number(event.currentTarget.value)); }}
        onKeyDown={(event) => {
          const values: Record<string, number> = { ArrowLeft: Math.round(position) - 1, ArrowDown: Math.round(position) - 1, ArrowRight: Math.round(position) + 1, ArrowUp: Math.round(position) + 1, Home: 0, End: LAST_STEP, PageUp: LAST_STEP, PageDown: 0 };
          if (!(event.key in values)) return;
          event.preventDefault();
          timeline.settle(values[event.key]);
        }}
        onPointerDown={(event) => {
          if (!event.isPrimary || event.button !== 0) return;
          event.preventDefault();
          event.currentTarget.focus();
          event.currentTarget.setPointerCapture(event.pointerId);
          pointer.current = event.pointerId;
          const value = pointerPosition(event);
          timeline.move(Math.min(LAST_STEP, Math.max(0, value)));
        }}
        onPointerMove={(event) => {
          if (pointer.current === event.pointerId) timeline.move(Math.min(LAST_STEP, Math.max(0, pointerPosition(event))));
        }}
        onPointerUp={(event) => {
          if (pointer.current !== event.pointerId) return;
          pointer.current = null;
          timeline.settle(pointerPosition(event));
        }}
        onLostPointerCapture={() => {
          if (pointer.current === null) return;
          pointer.current = null;
          timeline.settle(position);
        }} />
      <div className="timeline-labels" aria-hidden="true">{t.timeLabels.map((label) => <span key={label}>{label}</span>)}</div>
    </div>
    <div className="experiment-actions">
      {timeline.playing ? <button className="button primary" onClick={() => timeline.settle(LAST_STEP)}>{t.skip}</button>
        : seen ? <button className="button primary" onClick={onNext}>{t.check}<Icon name="arrow" /></button>
          : <button className="button primary" onClick={timeline.play}>{t.show[scenario]}<Icon name="arrow" /></button>}
    </div>
    <div className="experiment-explanation" key={`${scenario}-${settled}`}>
      {!timeline.playing && <p><strong>{explanation}</strong>{moved && <span>{down ? t.lowerAssets : t.higherAssets}</span>}</p>}
    </div>
    <div className="timeline-actions">
      <button className="quiet" onClick={() => timeline.settle(0)} title={t.rewindNote}><Icon name="rewind" />{t.rewind}</button>
      <button className="quiet" onClick={timeline.play}><Icon name="replay" />{t.replay}</button>
    </div>
    <p className="fineprint">{t.uncertainty} {t.rewindNote}</p>
  </>;
}
