import { readFileSync } from "node:fs";
import { illustration, subset } from "../web/data.js";
import { performance } from "../web/metrics.js";
import { bounds, estimation, solve, methods, efficientFrontier, contributions } from "../web/portfolio.js";
import { values } from "../web/valuation.js";
import { execute } from "../web/worker.js";

const input=JSON.parse(readFileSync(0,"utf8"));
const batches=input.batches.map(item=>{
  const b=bounds(item.lower,item.upper), stats=estimation(item.rows);
  const solved=methods.map(method=> {
    try { const w=solve(item.rows,b,method,item.rf,item.mar,stats);return {w,contribution:contributions(w,stats.cov)}; }
    catch(error){return {error:error.message};}
  });
  return { solved, frontier:efficientFrontier(stats,b), stats };
});
const params={panel:input.panel,assets:input.assets,benchmark:input.benchmark,rf:input.rf,mar:input.mar,
  lower:input.lower,upper:input.upper,lookback:60,every:20,cost:10,method:"Minimum Variance"};
const sma=execute("sma",{...params,ticker:input.assets[0],short:10,long:30,window:20,start:input.panel.dates[90]});
const rolling=methods.map(method=>execute("rolling",{...params,method}));
const risk=performance(rolling[1].dates,rolling[1].nav,input.rf,input.mar,.95);
const sample=illustration();
console.log(JSON.stringify({
  batches,sma,rolling,risk,sample,
  dcf:values("dcf",{flows:[100,110,120],rate:.10,growth:.02,cash:80,debt:200,shares:50,currency:"USD",bridgeCurrency:"USD"}),
  npv:values("npv",{flows:[-100,50,60],rate:.1}),
  capm:values("capm",{rf:.03,beta:1.2,premium:.05}),
  ddm:values("ddm",{dividend:2,rate:.09,growth:.03}),
}));
