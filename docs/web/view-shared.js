import { chartBox, el, table } from "./ui.js";
import { decimal, lines, percent, heatmap } from "./charts.js";

export const pct=x=>Number(x)/100;
export const status=()=>{const s=el("p",undefined,"status");s.setAttribute("role","status");return s;};
export function clear(node) {
  if (globalThis.Plotly) node.querySelectorAll(".js-plotly-plot").forEach(plot=>Plotly.purge(plot));
  node.replaceChildren();
}
export function replayView(root,run,example,prefix) {
  const result=chartBox("Realized out-of-sample NAV",prefix+"-nav",
    "The benchmark enters at the same first execution close and then holds. NAV includes entry fees.");
  root.append(result.section);
  const series=[["Strategy",run.nav]];
  if(run.benchmark) series.push(["Benchmark",run.benchmark]);
  lines(result.graph,run.dates,series,"NAV (starts at 1)",false,example);
  const detail=el("details");
  detail.append(el("summary","Trade dates, weights and costs"),
    table(["Execution close","Decision close","Turnover","Risky traded / NAV","Cost / NAV","Cost (NAV units)",...run.tickers],
      run.trades.map(t=>[t.execution,t.signal,percent(t.turnover),percent(t.traded),percent(t.feeShare),
        decimal(t.fee,6),...t.w.map(percent)])));
  root.append(detail);
}
export function covarianceView(stats,assets,example,prefix) {
  const block=el("details",undefined,"panel");
  block.append(el("summary","Covariance and correlation"));
  const plots=el("div",undefined,"plot-grid");
  const corr=chartBox("Correlation",prefix+"-correlation");
  const cov=chartBox("Annual covariance",prefix+"-covariance");
  plots.append(corr.section,cov.section);
  block.append(plots);
  block.addEventListener("toggle",()=>{
    if (!block.open) return;
    heatmap(corr.graph,stats.corr,assets,assets,"Correlation",example,{zmin:-1,zmax:1});
    heatmap(cov.graph,stats.cov,assets,assets,"Annual covariance",example,{zmid:0});
  });
  return block;
}
