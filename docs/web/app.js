import { illustration, subset } from "./data.js";
import { choose, el } from "./ui.js";
import { marketView, portfolioView, valuationView, riskView, titles } from "./views.js";

const byId=id=>document.getElementById(id);
const getInput=id=>byId(id);
const module=byId("module");
const sidebarSource=byId("source");
const compact=matchMedia("(max-width: 670px)");
if (compact.matches) byId("workspace-controls").open=false;
compact.addEventListener("change",event=>{ byId("workspace-controls").open=!event.matches; });
const views={market:marketView,portfolio:portfolioView,valuation:valuationView,risk:riskView};
let generation=0, importId=0, serial=0;
const pending=new Map();
const worker=new Worker(new URL("./worker.js",import.meta.url),{type:"module"});
worker.addEventListener("message",event=>{
  const {id,error,value}=event.data, resolve=pending.get(id);
  if (resolve) {
    pending.delete(id);
    resolve(error?{error}:{value});
  }
});
worker.addEventListener("error",()=>{
  for (const resolve of pending.values()) resolve({error:"The calculation worker could not start. Serve these files over HTTP or HTTPS."});
  pending.clear();
});
function request(kind,payload) {
  const id=++serial;
  return new Promise(resolve=>{
    pending.set(id,resolve);
    worker.postMessage({id,kind,payload});
  });
}

const state={
  view:"market", panel:illustration(), benchmark:"LAB-BENCH", r:{rf:0,mar:0},
  replays:{}, estimate:null, marketSettings:null, portfolioSettings:null, valueModel:"pe",
};

function sourceContext() {
  const panel=state.panel;
  byId("example-note").hidden=!panel?.illustrative;
  const benchmark=byId("benchmark");
  benchmark.disabled=!panel;
  choose(benchmark,[["","No benchmark"],...(panel?.tickers||[])],state.benchmark);
  byId("data-status").textContent=panel?`${panel.dates.length} aligned sessions · ${panel.tickers.length} tickers · ${panel.currency}`:"";
  byId("sample-note").textContent=panel
    ? `Daily close · ${panel.currency} · ${panel.basis.replaceAll("_"," ")} · ${panel.dates[0]} to ${panel.dates.at(-1)}`
    : "";
}

function showError(message="") {
  const target=byId("workspace-error");
  target.textContent=message;
  target.hidden=!message;
}

function resetResults() {
  state.replays={}; state.estimate=null; state.marketSettings=null; state.portfolioSettings=null;
}

function render() {
  const token=++generation;
  showError();
  for (const tab of document.querySelectorAll("[data-view]")) {
    if (tab.dataset.view===state.view) tab.setAttribute("aria-current","page");
    else tab.removeAttribute("aria-current");
  }
  if (globalThis.Plotly) module.querySelectorAll(".js-plotly-plot").forEach(node=>Plotly.purge(node));
  module.replaceChildren();
  const head=el("div",undefined,"module-head");
  head.append(el("h2",titles[state.view]));
  module.append(head);
  if (!state.panel && state.view!=="valuation") {
    module.append(el("p","Upload both CSV files or select Illustrative Example to start.","empty"));
    return;
  }
  const assets=state.panel?.tickers.filter(name=>name!==state.benchmark)||[];
  if (!assets.length && state.view!=="valuation") {
    module.append(el("p","Choose a different benchmark or import additional tickers.","empty"));
    return;
  }
  const context={
    state, assets, panel:state.panel, example:!!state.panel?.illustrative,
    data:state.panel&&assets.length?subset(state.panel,assets):null,
    report:showError,
    run(kind,options,status,output) {
      const ticket=generation;
      status.textContent="Calculating in background…";
      return request(kind,{panel:state.panel,benchmark:state.benchmark,...state.r,...options}).then(({error,value})=>{
        if (ticket!==generation || token!==generation) return;
        status.textContent="";
        if (error) {status.textContent=error;status.classList.add("error");return;}
        status.classList.remove("error");
        try {output(value);}
        catch(err){showError(err.message);}
      });
    },
  };
  views[state.view](module,context);
}

document.querySelector(".tabs").addEventListener("click",event=>{
  const tab=event.target.closest("[data-view]");
  if (!tab || tab.dataset.view===state.view) return;
  state.view=tab.dataset.view;render();
});
sidebarSource.addEventListener("change",()=>{
  importId++;
  const example=sidebarSource.value==="example";
  byId("upload-fields").hidden=example;
  byId("source-note").textContent=example
    ?"Original mathematical inputs for research and teaching. No quoted securities or historical returns."
    :"Provide prices and an independent exchange session calendar with identical coverage.";
  state.panel=example?illustration():null;
  state.benchmark=example?"LAB-BENCH":"";
  resetResults(); sourceContext(); render();
});
byId("benchmark").addEventListener("change",event=>{
  state.benchmark=event.target.value; resetResults(); render();
});
for (const name of ["rf","mar"]) getInput(name).addEventListener("change",event=>{
  const rate=event.target.valueAsNumber;
  if (!event.target.checkValidity() || !Number.isFinite(rate)) {
    event.target.value=state.r[name]*100;showError("Enter a rate between −99% and 100%.");return;
  }
  state.r[name]=rate/100; state.estimate=null;render();
});
byId("data-form").addEventListener("submit",async event=>{
  event.preventDefault();
  if (sidebarSource.value!=="upload") return;
  const price=byId("prices-file").files[0], calendar=byId("calendar-file").files[0];
  if (!price||!calendar) return showError("Choose both CSV files.");
  if (price.size>8_000_000||calendar.size>8_000_000) return showError("Each CSV is limited to 8 MB.");
  const id=++importId;
  byId("data-status").textContent="Validating private local inputs…";
  try {
    const decoder=new TextDecoder("utf-8",{fatal:true});
    const decode=async file=>decoder.decode(await file.arrayBuffer());
    const [prices,sessions]=await Promise.all([decode(price),decode(calendar)]);
    const {error,value}=await request("import",{prices,calendar:sessions});
    if (id!==importId || sidebarSource.value!=="upload") return;
    if(error) throw new Error(error);
    state.panel=value;state.benchmark="";resetResults();sourceContext();render();
  } catch(error) {
    if (id!==importId) return;
    sourceContext();showError(error.message);
  }
});
sourceContext();
render();
