#!/usr/bin/env python3
"""Consola local de desarrollo NOVA POS.

Servidor HTTP de sólo loopback, sin dependencias externas. Sirve una página
con estado de servicios, botones de arranque/parada, regeneración de datos
demo y progreso en vivo por SSE.

Uso:
    .venv/bin/python scripts/dev_console.py
    # abre http://127.0.0.1:8765
"""
from __future__ import annotations

import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
HOST = "127.0.0.1"
PORT = int(os.environ.get("NOVA_DEV_CONSOLE_PORT", "8765"))
ALLOWED_ACTIONS = {"start", "stop", "restart", "open", "reset", "seed", "fresh", "accounts"}
PROFILES = {"small", "demo", "standard", "huge"}

JOB_LOCK = threading.Lock()
JOB: dict = {
    "id": None,
    "action": None,
    "profile": None,
    "status": "idle",
    "percent": 0.0,
    "stage": "就绪",
    "started_at": None,
    "finished_at": None,
    "returncode": None,
    "logs": [],
}
CLIENTS: set[queue.Queue] = set()
CLIENTS_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now().strftime("%H:%M:%S")


def publish(event: dict) -> None:
    with CLIENTS_LOCK:
        targets = list(CLIENTS)
    for target in targets:
        try:
            target.put_nowait(event)
        except queue.Full:
            pass


def _append_log(line: str) -> None:
    text = line.rstrip("\n")
    if not text:
        return
    with JOB_LOCK:
        JOB["logs"].append(f"[{_now()}] {text}")
        JOB["logs"] = JOB["logs"][-500:]
    publish({"type": "log", "line": f"[{_now()}] {text}"})


def _set_job(**values) -> None:
    with JOB_LOCK:
        JOB.update(values)
    publish({"type": "job", **snapshot_job()})


def snapshot_job() -> dict:
    with JOB_LOCK:
        return {
            "id": JOB["id"],
            "action": JOB["action"],
            "profile": JOB["profile"],
            "status": JOB["status"],
            "percent": JOB["percent"],
            "stage": JOB["stage"],
            "started_at": JOB["started_at"],
            "finished_at": JOB["finished_at"],
            "returncode": JOB["returncode"],
            "logs": list(JOB["logs"]),
        }


def _tcp_open(port: int, host: str = "127.0.0.1", timeout: float = 0.5) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(timeout)
        return sock.connect_ex((host, port)) == 0


def _health() -> dict | None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=1.5) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception:
        return None


def status_payload() -> dict:
    from scripts.dev_data import status_snapshot

    try:
        snapshot = status_snapshot()
    except Exception as exc:  # base caída o migraciones pendientes
        snapshot = {"error": str(exc), "counts": {}}
    return {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "services": {
            "api": _tcp_open(8000),
            "frontend": _tcp_open(5173),
            "postgres": _tcp_open(5432),
        },
        "health": _health(),
        "data": snapshot,
        "job": snapshot_job(),
    }


def _command(action: str, profile: str) -> list[str]:
    if action in {"start", "stop", "restart"}:
        script = ROOT / "scripts" / "dev"
        return [str(script), action]
    if action == "reset":
        return [sys.executable, "-u", str(ROOT / "scripts" / "dev_data.py"), "reset"]
    if action == "seed":
        return [sys.executable, "-u", str(ROOT / "scripts" / "dev_data.py"), "seed", "--profile", profile]
    if action == "fresh":
        return [sys.executable, "-u", str(ROOT / "scripts" / "dev_data.py"), "fresh", "--profile", profile]
    if action == "accounts":
        return [sys.executable, "-u", str(ROOT / "scripts" / "dev_data.py"), "accounts"]
    raise ValueError("不支持的操作")


def _finish_job(job_id: str, returncode: int) -> None:
    with JOB_LOCK:
        if JOB.get("id") != job_id or JOB.get("status") != "running":
            return
        JOB["returncode"] = returncode
        JOB["status"] = "success" if returncode == 0 else "error"
        JOB["finished_at"] = datetime.now().isoformat(timespec="seconds")
        if returncode == 0:
            JOB["percent"] = 100.0
            JOB["stage"] = "已完成"
        else:
            JOB["stage"] = f"错误（代码 {returncode}）"
    publish({"type": "job", **snapshot_job()})


def _reader(proc: subprocess.Popen, job_id: str) -> None:
    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            if line.startswith("@@STAGE@@"):
                try:
                    stage = json.loads(line[len("@@STAGE@@"):].strip())
                    _set_job(percent=float(stage.get("percent", 0)), stage=str(stage.get("name", "")))
                    publish({"type": "stage", "percent": JOB["percent"], "stage": JOB["stage"]})
                    continue
                except Exception:
                    pass
            _append_log(line)
    except Exception as exc:
        _append_log(f"[控制台] 读取进程输出失败：{exc}")
    finally:
        try:
            returncode = proc.wait(timeout=5)
        except Exception:
            returncode = proc.poll()
            if returncode is None:
                returncode = -1
        _finish_job(job_id, returncode)


def _watchdog(proc: subprocess.Popen, job_id: str) -> None:
    """防止子进程已退出但管道未关闭时，界面一直卡在“运行中”。"""
    while True:
        if proc.poll() is not None:
            time.sleep(0.3)
            _finish_job(job_id, proc.returncode if proc.returncode is not None else -1)
            return
        time.sleep(0.5)


def start_job(action: str, profile: str = "demo", password: str | None = None) -> tuple[bool, str]:
    global JOB
    if action == "open":
        webbrowser.open("http://127.0.0.1:5173")
        return True, "正在浏览器中打开 NOVA POS。"
    if action not in ALLOWED_ACTIONS:
        return False, "无效操作。"
    if profile not in PROFILES:
        return False, "无效的数据规模。"
    with JOB_LOCK:
        if JOB["status"] == "running":
            return False, "已有操作正在运行。"
    command = _command(action, profile)
    if not Path(command[0]).exists() and action in {"start", "stop", "restart"}:
        return False, "缺少 scripts/dev，请先创建。"
    env = os.environ.copy()
    env["NOVA_DEV_PROGRESS"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    if action == "accounts":
        password = (password or "").strip()
        if len(password) < 8:
            return False, "密码至少需要 8 位。"
        env["NOVA_DEV_ACCOUNT_PASSWORD"] = password
    try:
        proc = subprocess.Popen(
            command,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            env=env,
        )
    except Exception as exc:
        return False, f"启动失败：{exc}"

    job_id = f"{int(time.time() * 1000)}"
    with JOB_LOCK:
        JOB = {
            "id": job_id,
            "action": action,
            "profile": profile,
            "status": "running",
            "percent": 0.0,
            "stage": "正在启动…",
            "started_at": datetime.now().isoformat(timespec="seconds"),
            "finished_at": None,
            "returncode": None,
            "logs": [],
        }
    publish({"type": "job", **snapshot_job()})
    _append_log(f"$ {' '.join(command)}")
    threading.Thread(target=_reader, args=(proc, job_id), daemon=True).start()
    threading.Thread(target=_watchdog, args=(proc, job_id), daemon=True).start()
    return True, "操作已启动。"


def _json(handler: BaseHTTPRequestHandler, payload: dict, status: int = 200) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


HTML = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NOVA DEV · 本地开发环境</title>
<style>
  :root {
    --bg: #0b0f14;
    --panel: #111820;
    --panel-2: #0e141b;
    --line: #22303d;
    --text: #e6edf3;
    --muted: #8b9bab;
    --accent: #39d98a;
    --accent-2: #4aa8ff;
    --danger: #ff6b6b;
    --warn: #ffc857;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, sans-serif;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; min-height: 100vh; color: var(--text); background:
      radial-gradient(900px 500px at 10% -10%, #12312a 0%, transparent 55%),
      radial-gradient(800px 500px at 100% 0%, #10253b 0%, transparent 50%),
      var(--bg);
    font-family: var(--sans);
  }
  .wrap { max-width: 1180px; margin: 0 auto; padding: 28px 22px 40px; }
  header { display: flex; align-items: flex-start; justify-content: space-between; gap: 18px; margin-bottom: 22px; }
  .brand { display: flex; gap: 12px; align-items: center; }
  .logo {
    width: 42px; height: 42px; border-radius: 12px; display: grid; place-items: center;
    background: linear-gradient(145deg, #1dd1a1, #0b6b52); color: #06251c;
    font-weight: 800; font-size: 20px; box-shadow: 0 8px 24px #0f8f6a44;
  }
  h1 { font-size: 18px; margin: 0; letter-spacing: .08em; }
  .sub { color: var(--muted); font-size: 12px; margin-top: 4px; }
  .version { font-family: var(--mono); font-size: 12px; color: var(--accent); border: 1px solid #1f5f4a; background: #0e211b; padding: 6px 10px; border-radius: 999px; }
  .grid { display: grid; grid-template-columns: 1.15fr .85fr; gap: 16px; }
  .card { background: linear-gradient(180deg, #121a23, #0f151c); border: 1px solid var(--line); border-radius: 16px; padding: 18px; box-shadow: 0 18px 50px #00000033; }
  .card h2 { font-size: 13px; margin: 0 0 14px; color: #c6d4df; letter-spacing: .04em; text-transform: uppercase; }
  .services { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .service { border: 1px solid var(--line); background: var(--panel-2); border-radius: 12px; padding: 12px; }
  .service .name { color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: .08em; }
  .service .value { font-family: var(--mono); font-size: 13px; margin-top: 7px; display: flex; align-items: center; gap: 7px; }
  .dot { flex: 0 0 8px; width: 8px; height: 8px; border-radius: 50%; background: var(--danger); box-shadow: 0 0 0 3px #ff6b6b22; }
  .dot.on { background: var(--accent); box-shadow: 0 0 0 3px #39d98a22; }
  .actions { display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; }
  button {
    font-family: var(--sans); font-size: 13px; border-radius: 10px; padding: 10px 12px;
    border: 1px solid var(--line); background: #18222d; color: var(--text); cursor: pointer;
    transition: .15s ease; text-align: left;
  }
  button:hover { border-color: #355062; background: #1b2a37; transform: translateY(-1px); }
  button.primary { background: linear-gradient(180deg, #1fbd7b, #14875a); border-color: #2ed492; color: #04140d; font-weight: 700; }
  button.primary:hover { filter: brightness(1.06); }
  button.ghost { background: transparent; }
  button.danger { border-color: #5a2a2a; background: #2a1518; color: #ffb6b6; }
  button.warn { border-color: #5a4a22; background: #2a2414; color: #ffe1a3; }
  button:disabled { opacity: .42; cursor: not-allowed; transform: none; }
  .row { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
  select, input[type="password"], input[type="text"] {
    background: #0d141b; color: var(--text); border: 1px solid var(--line); border-radius: 9px;
    padding: 9px 10px; font-family: var(--mono); font-size: 12px;
  }
  input[type="password"], input[type="text"] { width: 160px; }
  label { color: var(--muted); font-size: 12px; }
  .progress-head { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; margin-bottom: 8px; }
  .progress-title { font-size: 13px; color: #d8e4ee; }
  .progress-pct { font-family: var(--mono); color: var(--accent); font-size: 14px; }
  .bar { height: 10px; border-radius: 999px; background: #0a0f14; border: 1px solid #1b2935; overflow: hidden; }
  .fill { height: 100%; width: 0%; background: linear-gradient(90deg, #1fbd7b, #4aa8ff); transition: width .25s ease; }
  .log {
    margin-top: 12px; background: #070b0f; border: 1px solid #1b2935; border-radius: 12px;
    padding: 12px; height: 310px; overflow: auto; font-family: var(--mono); font-size: 11.5px;
    line-height: 1.55; color: #a9bac8; white-space: pre-wrap;
  }
  .log .muted { color: #5e7283; }
  .stats { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
  .stat { border: 1px solid var(--line); border-radius: 10px; padding: 10px; background: var(--panel-2); }
  .stat .k { color: var(--muted); font-size: 10.5px; letter-spacing: .04em; text-transform: uppercase; }
  .stat .v { font-family: var(--mono); font-size: 17px; margin-top: 4px; }
  .hint { color: var(--muted); font-size: 11.5px; line-height: 1.5; margin-top: 12px; }
  .pill { display: inline-block; font-family: var(--mono); font-size: 10px; color: var(--muted); border: 1px solid var(--line); border-radius: 999px; padding: 2px 7px; margin-left: 6px; }
  .modal-backdrop { position: fixed; inset: 0; background: #000a; display: none; align-items: center; justify-content: center; padding: 20px; z-index: 20; }
  .modal-backdrop.show { display: flex; }
  .modal { max-width: 520px; width: 100%; background: #121a23; border: 1px solid #2a3c4b; border-radius: 16px; padding: 20px; box-shadow: 0 30px 80px #000a; }
  .modal h3 { margin: 0 0 8px; font-size: 16px; }
  .modal p { color: #b8c7d4; font-size: 13px; line-height: 1.6; }
  .modal .actions { margin-top: 16px; }
  @media (max-width: 860px) { .grid { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      <div class="logo">N</div>
      <div>
        <h1>NOVA DEV</h1>
        <div class="sub">本地环境 · 演示数据 · 运维控制台</div>
      </div>
    </div>
    <div class="version" id="version">v—</div>
  </header>

  <div class="grid">
    <section class="card">
      <h2>服务状态</h2>
      <div class="services">
        <div class="service"><div class="name">API 8000</div><div class="value"><span class="dot" id="dot-api"></span><span id="txt-api">—</span></div></div>
        <div class="service"><div class="name">前端 5173</div><div class="value"><span class="dot" id="dot-front"></span><span id="txt-front">—</span></div></div>
        <div class="service"><div class="name">PostgreSQL 5432</div><div class="value"><span class="dot" id="dot-pg"></span><span id="txt-pg">—</span></div></div>
      </div>
      <div class="hint" id="health">正在检查 /api/health…</div>
      <div class="actions" style="margin-top:16px">
        <button class="primary" data-action="start">▶ 启动服务</button>
        <button class="ghost" data-action="stop">■ 停止</button>
        <button class="ghost" data-action="restart">↻ 重启</button>
        <button class="ghost" data-action="open">↗ 打开 NOVA POS</button>
      </div>
    </section>

    <section class="card">
      <h2>演示数据</h2>
      <div class="row">
        <label for="profile">数据规模</label>
        <select id="profile">
          <option value="small">small · 120 销售 / 60 SKU</option>
          <option value="demo" selected>demo · 4,500 销售 / 600 SKU</option>
          <option value="standard">standard · 同 demo</option>
          <option value="huge">huge · 30,000 销售 / 1,200 SKU</option>
        </select>
      </div>
      <div class="actions" style="margin-top:12px">
        <button class="primary" data-action="fresh">⟳ 重建演示数据</button>
        <button class="warn" data-action="seed">＋ 仅注入数据</button>
        <button class="danger" data-action="reset">⌫ 清空业务与税控</button>
      </div>
      <div class="hint">重建 = 清空业务 + 税控数据后重新注入。管理员、员工账号、系统设置、分类和单位会保留，密码不变。税控文档全部是 Mock。</div>
      <div class="hint" style="margin-top:14px; border-top:1px solid var(--line); padding-top:12px">
        <div class="row" style="margin-bottom:6px">
          <label for="dev-password">统一密码</label>
          <input id="dev-password" type="password" value="xxxxxxxx" autocomplete="new-password" spellcheck="false">
          <button class="warn" data-action="accounts">重置账号密码</button>
        </div>
        将全部管理员和员工账号的密码重置为上面的值，旧登录立即失效；业务数据不变。
      </div>
    </section>
  </div>

  <div class="grid" style="margin-top:16px">
    <section class="card">
      <div class="progress-head">
        <div class="progress-title" id="stage">就绪</div>
        <div class="progress-pct" id="pct">0%</div>
      </div>
      <div class="bar"><div class="fill" id="fill"></div></div>
      <div class="log" id="log"><span class="muted">暂无操作记录。</span></div>
    </section>

    <section class="card">
      <h2>数据概览</h2>
      <div class="stats" id="stats"></div>
      <div class="hint" id="dbinfo">—</div>
    </section>
  </div>
</div>

<div class="modal-backdrop" id="modal">
  <div class="modal">
    <h3 id="modal-title">确认操作</h3>
    <p id="modal-text"></p>
    <div class="actions">
      <button class="ghost" id="modal-cancel">取消</button>
      <button class="danger" id="modal-ok">确认继续</button>
    </div>
  </div>
</div>

<script>
const $ = (id) => document.getElementById(id);
const state = { busy: false, pending: null };

function setDot(id, on) {
  $(id).classList.toggle('on', !!on);
}

function renderStatus(data) {
  if (!data) return;
  const svc = data.services || {};
  setDot('dot-api', svc.api); $('txt-api').textContent = svc.api ? '在线' : '离线';
  setDot('dot-front', svc.frontend); $('txt-front').textContent = svc.frontend ? '在线' : '离线';
  setDot('dot-pg', svc.postgres); $('txt-pg').textContent = svc.postgres ? '在线' : '离线';
  const health = data.health;
  $('health').textContent = health ? `API：${health.message || '正常'} · ${health.version || ''}` : 'API 无响应';
  const version = data.data && data.data.version ? `v${data.data.version}` : 'v—';
  $('version').textContent = version;
  const counts = (data.data && data.data.counts) || {};
  const labels = {
    orders: '销售', products: 'SKU', client: '客户', suppliers: '供应商',
    purchase_orders: '采购', quotationrecord: '报价', expenses: '费用',
    cashregistersession: '班次', inventorytransaction: '库存流水',
    cash_movements: '现金流水', cash_daily_settlements: '现金日结',
    order_refund_records: '退款', daily_exchange_rate: 'BCV 汇率',
    employee: '员工', payroll_period: '工资周期', payroll_item: '工资单',
    payroll_advance: '预支', payroll_settlement: '结算',
    payroll_bank_export: '银行导出', fiscal_terminal: '税控终端',
    fiscal_document: '税控文档', fiscal_document_line: '税控行',
    fiscal_z_report: 'Z 报表'
  };
  const stats = Object.entries(labels).filter(([k]) => counts[k] !== undefined).map(([k, label]) =>
    `<div class="stat"><div class="k">${label}</div><div class="v">${Number(counts[k]).toLocaleString('zh-CN')}</div></div>`
  ).join('');
  $('stats').innerHTML = stats || '<div class="hint">尚未创建数据表。</div>';
  $('dbinfo').textContent = data.data && data.data.database ? data.data.database : '';
}

async function refreshStatus() {
  try {
    const response = await fetch('/api/status', {cache: 'no-store'});
    renderStatus(await response.json());
  } catch (error) {
    $('health').textContent = '控制台无法连接 API。';
  }
}

function appendLog(line) {
  const log = $('log');
  if (log.dataset.empty !== '0') { log.innerHTML = ''; log.dataset.empty = '0'; }
  const node = document.createElement('div');
  node.textContent = line;
  log.appendChild(node);
  log.scrollTop = log.scrollHeight;
}

function setBusy(busy) {
  state.busy = busy;
  document.querySelectorAll('button[data-action]').forEach((button) => { button.disabled = busy; });
  $('modal-ok').disabled = busy;
}

function updateJob(job) {
  if (!job) return;
  $('stage').textContent = job.stage || '—';
  $('pct').textContent = `${Math.round(job.percent || 0)}%`;
  $('fill').style.width = `${Math.max(0, Math.min(100, job.percent || 0))}%`;
  setBusy(job.status === 'running');
  if (job.status === 'success') { $('stage').textContent = '已完成'; refreshStatus(); }
  if (job.status === 'error') { $('stage').textContent = job.stage || '错误'; refreshStatus(); }
}

async function runAction(action) {
  const profile = $('profile').value;
  setBusy(true);
  $('stage').textContent = '正在启动…';
  $('pct').textContent = '0%';
  $('fill').style.width = '0%';
  $('log').innerHTML = '';
  $('log').dataset.empty = '0';
  try {
    const response = await fetch('/api/action', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({action, profile, password: $('dev-password').value})
    });
    const data = await response.json();
    if (!data.ok) {
      setBusy(false);
      appendLog(`错误：${data.message}`);
      $('stage').textContent = '错误';
      return;
    }
    appendLog(data.message || '操作已启动。');
    if (action === 'open') setBusy(false);
  } catch (error) {
    setBusy(false);
    appendLog(`错误：${error}`);
  }
}

function askConfirm(action) {
  const profile = $('profile').value;
  const copy = {
    fresh: `将删除本地库中的全部业务和税控数据，并重建“${profile}”演示数据。管理员、员工账号、系统设置、分类和单位会保留，密码不变。`,
    reset: '将删除本地库中的全部业务和税控数据，不重建。管理员、员工账号、系统设置、分类和单位会保留。',
    seed: `将删除当前数据并注入“${profile}”演示数据；账号密码不变。`,
    accounts: '将把所有管理员和员工账号的密码重置为输入框中的值，旧登录立即失效；业务数据不变。',
  };
  if (!copy[action]) { runAction(action); return; }
  state.pending = action;
  $('modal-title').textContent = action === 'reset' ? '清空业务与税控' : (action === 'accounts' ? '重置账号密码' : '重建演示数据');
  $('modal-text').textContent = copy[action];
  $('modal').classList.add('show');
}

document.querySelectorAll('button[data-action]').forEach((button) => {
  button.addEventListener('click', () => {
    const action = button.dataset.action;
    if (['fresh', 'reset', 'seed', 'accounts'].includes(action)) askConfirm(action);
    else runAction(action);
  });
});
$('modal-cancel').addEventListener('click', () => { $('modal').classList.remove('show'); state.pending = null; });
$('modal-ok').addEventListener('click', () => {
  const action = state.pending;
  $('modal').classList.remove('show');
  state.pending = null;
  if (action) runAction(action);
});

const source = new EventSource('/api/events');
source.addEventListener('hello', (event) => {
  const data = JSON.parse(event.data);
  updateJob(data.job);
  (data.logs || []).forEach(appendLog);
});
source.addEventListener('stage', (event) => {
  const data = JSON.parse(event.data);
  $('stage').textContent = data.stage || '';
  $('pct').textContent = `${Math.round(data.percent || 0)}%`;
  $('fill').style.width = `${Math.max(0, Math.min(100, data.percent || 0))}%`;
});
source.addEventListener('job', (event) => updateJob(JSON.parse(event.data)));
source.addEventListener('log', (event) => appendLog(JSON.parse(event.data).line));
source.onerror = () => { /* EventSource reintenta solo */ };
setInterval(refreshStatus, 4000);
refreshStatus();
</script>
</body>
</html>
'''


class Handler(BaseHTTPRequestHandler):
    server_version = "NovaDevConsole/1.0"

    def log_message(self, fmt: str, *args) -> None:
        # No llenar la terminal con cada request; sólo errores.
        if args and str(args[1]).startswith(("4", "5")):
            super().log_message(fmt, *args)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/status":
            _json(self, status_payload())
            return
        if parsed.path == "/api/events":
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
            client: queue.Queue = queue.Queue(maxsize=300)
            with CLIENTS_LOCK:
                CLIENTS.add(client)
            try:
                snapshot = snapshot_job()
                self._sse({"type": "hello", "job": snapshot, "logs": snapshot["logs"][-80:]})
                while True:
                    try:
                        event = client.get(timeout=15)
                        self._sse(event)
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                with CLIENTS_LOCK:
                    CLIENTS.discard(client)
            return
        _json(self, {"error": "not found"}, 404)

    def do_POST(self) -> None:
        if urlparse(self.path).path != "/api/action":
            _json(self, {"ok": False, "message": "not found"}, 404)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length) or b"{}")
            action = str(payload.get("action", ""))
            profile = str(payload.get("profile", "demo"))
            password = payload.get("password")
            ok, message = start_job(action, profile, str(password) if password else None)
            _json(self, {"ok": ok, "message": message, "job": snapshot_job()}, 200 if ok else 400)
        except Exception as exc:
            _json(self, {"ok": False, "message": str(exc)}, 500)

    def _sse(self, payload: dict) -> None:
        event = payload.get("type", "message")
        data = json.dumps(payload, ensure_ascii=False)
        self.wfile.write(f"event: {event}\ndata: {data}\n\n".encode("utf-8"))
        self.wfile.flush()


def main() -> int:
    os.chdir(ROOT)
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}"
    print(f"NOVA DEV Console: {url}")
    threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n正在关闭控制台...")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
