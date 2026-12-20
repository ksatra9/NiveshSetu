import { useEffect, useState } from "react";
import { dataset, seriesFor, simulateCrisis, money, type CrisisId } from "./intelligence";

export default function History() {
  const [crisis, setCrisis] = useState<CrisisId>("covid2020");
  const start = crisis === "covid2020" ? "2020-01-31" : "2008-03-31";
  const dates = seriesFor(crisis).observations.map(p => String(p[0])).filter(d => d >= start);
  const [chosen, choose] = useState("");
  const selected = dates.includes(chosen) ? chosen : dates[dates.length - 1];
  const [amount, setAmount] = useState(100000);
  const [contribution, setContribution] = useState(500);
  const sale = dates[Math.min(1, dates.indexOf(selected))];
  const [remote, setRemote] = useState<{key:string; result:ReturnType<typeof simulateCrisis>}>();
  const [failed, setFailed] = useState("");
  const body = JSON.stringify({crisis, amount, contribution, selected, sellDate:sale});
  const valid = amount > 0 && amount <= 1e12 && contribution >= 0 && contribution <= 1e12;
  const api = import.meta.env.VITE_INTELLIGENCE_API_URL ?? "/api";
  useEffect(() => {
    if (!valid || !api) return;
    const ctl = new AbortController();
    fetch(api + "/crises/simulate",{method:"POST",headers:{"Content-Type":"application/json"},body,signal:ctl.signal})
      .then(async r => {if(!r.ok) throw Error(); const result = await r.json(); if (![result.sell,result.hold,result.continued,result.paid].every(Number.isFinite)) throw Error(); if(!ctl.signal.aborted) setRemote({key:body,result});})
      .catch(() => {if(!ctl.signal.aborted) setFailed(body)});
    return () => ctl.abort();
  }, [api,body,valid]);
  const connected = remote?.key === body;
  const result = valid ? (connected ? remote.result : simulateCrisis(crisis,amount,selected,contribution,sale)) : null;
  return <article className="card stack"><h3>Compare choices during a historical downturn</h3>
    <label>Event <select value={crisis} onChange={e=>setCrisis(e.target.value as CrisisId)}><option value="covid2020">COVID-19 downturn</option><option value="gfc2008">Global financial crisis</option></select></label>
    <label>Starting amount (₹) <input type="number" min="1" value={amount} onChange={e=>setAmount(Number(e.target.value))}/></label>
    <label>Extra contribution per observation (₹) <input type="number" min="0" value={contribution} onChange={e=>setContribution(Number(e.target.value))}/></label>
    <label>Compare through <select value={selected} onChange={e=>choose(e.target.value)}>{dates.map(d=><option key={d}>{d}</option>)}</select></label>
    <p>{crisis==="covid2020"?"RBI monthly Nifty averages":"RBI financial year-end Nifty values"}. Each contribution occurs at a subsequent observation. Fees, dividends, taxes and interest on cash are excluded.</p>
    {result ? <dl><dt>Sell on {sale} and keep cash</dt><dd>{money(result.sell)}</dd><dt>Stay invested</dt><dd>{money(result.hold)}</dd><dt>Keep contributing</dt><dd>{money(result.continued)} from {money(result.paid)} contributed</dd></dl> : <p>Enter a positive starting amount and a non-negative contribution within ₹1 lakh crore.</p>}
    <small>{connected?"Historical calculation from team API":failed===body?"API unavailable · bundled historical observations":"Bundled historical observations"} · <a href={dataset.sources[crisis === "covid2020" ? "rbi2025" : "rbi2009"].url}>Read the RBI source</a></small>
  </article>
}
