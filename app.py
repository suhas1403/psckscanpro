from flask import Flask, request, jsonify, render_template_string, send_file
import sqlite3, csv, io, os, json
from datetime import datetime

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), 'packscan.db')

# ─── DATABASE SETUP ────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as db:
        db.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                obd TEXT UNIQUE NOT NULL,
                created_at TEXT NOT NULL,
                submitted_at TEXT NOT NULL,
                item_count INTEGER DEFAULT 0
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_obd TEXT NOT NULL,
                part_no TEXT, ring_type TEXT, dia TEXT, unit TEXT,
                field5 TEXT, make TEXT, location TEXT, model TEXT,
                type TEXT, fm_drg_no TEXT, order_no TEXT, qty TEXT,
                pkd_date TEXT, pkd_time TEXT, batch_no TEXT, id2 TEXT,
                raw_qr TEXT, scanned_at TEXT,
                FOREIGN KEY (session_obd) REFERENCES sessions(obd)
            )
        ''')
        db.commit()

# ─── HTML FRONTEND ──────────────────────────────────────────────
HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
<meta name="theme-color" content="#0d0d0f">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<title>PackScan Pro</title>
<link href="https://fonts.googleapis.com/css2?family=Bebas+Neue&family=JetBrains+Mono:wght@300;400;500;700&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/html5-qrcode/2.3.8/html5-qrcode.min.js"></script>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  :root {
    --bg: #0d0d0f; --surface: #141418; --surface2: #1c1c22;
    --border: #2a2a35; --amber: #f5a623; --amber-dim: #c47e10;
    --amber-glow: rgba(245,166,35,0.15); --green: #27e07f;
    --green-dim: rgba(39,224,127,0.12); --red: #ff4455;
    --red-dim: rgba(255,68,85,0.12); --text: #e8e8f0;
    --text-dim: #6b6b80; --text-muted: #3a3a4a;
    --font-head: 'Bebas Neue', sans-serif;
    --font-mono: 'JetBrains Mono', monospace;
  }
  html, body { height: 100%; background: var(--bg); color: var(--text); font-family: var(--font-mono); -webkit-tap-highlight-color: transparent; }
  body { background-image: repeating-linear-gradient(0deg, transparent, transparent 3px, rgba(255,255,255,0.012) 3px, rgba(255,255,255,0.012) 4px); min-height: 100vh; }
  .app { max-width: 480px; margin: 0 auto; min-height: 100vh; display: flex; flex-direction: column; }
  header { display: flex; align-items: center; justify-content: space-between; padding: 14px 20px; border-bottom: 1px solid var(--border); background: var(--surface); position: sticky; top: 0; z-index: 100; }
  .logo { font-family: var(--font-head); font-size: 26px; letter-spacing: 2px; color: var(--amber); text-shadow: 0 0 20px rgba(245,166,35,0.4); }
  .logo span { color: var(--text-dim); font-size: 12px; letter-spacing: 3px; display: block; font-family: var(--font-mono); font-weight: 300; margin-top: -4px; }
  .header-badge { background: var(--amber-glow); border: 1px solid var(--amber); color: var(--amber); font-size: 10px; letter-spacing: 1px; padding: 3px 8px; border-radius: 2px; }
  main { flex: 1; padding: 20px; display: flex; flex-direction: column; gap: 16px; }
  .view { display: none; flex-direction: column; gap: 16px; animation: fadeIn 0.2s ease; }
  .view.active { display: flex; }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; } }
  .card { background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 20px; }
  .card-title { font-family: var(--font-head); font-size: 20px; letter-spacing: 2px; color: var(--amber); margin-bottom: 14px; display: flex; align-items: center; gap: 10px; }
  .card-title::before { content: ''; display: block; width: 3px; height: 20px; background: var(--amber); }
  .btn { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 14px 24px; border: none; border-radius: 3px; font-family: var(--font-mono); font-size: 13px; font-weight: 700; letter-spacing: 1.5px; text-transform: uppercase; cursor: pointer; transition: all 0.15s; outline: none; width: 100%; }
  .btn-primary { background: var(--amber); color: #000; }
  .btn-primary:hover { background: #ffba40; }
  .btn-primary:active { transform: scale(0.98); }
  .btn-outline { background: transparent; color: var(--amber); border: 1px solid var(--amber); }
  .btn-outline:hover { background: var(--amber-glow); }
  .btn-danger { background: transparent; color: var(--red); border: 1px solid var(--red); }
  .btn-success { background: var(--green); color: #000; }
  .btn-success:active { transform: scale(0.98); }
  .btn-ghost { background: transparent; color: var(--text-dim); border: 1px solid var(--border); }
  .btn-ghost:hover { border-color: var(--text-dim); color: var(--text); }
  .btn-sm { padding: 8px 14px; font-size: 11px; width: auto; }
  .btn:disabled { opacity: 0.4; cursor: not-allowed; }
  .input-group { display: flex; flex-direction: column; gap: 6px; }
  .input-label { font-size: 10px; letter-spacing: 2px; color: var(--text-dim); text-transform: uppercase; }
  .input-field { background: var(--surface2); border: 1px solid var(--border); border-radius: 3px; padding: 12px 16px; color: var(--text); font-family: var(--font-mono); font-size: 16px; letter-spacing: 2px; outline: none; width: 100%; transition: border-color 0.15s; text-transform: uppercase; }
  .input-field:focus { border-color: var(--amber); }
  .input-field::placeholder { color: var(--text-muted); letter-spacing: 1px; text-transform: none; }
  .hero { text-align: center; padding: 30px 20px; border: 1px solid var(--border); border-radius: 4px; background: var(--surface); position: relative; overflow: hidden; }
  .hero::before { content: ''; position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 0%, rgba(245,166,35,0.08) 0%, transparent 70%); pointer-events: none; }
  .hero-icon { font-size: 48px; margin-bottom: 12px; filter: drop-shadow(0 0 12px rgba(245,166,35,0.5)); }
  .hero h1 { font-family: var(--font-head); font-size: 42px; letter-spacing: 4px; color: var(--amber); line-height: 1; text-shadow: 0 0 30px rgba(245,166,35,0.3); }
  .hero p { font-size: 11px; letter-spacing: 2px; color: var(--text-dim); margin-top: 8px; }
  .stats-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .stat-box { background: var(--surface2); border: 1px solid var(--border); border-radius: 3px; padding: 14px; }
  .stat-box .val { font-family: var(--font-head); font-size: 32px; color: var(--amber); }
  .stat-box .lbl { font-size: 10px; color: var(--text-dim); letter-spacing: 1px; margin-top: 2px; }
  .qr-container { display: flex; flex-direction: column; align-items: center; gap: 14px; padding: 20px; background: var(--surface2); border: 1px solid var(--border); border-radius: 4px; }
  #qr-display { background: #fff; padding: 12px; border-radius: 3px; }
  .qr-label { font-size: 11px; letter-spacing: 2px; color: var(--text-dim); text-align: center; }
  .obd-display { font-family: var(--font-head); font-size: 28px; letter-spacing: 6px; color: var(--amber); text-align: center; }
  #scanner-region { border-radius: 4px; overflow: hidden; border: 2px solid var(--amber); position: relative; }
  #scanner-region::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px; background: var(--amber); box-shadow: 0 0 8px var(--amber); animation: scanline 2s linear infinite; z-index: 10; pointer-events: none; }
  @keyframes scanline { 0% { top: 0; } 100% { top: 100%; } }
  .scan-status { display: flex; align-items: center; gap: 8px; padding: 10px 14px; background: var(--surface2); border: 1px solid var(--border); border-radius: 3px; font-size: 12px; letter-spacing: 1px; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--amber); animation: pulse 1s infinite; }
  .dot.green { background: var(--green); }
  .dot.red { background: var(--red); animation: none; }
  @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.3; } }
  .item-card { background: var(--surface2); border: 1px solid var(--border); border-left: 3px solid var(--green); border-radius: 3px; padding: 12px 14px; font-size: 11px; animation: slideIn 0.2s ease; position: relative; }
  @keyframes slideIn { from { opacity: 0; transform: translateX(-10px); } to { opacity: 1; transform: translateX(0); } }
  .item-card .item-part { font-family: var(--font-head); font-size: 18px; color: var(--amber); letter-spacing: 2px; margin-bottom: 6px; }
  .item-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4px 12px; }
  .item-field { display: flex; flex-direction: column; gap: 1px; }
  .item-field .k { color: var(--text-muted); font-size: 9px; letter-spacing: 1px; text-transform: uppercase; }
  .item-field .v { color: var(--text); font-size: 11px; }
  .item-remove { position: absolute; top: 8px; right: 8px; background: none; border: none; color: var(--text-muted); cursor: pointer; font-size: 14px; padding: 4px; border-radius: 2px; transition: color 0.15s; }
  .item-remove:hover { color: var(--red); }
  .items-list { display: flex; flex-direction: column; gap: 8px; max-height: 340px; overflow-y: auto; }
  .items-list::-webkit-scrollbar { width: 4px; }
  .items-list::-webkit-scrollbar-thumb { background: var(--border); border-radius: 2px; }
  .empty-state { text-align: center; padding: 30px; color: var(--text-muted); font-size: 12px; letter-spacing: 1px; }
  .empty-state .e-icon { font-size: 32px; margin-bottom: 8px; opacity: 0.4; }
  .dupe-warning { background: rgba(255,68,85,0.1); border: 1px solid var(--red); border-radius: 3px; padding: 10px 14px; font-size: 11px; color: var(--red); letter-spacing: 1px; display: none; }
  .dupe-warning.show { display: block; }
  .nav-tabs { display: flex; border-bottom: 1px solid var(--border); }
  .nav-tab { flex: 1; padding: 10px 8px; background: none; border: none; border-bottom: 2px solid transparent; color: var(--text-dim); font-family: var(--font-mono); font-size: 10px; letter-spacing: 2px; cursor: pointer; transition: all 0.15s; text-transform: uppercase; }
  .nav-tab.active { color: var(--amber); border-bottom-color: var(--amber); }
  .badge { font-size: 9px; letter-spacing: 1px; padding: 2px 7px; border-radius: 2px; font-weight: 700; display: inline-block; }
  .badge-amber { background: var(--amber-glow); color: var(--amber); border: 1px solid var(--amber-dim); }
  .badge-green { background: var(--green-dim); color: var(--green); border: 1px solid rgba(39,224,127,0.3); }
  .progress-bar { height: 2px; background: var(--border); border-radius: 1px; overflow: hidden; }
  .progress-fill { height: 100%; background: var(--amber); border-radius: 1px; transition: width 0.3s; }
  .success-hero { text-align: center; padding: 40px 20px; background: var(--surface); border: 1px solid var(--green); border-radius: 4px; box-shadow: 0 0 30px rgba(39,224,127,0.08); }
  .success-icon { font-size: 56px; margin-bottom: 12px; }
  .success-hero h2 { font-family: var(--font-head); font-size: 36px; color: var(--green); letter-spacing: 3px; }
  .success-hero p { font-size: 12px; color: var(--text-dim); margin-top: 8px; letter-spacing: 1px; }
  .summary-row { display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid var(--border); font-size: 12px; }
  .summary-row:last-child { border-bottom: none; }
  .summary-row .k { color: var(--text-dim); letter-spacing: 1px; }
  .summary-row .v { color: var(--amber); font-weight: 700; }
  .session-card { background: var(--surface); border: 1px solid var(--border); border-radius: 3px; overflow: hidden; }
  .session-header { display: flex; align-items: center; padding: 12px 16px; cursor: pointer; transition: background 0.15s; gap: 12px; }
  .session-header:hover { background: var(--surface2); }
  .session-obd { font-family: var(--font-head); font-size: 20px; color: var(--amber); letter-spacing: 2px; flex: 1; }
  .session-meta { font-size: 10px; color: var(--text-dim); letter-spacing: 1px; }
  .session-count { background: var(--amber-glow); border: 1px solid var(--amber); color: var(--amber); font-size: 11px; padding: 2px 8px; border-radius: 2px; letter-spacing: 1px; }
  .session-body { border-top: 1px solid var(--border); padding: 14px 16px; display: none; flex-direction: column; gap: 8px; }
  .session-body.open { display: flex; }
  .admin-item-row { display: grid; grid-template-columns: auto 1fr auto; gap: 8px; align-items: center; font-size: 11px; padding: 8px 0; border-bottom: 1px solid var(--text-muted); }
  .admin-item-row:last-child { border-bottom: none; }
  .admin-part { color: var(--amber); font-weight: 700; font-size: 12px; }
  .admin-detail { color: var(--text-dim); }
  .admin-qty { color: var(--green); font-weight: 700; }
  .sessions-list { display: flex; flex-direction: column; gap: 8px; }
  .search-field { background: var(--surface2); border: 1px solid var(--border); border-radius: 3px; padding: 10px 14px; color: var(--text); font-family: var(--font-mono); font-size: 12px; outline: none; flex: 1; min-width: 140px; transition: border-color 0.15s; }
  .search-field:focus { border-color: var(--amber); }
  .search-field::placeholder { color: var(--text-muted); }
  #toast { position: fixed; bottom: 24px; left: 50%; transform: translateX(-50%) translateY(80px); background: var(--surface2); border: 1px solid var(--border); border-radius: 3px; padding: 10px 20px; font-size: 12px; letter-spacing: 1px; z-index: 999; transition: transform 0.25s ease; white-space: nowrap; max-width: 90vw; }
  #toast.show { transform: translateX(-50%) translateY(0); }
  #toast.success { border-color: var(--green); color: var(--green); }
  #toast.error { border-color: var(--red); color: var(--red); }
  #toast.info { border-color: var(--amber); color: var(--amber); }
  ::-webkit-scrollbar { width: 4px; } ::-webkit-scrollbar-track { background: var(--surface); } ::-webkit-scrollbar-thumb { background: var(--border); border-radius: 2px; }
</style>
</head>
<body>
<div class="app">
  <header>
    <div class="logo">PackScan <span>WAREHOUSE · PACKING SYSTEM</span></div>
    <div class="header-badge" id="header-badge">READY</div>
  </header>
  <main>

    <!-- HOME -->
    <div class="view active" id="view-home">
      <div class="hero">
        <div class="hero-icon">📦</div>
        <h1>PACKSCAN</h1>
        <p>PACKING VERIFICATION SYSTEM · v2.0</p>
      </div>
      <div class="stats-row">
        <div class="stat-box"><div class="val" id="stat-sessions">—</div><div class="lbl">TOTAL SESSIONS</div></div>
        <div class="stat-box"><div class="val" id="stat-items">—</div><div class="lbl">ITEMS SCANNED</div></div>
      </div>
      <button class="btn btn-primary" onclick="showView('generate')">⊞ &nbsp;NEW PACKING SESSION</button>
      <button class="btn btn-ghost" onclick="showView('admin')">☰ &nbsp;ADMIN PANEL</button>
    </div>

    <!-- GENERATE -->
    <div class="view" id="view-generate">
      <button class="btn btn-ghost btn-sm" style="width:auto;align-self:flex-start" onclick="showView('home')">← BACK</button>
      <div class="card">
        <div class="card-title">OBD NUMBER</div>
        <div class="input-group">
          <div class="input-label">ENTER OBD / INVOICE NUMBER</div>
          <input class="input-field" id="obd-input" type="text" placeholder="e.g. OBD-20240423-001"
            oninput="onOBDInput(this.value)" onkeydown="if(event.key==='Enter')generateQR()">
        </div>
        <br>
        <button class="btn btn-primary" onclick="generateQR()" id="gen-btn" disabled>⊞ GENERATE QR CODE</button>
      </div>
      <div class="qr-container" id="qr-section" style="display:none">
        <div class="qr-label">MAIN QR CODE · OBD</div>
        <div id="qr-display"></div>
        <div class="obd-display" id="qr-obd-label"></div>
        <button class="btn btn-success" onclick="startSession()">▶ START SCANNING ITEMS →</button>
      </div>
    </div>

    <!-- SCAN -->
    <div class="view" id="view-scan">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <button class="btn btn-ghost btn-sm" style="width:auto" onclick="stopScannerAndGoBack()">← BACK</button>
        <div style="flex:1">
          <div style="font-size:10px;color:var(--text-dim);letter-spacing:2px">ACTIVE SESSION</div>
          <div style="font-family:var(--font-head);font-size:22px;color:var(--amber);letter-spacing:3px" id="scan-obd-label">—</div>
        </div>
        <div class="badge badge-green" id="scan-item-badge">0 ITEMS</div>
      </div>
      <div class="progress-bar"><div class="progress-fill" id="scan-progress" style="width:0%"></div></div>
      <div class="nav-tabs">
        <button class="nav-tab active" onclick="switchScanTab('camera',this)">📷 CAMERA</button>
        <button class="nav-tab" onclick="switchScanTab('manual',this)">✏️ MANUAL</button>
        <button class="nav-tab" onclick="switchScanTab('list',this)">📋 ITEMS</button>
      </div>

      <div id="tab-camera">
        <div id="scanner-region"></div>
        <div class="scan-status">
          <div class="dot" id="scan-dot"></div>
          <span id="scan-status-text">Initializing camera...</span>
        </div>
        <div class="dupe-warning" id="dupe-warning">⚠ Duplicate QR — already scanned.</div>
      </div>

      <div id="tab-manual" style="display:none">
        <div class="card">
          <div class="card-title" style="font-size:16px">MANUAL QR ENTRY</div>
          <div class="input-group">
            <div class="input-label">PASTE QR DATA</div>
            <textarea class="input-field" id="manual-qr-input" style="height:80px;resize:vertical;text-transform:none;letter-spacing:0"
              placeholder="2292L1S-A;Spacer;62.25;mm;-;M/S TVS;S1;APACHE 160 CC;SP;GT 1092 05/0;6029122;100;23-04-2026;07:37:36;100881;04658354"></textarea>
          </div>
          <br>
          <button class="btn btn-primary" onclick="manualAdd()">+ ADD ITEM</button>
        </div>
      </div>

      <div id="tab-list" style="display:none;flex-direction:column;gap:10px">
        <div style="display:flex;align-items:center;justify-content:space-between">
          <div style="font-size:11px;color:var(--text-dim);letter-spacing:1px">SCANNED ITEMS (<span id="list-count">0</span>)</div>
          <button class="btn btn-danger btn-sm" onclick="clearAllItems()">CLEAR ALL</button>
        </div>
        <div class="items-list" id="items-list">
          <div class="empty-state"><div class="e-icon">📭</div>No items scanned yet</div>
        </div>
      </div>

      <button class="btn btn-success" onclick="submitSession()" id="submit-btn" disabled>✓ SUBMIT SESSION</button>
    </div>

    <!-- SUCCESS -->
    <div class="view" id="view-success">
      <div class="success-hero">
        <div class="success-icon">✅</div>
        <h2>SUBMITTED</h2>
        <p>SESSION SAVED TO DATABASE</p>
      </div>
      <div class="card">
        <div class="card-title">SESSION SUMMARY</div>
        <div class="summary-row"><span class="k">OBD NUMBER</span><span class="v" id="sum-obd">—</span></div>
        <div class="summary-row"><span class="k">ITEMS PACKED</span><span class="v" id="sum-items">0</span></div>
        <div class="summary-row"><span class="k">SUBMITTED AT</span><span class="v" id="sum-time">—</span></div>
        <div class="summary-row"><span class="k">STATUS</span><span class="v" style="color:var(--green)">SAVED ✓</span></div>
      </div>
      <button class="btn btn-primary" onclick="newSession()">+ NEW SESSION</button>
      <button class="btn btn-ghost" onclick="showView('admin')">VIEW IN ADMIN →</button>
    </div>

    <!-- ADMIN -->
    <div class="view" id="view-admin">
      <div style="display:flex;align-items:center;gap:10px">
        <button class="btn btn-ghost btn-sm" style="width:auto" onclick="showView('home')">← BACK</button>
        <div style="flex:1;font-family:var(--font-head);font-size:24px;color:var(--amber);letter-spacing:3px">ADMIN PANEL</div>
        <a href="/api/export/csv" class="btn btn-outline btn-sm" style="text-decoration:none">⬇ ALL CSV</a>
      </div>
      <div style="display:flex;gap:8px">
        <input class="search-field" id="admin-search" placeholder="Search OBD or part..." oninput="filterSessions(this.value)">
        <button class="btn btn-ghost btn-sm" onclick="loadAdminSessions()">↻</button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap">
        <div class="stat-box" style="flex:1;min-width:80px"><div class="val" id="admin-stat-sessions" style="font-size:24px">—</div><div class="lbl">SESSIONS</div></div>
        <div class="stat-box" style="flex:1;min-width:80px"><div class="val" id="admin-stat-items" style="font-size:24px">—</div><div class="lbl">ITEMS</div></div>
        <div class="stat-box" style="flex:1;min-width:80px"><div class="val" id="admin-stat-today" style="font-size:24px">—</div><div class="lbl">TODAY</div></div>
      </div>
      <div class="sessions-list" id="sessions-list">
        <div class="empty-state"><div class="e-icon">🗄</div>No sessions found</div>
      </div>
    </div>

  </main>
</div>
<div id="toast"></div>

<script>
const state = { obd:'', scannedItems:[], scanner:null, scannerRunning:false, allSessions:[] };

// ── API CALLS ─────────────────────────────────────────────────
async function apiGet(url) {
  const r = await fetch(url); return r.json();
}
async function apiPost(url, data) {
  const r = await fetch(url, { method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data) });
  return r.json();
}

// ── VIEWS ─────────────────────────────────────────────────────
function showView(name) {
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.getElementById('view-' + name).classList.add('active');
  const badges = { home:'READY', generate:'NEW SESSION', scan:'SCANNING', success:'SUBMITTED', admin:'ADMIN' };
  document.getElementById('header-badge').textContent = badges[name] || name.toUpperCase();
  if (name === 'home') loadHomeStats();
  if (name === 'admin') loadAdminSessions();
}

async function loadHomeStats() {
  try {
    const d = await apiGet('/api/stats');
    document.getElementById('stat-sessions').textContent = d.sessions;
    document.getElementById('stat-items').textContent = d.items;
  } catch(e) { document.getElementById('stat-sessions').textContent = 'ERR'; }
}

// ── GENERATE ──────────────────────────────────────────────────
function onOBDInput(val) { document.getElementById('gen-btn').disabled = val.trim().length < 3; }

function generateQR() {
  const obd = document.getElementById('obd-input').value.trim().toUpperCase();
  if (!obd || obd.length < 3) { toast('Enter a valid OBD number','error'); return; }
  state.obd = obd;
  document.getElementById('qr-section').style.display = 'flex';
  document.getElementById('qr-obd-label').textContent = obd;
  const display = document.getElementById('qr-display');
  display.innerHTML = '';
  new QRCode(display, { text: obd, width:180, height:180, colorDark:'#000', colorLight:'#fff', correctLevel: QRCode.CorrectLevel.H });
}

function startSession() {
  if (!state.obd) { toast('Generate QR first','error'); return; }
  state.scannedItems = [];
  showView('scan');
  document.getElementById('scan-obd-label').textContent = state.obd;
  updateItemsUI();
  switchScanTab('camera', document.querySelector('.nav-tab'));
  setTimeout(initScanner, 300);
}

// ── SCANNER ───────────────────────────────────────────────────
function initScanner() {
  if (state.scannerRunning) return;
  try {
    state.scanner = new Html5Qrcode('scanner-region');
    state.scanner.start({ facingMode:'environment' }, { fps:10, qrbox:{width:250,height:250}, aspectRatio:1.0 },
      (decoded) => onQRScanned(decoded),
      () => {}
    ).then(() => {
      state.scannerRunning = true;
      document.getElementById('scan-dot').className = 'dot green';
      document.getElementById('scan-status-text').textContent = 'Camera active — point at item QR';
    }).catch(() => {
      document.getElementById('scan-dot').className = 'dot red';
      document.getElementById('scan-status-text').textContent = 'Camera error — use Manual tab';
      toast('Camera denied. Use Manual tab.','error');
    });
  } catch(e) {
    document.getElementById('scan-dot').className = 'dot red';
    document.getElementById('scan-status-text').textContent = 'Scanner unavailable — use Manual tab';
  }
}

async function stopScanner() {
  if (state.scanner && state.scannerRunning) {
    try { await state.scanner.stop(); } catch(e) {}
    state.scannerRunning = false;
  }
}

function stopScannerAndGoBack() {
  if (state.scannedItems.length > 0 && !confirm('Leave session? Unsaved items will be lost.')) return;
  stopScanner().then(() => { state.scannedItems = []; showView('generate'); });
}

let lastScanned = '', lastScannedTime = 0;
function onQRScanned(raw) {
  const now = Date.now();
  if (raw === lastScanned && now - lastScannedTime < 3000) return;
  lastScanned = raw; lastScannedTime = now;

  if (state.scannedItems.some(i => i.rawQR === raw)) {
    const el = document.getElementById('dupe-warning');
    el.classList.add('show'); setTimeout(() => el.classList.remove('show'), 2500);
    return;
  }
  const item = parseItemQR(raw);
  if (!item) { toast('Unrecognized QR format','error'); return; }
  state.scannedItems.push(item);
  updateItemsUI();
  toast('✓ ' + (item.partNo || 'Item') + ' added','success');
  const region = document.getElementById('scanner-region');
  if (region) { region.style.borderColor='var(--green)'; setTimeout(()=>region.style.borderColor='var(--amber)',500); }
}

// ── PARSE QR ──────────────────────────────────────────────────
function parseItemQR(raw) {
  const p = raw.trim().split(';');
  if (p.length < 4) return null;
  return {
    rawQR: raw, partNo:p[0]||'', ringType:p[1]||'', dia:p[2]||'', unit:p[3]||'',
    field5:p[4]||'', make:p[5]||'', location:p[6]||'', model:p[7]||'',
    type:p[8]||'', fmDrgNo:p[9]||'', orderNo:p[10]||'', qty:p[11]||'',
    pkdDate:p[12]||'', pkdTime:p[13]||'', batchNo:p[14]||'', id2:p[15]||'',
    scannedAt: new Date().toISOString()
  };
}

// ── MANUAL ────────────────────────────────────────────────────
function manualAdd() {
  const raw = document.getElementById('manual-qr-input').value.trim();
  if (!raw) { toast('Enter QR data','error'); return; }
  if (state.scannedItems.some(i => i.rawQR === raw)) { toast('Already scanned','error'); return; }
  const item = parseItemQR(raw);
  if (!item) { toast('Invalid QR format','error'); return; }
  state.scannedItems.push(item);
  document.getElementById('manual-qr-input').value = '';
  updateItemsUI();
  toast('✓ ' + (item.partNo||'Item') + ' added','success');
}

function removeItem(idx) { state.scannedItems.splice(idx,1); updateItemsUI(); }
function clearAllItems() { if (!confirm('Clear all items?')) return; state.scannedItems=[]; updateItemsUI(); }

function updateItemsUI() {
  const count = state.scannedItems.length;
  document.getElementById('scan-item-badge').textContent = count + ' ITEM' + (count!==1?'S':'');
  document.getElementById('list-count').textContent = count;
  document.getElementById('submit-btn').disabled = count === 0;
  document.getElementById('scan-progress').style.width = Math.min(count*10,100)+'%';
  renderItemsList();
}

function renderItemsList() {
  const el = document.getElementById('items-list');
  if (!state.scannedItems.length) { el.innerHTML='<div class="empty-state"><div class="e-icon">📭</div>No items scanned yet</div>'; return; }
  el.innerHTML = state.scannedItems.map((item,idx) => `
    <div class="item-card">
      <button class="item-remove" onclick="removeItem(${idx})">✕</button>
      <div class="item-part">${esc(item.partNo)} <span style="color:var(--text-dim);font-size:12px">${esc(item.ringType)}</span></div>
      <div class="item-grid">
        <div class="item-field"><div class="k">Make</div><div class="v">${esc(item.make)}</div></div>
        <div class="item-field"><div class="k">Model</div><div class="v">${esc(item.model)}</div></div>
        <div class="item-field"><div class="k">Dia</div><div class="v">${esc(item.dia)} ${esc(item.unit)}</div></div>
        <div class="item-field"><div class="k">Qty</div><div class="v" style="color:var(--green)">${esc(item.qty)}</div></div>
        <div class="item-field"><div class="k">Order No</div><div class="v">${esc(item.orderNo)}</div></div>
        <div class="item-field"><div class="k">PKD Date</div><div class="v">${esc(item.pkdDate)}</div></div>
        <div class="item-field"><div class="k">Batch</div><div class="v">${esc(item.batchNo)}</div></div>
        <div class="item-field"><div class="k">FM DRG</div><div class="v">${esc(item.fmDrgNo)}</div></div>
      </div>
    </div>`).join('');
}

// ── SUBMIT ────────────────────────────────────────────────────
async function submitSession() {
  if (!state.scannedItems.length) { toast('No items to submit','error'); return; }
  const btn = document.getElementById('submit-btn');
  btn.disabled=true; btn.textContent='⏳ SAVING...';
  try {
    const res = await apiPost('/api/sessions', { obd: state.obd, items: state.scannedItems });
    if (res.success) {
      document.getElementById('sum-obd').textContent = state.obd;
      document.getElementById('sum-items').textContent = state.scannedItems.length;
      document.getElementById('sum-time').textContent = new Date().toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit'});
      await stopScanner();
      showView('success');
    } else { throw new Error(res.error || 'Unknown error'); }
  } catch(e) {
    toast('Error: ' + e.message, 'error');
    btn.disabled=false; btn.textContent='✓ SUBMIT SESSION';
  }
}

function newSession() {
  state.obd=''; state.scannedItems=[];
  document.getElementById('obd-input').value='';
  document.getElementById('qr-section').style.display='none';
  document.getElementById('qr-display').innerHTML='';
  document.getElementById('gen-btn').disabled=true;
  showView('generate');
}

// ── SCAN TABS ─────────────────────────────────────────────────
function switchScanTab(tab, btn) {
  document.querySelectorAll('.nav-tab').forEach(t=>t.classList.remove('active'));
  if(btn) btn.classList.add('active');
  document.getElementById('tab-camera').style.display = tab==='camera'?'block':'none';
  document.getElementById('tab-manual').style.display = tab==='manual'?'block':'none';
  document.getElementById('tab-list').style.display   = tab==='list'?'flex':'none';
  if(tab==='camera' && !state.scannerRunning) initScanner();
}

// ── ADMIN ─────────────────────────────────────────────────────
async function loadAdminSessions() {
  try {
    const data = await apiGet('/api/sessions');
    state.allSessions = data.sessions || [];
    renderAdminSessions(state.allSessions);
    const stats = await apiGet('/api/stats');
    document.getElementById('admin-stat-sessions').textContent = stats.sessions;
    document.getElementById('admin-stat-items').textContent = stats.items;
    document.getElementById('admin-stat-today').textContent = stats.today;
  } catch(e) { toast('Could not load sessions','error'); }
}

function filterSessions(q) {
  const lq = q.toLowerCase();
  renderAdminSessions(state.allSessions.filter(s =>
    s.obd.toLowerCase().includes(lq) ||
    (s.items||[]).some(i => (i.partNo||'').toLowerCase().includes(lq) || (i.make||'').toLowerCase().includes(lq))
  ));
}

function renderAdminSessions(sessions) {
  const el = document.getElementById('sessions-list');
  if (!sessions.length) { el.innerHTML='<div class="empty-state"><div class="e-icon">🗄</div>No sessions found</div>'; return; }
  el.innerHTML = sessions.map((s,idx) => {
    const date = new Date(s.submitted_at);
    const dateStr = date.toLocaleDateString('en-IN',{day:'2-digit',month:'short',year:'numeric'});
    const timeStr = date.toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit'});
    const items = s.items || [];
    return `
      <div class="session-card">
        <div class="session-header" onclick="toggleSession('sess-${idx}')">
          <div>
            <div class="session-obd">${esc(s.obd)}</div>
            <div class="session-meta">${dateStr} · ${timeStr}</div>
          </div>
          <div style="display:flex;gap:6px;align-items:center">
            <span class="session-count">${items.length} ITEMS</span>
            <a href="/api/export/csv/${encodeURIComponent(s.obd)}" class="btn btn-outline btn-sm" style="text-decoration:none" onclick="event.stopPropagation()">↓CSV</a>
            <span style="color:var(--text-dim)">▾</span>
          </div>
        </div>
        <div class="session-body" id="sess-${idx}">
          ${items.length===0 ? '<div style="color:var(--text-dim);font-size:11px">No items</div>' :
            items.map(item=>`
              <div class="admin-item-row">
                <div class="admin-part">${esc(item.part_no)}</div>
                <div class="admin-detail">${esc(item.ring_type)} · ${esc(item.model)}<br>
                  <span style="color:var(--text-muted)">${esc(item.make)} · Ø${esc(item.dia)}${esc(item.unit)} · Order:${esc(item.order_no)}</span>
                </div>
                <div class="admin-qty">×${esc(item.qty)}</div>
              </div>`).join('')
          }
        </div>
      </div>`;
  }).join('');
}

function toggleSession(id) { const el=document.getElementById(id); if(el) el.classList.toggle('open'); }

// ── UTILS ─────────────────────────────────────────────────────
function esc(str) { if(!str) return ''; return String(str).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }

let toastTimer;
function toast(msg, type='info') {
  const el=document.getElementById('toast');
  el.textContent=msg; el.className='show '+type;
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>el.className='',2800);
}

loadHomeStats();
</script>
</body>
</html>"""

# ─── ROUTES ────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/api/stats')
def stats():
    with get_db() as db:
        sessions = db.execute('SELECT COUNT(*) as c FROM sessions').fetchone()['c']
        items    = db.execute('SELECT COUNT(*) as c FROM items').fetchone()['c']
        today    = datetime.now().strftime('%Y-%m-%d')
        today_c  = db.execute("SELECT COUNT(*) as c FROM sessions WHERE created_at LIKE ?", (today+'%',)).fetchone()['c']
    return jsonify(sessions=sessions, items=items, today=today_c)

@app.route('/api/sessions', methods=['GET'])
def get_sessions():
    with get_db() as db:
        sessions = db.execute('SELECT * FROM sessions ORDER BY created_at DESC').fetchall()
        result = []
        for s in sessions:
            items = db.execute('SELECT * FROM items WHERE session_obd=?', (s['obd'],)).fetchall()
            result.append({ **dict(s), 'items': [dict(i) for i in items] })
    return jsonify(sessions=result)

@app.route('/api/sessions', methods=['POST'])
def save_session():
    data = request.json
    obd   = data.get('obd', '').strip().upper()
    items = data.get('items', [])
    if not obd: return jsonify(success=False, error='OBD is required'), 400

    now = datetime.now().isoformat()
    try:
        with get_db() as db:
            # Upsert session
            db.execute('''INSERT INTO sessions (obd, created_at, submitted_at, item_count)
                          VALUES (?,?,?,?)
                          ON CONFLICT(obd) DO UPDATE SET submitted_at=?, item_count=?''',
                       (obd, now, now, len(items), now, len(items)))
            # Remove old items for this OBD (re-submit replaces)
            db.execute('DELETE FROM items WHERE session_obd=?', (obd,))
            # Insert items
            for item in items:
                db.execute('''INSERT INTO items
                    (session_obd,part_no,ring_type,dia,unit,field5,make,location,model,type,
                     fm_drg_no,order_no,qty,pkd_date,pkd_time,batch_no,id2,raw_qr,scanned_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (
                    obd, item.get('partNo',''), item.get('ringType',''), item.get('dia',''),
                    item.get('unit',''), item.get('field5',''), item.get('make',''),
                    item.get('location',''), item.get('model',''), item.get('type',''),
                    item.get('fmDrgNo',''), item.get('orderNo',''), item.get('qty',''),
                    item.get('pkdDate',''), item.get('pkdTime',''), item.get('batchNo',''),
                    item.get('id2',''), item.get('rawQR',''), item.get('scannedAt',now)
                ))
            db.commit()
        return jsonify(success=True, obd=obd, item_count=len(items))
    except Exception as e:
        return jsonify(success=False, error=str(e)), 500

@app.route('/api/sessions/<obd>', methods=['GET'])
def get_session(obd):
    with get_db() as db:
        s = db.execute('SELECT * FROM sessions WHERE obd=?', (obd.upper(),)).fetchone()
        if not s: return jsonify(error='Not found'), 404
        items = db.execute('SELECT * FROM items WHERE session_obd=?', (obd.upper(),)).fetchall()
    return jsonify(**dict(s), items=[dict(i) for i in items])

@app.route('/api/export/csv')
def export_all_csv():
    return _make_csv(None)

@app.route('/api/export/csv/<obd>')
def export_session_csv(obd):
    return _make_csv(obd.upper())

def _make_csv(obd_filter):
    with get_db() as db:
        if obd_filter:
            rows = db.execute('SELECT * FROM items WHERE session_obd=? ORDER BY id', (obd_filter,)).fetchall()
            sessions = db.execute('SELECT * FROM sessions WHERE obd=?', (obd_filter,)).fetchall()
        else:
            rows = db.execute('SELECT * FROM items ORDER BY session_obd, id').fetchall()
            sessions = db.execute('SELECT * FROM sessions ORDER BY created_at DESC').fetchall()

    sessions_map = {s['obd']: s for s in sessions}

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['OBD','Session Date','Session Time','Part No','Ring Type',
                     'Dia','Unit','Make','Location','Model','Type','FM DRG No',
                     'Order No','Qty','PKD Date','PKD Time','Batch No','ID2',
                     'Scanned At','Raw QR'])
    for item in rows:
        s = sessions_map.get(item['session_obd'], {})
        sub_at = dict(s).get('submitted_at', '') if s else ''
        dt = datetime.fromisoformat(sub_at) if sub_at else datetime.now()
        writer.writerow([
            item['session_obd'],
            dt.strftime('%d-%m-%Y'), dt.strftime('%H:%M:%S'),
            item['part_no'], item['ring_type'], item['dia'], item['unit'],
            item['make'], item['location'], item['model'], item['type'],
            item['fm_drg_no'], item['order_no'], item['qty'],
            item['pkd_date'], item['pkd_time'], item['batch_no'], item['id2'],
            item['scanned_at'], item['raw_qr']
        ])

    output.seek(0)
    fname = f"PackScan_{obd_filter or 'ALL'}_{datetime.now().strftime('%Y%m%d')}.csv"
    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8-sig')),  # utf-8-sig for Excel compatibility
        mimetype='text/csv',
        as_attachment=True,
        download_name=fname
    )

# ─── START ─────────────────────────────────────────────────────
if __name__ == '__main__':
    init_db()

    # Get local IP for display
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except:
        local_ip = "YOUR-PC-IP"

    # Try HTTPS first (required for camera on mobile browsers)
    try:
        import OpenSSL  # noqa
        ssl_context = 'adhoc'
        protocol = 'https'
    except ImportError:
        ssl_context = None
        protocol = 'http'
        print("\n⚠  pyopenssl not found — running HTTP only.")
        print("   Camera will NOT work on mobile. Run:")
        print("   pip install pyopenssl\n")

    print("\n" + "="*55)
    print("  ✅ PackScan Pro is running!")
    print(f"  Local:   {protocol}://localhost:8080")
    print(f"  Phone:   {protocol}://{local_ip}:8080")
    if protocol == 'https':
        print()
        print("  ⚠  Your browser will show a security warning.")
        print("     Tap 'Advanced' → 'Proceed to site' to continue.")
        print("     This is normal for self-signed certificates.")
    print("="*55 + "\n")

    app.run(host='0.0.0.0', port=8080, debug=False, ssl_context=ssl_context)