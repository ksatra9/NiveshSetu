import { useEffect, useState } from "react";
import { dataset } from "../teamHistory/intelligence";

const routes = ["market/overview","mutual-funds/schemes?limit=1","economy/indicators","news","data-status"];
async function read(path:string) {
  const response=await fetch((import.meta.env.VITE_INTELLIGENCE_API_URL ?? "/api")+"/"+path,{signal:AbortSignal.timeout(6000)});
  if(!response.ok) throw Error();
  return response.json();
}
export default function Observations() {
  const [rows,setRows]=useState<string[]>([]);
  const [attempt,retry]=useState(0);
  useEffect(()=>{
    let active=true;
    const bundled=dataset.series.nifty2020.observations.at(-1)!;
    const cpi=dataset.economy.find(d=>d.indicator.includes("CPI"))!;
    const formats=[
      async()=>{const d=await read(routes[0]);const [date,value]=d.series.observations.at(-1);return value+" points · monthly average · "+date;},
      async()=>{const [fund]=await read(routes[1]);return fund?.nav!=null ? fund.name+" · ₹"+fund.nav+" · "+fund.observation_date : "No AMFI observations imported yet";},
      async()=>{const d=(await read(routes[2])).find((r:{indicator:string})=>r.indicator.includes("CPI"));return d ? d.value+" "+d.unit+" · observed "+d.observation_date+" · published "+d.publication_date : "No CPI observation available";},
      async()=>{const [item]=await read(routes[3]);return item?.headline ?? "No published headlines available";},
      async()=>{const d=await read(routes[4]);return d.providers.map((p:{source?:string;last_success?:string;stale:boolean})=>(p.source??"Importer")+" · "+(p.last_success??"no successful import")+(p.stale?" · stale":"")).join(" / ")||"No import recorded";}
    ];
    const fallback=[bundled[1]+" points · "+bundled[0]+" · offline monthly average","NAV service unavailable",cpi.value+" "+cpi.unit+" · "+cpi.observationDate+" · offline observation","News service unavailable","Import status unavailable"];
    setRows([]);
    Promise.all(formats.map((f,i)=>f().catch(()=>fallback[i]))).then(values=>{if(active)setRows(values)});
    return ()=>{active=false};
  },[attempt]);
  return <section className="stack"><h3>Market and economy observations</h3><div className="cs-grid cs-four">{["Nifty 50","Mutual fund NAV","Inflation","News"].map((name,i)=><article key={name} className="card"><h4>{name}</h4><p>{rows[i]??"Loading…"}</p>{i<3 && <a href={[dataset.sources.rbi2025.url,dataset.sources.amfi.url,dataset.sources.mospiCpi.url][i]}>Source</a>}</article>)}</div><small>{rows[4]}</small><button onClick={()=>retry(n=>n+1)}>Refresh observations</button></section>;
}
