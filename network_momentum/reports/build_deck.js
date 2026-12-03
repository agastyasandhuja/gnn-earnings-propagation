// Builds reports/MAIF_ARQ_GNN.pptx in the MAIF ARQ template (Spring 2026 deck): white slides, Garamond,
// maroon #881C1C, title + short maroon rule + gray subtitle, maroon footer line with the MAIF logo.
// All numbers come from data_nm/facts.json (python nm_facts.py). Run: node reports/build_deck.js
const path = require("path");
const pptxgen = require(process.env.PPTXGENJS || "pptxgenjs");
const ROOT = path.resolve(__dirname, "..");
const F = require(path.join(ROOT, "data_nm", "facts.json"));
const FIG = (n) => path.join(ROOT, "reports", "figures", n);
const LOGO = path.join(ROOT, "reports", "maif_logo.jpeg");

const M = "881C1C", INK = "212721", GRAY = "505759", LG = "A2AAAD", ROSE = "DBBABA", ROW2 = "DBDBDB", W = "FFFFFF";
const FONT = "Garamond";
const pct = (x, d = 1) => `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(d)}%`;
const pct0 = (x) => `${x >= 0 ? "" : "−"}${Math.abs(x * 100).toFixed(1)}%`;
const pct2 = (x) => `${x >= 0 ? "" : "−"}${Math.abs(x * 100).toFixed(2)}%`;
const n2 = (x) => (x < 0 ? "−" : "") + Math.abs(x).toFixed(2);
const tt = (x) => `t ${n2(x)}`;

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9";
pres.author = "MAIF ARQ";
pres.title = "Supply-Chain Graph Neural Networks";
let page = 0;

function txt(s, text, o) {
  s.addText(text, Object.assign({ fontFace: FONT, color: INK, fontSize: 12, margin: 0, isTextBox: true, valign: "top" }, o));
}
function base(title, subtitle, notes) {
  const s = pres.addSlide(); page += 1;
  s.background = { color: W };
  txt(s, title, { x: 0.4, y: 0.25, w: 9.2, h: 0.6, fontSize: 24, bold: true, valign: "middle" });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.4, y: 0.85, w: 2.2, h: 0.06, fill: { color: M }, line: { color: M, width: 0 } });
  if (subtitle) txt(s, subtitle, { x: 0.4, y: 0.95, w: 9.2, h: 0.3, color: GRAY, valign: "middle" });
  s.addShape(pres.shapes.RECTANGLE, { x: 0, y: 5.05, w: 10, h: 0.03, fill: { color: M }, line: { color: M, width: 0 } });
  s.addImage({ path: LOGO, x: 0.3, y: 5.15, w: 0.95, h: 0.38, altText: "MAIF logo" });
  txt(s, String(page), { x: 9.4, y: 5.2, w: 0.4, h: 0.3, fontSize: 10, color: GRAY, align: "right", valign: "middle" });
  if (notes) s.addNotes(notes);
  return s;
}
function card(s, x, y, w, h, head, lines, o = {}) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h: 0.45, fill: { color: M }, line: { color: INK, width: 1 } });
  txt(s, head, { x: x + 0.1, y, w: w - 0.2, h: 0.45, fontSize: o.headSize || 14, bold: true, color: W, align: "center", valign: "middle" });
  s.addShape(pres.shapes.RECTANGLE, { x, y: y + 0.53, w, h: h - 0.53, fill: { color: W }, line: { color: M, width: 1 } });
  txt(s, lines.map((t, i) => ({ text: t, options: { bullet: { indent: 12 }, breakLine: i < lines.length - 1 } })),
      { x: x + 0.15, y: y + 0.65, w: w - 0.3, h: h - 0.75, fontSize: o.size || 12.5, paraSpaceAfter: 5 });
}
function numcard(s, x, y, w, h, num, head, body) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: W }, line: { color: M, width: 1 } });
  txt(s, num, { x: x + 0.1, y: y + 0.1, w: 0.8, h: h - 0.2, fontSize: 32, bold: true, color: M, align: "center", valign: "middle" });
  s.addShape(pres.shapes.LINE, { x: x + 0.95, y: y + 0.18, w: 0, h: h - 0.36, line: { color: M, width: 1.2 } });
  txt(s, head, { x: x + 1.1, y: y + 0.14, w: w - 1.25, h: 0.36, fontSize: 14, bold: true });
  txt(s, body, { x: x + 1.1, y: y + 0.5, w: w - 1.25, h: h - 0.6, fontSize: 11 });
}
function stat(s, x, y, w, big, label, sub) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h: 1.25, fill: { color: W }, line: { color: M, width: 1 } });
  txt(s, big, { x, y: y + 0.08, w, h: 0.6, fontSize: 30, bold: true, color: M, align: "center", valign: "middle" });
  txt(s, label, { x, y: y + 0.68, w, h: 0.28, fontSize: 12, bold: true, align: "center" });
  txt(s, sub, { x, y: y + 0.95, w, h: 0.25, fontSize: 10, color: GRAY, align: "center" });
}
function table(s, rows, x, y, w, colW, o = {}) {
  const fs = o.size || 11;
  const data = rows.map((r, i) => r.map((c, j) => ({
    text: String(c),
    options: i === 0 ? { bold: true, color: W, fill: { color: M }, fontSize: fs + 1, align: j ? "center" : "left" }
      : { color: j === 0 ? M : INK, bold: j === 0 || (o.boldRow === i), fill: { color: i % 2 ? ROSE : ROW2 }, fontSize: fs,
          align: j ? "center" : "left" } })));
  s.addTable(data, { x, y, w, colW, fontFace: FONT, border: { type: "solid", pt: 0.75, color: W }, margin: 0.05,
                     rowH: o.rowH || 0.27 });
}
function panel(s, x, y, w, h, head, sub, big, under, foot) {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: M }, line: { color: INK, width: 1 } });
  txt(s, head, { x, y: y + 0.15, w, h: 0.35, fontSize: 14, bold: true, color: W, align: "center" });
  txt(s, sub, { x: x + 0.15, y: y + 0.52, w: w - 0.3, h: 0.5, fontSize: 12, color: ROSE, align: "center" });
  txt(s, big, { x, y: y + 1.05, w, h: 0.85, fontSize: 44, bold: true, color: W, align: "center", valign: "middle" });
  s.addShape(pres.shapes.RECTANGLE, { x: x + 0.55, y: y + 1.98, w: w - 1.1, h: 0.03, fill: { color: ROSE }, line: { color: ROSE, width: 0 } });
  txt(s, under, { x: x + 0.15, y: y + 2.08, w: w - 0.3, h: 0.3, fontSize: 11, color: ROSE, align: "center" });
  txt(s, foot, { x: x + 0.15, y: y + 2.4, w: w - 0.3, h: h - 2.5, fontSize: 10.5, color: ROSE, align: "center" });
}
function img(s, file, x, y, w, h, alt) {
  s.addImage({ path: FIG(file), x, y, w, h, sizing: { type: "contain", w, h }, altText: alt });
}

const lo = F.lo, ls = F.ls, ic = F.ic.all, icr = F.ic.recent, dm = F.dm.all;
const g = lo["LO GNN v2"], spy = lo["SPY"], ew = lo["Equal-weight universe"], sf = lo["60/40"], mo = lo["LO Momentum 12-2"];
const lsg = ls["GNN v2"];
const p1 = dm["Linear same features"] > 2, p2 = dm["MLP no graph"] > 2, p3 = lsg.alpha_t > 2;
const yesno = (b) => (b ? "met" : "not met");

// 1. Title ------------------------------------------------------------------------------------------
{
  const s = pres.addSlide(); page += 1; s.background = { color: W };
  txt(s, "Supply-Chain Graph Neural Networks", { x: 0.5, y: 1.6, w: 9, h: 0.85, fontSize: 40, bold: true, color: M, valign: "middle" });
  txt(s, "for Cross-Sectional Stock Returns", { x: 0.5, y: 2.45, w: 9, h: 0.6, fontSize: 24, valign: "middle" });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.5, y: 3.25, w: 1.8, h: 0.04, fill: { color: M }, line: { color: M, width: 0 } });
  txt(s, "QRs   [names]", { x: 0.5, y: 3.45, w: 8, h: 0.32, fontSize: 14, bold: true, color: M, valign: "middle" });
  txt(s, "QTs    Sidharth Jain · [names]", { x: 0.5, y: 3.78, w: 8, h: 0.32, fontSize: 14, bold: true, color: M, valign: "middle" });
  txt(s, "MAIF ARQ  |  Fall 2026", { x: 0.5, y: 4.25, w: 8, h: 0.3, color: GRAY, valign: "middle" });
  s.addImage({ path: LOGO, x: 7.85, y: 4.85, w: 1.85, h: 0.61, altText: "MAIF logo" });
  s.addShape(pres.shapes.RECTANGLE, { x: 0, y: 5.05, w: 10, h: 0.03, fill: { color: M }, line: { color: M, width: 0 } });
  s.addNotes("We ask whether the web of business relationships between companies predicts stock returns, and whether a graph neural network can learn it. Data: CRSP, Compustat, FactSet Revere and OptionMetrics via WRDS.");
}

// 2. Strategy ---------------------------------------------------------------------------------------
{
  const s = base("Strategy", "One graph of company relationships · one GNN · one long-short portfolio",
    "The pipeline in one picture. The graph says who is connected to whom, the GNN learns which neighbors matter, and the portfolio trades the ranking it produces.");
  card(s, 0.4, 1.45, 3.05, 3.05, "Graph  ·  Who Is Connected",
    ["Supplier, customer and competitor links (FactSet Revere)", "Same-industry peers (SIC codes)", "Price-similarity neighbors", "Rebuilt monthly, point in time"]);
  card(s, 3.5, 1.45, 3.05, 3.05, "GNN  ·  Learns From Neighbors",
    ["9 stock features: momentum, volatility, size, turnover, value", "Attention over 5 link types", "Trained to rank next month’s returns", "Retrained every year, walk-forward"]);
  card(s, 6.6, 1.45, 3.05, 3.05, "Portfolio  ·  Trades the Ranking",
    ["~2,200 US stocks a month", "Long top decile, short bottom decile", "Each portfolio held 3 months", "10 bp cost per trade"]);
  s.addShape(pres.shapes.RECTANGLE, { x: 0.4, y: 4.6, w: 9.25, h: 0.4, fill: { color: M }, line: { color: INK, width: 1 } });
  txt(s, "Thesis: investors are slow to connect news across linked firms, so a stock’s neighbors predict its next month", { x: 0.5, y: 4.6, w: 9.05, h: 0.4, fontSize: 13, bold: true, color: W, align: "center", valign: "middle" });
}

// 3. Hypothesis -------------------------------------------------------------------------------------
{
  const s = base("Hypothesis & Inspiration", "Two papers and the question that connects them",
    "Cohen and Frazzini showed customer news reaches suppliers with a delay. Pu and coauthors showed graphs learned from prices predict returns out of sample. Our question is whether real economic links add to what prices already reveal, and whether a GNN can use both.");
  numcard(s, 0.4, 1.4, 4.55, 1.5, "01", "Cohen & Frazzini (2008)", "Customer returns predict supplier returns the next month, strongest in small, less-followed firms. Investors are slow to connect linked firms.");
  numcard(s, 5.1, 1.4, 4.55, 1.5, "02", "Pu, Roberts, Dong & Zohren (2023)", "Network momentum: graphs learned from price data predict returns across assets, out of sample.");
  numcard(s, 0.4, 3.05, 4.55, 1.5, "03", "Our Question", "Do real supplier, customer and competitor links carry information beyond industry and price-similarity graphs?");
  numcard(s, 5.1, 3.05, 4.55, 1.5, "04", "Our Model", "A relational graph attention network that weighs each neighbor and each link type, trained to rank stocks.");
}

// 4. Data -------------------------------------------------------------------------------------------
{
  const s = base("Portfolio & Data", "All data from WRDS (UMass license)  |  joined on PERMNO, GVKEY and CUSIP, never tickers",
    "Universe: every US common stock above $5 and above the NYSE 10th percentile of market cap, about 2,200 a month. Revere links are matched to CRSP by CUSIP. Book equity is used only after it was reported.");
  txt(s, "Data Sources", { x: 0.4, y: 1.35, w: 5.2, h: 0.3, fontSize: 14, bold: true, color: M });
  table(s, [["Dataset", "Used for"], ["CRSP monthly (v2)", "Returns, prices, size, SIC codes"], ["Compustat quarterly", "Book equity (point in time)"],
            ["FactSet Revere", "Customer / supplier / competitor links"], ["Fama-French", "Factor alphas, risk-free rate"],
            ["CRSP ETFs", "SPY and IEF benchmarks"]], 0.4, 1.7, 5.2, [1.8, 3.4], { size: 11, rowH: 0.3 });
  txt(s, "Specification", { x: 5.85, y: 1.35, w: 3.8, h: 0.3, fontSize: 14, bold: true, color: M });
  table(s, [["Parameter", "Value"], ["Universe", "~2,200 US stocks / month"], ["Frequency", "Monthly"], ["Train", "2005 → year before test"],
            ["Validate", "Last training year"], ["Test (OOS)", "2010 – 2025"], ["Benchmarks", "SPY, 60/40, equal-weight"], ["Costs", "10 bp per trade"]],
        5.85, 1.7, 3.8, [1.45, 2.35], { size: 11, rowH: 0.3 });
}

// 5. Phase 1 ----------------------------------------------------------------------------------------
{
  const s = base("Phase 1: Earnings Propagation", "Does one firm’s earnings news predict its partners’ returns? Not once tested fairly",
    "Our first idea. A borderline signal in 15 chip stocks disappeared with 39 firms, a fair same-group comparison, a better surprise measure and a pre-registered healthcare replication. Partners move with the reporter on the same two days, t 10.6, and nothing is left afterwards.");
  img(s, "maif_earnings_placebo.png", 0.4, 1.35, 5.9, 3.6, "Share of random graphs the real graph beats for each earnings test; only two chip-only results clear 95%");
  panel(s, 6.45, 1.4, 3.15, 3.5, "Why It Failed", "On earnings day everyone is watching", "t 10.6", "partners move the same 2 days",
        "…and nothing is left on day 1 (t −0.75). Following the news: Sharpe ≈ −0.9.");
}

// 6. Pivot ------------------------------------------------------------------------------------------
{
  const s = base("Phase 2: Network Momentum", "Slow information lives in smaller stocks and builds over weeks, so we went monthly and market-wide",
    "Across about 2,200 stocks a month, a stock’s next-month return follows last month’s returns of its industry peers and of its real supply-chain partners. Supply-chain links still matter after controlling for industry and a price-similarity graph, t 2.48, and beat all 200 random graphs.");
  img(s, "maif_nm_tstats.png", 0.4, 1.35, 5.9, 3.6, "Fama-MacBeth t-statistics: industry 3.76, supply chain 3.19, price similarity 1.00, supply chain beyond the other two 2.48");
  panel(s, 6.45, 1.4, 3.15, 3.5, "The Novel Result", "Real business links add information beyond industry codes", "t 2.48", "supply chain, beyond the other graphs",
        "Beats 100% of 200 random graphs. Absent in large caps; weaker since 2015.");
}

// 7. GNN architecture ----------------------------------------------------------------------------
{
  const s = base("GNN Architecture", "Relational graph attention, trained directly to rank stocks",
    "Each stock starts with nine features. Two graph layers let it read its neighbors: attention decides which neighbors matter within each link type, and a second attention decides which link types matter for that stock. The output is a ranking score, trained with an information-coefficient loss.");
  const steps = [["Stock features", "9 inputs"], ["Encoder", "MLP → 32"], ["Neighbor attention", "within each link type"], ["Link-type attention", "learned per stock"], ["× 2 layers", "residual"], ["Rank score", "IC loss"]];
  const bw = 1.4, gap = 0.17;
  steps.forEach(([a, b], i) => {
    const x = 0.4 + i * (bw + gap);
    s.addShape(pres.shapes.RECTANGLE, { x, y: 1.5, w: bw, h: 0.9, fill: { color: i === 2 || i === 3 ? M : W }, line: { color: M, width: 1 } });
    txt(s, a, { x: x + 0.05, y: 1.55, w: bw - 0.1, h: 0.45, fontSize: 12.5, bold: true, align: "center", valign: "middle", color: i === 2 || i === 3 ? W : INK });
    txt(s, b, { x: x + 0.05, y: 2.0, w: bw - 0.1, h: 0.35, fontSize: 10.5, align: "center", color: i === 2 || i === 3 ? ROSE : GRAY });
    if (i < steps.length - 1) s.addShape(pres.shapes.LINE, { x: x + bw, y: 1.95, w: gap, h: 0, line: { color: M, width: 1.5, endArrowType: "triangle" } });
  });
  txt(s, "Five link types", { x: 0.4, y: 2.65, w: 4.5, h: 0.3, fontSize: 14, bold: true, color: M });
  table(s, [["Link", "Source", "Typical / month"], ["Customers", "FactSet Revere", "~5,300"], ["Suppliers", "FactSet Revere", "~5,300"],
            ["Competitors", "FactSet Revere", "~9,900"], ["Price-similar", "36-month correlation", "~21,000"], ["Industry", "3-digit SIC", "group mean"]],
        0.4, 3.0, 4.5, [1.3, 1.85, 1.35], { size: 10.5, rowH: 0.27 });
  txt(s, "Why these choices", { x: 5.15, y: 2.65, w: 4.5, h: 0.3, fontSize: 14, bold: true, color: M });
  txt(s, [{ text: "Typed links: customer news and supplier news can matter differently", options: { bullet: { indent: 12 }, breakLine: true } },
          { text: "Attention: not every neighbor is equally informative", options: { bullet: { indent: 12 }, breakLine: true } },
          { text: "Revenue share weights the strongest supply links", options: { bullet: { indent: 12 }, breakLine: true } },
          { text: "IC loss: the portfolio only uses the ranking", options: { bullet: { indent: 12 } } }],
      { x: 5.15, y: 3.0, w: 4.5, h: 1.9, fontSize: 12, paraSpaceAfter: 6 });
}

// 8. Training / walk-forward ------------------------------------------------------------------------
{
  const s = base("Walk-Forward Training", "Every prediction is made by a model that never saw that year",
    "For each test year from 2010 to 2025 we train on all earlier months, use the last training year to choose how long to train, retrain with five random seeds, and average them. Nothing about the design was tuned on test years; it was written down before running.");
  const steps = [["Train", "all months before year Y"], ["Validate", "year Y − 1 picks epochs"], ["Retrain", "5 seeds, averaged"], ["Predict", "each month of year Y"], ["Repeat", "Y = 2010 … 2025"]];
  const bw = 1.7, gap = 0.17;
  steps.forEach(([a, b], i) => {
    const x = 0.4 + i * (bw + gap);
    s.addShape(pres.shapes.RECTANGLE, { x, y: 1.5, w: bw, h: 1.0, fill: { color: i === 3 ? M : W }, line: { color: M, width: 1 } });
    txt(s, a, { x, y: 1.55, w: bw, h: 0.45, fontSize: 14, bold: true, align: "center", valign: "middle", color: i === 3 ? W : INK });
    txt(s, b, { x: x + 0.08, y: 2.0, w: bw - 0.16, h: 0.45, fontSize: 11, align: "center", color: i === 3 ? ROSE : GRAY });
    if (i < steps.length - 1) s.addShape(pres.shapes.LINE, { x: x + bw, y: 2.0, w: gap, h: 0, line: { color: M, width: 1.5, endArrowType: "triangle" } });
  });
  table(s, [["Benchmark", "What it isolates"], ["Linear model, same features", "Does the neural network add anything?"], ["MLP, no graph", "Does the graph add anything?"],
            ["12-month momentum", "Is it just ordinary momentum?"]],
        0.4, 2.8, 9.2, [3.4, 5.8], { size: 11.5, rowH: 0.36 });
}

// 9. Prediction quality -----------------------------------------------------------------------------
{
  const s = base("Prediction Quality", `GNN rank IC ${(ic["GNN v2"].mean * 100).toFixed(2)}% (${tt(ic["GNN v2"].t)}), out of sample 2010 – 2025`,
    `Rank IC is the correlation between predicted and actual next-month return rankings. Versus the linear model with the same features the difference has t ${n2(dm["Linear same features"])}; versus the MLP with no graph, t ${n2(dm["MLP no graph"])}. Our pre-registered bar was t above 2 for both.`);
  img(s, "v2_ic.png", 0.4, 1.35, 6.3, 3.6, "Mean monthly rank IC with 95% intervals for the GNN, linear, MLP and momentum");
  const rows = [["Test (2010–25)", "t", "Bar"], ["GNN vs linear", n2(dm["Linear same features"]), yesno(p1)], ["GNN vs same net, no graph", n2(dm["MLP no graph"]), yesno(p2)],
                ["GNN vs momentum", n2(dm["Momentum 12-2"]), "—"]];
  table(s, rows, 6.85, 1.45, 2.8, [1.6, 0.55, 0.65], { size: 10.5, rowH: 0.34 });
  txt(s, "Bar = pre-registered criterion (t > 2), decided before running.", { x: 6.85, y: 3.35, w: 2.8, h: 0.6, fontSize: 10, color: GRAY });
}

// 10. Performance summary ---------------------------------------------------------------------------
{
  const s = base("Risk-Adjusted Performance", `Long-only top decile vs benchmarks, out of sample ${F.period[0]} – ${F.period[1]}, net of costs`,
    "We report risk-adjusted numbers, not total returns: any long-only stock portfolio rose a lot in 2010-2025, so total return says little about the model. A Fama-French regression explains 90% of the long-only portfolio with market exposure (0.97) and a tilt to smaller stocks (0.46); its factor-adjusted alpha is about zero (−0.08% a month, t −0.61). It holds about 230 stocks across all sectors, only 2.6% semiconductors. The model's skill shows in the ranking accuracy and the market-neutral long-short portfolio.");
  stat(s, 0.4, 1.4, 2.95, g.sharpe.toFixed(2), "Sharpe Ratio", `equal-weight ${ew.sharpe.toFixed(2)} · SPY ${spy.sharpe.toFixed(2)}`);
  stat(s, 3.5, 1.4, 2.95, pct0(g.maxdd), "Max Drawdown", `equal-weight ${pct0(ew.maxdd)} · SPY ${pct0(spy.maxdd)}`);
  stat(s, 6.6, 1.4, 2.95, `t ${n2(F.lo_alpha.t)}`, "Long-Only Alpha", "≈ 0 after 6 factors: returns are market + size");
  const r = (n, k) => [n, pct0(lo[k].ann), pct0(lo[k].vol), lo[k].sharpe.toFixed(2), pct0(lo[k].maxdd), lo[k].calmar.toFixed(2)];
  table(s, [["Strategy", "Ann. Return", "Volatility", "Sharpe", "Max DD", "Calmar"], r("GNN top decile", "LO GNN v2"),
            r("Momentum top decile", "LO Momentum 12-2"), r("Linear top decile", "LO Linear same features"), r("Equal-weight universe", "Equal-weight universe"),
            r("SPY", "SPY"), r("60/40", "60/40")], 0.4, 2.85, 9.2, [2.3, 1.4, 1.4, 1.3, 1.4, 1.4], { size: 11, rowH: 0.28, boldRow: 1 });
}

// 11. Long-short ------------------------------------------------------------------------------------
{
  const s = base("Market-Neutral Long-Short", `GNN net alpha ${(lsg.alpha * 100).toFixed(2)}% / month (${tt(lsg.alpha_t)}) after Fama-French 5 factors + momentum`,
    `Top minus bottom decile, held three months, net of costs. The alpha controls for market, size, value, profitability, investment and momentum. Pre-registered bar: alpha t above 2, ${yesno(p3)}.`);
  img(s, "v2_longshort_wealth.png", 0.4, 1.35, 5.9, 3.6, "Growth of $1 in each model's long-short portfolio, 2010-2025");
  const rows = [["Model", "Net/mo", "Sharpe", "α t"]].concat(["GNN v2", "Linear same features", "MLP no graph", "Momentum 12-2"].map((k) =>
    [k.replace("GNN v2", "GNN").replace("Linear same features", "Linear").replace("MLP no graph", "MLP").replace("Momentum 12-2", "Momentum"), pct2(ls[k].mean), ls[k].sharpe.toFixed(2), n2(ls[k].alpha_t)]));
  table(s, rows, 6.45, 1.45, 3.2, [1.15, 0.75, 0.65, 0.65], { size: 10.5, rowH: 0.32, boldRow: 1 });
  txt(s, "α t = t-statistic of the 6-factor alpha (Newey-West).", { x: 6.45, y: 3.55, w: 3.2, h: 0.5, fontSize: 10, color: GRAY });
}

// 11b. Round 2 --------------------------------------------------------------------------------------
{
  const r2 = F.round2, vm = r2.vm;
  const s = base("Two Refinements, Pre-Registered", "Stricter bar for multiple tests (Holm): t > 2.24 for the best test, t > 1.96 for the second",
    `Two follow-ups, written down before running. First, volatility management: scale the long-short book to about 10% annual volatility using its own last six months, capped at 2x. This cuts exposure before the sharp junk-stock rallies that hurt the strategy, and lifts the six-factor alpha to t ${vm.alpha_t.toFixed(2)}. Second, direction: customers' returns predict their suppliers' next-month returns, t ${r2.cust_t.toFixed(2)}, while suppliers' returns say nothing about customers, t ${r2.supp_t.toFixed(2)}. That is exactly the direction Cohen and Frazzini found.`);
  card(s, 0.4, 1.45, 4.5, 3.05, "A  ·  Volatility Management",
    ["Scale the long-short book to ~10% annual volatility using its last 6 months (cap 2×)",
     `Sharpe ${ls["GNN v2"].sharpe.toFixed(2)} → ${vm.sharpe.toFixed(2)}`,
     `Max drawdown ${pct0(ls["GNN v2"].maxdd)} → ${pct0(vm.maxdd)}`,
     `6-factor alpha ${(vm.alpha * 100).toFixed(2)}% / month, t ${vm.alpha_t.toFixed(2)}: met (bar 1.96)`], { size: 12.5 });
  card(s, 5.1, 1.45, 4.5, 3.05, "B  ·  Direction of Information",
    [`Customers’ returns → their suppliers’ next month: t ${r2.cust_t.toFixed(2)}, met (bar 2.24)`,
     `Suppliers’ returns → customers’ next month: t ${r2.supp_t.toFixed(2)}, nothing`,
     "News flows up the supply chain, as Cohen & Frazzini (2008) found"], { size: 12.5 });
  s.addShape(pres.shapes.RECTANGLE, { x: 0.4, y: 4.6, w: 9.2, h: 0.4, fill: { color: M }, line: { color: INK, width: 1 } });
  txt(s, "First factor-adjusted alpha above the bar, and a clean answer on which way information travels", { x: 0.5, y: 4.6, w: 9.0, h: 0.4, fontSize: 13, bold: true, color: W, align: "center", valign: "middle" });
}

// 12. Regimes ---------------------------------------------------------------------------------------
{
  const reg = F.regimes, keys = ["2010-2014", "2015-2019", "COVID crash", "COVID recovery", "2021", "2022 rate hikes", "2023-2025"];
  const won = keys.filter((k) => reg[k]["LO GNN v2"] > reg[k]["Equal-weight universe"]).length;
  const s = base("Regime Breakdown", "Long-only GNN relative to the equal-weight universe, and the market-neutral version, by period",
    `By market period, net of costs. Long-only is shown relative to the equal-weighted universe so the market's own move is taken out; long-short as its average monthly return. The long-short portfolio is market-neutral: it lost when speculative stocks rallied (2020 recovery, 2023-2025) and gained in the 2022 sell-off. We don't claim a regime edge from seven periods.`);
  const pp = (x) => `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(1)} pp`;
  const nmon = { "2010-2014": 60, "2015-2019": 60, "COVID crash": 2, "COVID recovery": 9, "2021": 12, "2022 rate hikes": 12, "2023-2025": 36 };
  const mo = (x, k) => pct2(Math.pow(1 + x, 1 / nmon[k]) - 1);
  const rows = [["Regime", "Long-only vs equal-wt", "Long-short / month"]].concat(keys.map((k) =>
    [k, pp(reg[k]["LO GNN v2"] - reg[k]["Equal-weight universe"]), mo(reg[k]["LS GNN v2"], k)]));
  table(s, rows, 0.4, 1.4, 5.85, [2.05, 1.9, 1.9], { size: 11, rowH: 0.36 });
  s.addShape(pres.shapes.RECTANGLE, { x: 6.45, y: 1.4, w: 3.15, h: 3.5, fill: { color: M }, line: { color: INK, width: 1 } });
  txt(s, "Takeaway", { x: 6.45, y: 1.55, w: 3.15, h: 0.35, fontSize: 14, bold: true, color: W, align: "center" });
  txt(s, `${won} of ${keys.length}`, { x: 6.45, y: 2.0, w: 3.15, h: 0.85, fontSize: 44, bold: true, color: W, align: "center", valign: "middle" });
  txt(s, "periods where the long-only GNN beat the equal-weight universe", { x: 6.6, y: 2.9, w: 2.85, h: 0.6, fontSize: 11.5, color: ROSE, align: "center" });
  s.addShape(pres.shapes.RECTANGLE, { x: 7.0, y: 3.6, w: 2.05, h: 0.03, fill: { color: ROSE }, line: { color: ROSE, width: 0 } });
  txt(s, "Consistent but small. The long-short side loses in speculative rallies.", { x: 6.6, y: 3.75, w: 2.85, h: 0.9, fontSize: 11, color: ROSE, align: "center" });
}

// 13. Drawdown --------------------------------------------------------------------------------------
{
  const s = base("Drawdown & Risk-Adjusted Returns", "How deep the losses went, and return per unit of drawdown",
    "Drawdown is the fall from the previous peak. Calmar is annual return divided by the worst drawdown.");
  img(s, "v2_drawdown.png", 0.4, 1.35, 6.3, 3.0, "Drawdown over time for the GNN long-only portfolio, SPY and 60/40");
  txt(s, "Calmar Ratio", { x: 6.9, y: 1.35, w: 2.7, h: 0.3, fontSize: 14, bold: true, color: M });
  txt(s, "Annualized return ÷ max drawdown", { x: 6.9, y: 1.65, w: 2.7, h: 0.25, fontSize: 10, color: GRAY });
  const items = [["GNN", g.calmar], ["Momentum", mo.calmar], ["Equal-wt", ew.calmar], ["SPY", spy.calmar], ["60/40", sf.calmar]]
    .sort((a, b) => b[1] - a[1]);
  const mx = Math.max(...items.map((i) => i[1]));
  items.forEach(([lab, v], i) => {
    const y = 2.0 + i * 0.5;
    txt(s, lab, { x: 6.9, y, w: 0.95, h: 0.35, fontSize: 11.5, valign: "middle" });
    s.addShape(pres.shapes.RECTANGLE, { x: 7.85, y: y + 0.07, w: Math.max(0.05, 1.3 * v / mx), h: 0.22, fill: { color: lab === "GNN" ? M : LG }, line: { color: W, width: 0 } });
    txt(s, v.toFixed(2), { x: 9.2, y, w: 0.45, h: 0.35, fontSize: 11.5, bold: lab === "GNN", align: "right", valign: "middle" });
  });
  txt(s, `Max drawdown: GNN ${pct0(g.maxdd)} · SPY ${pct0(spy.maxdd)} · 60/40 ${pct0(sf.maxdd)}`, { x: 0.4, y: 4.5, w: 6.3, h: 0.35, fontSize: 12, bold: true, color: M });
}

// 14. Rigor -----------------------------------------------------------------------------------------
{
  const s = base("How We Kept It Honest", "Safeguards a quant panel will ask about",
    "Every test was written down before it ran, including the ones that failed. Graph links are used only while they were known. Every result is compared with randomly shuffled graphs. We spot-checked FactSet's link dates against NVIDIA's 10-K filings: 10 of 12 were dated on or after the filing.");
  numcard(s, 0.4, 1.4, 4.55, 1.1, "01", "Pre-registered", "Designs and success bars written before data was pulled or models ran.");
  numcard(s, 5.1, 1.4, 4.55, 1.1, "02", "Point in time", "Links, book equity and graphs use only what was known that month.");
  numcard(s, 0.4, 2.62, 4.55, 1.1, "03", "Placebo graphs", "Real graphs vs hundreds of randomly relabeled graphs of the same shape.");
  numcard(s, 5.1, 2.62, 4.55, 1.1, "04", "Walk-forward", "Trained on past years only; 16 out-of-sample test years.");
  numcard(s, 0.4, 3.84, 4.55, 1.1, "05", "Costs & turnover", "Measured turnover, 10 bp per trade, 3-month holding.");
  numcard(s, 5.1, 3.84, 4.55, 1.1, "06", "Data audit", "Revere link dates vs NVIDIA 10-Ks: 10 of 12 on or after the filing.");
}

// 15. Limitations -----------------------------------------------------------------------------------
{
  const s = base("Limitations & Honest Caveats", "What we own before you ask",
    "The earnings idea failed. The network effect is real but small, concentrated in smaller stocks and weaker since 2015. Equal-weighted small-cap portfolios cost more to trade than our 10 bp assumption in practice.");
  const cards = [["Earnings Idea Failed", "Partners reprice the same day; nothing tradeable remains at daily frequency."],
                 ["Effect Is Fading", "Supply-chain signal: t 3.21 in 2005–14, t 0.86 in 2015–25."],
                 ["Small-Cap Exposure", "Effect lives in smaller stocks, where real costs exceed 10 bp."],
                 ["Many Tests Run", "~25 tests overall; pre-registration, placebos and a multiple-testing correction guard against luck."],
                 ["Graph Adds Little", "The GNN beats the linear model, but not the same network without the graph (t 0.56)."],
                 ["What This Means", "A strong ranking model; tradeable alpha is borderline (t 2.00 volatility-managed), so paper trade first."]];
  cards.forEach(([h, b], i) => {
    const x = 0.4 + (i % 3) * 3.1, y = 1.4 + Math.floor(i / 3) * 1.8;
    s.addShape(pres.shapes.RECTANGLE, { x, y, w: 2.95, h: 0.4, fill: { color: i === 5 ? INK : M }, line: { color: INK, width: 1 } });
    txt(s, h, { x: x + 0.08, y, w: 2.79, h: 0.4, fontSize: 13, bold: true, color: W, align: "center", valign: "middle" });
    s.addShape(pres.shapes.RECTANGLE, { x, y: y + 0.45, w: 2.95, h: 1.15, fill: { color: W }, line: { color: M, width: 1 } });
    txt(s, b, { x: x + 0.12, y: y + 0.55, w: 2.71, h: 0.98, fontSize: 11.5 });
  });
}

// 16. What's next -----------------------------------------------------------------------------------
{
  const s = base("What’s Next", "Three directions to push the system further",
    "News co-mentions and shared analyst coverage are graph types documented to predict returns. The customer-to-supplier direction is our strongest specific finding, so it is the next signal to trade. And the live pipeline lets us judge the strategy on months the model has never seen.");
  const rows = [["01", "BETTER GRAPHS", "Shared analyst coverage & news co-mentions", "Ali & Hirshleifer (2020) find connected-firm momentum through shared analysts; news co-mentions are a fast-updating graph. Both plug straight into GNN as new link types."],
                ["02", "DIRECTIONAL SIGNAL", "Trade customer → supplier news directly", "Customers’ returns predict their suppliers’ next month (t 2.77). A portfolio on this signal, or a separate GNN input, is the next pre-registered test."],
                ["03", "LIVE TEST", "Twelve months of paper trading", "A live pipeline now scores the latest month and logs the target book before its returns exist: the only truly out-of-sample test left."]];
  rows.forEach(([n, tag, head, body], i) => {
    const y = 1.4 + i * 1.18;
    s.addShape(pres.shapes.RECTANGLE, { x: 0.4, y, w: 9.2, h: 1.05, fill: { color: W }, line: { color: M, width: 1 } });
    s.addShape(pres.shapes.RECTANGLE, { x: 0.4, y, w: 1.1, h: 1.05, fill: { color: M }, line: { color: M, width: 0 } });
    txt(s, n, { x: 0.4, y, w: 1.1, h: 1.05, fontSize: 32, bold: true, color: W, align: "center", valign: "middle" });
    txt(s, tag, { x: 1.7, y: y + 0.1, w: 7.7, h: 0.22, fontSize: 10, bold: true, color: M });
    txt(s, head, { x: 1.7, y: y + 0.3, w: 7.7, h: 0.3, fontSize: 15, bold: true });
    txt(s, body, { x: 1.7, y: y + 0.6, w: 7.7, h: 0.42, fontSize: 11 });
  });
}

// 17. Thank you -------------------------------------------------------------------------------------
{
  const s = pres.addSlide(); page += 1; s.background = { color: M };
  txt(s, "Thank You", { x: 0, y: 1.3, w: 10, h: 1.2, fontSize: 60, bold: true, color: W, align: "center", valign: "middle" });
  txt(s, "Questions?", { x: 0, y: 2.5, w: 10, h: 0.5, fontSize: 22, color: ROSE, align: "center", valign: "middle" });
  [[`t ${ic["GNN v2"].t.toFixed(2)}`, "GNN rank IC"], [`t ${F.round2.cust_t.toFixed(2)}`, "Customers → suppliers"], [`t ${F.round2.vm.alpha_t.toFixed(2)}`, "Vol-managed alpha"]].forEach(([a, b], i) => {
    const x = 1.5 + i * 2.4;
    s.addShape(pres.shapes.RECTANGLE, { x, y: 3.6, w: 2.1, h: 0.95, fill: { color: M }, line: { color: W, width: 1.5 } });
    txt(s, a, { x: x + 0.05, y: 3.65, w: 2.0, h: 0.5, fontSize: 22, bold: true, color: W, align: "center", valign: "middle" });
    txt(s, b, { x: x + 0.05, y: 4.15, w: 2.0, h: 0.32, fontSize: 10, color: ROSE, align: "center", valign: "middle" });
  });
  txt(s, "MAIF ARQ  |  Fall 2026  ·  github.com/sidjainnn/GNN", { x: 5.0, y: 5.2, w: 4.9, h: 0.3, fontSize: 10, color: ROSE, align: "right", valign: "middle" });
}

// 18. Appendix --------------------------------------------------------------------------------------
{
  const s = base("Appendix", "Reference material for Q&A");
  const items = [["A.1", "Phase 1 earnings tests, full table"], ["A.2", "GNN hyperparameters & training"], ["A.3", "Network momentum regressions"],
                 ["A.4", "Data audit: Revere vs NVIDIA 10-Ks"], ["A.5", "Universe & feature definitions"], ["A.6", "Code & pre-registrations on GitHub"]];
  items.forEach(([a, b], i) => {
    const x = 0.4 + (i % 2) * 4.65, y = 1.4 + Math.floor(i / 2) * 1.15;
    s.addShape(pres.shapes.RECTANGLE, { x, y, w: 4.5, h: 0.95, fill: { color: W }, line: { color: M, width: 1 } });
    txt(s, a, { x: x + 0.1, y, w: 0.9, h: 0.95, fontSize: 22, bold: true, color: M, align: "center", valign: "middle" });
    txt(s, b, { x: x + 1.1, y, w: 3.3, h: 0.95, fontSize: 13, valign: "middle" });
  });
}

// A.1 -----------------------------------------------------------------------------------------------
{
  const s = base("A.1  Phase 1 Earnings Tests", "Partner return days 2–21 vs the reporter’s 2-day move; event-level, 2018 onward");
  table(s, [["Test", "Slope (t)", "Beats random graphs"], ["15 chip firms, all links", "0.078 (1.94)", "96.6%"], ["39 firms, all links", "0.004 (0.22)", "53.2%"],
            ["39 firms, same-group comparison", "−0.014 (−0.81)", "21.8%"], ["Chip-to-chip, same-group", "0.078 (1.94)", "96.8%"],
            ["Chip news → customers, same-group", "0.088 (1.43)", "87.6%"], ["Small suppliers ↔ chips", "t −0.94 to −1.16", "12–15%"],
            ["Options-scaled surprise", "t 0.26", "59.4%"], ["Healthcare, 44 firms (pre-registered)", "0.020 (0.60)", "75.0%"]],
        0.4, 1.4, 9.2, [4.6, 2.3, 2.3], { size: 11.5, rowH: 0.36 });
}

// A.2 -----------------------------------------------------------------------------------------------
{
  const s = base("A.2  GNN Details", "Fixed before running; no hyperparameter search");
  table(s, [["Setting", "Value"], ["Features", "r1, 3/6/12-month momentum, 12-mo volatility, log size, turnover, log B/M (+ missing flag)"],
            ["Hidden size / layers", "32 / 2 relational attention layers, residual"], ["Link types", "customer, supplier, competitor, price-similar (attention); industry (mean)"],
            ["Edge weight", "1 + revenue share / 10 where FactSet reports it"], ["Loss", "− monthly correlation with rank-transformed next-month returns"],
            ["Optimizer", "Adam, lr 1e-3, epochs chosen on last training year (≤ 60, stop after 10 without gain)"],
            ["Ensemble", "5 seeds averaged"], ["Software", "PyTorch 2.15 (CPU)"]], 0.4, 1.4, 9.2, [2.4, 6.8], { size: 11, rowH: 0.36 });
}

pres.writeFile({ fileName: path.join(ROOT, "reports", "MAIF_ARQ_GNN.pptx") }).then((f) => console.log("wrote", f));
