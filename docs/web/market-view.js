import { button, cards, chartBox, el, fields, form, control, pane } from "./ui.js";
import { clear, covarianceView, replayView, status } from "./view-shared.js";
import { decimal, lines, percent } from "./charts.js";
import { mean } from "./metrics.js";

export function marketView(root,ctx) {
  const {state,assets,data,example}=ctx;
  const dates=data.dates, defaultStart=dates[Math.min(dates.length-2,Math.floor(dates.length*.65))];
  const settings=state.marketSettings||{ticker:assets[0],short:10,long:30,window:20,start:defaultStart,cost:10};
  const panel=pane("Market settings","Inspect the selected daily close, then run a signal that trades at the next listed close.");
  const controls=form([
    control("Market ticker","ticker","select",settings.ticker,{items:assets}),
    control("Short SMA sessions","short","number",settings.short,{min:1,max:500,step:1}),
    control("Long SMA sessions","long","number",settings.long,{min:2,max:1000,step:1}),
    control("Volatility window sessions","window","number",settings.window,{min:2,max:1000,step:1}),
    control("First eligible SMA decision date","start","date",settings.start,{min:dates[0],max:dates.at(-2)}),
    control("SMA trade cost (bps)","cost","number",settings.cost,{min:0,max:1000,step:.1}),
  ],[button("Update market charts","chart"),button("Run SMA replay","sma","submit","secondary")]);
  const marketOut=el("div"), replayOut=el("div"), msg=status();
  panel.append(controls,msg);root.append(panel,marketOut,replayOut);

  function inputs() {
    const v=fields(controls);
    return {ticker:v.ticker,short:Number(v.short),long:Number(v.long),window:Number(v.window),start:v.start,cost:Number(v.cost)};
  }
  function draw(result) {
    clear(marketOut);
    marketOut.append(cards([["Last close",decimal(result.price.at(-1),2)],["Daily observations",result.daily.length],
      ["Sample daily mean",percent(mean(result.daily))]]));
    const grid=el("div",undefined,"plot-grid"), prices=chartBox("Price and moving averages","market-prices");
    const returns=chartBox("Simple and log returns","market-returns");
    grid.append(prices.section,returns.section);marketOut.append(grid);
    const vol=chartBox("Rolling annualized volatility","market-volatility");
    marketOut.append(vol.section);
    lines(prices.graph,dates,[["Close",result.price],["Short SMA",result.fast],["Long SMA",result.slow]],"Price",false,example);
    lines(returns.graph,dates.slice(1),[["Simple return",result.daily],["Log return",result.log]],"Daily return",true,example);
    lines(vol.graph,dates.slice(1),[["Rolling volatility",result.vol]],"Annualized volatility",true,example);
    if (result.relationships) marketOut.append(covarianceView(result.relationships,assets,example,"market"));
  }
  function replay(run) {
    clear(replayOut);replayView(replayOut,run,example,"sma");
  }
  controls.addEventListener("submit",event=>{
    event.preventDefault(); const options=inputs();state.marketSettings=options;
    if (event.submitter.value==="sma") {
      ctx.run("sma",options,msg,value=>{
        state.replays.sma=value;replay(value);
        ctx.run("market",{...options,assets},msg,draw);
      });
    } else ctx.run("market",{...options,assets},msg,draw);
  });
  if (state.replays.sma) replay(state.replays.sma);
  ctx.run("market",{...inputs(),assets},msg,draw);
}
