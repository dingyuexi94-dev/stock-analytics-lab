import { currencies } from "./data.js";
import { sum } from "./metrics.js";

function finite(values) {
  if (!values.every(Number.isFinite)) throw new Error("Enter finite numeric inputs.");
}
function spread(rate, growth) {
  finite([rate, growth]);
  if (rate <= -1 || growth <= -1 || rate - growth < .001 - 1e-12) {
    throw new Error("Both rates must exceed −100%; discount rate must exceed growth by at least 0.10 percentage points.");
  }
}
export function values(model, p) {
  if (model === "pe") {
    finite([p.lowEPS,p.highEPS,p.lowPE,p.highPE]);
    if (!(p.lowEPS > 0 && p.highEPS > p.lowEPS && p.lowPE > 0 && p.highPE > p.lowPE)) {
      throw new Error("Use positive and increasing EPS and P/E ranges.");
    }
    const grid = (a,b) => Array.from({length:7}, (_,i) => a + i * (b-a)/6);
    const eps = grid(p.lowEPS,p.highEPS), pe = grid(p.lowPE,p.highPE);
    return { eps, pe, matrix: eps.map(a => pe.map(b => a*b)) };
  }
  if (model === "ddm") {
    spread(p.rate,p.growth); finite([p.dividend]);
    if (p.dividend < 0) throw new Error("Next-year dividend must be nonnegative.");
    return { value:p.dividend/(p.rate-p.growth) };
  }
  if (model === "npv") {
    finite([p.rate,...p.flows]);
    if (p.rate <= -1 || p.flows.length < 2) throw new Error("Provide t=0 and at least one later flow; rate must exceed −100%.");
    return { value:sum(p.flows.map((x,i) => x/(1+p.rate)**i)) };
  }
  if (model === "capm") {
    finite([p.rf,p.beta,p.premium]);
    return { value:p.rf+p.beta*p.premium };
  }
  if (model !== "dcf") throw new Error("Unknown valuation model.");
  spread(p.rate,p.growth); finite([...p.flows,p.cash,p.debt,p.shares]);
  if (!currencies.includes(p.currency) || p.currency !== p.bridgeCurrency) throw new Error("Use the same supported currency for FCFF and the balance sheet.");
  if (!p.flows.length || !(p.flows.at(-1)>0 && p.shares>0 && p.cash>=0 && p.debt>=0)) {
    throw new Error("Use positive terminal-year FCFF and shares, and nonnegative cash and debt.");
  }
  const pv = p.flows.map((flow,i) => flow/(1+p.rate)**(i+1));
  const terminal = p.flows.at(-1)*(1+p.growth)/(p.rate-p.growth)/(1+p.rate)**p.flows.length;
  const enterprise = sum(pv)+terminal, equity = enterprise+p.cash-p.debt;
  finite([terminal,enterprise,equity,equity/p.shares]);
  return { pv, terminal, enterprise, equity, value:equity/p.shares };
}
