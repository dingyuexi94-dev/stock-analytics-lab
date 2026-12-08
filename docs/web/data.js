// Strict common-session, single-currency close panel.
export const currencies = ["USD","CAD","EUR","GBP","JPY","CHF","AUD","NZD","HKD","SGD",
  "CNY","SEK","NOK","DKK","INR","KRW","TWD","BRL","MXN","ZAR"];
const bases = ["total_return_adjusted","split_adjusted_price"];
const required = ["date","ticker","price","currency","price_basis"];

export function parseCSV(text) {
  const input = text.replace(/^\uFEFF/, "");
  const records = [];
  let row = [], value = "", quoted = false, closed = false;
  const field = () => { row.push(value.trim()); value = ""; closed = false; };
  const record = () => { field(); if (row.some(Boolean)) records.push(row); row = []; };
  for (let i = 0; i < input.length; i++) {
    const char = input[i];
    if (quoted) {
      if (char === '"' && input[i + 1] === '"') { value += '"'; i++; }
      else if (char === '"') { quoted = false; closed = true; }
      else value += char;
    } else if (char === ",") field();
    else if (char === "\r" || char === "\n") {
      if (char === "\r" && input[i + 1] === "\n") i++;
      record();
    } else if (char === '"' && !value.trim() && !closed) { value = ""; quoted = true; }
    else if (char === '"' || (closed && !/\s/.test(char))) throw new Error("Malformed quoted CSV field.");
    else if (!closed) value += char;
  }
  if (quoted) throw new Error("Unclosed quoted CSV field.");
  record();
  const [header, ...rows] = records;
  if (!header?.length || new Set(header).size !== header.length || header.includes("") ||
      rows.some(items => items.length !== header.length)) throw new Error("CSV needs unique headers and consistent row widths.");
  return { header, rows: rows.map(values => Object.fromEntries(header.map((key, i) => [key, values[i]]))) };
}

function dateStamp(value) {
  const timestamp = Date.parse(value + "T00:00:00Z");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || !Number.isFinite(timestamp)
      || new Date(timestamp).toISOString().slice(0, 10) !== value) throw new Error("Dates must use valid YYYY-MM-DD values.");
  return timestamp;
}

export function validate(pricesCSV, sessionsCSV) {
  const prices = parseCSV(pricesCSV), sessions = parseCSV(sessionsCSV);
  if (!required.every(key => prices.header.includes(key)) || !sessions.header.includes("date")) {
    throw new Error("Prices require date, ticker, price, currency, price_basis. Calendar requires date.");
  }
  const dates = sessions.rows.map(row => row.date);
  if (dates.length < 3 || !prices.rows.length) throw new Error("Provide prices and at least three sessions.");
  if (dates.length > 5000) throw new Error("The browser edition supports up to 5,000 sessions.");
  dates.forEach((value, i) => {
    const day = new Date(dateStamp(value)).getUTCDay();
    if (day === 0 || day === 6 || (i && value <= dates[i - 1])) {
      throw new Error("Calendar must contain unique, increasing Monday–Friday sessions.");
    }
  });
  const permitted = new Set(dates);
  const tickers = [...new Set(prices.rows.map(row => row.ticker))].sort();
  if (tickers.length > 30 || tickers.some(name => !/^[A-Z0-9][A-Z0-9._-]{0,19}$/.test(name))) {
    throw new Error("Use at most 30 valid uppercase ticker identifiers.");
  }
  const currency = prices.rows[0].currency, basis = prices.rows[0].price_basis;
  const lookup = new Map();
  for (const row of prices.rows) {
    dateStamp(row.date);
    if (!permitted.has(row.date)) throw new Error("Price date outside the supplied trading calendar: " + row.date);
    if (row.currency !== currency || !currencies.includes(currency)) throw new Error("All prices need one supported currency.");
    if (row.price_basis !== basis || !bases.includes(basis)) throw new Error("Use one declared adjusted price basis.");
    if (!/^[+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(row.price) ||
        !Number.isFinite(Number(row.price)) || Number(row.price) <= 0) throw new Error("Prices must be finite and positive.");
    const key = row.date + "|" + row.ticker;
    if (lookup.has(key)) throw new Error("Duplicate date/ticker key.");
    lookup.set(key, Number(row.price));
  }
  return { dates, tickers, currency, basis, illustrative: false, prices: dates.map(date => tickers.map(ticker => {
    const key = date + "|" + ticker;
    if (!lookup.has(key)) throw new Error("Missing price for " + ticker + " on " + date + ".");
    return lookup.get(key);
  })) };
}

export function illustration() {
  const dates = [];
  for (let day = Date.UTC(2024, 0, 2); dates.length < 155; day += 86400000) {
    const date = new Date(day);
    if (date.getUTCDay() > 0 && date.getUTCDay() < 6) dates.push(date.toISOString().slice(0, 10));
  }
  const sums = [0, 0, 0, 0];
  const prices = dates.map((_, t) => [
    .0009 + .009 * Math.sin(t * .35) + .003 * Math.cos(t * .17),
    .0007 + .006 * Math.sin(t * .21 + 1) + .004 * Math.cos(t * .31),
    .0007 + .006 * Math.sin(t * .27) + .002 * Math.cos(t * .14),
    .00065 + .005 * Math.sin(t * .45 + 2) + .004 * Math.cos(t * .11),
  ].map((change, i) => 100 * Math.exp(sums[i] += change)));
  return { dates, prices, tickers: ["LAB-A","LAB-B","LAB-BENCH","LAB-C"], currency: "USD",
    basis: "split_adjusted_price", illustrative: true };
}

export function subset(panel, tickers) {
  const indices = tickers.map(name => panel.tickers.indexOf(name));
  if (!indices.length || indices.includes(-1)) throw new Error("Choose at least one available asset.");
  return { ...panel, tickers, prices: panel.prices.map(row => indices.map(i => row[i])) };
}

export function returns(prices) {
  return prices.slice(1).map((row, i) => row.map((price, j) => {
    const value = price / prices[i][j] - 1;
    if (!Number.isFinite(value) || value <= -1) throw new Error("Price ratio exceeds the supported return range.");
    return value;
  }));
}
