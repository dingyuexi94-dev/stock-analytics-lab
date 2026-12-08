export const N = 252;
export const sum = values => values.reduce((a, b) => a + b, 0);
export const dot = (a, b) => a.reduce((total, value, i) => total + value * b[i], 0);
export const mean = values => sum(values) / values.length;
export const std = values => {
  const average = mean(values);
  return Math.sqrt(sum(values.map(x => (x - average) ** 2)) / (values.length - 1));
};
export function dailyRate(rate) {
  if (!Number.isFinite(rate) || rate <= -1) throw new Error("Effective annual rate must exceed −100%.");
  return Math.expm1(Math.log1p(rate) / N);
}
export function ratios(r, rf, mar) {
  const target = dailyRate(mar);
  const sigma = std(r);
  const downside = Math.sqrt(mean(r.map(x => Math.min(x - target, 0) ** 2)));
  return { sharpe: sigma > 1e-12 ? Math.sqrt(N) * (mean(r) - dailyRate(rf)) / sigma : null,
    sortino: downside > 1e-12 ? Math.sqrt(N) * (mean(r) - target) / downside : null,
    volatility: Math.sqrt(N) * sigma, annualMean: N * mean(r) };
}
export function tails(r, confidence) {
  if (!r.length || !r.every(Number.isFinite) || !(confidence > 0 && confidence < 1)) {
    throw new Error("Use finite returns and confidence strictly between 0 and 100%.");
  }
  const losses = r.map(x => -x).sort((a, b) => a - b);
  const rank = Math.max(0, Math.ceil(confidence * r.length - 1e-12) - 1);
  const mass = (1 - confidence) * r.length;
  const whole = Math.min(r.length - 1, Math.floor(mass + 1e-12));
  const worst = losses.slice().reverse();
  const es = (sum(worst.slice(0, whole)) + Math.max(0, mass - whole) * worst[whole]) / mass;
  return { var: losses[rank], es };
}
export function performance(dates, nav, rf, mar, confidence) {
  if (nav.length < 3 || nav.some(v => !Number.isFinite(v) || v <= 0)) {
    throw new Error("At least two finite realized returns are required.");
  }
  let peak = 0;
  const drawdown = nav.map(value => { peak = Math.max(value, peak); return value / peak - 1; });
  const r = nav.slice(1).map((value, i) => value / nav[i] - 1);
  const elapsed = (Date.parse(dates.at(-1)) - Date.parse(dates[0])) / 86400000;
  if (!(elapsed > 0)) throw new Error("NAV must span increasing dates.");
  const total = nav.at(-1) / nav[0] - 1;
  return { total, cagr: Math.expm1(Math.log1p(total) * 365.2425 / elapsed),
    maxDrawdown: Math.min(...drawdown), drawdown, r, ...ratios(r, rf, mar), ...tails(r, confidence) };
}
export function structure(rows) {
  const n = rows.length, columns = rows[0]?.length;
  if (n < 2 || !columns || rows.some(row => row.length !== columns || !row.every(Number.isFinite))) {
    throw new Error("Use a rectangular matrix of at least two finite return observations.");
  }
  const vectors = rows[0].map((_, i) => rows.map(row => row[i]));
  const means = vectors.map(mean), centered = vectors.map((v, i) => v.map(x => x - means[i]));
  const cov = centered.map(a => centered.map(b => N * dot(a, b) / (n - 1)));
  const corr = cov.map((row, i) => row.map((value, j) => {
    const denom = Math.sqrt(cov[i][i] * cov[j][j]);
    return denom > 0 ? value / denom : null;
  }));
  return { mu: means.map(x => N * x), cov, corr };
}
export function stress(weights, shocks) {
  if (weights.length !== shocks.length || shocks.some(x => !Number.isFinite(x) || x < -1)
      || Math.abs(sum(weights) - 1) > 1e-7 || weights.some(x => !Number.isFinite(x) || x < 0)) {
    throw new Error("Use fully allocated weights and one finite shock of at least −100% per asset.");
  }
  return { impact: dot(weights, shocks), hhi: dot(weights, weights) };
}
