import { button, chartBox, choose, control, el, fields, form, pane, table } from "./ui.js";
import { clear, covarianceView, pct, replayView, status } from "./view-shared.js";
import { cloud, decimal, percent, weights } from "./charts.js";
import { methods } from "./portfolio.js";

export function portfolioView(root,ctx) {
  const {state,assets,data,example}=ctx;
  if (assets.length<2) {root.append(el("p","Choose at least two investable assets.","empty"));return;}
  const defaults={lower:0,upper:100,lookback:Math.min(60,data.dates.length-1),every:20,cost:10,method:methods[1]};
  const settings=state.portfolioSettings||defaults;
  const panel=pane("Portfolio settings","The cloud uses a fixed sampling seed (4710). The frontier separately minimizes variance at each target return.");
  const controls=form([
    control("Lower weight bound (%)","lower","number",settings.lower,{min:0,max:100,step:.01}),
    control("Upper weight bound (%)","upper","number",settings.upper,{min:0,max:100,step:.01}),
    control("Optimization lookback (returns)","lookback","number",settings.lookback,{min:1,max:data.dates.length-1,step:1}),
    control("Rolling allocation method","method","select",settings.method,{items:methods}),
    control("Rebalance every (sessions)","every","number",settings.every,{min:1,max:252,step:1}),
    control("Portfolio trade cost (bps)","cost","number",settings.cost,{min:0,max:1000,step:.1}),
  ],[button("Solve portfolios and frontier","optimize"),button("Run rolling evaluation","rolling","submit","secondary")]);
  const details=el("details"), checkbox=el("input"), label=el("label",undefined,"check");
  checkbox.type="checkbox";checkbox.name="specific";checkbox.checked=!!settings.specific;
  label.append(checkbox,el("span","Apply asset-specific bounds"));
  const specific=el("div",undefined,"controls");
  for (const [i,name] of assets.entries()) {
    specific.append(control(name+" lower (%)","lo"+i,"number",settings["lo"+i]??0,{min:0,max:100,step:.01}),
      control(name+" upper (%)","hi"+i,"number",settings["hi"+i]??100,{min:0,max:100,step:.01}));
  }
  function updateSpecific() {
    specific.hidden=!checkbox.checked;
    for(const field of specific.querySelectorAll("input"))field.disabled=!checkbox.checked;
  }
  updateSpecific();
  checkbox.addEventListener("change",updateSpecific);
  details.append(el("summary","Asset-specific bounds"),label,specific);
  controls.insertBefore(details,controls.lastElementChild);details.open=checkbox.checked;
  const msg=status(), estimate=el("div"), replay=el("div");
  panel.append(controls,msg);root.append(panel,estimate,replay);

  function options() {
    const v=fields(controls);state.portfolioSettings=v;
    return {assets,lower:assets.map((_,i)=>pct(v.specific?v["lo"+i]:v.lower)),
      upper:assets.map((_,i)=>pct(v.specific?v["hi"+i]:v.upper)),lookback:Number(v.lookback),
      method:v.method,every:Number(v.every),cost:Number(v.cost)};
  }

  function display(result) {
    clear(estimate);
    const graph=chartBox("Risk–Return Portfolio Cloud & Efficient Frontier","portfolio-cloud",
      "Estimation window: "+result.dates[0]+" to "+result.dates.at(-1)+" · "+result.dates.length+" daily returns");
    estimate.append(graph.section);cloud(graph.graph,result,assets,example);
    for (const warning of result.warnings) estimate.append(el("p",warning,"notice"));
    const compare=pane("Allocation comparison","Current estimation window only · Annualized arithmetic mean and volatility.");
    compare.append(table(["Method",...assets,"Annual mean","Volatility","Sharpe","Sortino"],
      methods.map(method=>{
        const item=result.cases.find(entry=>entry.method===method);
        return [method,...assets.map((_,i)=>item?percent(item.w[i]):"—"),
          percent(item?.annualMean),percent(item?.vol),decimal(item?.sharpe),decimal(item?.sortino)];
      })));
    estimate.append(compare);
    if (result.cases.length) {
      const grid=el("div",undefined,"plot-grid");
      const allocation=chartBox("Asset weights","portfolio-weights");
      const risk=pane("Volatility contributions","Signed annual contributions, in percentage points; contributions sum to portfolio volatility.");
      const selection=control("Risk contribution allocation","contribution","select",result.cases[0].method,
                              {items:result.cases.map(item=>item.method)});
      const select=selection.querySelector("select"), out=el("div");
      const show=()=>{
        const chosen=result.cases.find(entry=>entry.method===select.value);
        out.replaceChildren(table(["Asset","Weight","Contribution (pp)","Share of risk"],
          assets.map((name,i)=>[name,percent(chosen.w[i]),decimal(100*chosen.contributions[i]),percent(chosen.contributions[i]/chosen.vol)])));
      };
      select.addEventListener("change",show);show();
      risk.append(selection,out);grid.append(allocation.section,risk);estimate.append(grid);
      weights(allocation.graph,assets,result.cases,example);
    }
    estimate.append(covarianceView(result.stats,assets,example,"portfolio"));
  }

  function displayReplay(result) {
    clear(replay);replayView(replay,result,example,"rolling");
  }
  controls.addEventListener("submit",event=>{
    event.preventDefault();
    const settings=options();
    if(event.submitter.value==="rolling") {
      clear(replay);
      ctx.run("rolling",settings,msg,value=>{state.replays.rolling=value;displayReplay(value);});
    } else {
      state.estimate=null;clear(estimate);
      ctx.run("optimize",settings,msg,value=>{state.estimate=value;display(value);});
    }
  });
  if (state.estimate) display(state.estimate);
  else if (example) ctx.run("optimize",options(),msg,value=>{state.estimate=value;display(value);});
  if (state.replays.rolling) displayReplay(state.replays.rolling);
}
