import { returns } from "./data.js";
import { N, std, sum } from "./metrics.js";
import { solve } from "./portfolio.js";

export function moving(values, n, method) {
  if (!Number.isInteger(n) || n<1 || (method==="vol" && n<2)) throw new Error("Choose a valid integer window.");
  return values.map((_,i)=>{
    if (i+1<n) return null;
    const window=values.slice(i-n+1,i+1);
    return method==="vol"?std(window)*Math.sqrt(N):sum(window)/n;
  });
}

export function market(panel,ticker,short,long,window) {
  if (short>=long) throw new Error("Short SMA must be below long SMA.");
  const index=panel.tickers.indexOf(ticker);
  if (index<0) throw new Error("Choose an investable ticker.");
  const price=panel.prices.map(row=>row[index]);
  const daily=returns(price.map(x=>[x])).map(x=>x[0]);
  const log=price.slice(1).map((x,i)=>Math.log(x)-Math.log(price[i]));
  return {price,daily,log,fast:moving(price,short),slow:moving(price,long),vol:moving(daily,window,"vol")};
}

export function smaDecisions(panel,ticker,short,long,window,start) {
  const series=market(panel,ticker,short,long,window), decisions=[];
  let prior=null;
  for (let i=0;i<panel.dates.length-1;i++) {
    if (panel.dates[i]<start || series.slow[i]===null) continue;
    const target=+(series.fast[i]>series.slow[i]);
    if (target!==prior) decisions.push({i,w:[target]});
    prior=target;
  }
  if (!decisions.length) throw new Error("No eligible SMA decision after warm-up with a later close.");
  return decisions;
}

export function replay(panel, decisions, bps) {
  if (!decisions.length || !Number.isFinite(bps) || bps<0 || bps>1000) throw new Error("Use valid decisions and fee from 0 to 1,000 bps.");
  const map=new Map();
  const {dates, prices,tickers}=panel;
  for (const {i,w} of decisions) {
    if (!Number.isInteger(i)||i<0||i+1>=dates.length||map.has(i+1)||w.length!==tickers.length||
        w.some(x=>!Number.isFinite(x)||x < -1e-10)||sum(w)>1+2e-7) throw new Error("Invalid export weights or execution date.");
    const positive=w.map(x=>Math.max(0,x)), total=sum(positive);
    map.set(i+1,{ i,w:total>1?positive.map(x=>x/total):positive });
  }
  const start=Math.min(...map.keys())-1, r=returns(prices), fee=bps/10000;
  let holdings=tickers.map(()=>0), cash=1;
  const nav=[1], positions=[holdings.concat(1)], trades=[];
  for (let i=start+1;i<dates.length;i++) {
    holdings=holdings.map((v,j)=>v*(1+r[i-1][j]));
    const before=cash+sum(holdings);
    if (map.has(i)) {
      const {i:decision,w}=map.get(i);
      const targetCash=Math.max(0,1-sum(w));
      const traded=net=>sum(w.map((x,j)=>Math.abs(x*net-holdings[j])));
      let low=0, high=before;
      if (fee) for (let k=0;k<62;k++) {
        const middle=(low+high)/2;
        if (middle+fee*traded(middle)>before) high=middle;
        else low=middle;
      }
      const net=fee?(low+high)/2:before;
      trades.push({ execution:dates[i],signal:dates[decision],turnover:.5*(sum(w.map((x,j)=>Math.abs(x-holdings[j]/before)))+
        Math.abs(targetCash-cash/before)), traded:traded(net)/before, fee:before-net, feeShare:(before-net)/before,w });
      holdings=w.map(x=>x*net); cash=targetCash*net;
    }
    const value=cash+sum(holdings);
    if (!(value>0) || !Number.isFinite(value)) throw new Error("Nonpositive or non-finite NAV.");
    nav.push(value);
    positions.push(holdings.concat(cash).map(x=>x/value));
  }
  return {nav,dates:dates.slice(start),positions,trades,tickers,start};
}

export function rollingDecisions(panel,b,method,lookback,every,rf,mar) {
  const r=returns(panel.prices), decisions=[];
  if (!Number.isInteger(lookback)||lookback<=panel.tickers.length||!Number.isInteger(every)||every<1||r.length<lookback+2) {
    throw new Error("Use more lookback returns than assets and leave at least two later sessions.");
  }
  if (Math.ceil((r.length-lookback)/every)>150) throw new Error("Browser limit: 150 fits. Increase the rebalance interval.");
  for (let end=lookback-1;end<r.length-1;end+=every) {
    try { decisions.push({i:end+1,w:solve(r.slice(end-lookback+1,end+1),b,method,rf,mar)}); }
    catch(error){throw new Error("Decision "+panel.dates[end+1]+": "+error.message);}
  }
  return decisions;
}

export function withBenchmark(run, reference, fee) {
  if (reference) run.benchmark=replay(reference,[{i:run.start,w:[1]}],fee).nav;
  return run;
}
