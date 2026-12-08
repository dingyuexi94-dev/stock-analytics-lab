import { validate, subset, returns } from "./data.js";
import { bounds, estimation, efficientFrontier, solve, samples, point, methods, contributions } from "./portfolio.js";
import { ratios, structure } from "./metrics.js";
import { market, smaDecisions, rollingDecisions, replay, withBenchmark } from "./replay.js";

export function execute(kind,p) {
  if (kind==="import") return validate(p.prices,p.calendar);
  const {panel,benchmark}=p;
  const reference=benchmark?subset(panel,[benchmark]):null;
  if (kind==="market" || kind==="sma") {
    const active=subset(panel,[p.ticker]);
    if (kind==="market") {
      const universe=p.assets?.length>1?subset(panel,p.assets):null;
      return {...market(active,p.ticker,p.short,p.long,p.window),
        relationships:universe?structure(returns(universe.prices)):null};
    }
    const decision=smaDecisions(active,p.ticker,p.short,p.long,p.window,p.start);
    return withBenchmark(replay(active,decision,p.cost),reference,p.cost);
  }
  const b=bounds(p.lower,p.upper);
  const active=subset(panel,p.assets);
  if (active.tickers.length!==b.lower.length) throw new Error("Provide one bound pair per asset.");
  if (kind==="rolling") {
    const decisions=rollingDecisions(active,b,p.method,p.lookback,p.every,p.rf,p.mar);
    return withBenchmark(replay(active,decisions,p.cost),reference,p.cost);
  }
  if (kind!=="optimize") throw new Error("Unknown worker operation.");
  if (!Number.isInteger(p.lookback)||p.lookback<1||p.lookback>=active.dates.length) throw new Error("Choose a valid estimation window.");
  const rows=returns(active.prices).slice(-p.lookback), stats=estimation(rows);
  const first=solve(rows,b,methods[1],p.rf,p.mar,stats);
  const warnings=[], cases=[];
  for (const method of methods) {
    try {
      const w=method===methods[1]?first:solve(rows,b,method,p.rf,p.mar,stats);
      const diagnostic=point(w,stats,p.rf);
      cases.push({method,...diagnostic,sortino:ratios(rows.map(row=>row.reduce((total,x,i)=>total+x*w[i],0)),p.rf,p.mar).sortino,
        contributions:contributions(w,stats.cov)});
    } catch(error){ warnings.push(method+": "+error.message); }
  }
  return { dates:active.dates.slice(-rows.length), stats, warnings, cases,
    cloud:samples(b).map(w=>point(w,stats,p.rf)),
    frontier:efficientFrontier(stats,b,28,first).map(w=>point(w,stats,p.rf)) };
}

if (typeof self !== "undefined") self.addEventListener("message",event=>{
  const {id,kind,payload}=event.data;
  try { self.postMessage({id,value:execute(kind,payload)}); }
  catch(error){ self.postMessage({id,error:error.message}); }
});
