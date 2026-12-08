import { currencies } from "./data.js";
import { performance, stress } from "./metrics.js";
import { values } from "./valuation.js";
import { decimal, heatmap, lines, percent, plot } from "./charts.js";
import { button, cards, chartBox, control, el, fields, form, pane, table } from "./ui.js";
import { clear, pct, replayView, status } from "./view-shared.js";

const valuationModels=[["pe","EPS × P/E"],["ddm","DDM"],["npv","NPV"],["capm","CAPM"],["dcf","FCFF DCF"]];
const valDefaults={
  pe:{lowEPS:2,highEPS:5,lowPE:8,highPE:20,currency:"USD"},
  ddm:{dividend:2,rate:9,growth:3,currency:"USD"},
  npv:{flows:"-100, 50, 60",rate:10,currency:"USD"},
  capm:{rf:3,beta:1.2,premium:5},
  dcf:{flows:"100, 110, 120",cash:80,debt:200,shares:50,rate:10,growth:2,currency:"USD",bridgeCurrency:"USD"},
};

function listFlows(text) {
  const sections=text.split(",");
  if (sections.length>100||sections.some(x=>!x.trim()||!Number.isFinite(Number(x)))) {
    throw new Error("Use up to 100 finite, comma-separated cash flows.");
  }
  return sections.map(Number);
}

export function valuationView(root,ctx) {
  const {state}=ctx;
  const intro=pane("Scenario assumptions","These independent teaching assumptions are conditional inputs. Outputs are scenario values or required returns, never forecasts.");
  const model=control("Valuation model","model","select",state.valueModel,{items:valuationModels});
  const select=model.querySelector("select"), formArea=el("div"), output=el("div");
  intro.append(model,formArea);root.append(intro,output);
  let initial=true;
  function mount() {
    clear(output);formArea.replaceChildren();
    const kind=select.value;
    state.valueModel=kind;
    const defaults={...valDefaults[kind],...state.valuationInputs?.[kind]};
    const number=(name,label)=>control(label,name,"number",defaults[name],{step:"any"});
    const currency=(name,label)=>control(label,name,"select",defaults[name],{items:currencies});
    const flow=label=>control(label,"flows","text",defaults.flows);
    const rows={
      pe:[number("lowEPS","Low EPS"),number("highEPS","High EPS"),number("lowPE","Low P/E multiple"),
        number("highPE","High P/E multiple"),currency("currency","Currency")],
      ddm:[number("dividend","Next-year dividend per share"),number("rate","Cost of equity (%)"),
        number("growth","Perpetual dividend growth (%)"),currency("currency","Currency")],
      npv:[flow("Cash flows including t=0"),number("rate","Discount rate (%)"),currency("currency","Currency")],
      capm:[number("rf","Risk-free rate (%)"),number("beta","Equity beta"),number("premium","Market excess return (%)")],
      dcf:[flow("Annual FCFF (millions)"),number("rate","WACC (%)"),number("growth","Terminal growth (%)"),
        currency("currency","FCFF currency"),number("cash","Cash (millions)"),number("debt","Debt (millions)"),
        number("shares","Diluted shares (millions)"),currency("bridgeCurrency","Cash and debt currency")],
    };
    const inputs=form(rows[kind],[button("Calculate scenario")]);
    formArea.append(inputs);
    function calculate() {
      clear(output);ctx.report();
      const raw=fields(inputs);
      state.valuationInputs={...state.valuationInputs,[kind]:raw};
      try {
        const options={...raw};
        for(const control of inputs.querySelectorAll("input[type=number]")) options[control.name]=control.valueAsNumber;
        for(const key of ["rate","growth","rf","premium"]) if(key in options) options[key]=pct(options[key]);
        if(raw.flows!==undefined) options.flows=listFlows(raw.flows);
        const result=values(kind,options), illustrative=ctx.example;
        if (kind==="pe") {
          const grid=chartBox("EPS × P/E sensitivity","pe-sensitivity","Conditional share price for each EPS and multiple pair.");
          output.append(grid.section);
          heatmap(grid.graph,result.matrix,result.pe.map(v=>v.toFixed(2)+"×"),result.eps.map(v=>"EPS "+v.toFixed(2)),
            raw.currency+" / share",illustrative);
          return;
        }
        const labels={ddm:"DDM scenario per share",npv:"Net present value",capm:"CAPM required return",dcf:"DCF scenario per share"};
        output.append(cards([[labels[kind],kind==="capm"?percent(result.value):raw.currency+" "+decimal(result.value,2)]]));
        if (kind==="npv") output.append(el("p","The initial cash flow is at t=0 and is not discounted.","muted"));
        else if (kind==="ddm") output.append(el("p","Next-year dividend divided by cost of equity minus perpetual growth.","muted"));
        else if (kind==="capm") output.append(el("p","Annual risk-free rate plus beta times the market excess return.","muted"));
        else {
          const bridge=pane("Enterprise-to-equity bridge","Forecast and terminal cash flows are discounted at WACC. Cash and debt are in millions; the final output is in currency units per diluted share.");
          bridge.append(table(["Bridge component",raw.currency+" millions"],[
            ...result.pv.map((v,i)=>["Year "+(i+1)+" PV of FCFF",decimal(v)]),
            ["PV of terminal value",decimal(result.terminal)],["Enterprise value",decimal(result.enterprise)],
            ["Add cash",decimal(options.cash)],["Subtract debt",decimal(-options.debt)],["Equity value",decimal(result.equity)],
          ]));output.append(bridge);
          const rates=Array.from({length:5},(_,i)=>options.rate+(i-2)*.005);
          const growth=Array.from({length:5},(_,i)=>options.growth+(i-2)*.005);
          const matrix=growth.map(g=>rates.map(r=>{
            try {return values("dcf",{...options,rate:r,growth:g}).value;}
            catch {return null;}
          }));
          const chart=chartBox("WACC and terminal growth sensitivity","dcf-sensitivity",
            "WACC across columns and perpetual growth across rows. Cells below the required discount–growth spread are blank.");
          output.append(chart.section);
          heatmap(chart.graph,matrix,rates.map(v=>percent(v)),growth.map(v=>percent(v)),raw.currency+" / share",illustrative);
        }
      } catch(error){ctx.report(error.message);}
    }
    inputs.addEventListener("submit",event=>{event.preventDefault();calculate();});
    if(initial && (state.valuationInputs?.[kind] || ctx.example)) calculate();
    initial=false;
  }
  select.addEventListener("change",mount);
  mount();
}

export function riskView(root,ctx) {
  const {state,assets,example}=ctx;
  const report=el("div"), loading=status();
  root.append(loading,report);
  const definitions=[["total","Cumulative return"],["cagr","CAGR"],["volatility","Annualized volatility"],
    ["maxDrawdown","Maximum drawdown"],["sharpe","Sharpe"],["sortino","Sortino"],["var","Historical VaR"],
    ["es","Expected shortfall"]];
  function render() {
    clear(report);
    const names=Object.keys(state.replays), chosen=names.includes(state.riskWhich)?state.riskWhich:names.at(-1);
    const settings=pane("Evaluation and risk settings","Risk-free and return hurdles come from the sidebar. Historical VaR and ES treat a positive number as a loss; neither predicts future returns.");
    const filters=el("div",undefined,"controls");
    const runInput=control("Out-of-sample run","evaluation","select",chosen||"",{items:names.length?
      names.map(name=>[name,name==="sma"?"SMA strategy":"Rolling portfolio"]):[["","No replay recorded"]]});
    const confidence=control("Historical loss confidence (%)","confidence","number",state.confidence??95,{min:80,max:99,step:1});
    filters.append(runInput,confidence);settings.append(filters);report.append(settings);
    runInput.querySelector("select").addEventListener("change",event=>{state.riskWhich=event.target.value;render();});
    confidence.querySelector("input").addEventListener("change",event=>{
      if(!event.target.checkValidity())return;
      state.confidence=event.target.valueAsNumber;render();
    });
    const run=state.replays[chosen];
    let weights=assets.map(()=>1/assets.length), labels=assets;
    if (run) {
      if(run.nav.length<3) {
        report.append(el("p","At least two realized returns are required for historical risk metrics.","empty"));
        replayView(report,run,example,"risk");
        return;
      }
      const result=performance(run.dates,run.nav,state.r.rf,state.r.mar,(state.confidence??95)/100);
      const reference=run.benchmark?performance(run.dates,run.benchmark,state.r.rf,state.r.mar,(state.confidence??95)/100):null;
      const format=(key,value)=>key==="sharpe"||key==="sortino"?decimal(value):percent(value);
      report.append(cards([["Cumulative return",percent(result.total)],["Maximum drawdown",percent(result.maxDrawdown)],
        ["Historical VaR (daily loss)",percent(result.var)],["Expected shortfall (daily loss)",percent(result.es)]]));
      const summary=pane("Sample metrics",run.dates[1]+" to "+run.dates.at(-1)+" · "+result.r.length+" realized daily observations");
      summary.append(table(reference?["Metric","Strategy","Benchmark"]:["Metric","Strategy"],definitions.map(([key,label])=>
        reference?[label,format(key,result[key]),format(key,reference[key])]:[label,format(key,result[key])])));
      report.append(summary);
      replayView(report,run,example,"risk");
      const plots=el("div",undefined,"plot-grid");
      const dd=chartBox("Drawdown","risk-drawdown"), dist=chartBox("Daily return distribution","risk-distribution");
      plots.append(dd.section,dist.section);report.append(plots);
      const series=[["Strategy",result.drawdown]];
      if(reference) series.push(["Benchmark",reference.drawdown]);
      lines(dd.graph,run.dates,series,"Drawdown",true,example);
      plot(dist.graph,[{type:"histogram",x:result.r,nbinsx:24,marker:{color:"#147a94"},name:"Daily return"}],
           {xaxis:{tickformat:".1%",title:{text:"Net daily return"}},yaxis:{title:{text:"Observations"}}},example);
      const weightsPlot=chartBox("Observed closing weights","risk-weights");
      const tradePlot=chartBox("Turnover and traded cost","risk-costs");
      report.append(weightsPlot.section,tradePlot.section);
      labels=run.tickers.concat("Cash");
      weights=run.positions.at(-1);
      lines(weightsPlot.graph,run.dates,labels.map((name,i)=>[name,run.positions.map(row=>row[i])]),"Closing weight",true,example);
      lines(tradePlot.graph,run.trades.map(t=>t.execution),[["Turnover",run.trades.map(t=>t.turnover)],["Fee / NAV",run.trades.map(t=>t.feeShare)]],
        "Share of NAV",true,example);
    } else report.append(el("p","Run an SMA or rolling portfolio replay to populate realized risk charts. Until then, stress uses equal weights.","empty"));
    const scenario=pane("Asset shock stress test","Fixed closing weights and one-step price shocks. No rebalancing or correlation inference.");
    const grid=el("div",undefined,"controls"), result=el("div"), shocks=[];
    for(const name of labels) {
      const field=control(name+" shock (%)","shock"+shocks.length,"number",state.shocks?.[name]??0,{min:-100,max:1000,step:.1});
      shocks.push(field.querySelector("input"));grid.append(field);
    }
    function update() {
      if(shocks.some(input=>!input.checkValidity()))return;
      state.shocks={...state.shocks,...Object.fromEntries(labels.map((name,i)=>[name,shocks[i].valueAsNumber]))};
      const stats=stress(weights,shocks.map(input=>pct(input.valueAsNumber)));
      result.replaceChildren(cards([["Concentration (HHI)",decimal(stats.hhi,4)],
        ["Effective holdings",decimal(1/stats.hhi,2)],["Estimated instantaneous impact",percent(stats.impact)]]));
    }
    for(const input of shocks)input.addEventListener("input",update);
    scenario.append(grid,result);report.append(scenario);update();
  }
  render();
  if (example && !Object.keys(state.replays).length && assets.length>1) {
    ctx.run("rolling",{assets,lower:assets.map(()=>0),upper:assets.map(()=>1),lookback:60,every:20,
      method:"Minimum Variance",cost:10},loading,value=>{state.replays.rolling=value;render();});
  }
}
