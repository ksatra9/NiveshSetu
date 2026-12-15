import { useEffect, useRef, type ReactNode } from 'react';
import { copy, fill, type Language } from './content.ts';
import { rupees, START_PRICE, START_VALUE, UNIT_COUNT } from './finance.ts';

const paths = {
  arrow: 'M4 10h11m-4-4 4 4-4 4', back: 'M16 10H5m4-4-4 4 4 4', chevron: 'm6 8 4 4 4-4',
  globe: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM3 10h14m-7-7c2.9 3.1 2.9 10.9 0 14-2.9-3.1-2.9-10.9 0-14Z',
  shield: 'M10 2.5 16 5v4.4c0 3.7-2.6 6.3-6 8.1-3.4-1.8-6-4.4-6-8.1V5l6-2.5Zm-2.5 7.4 1.7 1.7 3.5-3.4',
  info: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM10 9v4m0-6h.01',
  replay: 'M4.5 8a5.8 5.8 0 1 1 .8 5.9M4 4.5V8h3.5', rewind: 'M4 5v10m11-10-8 5 8 5V5Z',
  check: 'm4 10 4 4 8-8', close: 'm5 5 10 10m0-10L5 15', document: 'M6 3.5h5l3.5 3.5V17h-9V3.5ZM11 4v3.5h3.5M8 10h4m-4 3h4',
  coins: 'M15 6c0 1.4-2.2 2.5-5 2.5S5 7.4 5 6m10 0c0-1.4-2.2-2.5-5-2.5S5 4.6 5 6m10 0v7.5c0 1.4-2.2 2.5-5 2.5s-5-1.1-5-2.5V6m10 4c0 1.4-2.2 2.5-5 2.5S5 11.4 5 10',
  calendar: 'M4 5h12v12H4V5Zm0 4h12M7 3v4m6-4v4',
  graph: 'M4 5v11h12M6 8l4 3 3-2 3 4',
};

export function Icon({ name }: { name: keyof typeof paths }) {
  return <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>;
}

export function Brand() {
  return <span className="brand"><img src="/mark.svg" alt="" width="36" height="36" /><span>Pehla Kadam</span></span>;
}

export function Units({ price, compact = false }: { price: number; compact?: boolean }) {
  return <div className={`units${compact ? ' units-compact' : ''}`} aria-hidden="true">
    {Array.from({ length: UNIT_COUNT }, (_, index) => <span className="unit" key={index}>
      <span className="unit-fill" style={{ height: `${(price / START_PRICE) * 80}%` }} />
      <span className="unit-guide" />
    </span>)}
  </div>;
}

export function Ticket({ language, price, invite = false, children }: { language: Language; price: number; invite?: boolean; children?: ReactNode }) {
  const t = copy[language];
  return <section className={`ticket${invite ? ' invite-ticket' : ''}`} aria-label={t.practiceMoney}>
    <div className="ticket-head"><span><Icon name="coins" />{t.practiceMoney}</span><span>{t.fictional}</span></div>
    <div className="ticket-core" aria-hidden={!invite}>
      <div className="amount">{rupees(price * UNIT_COUNT)}</div>
      <Units price={price} />
      {!invite && <div className="baseline">{fill(t.baseline, { total: rupees(START_VALUE), price: rupees(START_PRICE) })}</div>}
    </div>
    <div className="perforation" />
    <div className="ticket-foot" aria-hidden={!invite}>
      {invite ? <><strong>{t.ten}</strong><span>{fill(t.startPrice, { price: rupees(price) })}</span></> : children}
    </div>
  </section>;
}

export function Sheet({ title, close, onClose, children }: { title: string; close: string; onClose: () => void; children: ReactNode }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    const previous = document.activeElement;
    element?.showModal();
    return () => {
      element?.close();
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus();
    };
  }, []);
  return <dialog ref={dialog} className="sheet" aria-labelledby="sheet-title" onCancel={(event) => { event.preventDefault(); onClose(); }} onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="sheet-content">
      <div className="sheet-head"><h2 id="sheet-title">{title}</h2><button className="icon-button" aria-label={close} onClick={onClose} autoFocus><Icon name="close" /></button></div>
      {children}
    </div>
  </dialog>;
}
