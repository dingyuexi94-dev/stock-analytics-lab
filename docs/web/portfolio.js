// Bounded convex optimization using projected gradients and one-dimensional dual searches.
import { N, dailyRate, dot, sum, ratios, structure } from "./metrics.js";

export const methods = ["Equal Weight","Minimum Variance","Maximum Sharpe","Maximum Sortino"];
const TOL = 2e-7;

export function bounds(lower, upper) {
  if (lower.length < 2 || upper.length !== lower.length ||
      lower.some((x, i) => !Number.isFinite(x) || !Number.isFinite(upper[i]) || x < 0 || upper[i] > 1 || x > upper[i])
      || sum(lower) > 1 + 1e-12 || sum(upper) < 1 - 1e-12) {
    throw new Error("Infeasible long-only bounds. Lower and upper totals must bracket 100%.");
  }
  return { lower, upper };
}

export function feasible(w, b) {
  return w.length === b.lower.length && Math.abs(sum(w) - 1) <= TOL &&
    w.every((x,i) => Number.isFinite(x) && x >= b.lower[i]-TOL && x <= b.upper[i]+TOL);
}

function fixed(b) {
  if (Math.abs(1 - sum(b.lower)) <= 1e-12) return b.lower.slice();
  if (Math.abs(1 - sum(b.upper)) <= 1e-12) return b.upper.slice();
  return null;
}

function project(v, b) {
  const {lower, upper} = b;
  let a = Math.min(...v.map((x,i) => x-upper[i]));
  let z = Math.max(...v.map((x,i) => x-lower[i]));
  const cap = (x,i,shift) => Math.min(upper[i],Math.max(lower[i],x-shift));
  for (let step=0;step<49;step++) {
    const m = (a+z)/2;
    let total=0;
    for (let i=0;i<v.length;i++) total += cap(v[i],i,m);
    if (total > 1) a=m;
    else z=m;
  }
  return v.map((x,i) => cap(x,i,(a+z)/2));
}

function maxLinear(mu, b) {
  const w = b.lower.slice();
  let rest = 1-sum(w), cutoff = null;
  for (const i of mu.map((_,i)=>i).sort((a,c)=>mu[c]-mu[a])) {
    if (rest <= 1e-13) break;
    const amount = Math.min(rest,b.upper[i]-w[i]);
    w[i] += amount;
    rest -= amount;
    if (amount > 0) cutoff = mu[i];
  }
  if (!feasible(w,b)) throw new Error("Could not find a feasible return endpoint.");
  return { w, cutoff };
}

function eigenvalues(cov) {
  const a=cov.map(row=>row.slice()), n=a.length;
  const scale = Math.max(...a.map((row,i)=>Math.abs(row[i])));
  if (!Number.isFinite(scale) || scale <= 1e-18) return [0];
  for (let sweep=0;sweep<80;sweep++) {
    let largest = 0;
    for (let p=0;p<n-1;p++) for (let q=p+1;q<n;q++) {
      const off=a[p][q];
      largest=Math.max(largest,Math.abs(off));
      if (Math.abs(off) <= scale*1e-14) continue;
      const tau=(a[q][q]-a[p][p])/(2*off);
      const t=(tau>=0?1:-1)/(Math.abs(tau)+Math.hypot(1,tau));
      const c=1/Math.hypot(1,t), s=t*c;
      for (let k=0;k<n;k++) if (k!==p && k!==q) {
        const ap=a[k][p], aq=a[k][q];
        a[k][p]=a[p][k]=c*ap-s*aq;
        a[k][q]=a[q][k]=s*ap+c*aq;
      }
      a[p][p]-=t*off; a[q][q]+=t*off; a[p][q]=a[q][p]=0;
    }
    if (largest<=scale*1e-12) return a.map((row,i)=>row[i]);
  }
  throw new Error("Covariance eigensolver did not converge.");
}

export function estimation(rows) {
  if (rows.length <= (rows[0]?.length || 0) || rows[0]?.length < 2) {
    throw new Error("Use more finite observations than assets, and at least two assets.");
  }
  const stats = structure(rows);
  const eigen=eigenvalues(stats.cov), biggest=Math.max(...eigen);
  if (biggest<=1e-18 || Math.min(...eigen)<=biggest*1e-10) {
    throw new Error("Singular or ill-conditioned covariance. Remove constant or duplicate series.");
  }
  return stats;
}

function quadratic(cov) {
  const scale=Math.max(...cov.map((row,i)=>row[i]));
  const matrix=cov.map(row=>row.map(v=>v/scale));
  return { lip: 2*Math.max(...matrix.map(row=>sum(row.map(Math.abs)))),
    evaluate(w) {
      const product=matrix.map(row=>dot(row,w));
      return { loss: dot(w,product), grad: product.map(x=>2*x) };
    } };
}

function shortfall(rows, rate) {
  const deviations = rows.map(row=>row.map(x=>x-rate));
  const scale=Math.max(1e-12,Math.sqrt(deviations.reduce((a,row)=>a+dot(row,row),0)/rows.length));
  const matrix = deviations.map(row=>row.map(x=>x/scale));
  return { lip: 2, evaluate(w) {
    const grad=w.map(()=>0);
    let loss=0;
    for (const row of matrix) {
      const miss=Math.min(0,dot(row,w));
      if (!miss) continue;
      loss+=miss*miss;
      for (let i=0;i<w.length;i++) grad[i]+=2*miss*row[i];
    }
    return { loss:loss/matrix.length, grad:grad.map(x=>x/matrix.length) };
  } };
}

function minimum(problem, b, coeff, tilt=0, start=null) {
  const singleton = fixed(b);
  if (singleton) return { w: singleton, loss: problem.evaluate(singleton).loss };
  let w = start || project(b.lower.map(()=>0),b);
  let nextInput=w.slice(), momentum=1;
  const objective = x => problem.evaluate(x).loss - tilt*dot(coeff,x);
  let previous=objective(w);
  for (let iter=0;iter<4000;iter++) {
    const g=problem.evaluate(nextInput).grad;
    let next=project(nextInput.map((value,i)=>value-(g[i]-tilt*coeff[i])/problem.lip),b);
    let value=objective(next);
    if (value > previous + 1e-13*(1+Math.abs(previous))) {
      momentum=1;
      const restart=problem.evaluate(w).grad;
      next=project(w.map((v,i)=>v-(restart[i]-tilt*coeff[i])/problem.lip),b);
      value=objective(next);
    }
    const change=Math.max(...next.map((x,i)=>Math.abs(x-w[i])));
    if (change<3e-9 || iter%20===19) {
      const grad=problem.evaluate(next).grad;
      const check=project(next.map((v,i)=>v-(grad[i]-tilt*coeff[i])/problem.lip),b);
      if (Math.max(...check.map((x,i)=>Math.abs(x-next[i]))) < 2e-9 && feasible(next,b)) {
        return { w:next, loss:problem.evaluate(next).loss };
      }
    }
    const step=(1+Math.sqrt(1+4*momentum*momentum))/2;
    nextInput=next.map((v,i)=>v+(momentum-1)/step*(v-w[i]));
    momentum=step; w=next; previous=value;
  }
  throw new Error("Projected optimizer exceeded its convergence limit; try fewer or less collinear assets.");
}

export function efficientFrontier(stats, b, count=28, first=null) {
  const {mu,cov}=stats, problem=quadratic(cov);
  const scale=Math.max(...mu)-Math.min(...mu);
  const start=first || minimum(problem,b,mu).w;
  if (scale <= 1e-12) return [start];
  const coeff=mu.map(x=>(x-Math.min(...mu))/scale);
  const {w:maxW,cutoff}=maxLinear(coeff,b);
  const firstMean=dot(coeff,start), highest=dot(coeff,maxW);
  if (highest-firstMean<1e-10) return [start];
  const face=bounds(b.lower.map((v,i)=>coeff[i]>cutoff?b.upper[i]:v),
    b.upper.map((v,i)=>coeff[i]<cutoff?b.lower[i]:v));
  const endpoint=minimum(problem,face,coeff).w;
  if (count===2) return [start,endpoint];
  const highestInterior=firstMean+(highest-firstMean)*(count-2)/(count-1);
  let limit=1, high=minimum(problem,b,coeff,limit,start);
  while (dot(coeff,high.w)<highestInterior && limit<1e6) {
    limit*=2; high=minimum(problem,b,coeff,limit,high.w);
  }
  if (dot(coeff,high.w)<highestInterior) throw new Error("Unable to bracket frontier target.");
  const points=[start];
  for (let i=1;i<count-1;i++) {
    const target=firstMean+(highest-firstMean)*i/(count-1);
    let a=0,z=limit, lo=start, hi=high.w;
    for (let j=0;j<36;j++) {
      const m=(a+z)/2;
      const w=minimum(problem,b,coeff,m,lo).w;
      const achieved=dot(coeff,w);
      if (achieved<target) {a=m;lo=w;}
      else {z=m;hi=w;}
      if (Math.abs(achieved-target)<2e-9) break;
    }
    const x=dot(coeff,lo), y=dot(coeff,hi);
    const fraction=y>x?Math.max(0,Math.min(1,(target-x)/(y-x))):0;
    const solution=lo.map((v,k)=>v+(hi[k]-v)*fraction);
    if (!feasible(solution,b) || Math.abs(dot(coeff,solution)-target)>1e-7) throw new Error("Frontier target failed feasibility check.");
    points.push(solution);
  }
  points.push(endpoint);
  return points;
}

function maximizeRatio(rows, stats, b, annual, sortino) {
  const target=dailyRate(annual), {mu,cov}=stats;
  const excess=mu.map(x=>x/N-target);
  const {w:end}=maxLinear(excess,b);
  const max=dot(excess,end);
  if (max<=1e-10) throw new Error("No feasible positive excess return at this hurdle.");
  const coef=excess.map(x=>x/max);
  const problem=sortino?shortfall(rows,target):quadratic(cov);
  const evaluate=(tilt, start)=> {
    const result=minimum(problem,b,coef,tilt,start);
    const gain=dot(coef,result.w);
    if (gain>1e-8 && result.loss<=1e-15) throw new Error("Risk denominator is zero or numerically negligible.");
    return {...result, sign:tilt*gain-2*result.loss};
  };
  let a=0,z=1, low=evaluate(0), high=evaluate(z,low.w);
  while (high.sign<0 && z<2**37) {z*=2; high=evaluate(z,high.w);}
  if (high.sign<0) throw new Error("Ratio optimizer could not bracket a positive optimum.");
  for (let i=0;i<42;i++) {
    const m=(a+z)/2, result=evaluate(m,low.w);
    if (result.sign<0) {a=m;low=result;}
    else {z=m;high=result;}
    if (z-a<1e-10*(1+z)) break;
  }
  const result=high.w, daily=rows.map(row=>dot(row,result));
  const reported=ratios(daily,sortino?0:annual,sortino?annual:0)[sortino?"sortino":"sharpe"];
  if (!(reported>0) || !feasible(result,b)) throw new Error("Ratio optimum did not pass positivity and feasibility checks.");
  return result;
}

export function solve(rows,b, method,rf=0,mar=0, stats=null) {
  if (rows[0]?.length !== b.lower.length) throw new Error("Weight bounds must match asset count.");
  if (method===methods[0]) {
    const w=b.lower.map(()=>1/b.lower.length);
    if (!feasible(w,b)) throw new Error("Equal Weight is infeasible under these bounds.");
    return w;
  }
  const m=stats||estimation(rows);
  if (method===methods[1]) return minimum(quadratic(m.cov),b,m.mu).w;
  if (method===methods[2]) return maximizeRatio(rows,m,b,rf,false);
  if (method===methods[3]) return maximizeRatio(rows,m,b,mar,true);
  throw new Error("Unknown portfolio method.");
}

export function samples(b, count=500, initial=4710) {
  let seed=initial>>>0;
  function uniform(){ seed=(Math.imul(1664525,seed)+1013904223)>>>0; return seed/4294967296; }
  return Array.from({length:count},()=>{
    let remaining=1;
    const order=b.lower.map((_,i)=>i);
    for (let i=order.length-1;i>0;i--) {
      const j=Math.floor(uniform()*(i+1));
      [order[i],order[j]]=[order[j],order[i]];
    }
    const w=[];
    for (let k=0;k<order.length;k++) {
      const i=order[k], others=order.slice(k+1);
      const from=Math.max(b.lower[i],remaining-sum(others.map(j=>b.upper[j])));
      const to=Math.min(b.upper[i],remaining-sum(others.map(j=>b.lower[j])));
      w[i]=from+Math.max(0,to-from)*uniform();
      remaining-=w[i];
    }
    if (!feasible(w,b)) throw new Error("Sampled portfolio violates its bounds.");
    return w;
  });
}

export function point(w,stats,rf) {
  const vol=Math.sqrt(Math.max(0,dot(w,stats.cov.map(row=>dot(row,w)))));
  const annualMean=dot(stats.mu,w);
  return { w, vol, annualMean, sharpe:vol>1e-10?(annualMean-N*dailyRate(rf))/vol:null };
}

export function contributions(w,cov) {
  const product=cov.map(row=>dot(row,w)), vol=Math.sqrt(dot(w,product));
  if (!(vol>1e-12)) throw new Error("Volatility contributions are undefined at zero risk.");
  return product.map((x,i)=>w[i]*x/vol);
}
