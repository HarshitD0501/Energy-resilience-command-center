/*
 * Energy Resilience Command Center — dashboard client.
 *
 * Data strategy: prefer the backend API (served same-origin by FastAPI); if the
 * backend is unreachable (e.g. opening index.html directly via file://), fall back
 * to an identical in-browser mock so the dashboard always renders. Every render
 * function consumes the API response shape; local fallbacks return the same shape.
 */

const API_BASE = ""; // same-origin when served by uvicorn
const backend = { available: false, token: null, user: null, role: null };

// ------------------------------------------------------------------ local fallback
const local = {
  riskScore: 86,
  affectedImportShare: 43,
  reserveInventory: 9.8,
  baseDailyDemand: 5.1,
  evidence: [
    { source: "Maritime security bulletin", note: "Alert near Persian Gulf approaches", reliability: 0.88, freshness_minutes: 6, owner: "Maritime Risk Agent" },
    { source: "Commodity price feed", note: "Brent volatility breached threshold", reliability: 0.92, freshness_minutes: 9, owner: "Commodity Agent" },
    { source: "AIS congestion monitor", note: "Queue length increased near Hormuz corridor", reliability: 0.84, freshness_minutes: 11, owner: "Maritime Risk Agent" },
    { source: "Internal import flow model", note: "43% exposure mapped to affected corridor", reliability: 0.9, freshness_minutes: 14, owner: "Risk Intelligence" }
  ],
  suppliers: [
    { route: "West Africa via Cape of Good Hope", compatibility: 87, delay_days: 5, premium_pct: 8.2, risk: 31, recommendation: "Approve spot tender shortlist" },
    { route: "Russia Far East via Pacific corridor", compatibility: 78, delay_days: 7, premium_pct: 6.6, risk: 44, recommendation: "Use for coastal refinery blend" },
    { route: "US Gulf via Atlantic route", compatibility: 72, delay_days: 9, premium_pct: 11.4, risk: 29, recommendation: "Reserve as secondary option" },
    { route: "Latin America via Atlantic route", compatibility: 69, delay_days: 10, premium_pct: 10.1, risk: 35, recommendation: "Run refinery assay review" }
  ],
  actions: [
    "Run disruption scenario every 6 hours while Hormuz risk remains high.",
    "Open alternate supplier tender for compatible West African crude grades.",
    "Release controlled SPR drawdown for first response window.",
    "Prioritize coastal refineries with limited alternate-route flexibility.",
    "Require human approval before procurement or policy execution."
  ]
};

const state = { audit: [] };

const elements = {
  map: document.getElementById("route-map"),
  riskScore: document.getElementById("risk-score"),
  affectedImports: document.getElementById("affected-imports"),
  supplyGap: document.getElementById("supply-gap"),
  freshness: document.getElementById("freshness"),
  severity: document.getElementById("severity"),
  duration: document.getElementById("duration"),
  scenarioResults: document.getElementById("scenario-results"),
  evidenceList: document.getElementById("evidence-list"),
  procurementTable: document.getElementById("procurement-table"),
  releaseRate: document.getElementById("release-rate"),
  reserveCoverage: document.getElementById("reserve-coverage"),
  reserveChart: document.getElementById("reserve-chart"),
  actionList: document.getElementById("action-list"),
  briefOutput: document.getElementById("brief-output"),
  auditLog: document.getElementById("audit-log"),
  rerunButton: document.getElementById("rerun-button"),
  briefButton: document.getElementById("brief-button"),
  copyBrief: document.getElementById("copy-brief"),
  // Added elements (present when index.html includes them).
  conn: document.getElementById("conn"),
  agentActivity: document.getElementById("agent-activity"),
  loginForm: document.getElementById("login-form"),
  loginUser: document.getElementById("login-user"),
  loginPass: document.getElementById("login-pass"),
  loginBtn: document.getElementById("login-btn"),
  loginStatus: document.getElementById("login-status")
};

// ------------------------------------------------------------------ API helpers
function authHeaders() {
  return backend.token ? { Authorization: `Bearer ${backend.token}` } : {};
}

async function apiGet(path) {
  const res = await fetch(API_BASE + path, { headers: { ...authHeaders() } });
  if (!res.ok) throw new Error(`GET ${path} -> ${res.status}`);
  return res.json();
}

async function apiPost(path, body) {
  const res = await fetch(API_BASE + path, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(body || {})
  });
  if (!res.ok) throw new Error(`POST ${path} -> ${res.status}`);
  return res.json();
}

async function probeBackend() {
  try {
    const h = await apiGet("/api/health");
    backend.available = h.status === "ok";
  } catch {
    backend.available = false;
  }
  setConnStatus();
  return backend.available;
}

function setConnStatus() {
  if (!elements.conn) return;
  const label = backend.available ? "Live API" : "Offline (local mock)";
  elements.conn.textContent = label;
  elements.conn.dataset.state = backend.available ? "online" : "offline";
}

// ------------------------------------------------------------------ local compute (fallback)
function localScenario(severity, duration) {
  const disruptedDemand = local.baseDailyDemand * (local.affectedImportShare / 100) * (severity / 100);
  const supply_gap_mb = disruptedDemand * duration * 0.82;
  const release_rate_mbd = Math.min(1.1 + (severity - 62) / 100, 1.45);
  const coverage_days = Math.max(Math.floor(local.reserveInventory / release_rate_mbd), 1);
  const price_impact_pct = Math.round(7 + severity * 0.24 + duration * 0.18);
  const confidence_pct = Math.round(82 - severity * 0.09 + local.evidence.length * 1.4);
  return { severity, duration, supply_gap_mb, release_rate_mbd, coverage_days, price_impact_pct, confidence_pct };
}

function localReserve(release_rate, duration) {
  const schedule = [];
  for (let i = 0; i < Math.min(duration, 14); i += 1) {
    const remaining = Math.max(local.reserveInventory - release_rate * (i + 1), 0);
    const percent = Math.max((remaining / local.reserveInventory) * 100, 0);
    schedule.push({ day: i + 1, remaining_mb: remaining, percent });
  }
  const coverage_days = Math.max(Math.floor(local.reserveInventory / release_rate), 1);
  return { release_rate_mbd: release_rate, coverage_days, schedule };
}

function localTwin() {
  const meta = {
    persian_gulf: [618, 244, "Persian Gulf", "supplier", false],
    hormuz: [698, 270, "Strait of Hormuz", "chokepoint", true],
    mumbai: [866, 326, "Mumbai port", "port", false],
    jamnagar: [842, 282, "Jamnagar refinery", "refinery", false],
    mangalore: [878, 380, "Mangalore refinery", "refinery", false],
    west_africa: [430, 368, "West Africa alternate", "supplier", false],
    cape: [564, 470, "Cape route", "waypoint", false]
  };
  const nodes = Object.entries(meta).map(([id, [x, y, label, kind, is_risk]]) => ({ id, x, y, label, kind, is_risk }));
  const routes = [
    { id: "r1", node_ids: ["persian_gulf", "hormuz", "jamnagar"], color: "#c2410c", width: 7 },
    { id: "r2", node_ids: ["persian_gulf", "hormuz", "mumbai"], color: "#c2410c", width: 5 },
    { id: "r3", node_ids: ["west_africa", "cape", "mangalore"], color: "#0f766e", width: 5 },
    { id: "r4", node_ids: ["west_africa", "cape", "mumbai"], color: "#0f766e", width: 4 }
  ];
  return { nodes, routes };
}

// ------------------------------------------------------------------ data source (API or fallback)
async function getScenario(severity, duration) {
  if (backend.available) {
    try { return await apiPost("/api/scenario", { severity, duration }); } catch { backend.available = false; setConnStatus(); }
  }
  return localScenario(severity, duration);
}

async function getReserve(severity, duration, scenario) {
  if (backend.available) {
    try { return await apiPost("/api/reserve", { severity, duration }); } catch { backend.available = false; setConnStatus(); }
  }
  return localReserve(scenario.release_rate_mbd, duration);
}

async function getTwin() {
  if (backend.available) {
    try { return await apiGet("/api/twin"); } catch { backend.available = false; setConnStatus(); }
  }
  return localTwin();
}

async function getRisk() {
  if (backend.available) {
    try { return await apiGet("/api/risk"); } catch { backend.available = false; setConnStatus(); }
  }
  return {
    risk_score: local.riskScore, affected_import_share: local.affectedImportShare,
    affected_corridor: "Strait of Hormuz", confidence: 0.81, evidence: local.evidence
  };
}

async function getProcurement() {
  if (backend.available) {
    try { return await apiGet("/api/procurement"); } catch { backend.available = false; setConnStatus(); }
  }
  // Local ranking mirrors backend: compatibility - delay*2 - premium - risk*0.45
  return [...local.suppliers]
    .map((s) => ({ ...s, score: s.compatibility - s.delay_days * 2 - s.premium_pct - s.risk * 0.45 }))
    .sort((a, b) => b.score - a.score)
    .map((s, i) => ({ ...s, rank: i + 1 }));
}

// ------------------------------------------------------------------ rendering
function formatMillionBarrels(value) {
  return `${value.toFixed(1)} mb`;
}

async function renderScenario() {
  const severity = Number(elements.severity.value);
  const duration = Number(elements.duration.value);
  const result = await getScenario(severity, duration);
  const reserve = await getReserve(severity, duration, result);

  elements.riskScore.textContent = Math.round(local.riskScore);
  elements.affectedImports.textContent = `${local.affectedImportShare}%`;
  elements.supplyGap.textContent = formatMillionBarrels(result.supply_gap_mb);
  elements.releaseRate.textContent = `${result.release_rate_mbd.toFixed(1)} mb/day`;
  elements.reserveCoverage.textContent = `${reserve.coverage_days} days`;

  const items = [
    ["Import volume affected", `${local.affectedImportShare}% of monitored crude flow`],
    ["Modeled supply gap", formatMillionBarrels(result.supply_gap_mb)],
    ["Estimated price impact", `+${result.price_impact_pct}% stress premium`],
    ["Confidence score", `${result.confidence_pct}% with high evidence coverage`]
  ];
  elements.scenarioResults.innerHTML = items
    .map(([label, value]) => `<div class="impact-item"><span>${label}</span><strong>${value}</strong></div>`)
    .join("");

  renderReserveChart(reserve);
  await renderBrief(result, reserve);
}

function renderReserveChart(reserve) {
  elements.reserveChart.innerHTML = reserve.schedule
    .slice(0, 14)
    .map((day) => `
      <div class="bar-row">
        <span>Day ${day.day}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${day.percent}%"></div></div>
        <span>${day.remaining_mb.toFixed(1)} mb</span>
      </div>
    `)
    .join("");
}

async function renderEvidence() {
  const risk = await getRisk();
  const evidence = risk.evidence || local.evidence;
  elements.evidenceList.innerHTML = evidence
    .map((item) => `<li><strong>${item.source}</strong>: ${item.note}. Freshness ${item.freshness_minutes} min; reliability ${Math.round(item.reliability * 100)}%.</li>`)
    .join("");
}

async function renderProcurement() {
  const ranked = await getProcurement();
  elements.procurementTable.innerHTML = ranked
    .map((supplier, index) => `
      <tr>
        <td class="score">#${supplier.rank || index + 1}</td>
        <td>${supplier.route}</td>
        <td>${supplier.compatibility}%</td>
        <td>${supplier.delay_days} days</td>
        <td>+${supplier.premium_pct}%</td>
        <td>${supplier.risk}/100</td>
        <td>${supplier.recommendation}</td>
      </tr>
    `)
    .join("");
}

function renderActions(actions) {
  elements.actionList.innerHTML = (actions || local.actions).map((a) => `<li>${a}</li>`).join("");
}

async function renderBrief(scenario, reserve) {
  if (backend.available) {
    try {
      const severity = Number(elements.severity.value);
      const duration = Number(elements.duration.value);
      const brief = await apiPost("/api/brief", { severity, duration });
      elements.briefOutput.textContent = brief.text;
      return;
    } catch { backend.available = false; setConnStatus(); }
  }
  // Local template (ports renderBrief).
  const s = scenario || await getScenario(Number(elements.severity.value), Number(elements.duration.value));
  const r = reserve || localReserve(s.release_rate_mbd, s.duration);
  elements.briefOutput.textContent = `Crisis Response Brief

Event: Strait of Hormuz partial disruption
Risk Level: High
Affected Import Share: ${local.affectedImportShare}%
Scenario Window: ${s.duration} days
Expected Supply Gap: ${formatMillionBarrels(s.supply_gap_mb)}
Estimated Price Impact: +${s.price_impact_pct}%

Recommended Actions:
1. Divert procurement to compatible West African and secondary Atlantic-route crude alternatives.
2. Release ${r.release_rate_mbd.toFixed(1)} million barrels/day from SPR while alternate cargoes are scheduled.
3. Prioritize coastal refineries with lower alternate-route flexibility.
4. Re-run scenario every 6 hours while Hormuz risk remains elevated.
5. Keep procurement and policy execution behind human approval.

Confidence: ${s.confidence_pct}%
Evidence Coverage: High
Human Approval Required: Yes`;
}

function renderAgentActivity(runs) {
  if (!elements.agentActivity) return;
  elements.agentActivity.innerHTML = (runs || [])
    .map((r) => `<li><strong>${r.agent}</strong><span>${r.summary}</span></li>`)
    .join("");
}

// ------------------------------------------------------------------ audit
async function loadAudit() {
  if (backend.available) {
    try {
      const rows = await apiGet("/api/audit");
      state.audit = rows.map((r) => ({ stamp: new Date(r.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }), message: r.message }));
      renderAudit();
      return;
    } catch { backend.available = false; setConnStatus(); }
  }
  renderAudit();
}

async function addAudit(message) {
  if (backend.available && backend.token) {
    try {
      await apiPost("/api/audit", { action: "note", message });
      await loadAudit();
      return;
    } catch { /* fall through to local */ }
  }
  const stamp = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  state.audit.unshift({ stamp, message });
  renderAudit();
}

function renderAudit() {
  elements.auditLog.innerHTML = state.audit
    .map((entry) => `<div class="audit-item"><span>${entry.stamp}</span><strong>${entry.message}</strong></div>`)
    .join("");
}

// ------------------------------------------------------------------ orchestration (Run scenario)
async function runOrchestration() {
  const severity = Number(elements.severity.value);
  const duration = Number(elements.duration.value);
  if (backend.available) {
    try {
      const result = await apiPost("/api/agents/run", { severity, duration });
      renderActions(result.actions);
      renderAgentActivity(result.agent_runs);
      if (result.brief) elements.briefOutput.textContent = result.brief.text;
      await loadAudit();
      return;
    } catch { backend.available = false; setConnStatus(); }
  }
  renderActions(local.actions);
  await addAudit("14-day Hormuz scenario re-run with current severity setting.");
}

// ------------------------------------------------------------------ map
function drawMap(twin) {
  const canvas = elements.map;
  const context = canvas.getContext("2d");
  context.clearRect(0, 0, canvas.width, canvas.height);

  context.fillStyle = "#dce7df";
  drawLand(context, [[60, 160], [220, 118], [350, 150], [328, 276], [160, 310], [68, 248]]);
  drawLand(context, [[520, 96], [760, 72], [880, 188], [808, 320], [600, 334], [484, 242]]);
  drawLand(context, [[840, 258], [1110, 232], [1160, 420], [960, 496], [814, 390]]);
  drawLand(context, [[388, 338], [554, 296], [640, 402], [532, 508], [350, 474]]);

  const byId = {};
  twin.nodes.forEach((n) => { byId[n.id] = n; });

  twin.routes.forEach((route) => {
    const pts = route.node_ids.map((id) => byId[id]).filter(Boolean);
    drawRoute(context, pts, route.color, route.width);
  });

  twin.nodes.forEach((node) => {
    const isRisk = node.is_risk;
    context.beginPath();
    context.arc(node.x, node.y, isRisk ? 14 : 9, 0, Math.PI * 2);
    context.fillStyle = isRisk ? "#c2410c" : "#2563eb";
    context.fill();
    context.strokeStyle = "#ffffff";
    context.lineWidth = 3;
    context.stroke();
    context.fillStyle = "#18212f";
    context.font = "700 18px system-ui";
    context.fillText(node.label, node.x + 16, node.y + 6);
  });
}

function drawLand(context, points) {
  context.beginPath();
  points.forEach(([x, y], index) => {
    if (index === 0) context.moveTo(x, y);
    else context.lineTo(x, y);
  });
  context.closePath();
  context.fill();
}

function drawRoute(context, points, color, width) {
  if (points.length < 2) return;
  context.beginPath();
  points.forEach((point, index) => {
    if (index === 0) context.moveTo(point.x, point.y);
    else context.lineTo(point.x, point.y);
  });
  context.strokeStyle = color;
  context.lineWidth = width;
  context.lineCap = "round";
  context.setLineDash(color === "#c2410c" ? [12, 10] : []);
  context.stroke();
  context.setLineDash([]);
}

// ------------------------------------------------------------------ auth (login)
async function doLogin(event) {
  if (event) event.preventDefault();
  if (!backend.available) { setLoginStatus("Backend offline"); return; }
  const username = elements.loginUser.value.trim();
  const password = elements.loginPass.value;
  try {
    const form = new URLSearchParams({ username, password });
    const res = await fetch(API_BASE + "/api/auth/login", { method: "POST", body: form });
    if (!res.ok) throw new Error("bad credentials");
    const data = await res.json();
    backend.token = data.access_token;
    backend.user = data.username;
    backend.role = data.role;
    setLoginStatus(`${data.username} (${data.role})`);
    await addAudit(`Analyst ${data.username} signed in.`);
  } catch {
    setLoginStatus("Login failed");
  }
}

function setLoginStatus(text) {
  if (elements.loginStatus) elements.loginStatus.textContent = text;
}

// ------------------------------------------------------------------ events + init
function bindEvents() {
  elements.severity.addEventListener("input", renderScenario);
  elements.duration.addEventListener("change", renderScenario);
  elements.rerunButton.addEventListener("click", async () => {
    await renderScenario();
    await runOrchestration();
  });
  elements.briefButton.addEventListener("click", async () => {
    await renderBrief();
    await addAudit("Executive crisis response brief generated with current evidence set.");
  });
  elements.copyBrief.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(elements.briefOutput.textContent);
      await addAudit("Executive brief copied to clipboard.");
    } catch {
      await addAudit("Clipboard copy blocked by browser permissions.");
    }
  });
  if (elements.loginForm) elements.loginForm.addEventListener("submit", doLogin);
  if (elements.loginBtn) elements.loginBtn.addEventListener("click", doLogin);
}

async function init() {
  await probeBackend();
  const twin = await getTwin();
  drawMap(twin);
  await renderScenario();
  await renderEvidence();
  await renderProcurement();
  renderActions(local.actions);
  await loadAudit();
  if (!backend.available) {
    await addAudit("Risk signal detected and Hormuz workflow initialized (offline mode).");
    await addAudit("Evidence layer attached four cited source signals.");
  }
  bindEvents();
}

init();
