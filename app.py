# ============================================================================
# ADIMA — Autonomous Digital Infrastructure Migration Architect
# Single-file Streamlit sandbox. Simulation only: no real cloud calls, ever.
# Field rules in force:
#   1) Begin and finish in an isolated sandbox.
#   2) Log every agent action (hash-chained, append-only).
#   3) Rollback after writes reach the target requires REVERSE REPLICATION,
#      never a snapshot alone. (REQ-RB-07, proven by T-RB-07)
# ============================================================================
import html
import json
import math
import random
import time
import hashlib
from datetime import datetime, timezone, timedelta

import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

# ----------------------------------------------------------------------------
# Palette — mission-control hues derived from the subject:
# source cloud (cyan) -> replication stream (blue) -> target cloud (violet),
# with semantic success/warn/danger and warm/cool neutrals.
# ----------------------------------------------------------------------------
P = {
    "bg": "#05070d", "surf": "#0b1222", "surf2": "#111a30", "line": "#223052",
    "txt": "#e8eefb", "mut": "#93a4c3",
    "ind": "#6366f1", "vio": "#a855f7", "mag": "#d946ef", "cya": "#22d3ee",
    "blu": "#3b82f6", "grn": "#34d399", "lim": "#a3e635", "amb": "#fbbf24",
    "red": "#f43f5e", "ora": "#fb923c", "tea": "#2dd4bf",
}
STRAT_COLOR = {"agent": P["vio"], "manual": P["amb"], "bigbang": P["red"]}
DB_HUES = [P["cya"], P["vio"], P["amb"], P["grn"], P["mag"], P["ora"], P["blu"]]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap');
:root{
  --bg:#05070d; --surf:#0b1222; --surf2:#111a30; --line:#223052;
  --txt:#e8eefb; --mut:#93a4c3; --ind:#6366f1; --vio:#a855f7; --mag:#d946ef;
  --cya:#22d3ee; --blu:#3b82f6; --grn:#34d399; --amb:#fbbf24; --red:#f43f5e;
}
html,body,[data-testid="stAppViewContainer"]{font-family:'Space Grotesk',sans-serif;color:var(--txt);}
[data-testid="stAppViewContainer"]{
  background:
    radial-gradient(900px 520px at 12% -8%, rgba(99,102,241,.22), transparent 60%),
    radial-gradient(820px 560px at 92% 108%, rgba(34,211,238,.14), transparent 60%),
    radial-gradient(700px 420px at 74% 12%, rgba(217,70,239,.10), transparent 60%),
    repeating-linear-gradient(0deg, rgba(148,163,184,.045) 0 1px, transparent 1px 64px),
    repeating-linear-gradient(90deg, rgba(148,163,184,.045) 0 1px, transparent 1px 64px),
    var(--bg);
  background-attachment: fixed;
}
[data-testid="stAppViewContainer"]::before{
  content:""; position:fixed; inset:0; pointer-events:none; opacity:.28; mix-blend-mode:soft-light;
  background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='140' height='140'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/></filter><rect width='140' height='140' filter='url(%23n)' opacity='0.5'/></svg>");
}
[data-testid="stHeader"]{background:transparent;}
#MainMenu, footer {visibility:hidden;}
.block-container{padding-top:1.1rem; padding-bottom:2rem; max-width:1500px;}
section[data-testid="stSidebar"]{
  background:linear-gradient(180deg,#0a0f1e,#0c1226 55%,#0a0f1e);
  border-right:1px solid var(--line);
}
section[data-testid="stSidebar"] *{color:var(--txt);}
::-webkit-scrollbar{width:10px;height:10px;}
::-webkit-scrollbar-track{background:#0a101f;}
::-webkit-scrollbar-thumb{background:linear-gradient(180deg,var(--cya),var(--ind),var(--vio));border-radius:8px;border:2px solid #0a101f;}
::-webkit-scrollbar-thumb:hover{background:linear-gradient(180deg,#67e8f9,#818cf8,#c084fc);}
*{scrollbar-width:thin;scrollbar-color:#5b6cff #0a101f;}
h1,h2,h3{color:var(--txt);letter-spacing:.2px;}
.card{background:linear-gradient(160deg,rgba(21,30,54,.94),rgba(11,17,33,.96));
  border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin-bottom:12px;
  box-shadow:0 12px 32px rgba(2,6,18,.55);}
.card h4{margin:0 0 8px 0;font-size:12px;letter-spacing:1.6px;text-transform:uppercase;color:var(--mut);}
[data-testid="stVerticalBlockBorderWrapper"]{
  background:linear-gradient(160deg,rgba(21,30,54,.9),rgba(11,17,33,.94));
  border:1px solid var(--line)!important;border-radius:16px!important;
  box-shadow:0 12px 32px rgba(2,6,18,.5);}
.hdr{display:flex;align-items:center;gap:16px;padding:14px 18px;margin-bottom:12px;
  border:1px solid var(--line);border-radius:18px;
  background:linear-gradient(100deg,rgba(99,102,241,.16),rgba(11,17,33,.92) 38%,rgba(34,211,238,.10) 78%,rgba(217,70,239,.14));}
.hdr .logo{width:46px;height:46px;flex:0 0 46px;}
.hdr .title{font-size:21px;font-weight:700;line-height:1.05;}
.hdr .sub{font-size:11.5px;color:var(--mut);letter-spacing:.6px;}
.badge{display:inline-block;padding:3px 10px;border-radius:999px;font-size:10.5px;font-weight:600;
  letter-spacing:1.2px;border:1px solid;}
.b-sand{color:#a5f3fc;border-color:#155e75;background:rgba(34,211,238,.10);}
.b-live{color:#bbf7d0;border-color:#166534;background:rgba(52,211,153,.12);}
.b-halt{color:#fecdd3;border-color:#9f1239;background:rgba(244,63,94,.14);}
.b-rep{color:#f5d0fe;border-color:#86198f;background:rgba(217,70,239,.12);}
.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;vertical-align:1px;}
.pulse{animation:pu 1.4s ease-in-out infinite;}
@keyframes pu{0%,100%{opacity:1;box-shadow:0 0 0 0 rgba(52,211,153,.5);}50%{opacity:.55;box-shadow:0 0 0 6px rgba(52,211,153,0);}}
.clock{font-family:'JetBrains Mono',monospace;font-size:17px;color:#a5f3fc;}
.chip{display:inline-block;padding:2px 9px;border-radius:999px;font-size:10px;font-weight:700;letter-spacing:1px;}
.c-ok{background:rgba(52,211,153,.14);color:#6ee7b7;border:1px solid rgba(52,211,153,.4);}
.c-run{background:rgba(34,211,238,.13);color:#67e8f9;border:1px solid rgba(34,211,238,.4);}
.c-warn{background:rgba(251,191,36,.13);color:#fcd34d;border:1px solid rgba(251,191,36,.4);}
.c-err{background:rgba(244,63,94,.14);color:#fda4af;border:1px solid rgba(244,63,94,.45);}
.c-info{background:rgba(59,130,246,.14);color:#93c5fd;border:1px solid rgba(59,130,246,.4);}
.c-mut{background:rgba(147,164,195,.10);color:#aebcd8;border:1px solid rgba(147,164,195,.3);}
.c-vio{background:rgba(168,85,247,.14);color:#d8b4fe;border:1px solid rgba(168,85,247,.4);}
.mgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:10px;margin-bottom:12px;}
.mcard{border:1px solid var(--line);border-left:3px solid var(--ind);border-radius:14px;padding:10px 12px;
  background:linear-gradient(160deg,rgba(21,30,54,.92),rgba(11,17,33,.95));transition:transform .15s ease, border-color .15s;}
.mcard:hover{transform:translateY(-2px);border-color:#3b4f83;}
.mcard .l{font-size:10px;letter-spacing:1.4px;text-transform:uppercase;color:var(--mut);}
.mcard .v{font-family:'JetBrains Mono',monospace;font-size:23px;font-weight:600;margin:3px 0 2px;}
.mcard .s{font-size:11px;color:var(--mut);margin-bottom:5px;}
.tbl{width:100%;border-collapse:collapse;font-size:12px;}
.tbl th{font-size:10px;letter-spacing:1.3px;text-transform:uppercase;color:var(--mut);text-align:left;
  padding:6px 8px;border-bottom:1px solid var(--line);}
.tbl td{padding:6px 8px;border-bottom:1px solid rgba(34,48,82,.55);vertical-align:top;}
.tbl tr:hover td{background:rgba(99,102,241,.06);}
.mono{font-family:'JetBrains Mono',monospace;}
.audit{max-height:270px;overflow-y:auto;font-family:'JetBrains Mono',monospace;font-size:10.6px;line-height:1.75;
  padding-right:6px;}
.audit .t{color:#7d90b5;} .audit .h{color:#5b6e93;}
.modrow{display:flex;align-items:center;gap:8px;padding:5px 2px;border-bottom:1px dashed rgba(34,48,82,.6);font-size:12px;}
.modrow .nm{flex:1;} .modrow .st{font-size:10px;font-weight:700;letter-spacing:1px;}
.modrow .dt{color:var(--mut);font-size:10.5px;max-width:150px;text-align:right;}
.confbar{height:9px;border-radius:6px;background:#131c33;overflow:hidden;border:1px solid var(--line);}
.confbar>div{height:100%;background:linear-gradient(90deg,var(--red),var(--amb) 45%,var(--grn) 75%,var(--cya));}
.ev{display:inline-block;margin:2px 3px 2px 0;padding:2px 8px;border-radius:6px;font-size:10px;
  font-family:'JetBrains Mono',monospace;background:rgba(59,130,246,.12);border:1px solid rgba(59,130,246,.35);color:#93c5fd;}
.alert{border:1px solid rgba(251,191,36,.5);background:rgba(251,191,36,.08);border-radius:12px;
  padding:9px 13px;margin-bottom:10px;font-size:12.5px;color:#fde68a;}
.alert.red{border-color:rgba(244,63,94,.55);background:rgba(244,63,94,.09);color:#fecdd3;}
.alert.grn{border-color:rgba(52,211,153,.5);background:rgba(52,211,153,.08);color:#a7f3d0;}
[data-testid="stRadio"] [role="radiogroup"]{gap:6px;flex-wrap:wrap;}
[data-testid="stRadio"] [role="radiogroup"] label{
  background:#101a30;border:1px solid var(--line);border-radius:999px;padding:5px 14px;margin:0;transition:all .15s;}
[data-testid="stRadio"] [role="radiogroup"] label:has(input:checked){
  background:linear-gradient(90deg,rgba(99,102,241,.35),rgba(34,211,238,.25));border-color:#4f5fd8;}
[data-testid="stRadio"] [role="radiogroup"] label p{font-size:12.5px;font-weight:600;}
.stButton>button{border-radius:11px;border:1px solid #2c3d68;background:#121c34;color:var(--txt);
  font-weight:600;font-size:13px;transition:all .15s;}
.stButton>button:hover{border-color:var(--cya);color:#a5f3fc;box-shadow:0 0 14px rgba(34,211,238,.25);}
.stButton>button[kind="primary"]{background:linear-gradient(90deg,#4f46e5,#0891b2);border:0;color:#fff;}
.stButton>button[kind="primary"]:hover{box-shadow:0 0 18px rgba(99,102,241,.5);color:#fff;}
.stDownloadButton>button{border-radius:11px;border:1px solid #2c3d68;background:#121c34;color:var(--txt);font-weight:600;}
[data-testid="stSlider"] [role="slider"]{background:var(--cya);border-color:var(--cya);box-shadow:0 0 8px rgba(34,211,238,.6);}
[data-testid="stToggle"] input:checked+div{background:linear-gradient(90deg,var(--ind),var(--cya))!important;}
[data-testid="stSelectbox"] div[data-baseweb="select"]>div{background:#101a30;border-color:#2c3d68;border-radius:11px;}
[data-testid="stNumberInput"] input{background:#101a30;border-color:#2c3d68;color:var(--txt);}
pre.testout{background:#080d1a;border:1px solid var(--line);border-radius:12px;padding:12px 14px;
  font-family:'JetBrains Mono',monospace;font-size:11px;line-height:1.7;color:#c9d6ee;overflow-x:auto;}
.sb-h{font-size:10.5px;letter-spacing:1.8px;text-transform:uppercase;color:#8fa3c8;margin:14px 0 4px;
  border-bottom:1px solid var(--line);padding-bottom:4px;}
.foot{color:#6d80a5;font-size:11px;text-align:center;margin-top:16px;letter-spacing:.4px;}
button:focus-visible, input:focus-visible, [role="slider"]:focus-visible{outline:2px solid var(--cya)!important;outline-offset:2px;}
</style>
"""

# ============================================================================
# DATA CONTRACTS — versioned, strict, extra-forbidden, hash-sealed envelopes
# ============================================================================
SCHEMA_VER = "1.2.0"
NOW = datetime.now(timezone.utc)

def canon(d):
    return json.dumps(d, sort_keys=True, separators=(",", ":"), default=str)

def sha(d):
    return hashlib.sha256(canon(d).encode()).hexdigest()

class Envelope(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    id: str = Field(min_length=3, max_length=80)
    source: str = Field(min_length=2, max_length=60)
    event_time: datetime
    ingest_time: datetime
    confidence: float = Field(ge=0.0, le=1.0)
    units: str
    schema_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("event_time", "ingest_time")
    @classmethod
    def _utc(cls, v):
        if v.tzinfo is None or v.utcoffset() != timedelta(0):
            raise ValueError("E_TZ: timestamps must be UTC")
        return v

    @model_validator(mode="after")
    def _order_hash(self):
        if self.ingest_time < self.event_time:
            raise ValueError("E_ORDER: ingest before event")
        if self.schema_version != SCHEMA_VER:
            raise ValueError("E_VERSION: unsupported schema version")
        d = self.model_dump(mode="json")
        d.pop("content_hash")
        if sha(d) != self.content_hash:
            raise ValueError("E_HASH: content hash mismatch")
        return self

class ServiceRecord(Envelope):
    units: str = Field(pattern=r"^GB\|writes/s$")
    name: str = Field(min_length=2, max_length=60)
    kind: str = Field(pattern=r"^(api|edge|db|cache|queue|store|worker|index)$")
    size_gb: float = Field(gt=0.0, le=100000.0)
    writes_per_s: float = Field(ge=0.0, le=1000000.0)
    criticality: int = Field(ge=1, le=5)
    deps: list[str]

class ConfigRecord(Envelope):
    units: str = Field(pattern=r"^bytes$")
    path: str = Field(min_length=1, max_length=200)
    fmt: str = Field(pattern=r"^(yaml|json|toml|env)$")
    size_bytes: int = Field(ge=0, le=5000000)
    secret_scan: str = Field(pattern=r"^(clean|flagged)$")

class TopologyRecord(Envelope):
    units: str = Field(pattern=r"^ms\|Mbps$")
    src: str
    dst: str
    proto: str = Field(pattern=r"^(tcp|udp|http|grpc)$")
    port: int = Field(ge=1, le=65535)
    latency_ms: float = Field(ge=0.0, le=5000.0)
    bandwidth_mbps: float = Field(gt=0.0, le=1000000.0)

class TraceRecord(Envelope):
    units: str = Field(pattern=r"^ms$")
    trace_id: str = Field(min_length=6)
    src: str
    dst: str
    dur_ms: float = Field(ge=0.0, le=600000.0)
    status_code: int = Field(ge=100, le=599)
    sampled: bool

class PriceRecord(Envelope):
    units: str = Field(pattern=r"^USD/unit$")
    provider: str
    sku: str
    unit: str = Field(pattern=r"^(GB-hour|GB-egress|vCPU-hour|instance-hour)$")
    price: float = Field(ge=0.0, le=10000.0)
    currency: str = Field(pattern=r"^USD$")

def seal(cls, rid, **payload):
    d = dict(id=rid, source="fixture-generator", event_time=NOW - timedelta(seconds=60),
             ingest_time=NOW, confidence=0.97, schema_version=SCHEMA_VER, **payload)
    d["content_hash"] = sha({k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in d.items()})
    return d

def err_code(exc: ValidationError):
    e = exc.errors()[0]
    t = e["type"]
    if t == "missing": return "E_MISSING"
    if t == "extra_forbidden": return "E_EXTRA"
    if t.startswith(("greater_than", "less_than")): return "E_RANGE"
    if t in ("string_pattern_match",): return "E_MALFORMED"
    if t.endswith("_type") or t == "literal_error": return "E_TYPE"
    if t.startswith("datetime"): return "E_TIME"
    if t == "value_error":
        m = str(e.get("ctx", {}).get("error", ""))
        for code in ("E_HASH", "E_TZ", "E_ORDER", "E_VERSION"):
            if code in m: return code
    return "E_SCHEMA"

def build_fixtures():
    """One valid + three invalid fixtures per model, each with its own error code."""
    fx = []
    valids = {
        ServiceRecord: dict(units="GB|writes/s", name="ledger-db", kind="db", size_gb=120.0,
                            writes_per_s=260.0, criticality=5, deps=[]),
        ConfigRecord: dict(units="bytes", path="/etc/orders/app.yaml", fmt="yaml",
                           size_bytes=2048, secret_scan="clean"),
        TopologyRecord: dict(units="ms|Mbps", src="orders-api", dst="ledger-db", proto="tcp",
                             port=5432, latency_ms=1.8, bandwidth_mbps=10000.0),
        TraceRecord: dict(units="ms", trace_id="tr-9f2c81a4", src="payments-core",
                          dst="fraud-scoring", dur_ms=12.4, status_code=200, sampled=True),
        PriceRecord: dict(units="USD/unit", provider="target-cloud", sku="egress-standard",
                          unit="GB-egress", price=0.085, currency="USD"),
    }
    for i, (cls, payload) in enumerate(valids.items()):
        rid = f"rec-{cls.__name__[:4].lower()}-{i:02d}"
        good = seal(cls, rid, **payload)
        fx.append((cls, f"{rid}-valid", good, None))
        miss = dict(good); miss.pop("units")
        fx.append((cls, f"{rid}-missing-units", miss, "E_MISSING"))
        bad = dict(good)
        range_field = {ServiceRecord: ("size_gb", -5.0), ConfigRecord: ("size_bytes", -1),
                       TopologyRecord: ("port", 70000), TraceRecord: ("dur_ms", -3.0),
                       PriceRecord: ("price", -1.0)}[cls]
        bad[range_field[0]] = range_field[1]
        bad["content_hash"] = sha({k: (v.isoformat() if isinstance(v, datetime) else v)
                                   for k, v in bad.items() if k != "content_hash"})
        fx.append((cls, f"{rid}-out-of-range", bad, "E_RANGE"))
        tamper = dict(good)
        tamper["confidence"] = 0.99  # mutated after sealing -> hash mismatch
        fx.append((cls, f"{rid}-tampered-hash", tamper, "E_HASH"))
    return fx

def ingest_records(raw_dicts):
    """Collection-level validation: duplicates, staleness, contradictions, quarantine."""
    accepted, quarantine, seen = [], [], {}
    newest = max((r.get("event_time", NOW) for r in raw_dicts
                  if isinstance(r.get("event_time"), datetime)), default=NOW)
    for r in raw_dicts:
        rid = r.get("id", "?")
        try:
            if isinstance(r.get("event_time"), datetime) and (newest - r["event_time"]).total_seconds() > 900:
                quarantine.append(("E_STALE", rid, "event older than freshness window (900 s)")); continue
            if rid in seen:
                if seen[rid] == r.get("content_hash"):
                    quarantine.append(("E_DUP", rid, "duplicate delivery suppressed")); continue
                quarantine.append(("E_CONFLICT", rid, "same id, contradictory content")); continue
            obj = ServiceRecord(**r)
            seen[rid] = obj.content_hash
            accepted.append(obj)
        except ValidationError as ex:
            quarantine.append((err_code(ex), rid, ex.errors()[0]["msg"][:70]))
        except TypeError:
            quarantine.append(("E_TYPE", rid, "malformed record structure"))
    return accepted, quarantine

# ----------------------------------------------------------------------------
# Shared policy predicates — the SAME functions the live engine calls.
# ----------------------------------------------------------------------------
def rollback_gate(writes_reached_target, reverse_armed, reverse_ready):
    """REQ-RB-07: snapshot-only rollback is forbidden once writes hit the target."""
    if not writes_reached_target:
        return "noop", "Source is still authoritative — nothing to roll back."
    if not reverse_armed:
        return "blocked", "BLOCKED (REQ-RB-07): writes reached target; a snapshot alone would lose them. Reverse replication required."
    if not reverse_ready:
        return "wait", "Reverse CDC is catching up — rollback deferred until lag converges."
    return "allow", "Reverse replication healthy — failback preserves every write."

def approval_valid(approval, action, now_t):
    if approval is None: return False, "no approval"
    if approval["hash"] != sha(action)[:16]: return False, "action changed since approval — void"
    if now_t > approval["expires"]: return False, "approval expired — void"
    return True, "ok"

def policy_checkpoint(wave):
    if not wave.get("checkpoint_id"):
        raise RuntimeError("E_POLICY: wave start refused — checkpoint missing (hard rule)")
    return True

def executor_guard(mode):
    if mode != "sandbox":
        raise RuntimeError("E_SANDBOX: executor refuses non-sandbox mode — fail closed")
    return True

def tarjan_scc(nodes, edges):
    idx, low, on, stack, out = {}, {}, set(), [], []
    ctr = [0]
    adj = {n: [] for n in nodes}
    for a, b in edges:
        if a in adj and b in adj: adj[a].append(b)
    def visit(v):
        idx[v] = low[v] = ctr[0]; ctr[0] += 1
        stack.append(v); on.add(v)
        for w in adj[v]:
            if w not in idx:
                visit(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], idx[w])
        if low[v] == idx[v]:
            comp = []
            while True:
                w = stack.pop(); on.discard(w); comp.append(w)
                if w == v: break
            out.append(comp)
    for n in nodes:
        if n not in idx: visit(n)
    return out

# ============================================================================
# SELF-TESTS — executed for real at startup; output shown in Contracts tab.
# ============================================================================
def run_self_tests():
    t0 = time.perf_counter()
    rows, lines = [], []
    def check(tid, name, fn):
        try:
            detail = fn()
            rows.append((tid, name, "PASS", detail)); lines.append(f"{tid}  {name:<38} PASS   {detail}")
        except Exception as ex:
            rows.append((tid, name, "FAIL", str(ex)[:90])); lines.append(f"{tid}  {name:<38} FAIL   {ex}")
    rng = random.Random(11)

    def t_env():
        fx = build_fixtures(); bad = 0
        for cls, fid, data, expect in fx:
            try:
                cls(**data); got = None
            except ValidationError as ex:
                got = err_code(ex)
            if got != expect: bad += 1
        assert bad == 0, f"{bad} fixtures misclassified"
        return f"{len(fx)} fixtures, every invalid rejected with its exact code"
    check("T-ENV-01", "fixtures reject with specific codes", t_env)

    def t_round():
        for i in range(40):
            r = ServiceRecord(**seal(ServiceRecord, f"prop-{i:03d}", units="GB|writes/s",
                name=f"svc-{i}", kind="db", size_gb=round(rng.uniform(1, 900), 2),
                writes_per_s=round(rng.uniform(0, 900), 2), criticality=rng.randint(1, 5), deps=[]))
            assert ServiceRecord.model_validate_json(r.model_dump_json()) == r
        return "40/40 serialize→parse round-trips lost nothing"
    check("T-PROP-02", "schema round-trip property (40 cases)", t_round)

    def t_corrupt():
        rejected = 0
        for i in range(40):
            d = seal(ServiceRecord, f"cor-{i:03d}", units="GB|writes/s", name=f"svc-{i}", kind="db",
                     size_gb=50.0, writes_per_s=10.0, criticality=3, deps=[])
            field = rng.choice(["size_gb", "criticality", "kind", "confidence"])
            d[field] = rng.choice(["corrupted", -99, 9.5, None])
            try:
                ServiceRecord(**d)
            except ValidationError:
                rejected += 1
        assert rejected == 40, f"{40 - rejected} corruptions slipped through"
        return "40/40 random corruptions rejected — none usable silently"
    check("T-PROP-03", "corruption rejected or quarantined", t_corrupt)

    def t_ingest():
        good = seal(ServiceRecord, "ing-a", units="GB|writes/s", name="ok-db", kind="db",
                    size_gb=10.0, writes_per_s=5.0, criticality=2, deps=[])
        stale = seal(ServiceRecord, "ing-b", units="GB|writes/s", name="old-db", kind="db",
                     size_gb=10.0, writes_per_s=5.0, criticality=2, deps=[])
        stale["event_time"] = NOW - timedelta(seconds=3600)
        stale["content_hash"] = sha({k: (v.isoformat() if isinstance(v, datetime) else v)
                                     for k, v in stale.items() if k != "content_hash"})
        conflict = dict(good); conflict["name"] = "evil-twin"
        conflict["content_hash"] = sha({k: (v.isoformat() if isinstance(v, datetime) else v)
                                        for k, v in conflict.items() if k != "content_hash"})
        malformed = dict(good); malformed["id"] = "ing-d"; malformed["size_gb"] = "huge"
        acc, q = ingest_records([good, dict(good), stale, conflict, malformed])
        codes = sorted(c for c, _, _ in q)
        assert len(acc) == 1 and codes == ["E_CONFLICT", "E_DUP", "E_STALE", "E_TYPE"], codes
        return "dup/stale/conflict/malformed → quarantined; 1 accepted"
    check("T-ING-04", "quarantine: dup, stale, conflict, type", t_ingest)

    def t_replay():
        state, applied = {"v": 0}, set()
        def apply(ev):
            if ev["idem"] in applied: return False
            applied.add(ev["idem"]); state["v"] += 1; return True
        e1, e2 = {"idem": "k1"}, {"idem": "k2"}
        apply(e1); apply(e1); apply(e2); apply(e1)  # duplicate + out-of-order redelivery
        assert state["v"] == 2, "state changed more than once per event"
        return "duplicate + out-of-order delivery changed state exactly once each"
    check("T-RPL-05", "idempotent replay / dedupe", t_replay)

    def t_trap():
        assert rollback_gate(False, False, False)[0] == "noop"
        assert rollback_gate(True, False, False)[0] == "blocked"
        assert rollback_gate(True, True, False)[0] == "wait"
        assert rollback_gate(True, True, True)[0] == "allow"
        return "snapshot-only rollback BLOCKED after target writes; reverse path allowed"
    check("T-RB-07", "THE TRAP: reverse replication required", t_trap)

    def t_appr():
        action = {"type": "cutover", "wave": 2, "plan": "v1"}
        ap = {"hash": sha(action)[:16], "expires": 100.0}
        assert approval_valid(ap, action, 50.0)[0]
        action["plan"] = "v2"
        assert not approval_valid(ap, action, 50.0)[0]
        assert not approval_valid({"hash": sha(action)[:16], "expires": 10.0}, action, 50.0)[0]
        return "changed action voids approval; expired approval voids"
    check("T-APR-08", "approval bound to exact action hash", t_appr)

    def t_chk():
        try:
            policy_checkpoint({"checkpoint_id": None}); raise AssertionError("wave started without checkpoint")
        except RuntimeError:
            pass
        assert policy_checkpoint({"checkpoint_id": "chk-1"})
        return "wave start without checkpoint raises E_POLICY"
    check("T-CHK-09", "checkpoint before every wave", t_chk)

    def t_sand():
        try:
            executor_guard("live"); raise AssertionError("live mode was permitted")
        except RuntimeError:
            pass
        assert executor_guard("sandbox")
        return "executor fails closed outside sandbox"
    check("T-ISO-10", "sandbox isolation, fail closed", t_sand)

    def t_scc():
        nodes = ["ord", "pay", "fraud", "ledger", "auth"]
        edges = [("ord", "pay"), ("pay", "fraud"), ("fraud", "ord"), ("pay", "ledger")]
        comps = tarjan_scc(nodes, edges)
        cyc = [c for c in comps if len(c) > 1]
        assert len(cyc) == 1 and set(cyc[0]) == {"ord", "pay", "fraud"}
        return "cycle {orders,payments,fraud} detected → must co-migrate in one wave"
    check("T-SCC-11", "SCC grouping detects atomic cycle", t_scc)

    dt = time.perf_counter() - t0
    passed = sum(1 for r in rows if r[2] == "PASS")
    lines.append(""); lines.append(f"{passed} passed, {len(rows)-passed} failed in {dt:.3f}s  (mode: sandbox, seed: 11)")
    return {"rows": rows, "output": "\n".join(lines), "passed": passed,
            "total": len(rows), "secs": dt, "fixtures": build_fixtures()}

# ============================================================================
# SEEDED ESTATE CATALOG
# ============================================================================
def catalog():
    C = [
        # id, name, kind, size_gb, writes/s, crit, deps, x, y, team
        ("edge",  "edge-gateway",   "edge",   2.0,   0.0, 5, ["auth","cat","ord","srch"], .50,.95,"platform"),
        ("auth",  "auth-api",       "api",    2.0,   0.0, 5, ["users","sess"],            .17,.78,"identity"),
        ("cat",   "catalog-api",    "api",    2.0,   0.0, 4, ["catdb","media"],           .42,.78,"commerce"),
        ("srch",  "search-index",   "index", 40.0,  25.0, 3, ["catdb"],                   .63,.78,"discovery"),
        ("ord",   "orders-api",     "api",    2.0,   0.0, 5, ["inv","pay","orddb"],       .82,.78,"orders"),
        ("users", "user-db",        "db",    60.0, 140.0, 5, [],                          .07,.55,"identity"),
        ("sess",  "session-cache",  "cache",  8.0, 600.0, 4, [],                          .23,.55,"identity"),
        ("catdb", "catalog-db",     "db",   110.0,  60.0, 4, [],                          .40,.55,"commerce"),
        ("media", "media-store",    "store",420.0,   4.0, 3, [],                          .55,.55,"commerce"),
        ("orddb", "orders-db",      "db",    70.0, 210.0, 5, [],                          .73,.55,"orders"),
        ("inv",   "inventory-db",   "db",    45.0, 120.0, 4, [],                          .90,.55,"orders"),
        ("pay",   "payments-core",  "api",    2.0,   0.0, 5, ["ledger","fraud"],          .86,.34,"payments"),
        ("fraud", "fraud-scoring",  "api",    2.0,   0.0, 5, ["ord"],                     .70,.19,"risk"),
        ("ledger","ledger-db",      "db",   120.0, 260.0, 5, [],                          .54,.32,"payments"),
        ("queue", "event-queue",    "queue", 12.0, 300.0, 4, [],                          .30,.32,"platform"),
        ("notif", "notifications",  "worker", 2.0,   0.0, 2, ["queue"],                   .14,.19,"growth"),
        ("etl",   "analytics-etl",  "worker", 2.0,   0.0, 2, ["orddb","ledger"],          .40,.13,"data"),
    ]
    return {c[0]: dict(id=c[0], name=c[1], kind=c[2], size=c[3], wps=c[4], crit=c[5],
                       deps=list(c[6]), x=c[7], y=c[8], team=c[9]) for c in C}

HIDDEN = {
    "feat":   dict(id="feat", name="feature-store", kind="api", size=30.0, wps=35.0, crit=4,
                   deps=["featdb"], x=.93, y=.16, team="risk"),
    "featdb": dict(id="featdb", name="feature-db", kind="db", size=25.0, wps=20.0, crit=4,
                   deps=[], x=1.02, y=.32, team="risk"),
}
SCENARIOS = {
    "normal": "Normal — steady-state estate",
    "adv1":   "ADV-1 · hidden runtime dependency",
    "adv2":   "ADV-2 · CDC lag never converges",
    "adv3":   "ADV-3 · price change mid-plan",
}
STRATS = {"agent": "Agent-planned (SCC + CDC gates)", "manual": "Manual topological waves",
          "bigbang": "Big-bang move"}
MODULES = [("disc","discovery"),("dep","dependency mapper"),("prof","workload profiler"),
           ("plan","wave planner"),("cost","cost estimator"),("val","validator"),
           ("rb","rollback controller")]
CDC_KINDS = {"db", "queue", "index"}
PRICE_V1 = dict(egress=0.085, src_hr=42.0, tgt_hr=38.0, commit=120.0, repl_hr=6.0)
PRICE_V2 = dict(egress=0.110, src_hr=42.0, tgt_hr=52.4, commit=166.0, repl_hr=6.0)  # +38% compute

# ============================================================================
# SIMULATION ENGINE — deterministic, seeded, sandbox-only, fully audited.
# ============================================================================
class Engine:
    def __init__(self, cfg):
        self.cfg = dict(cfg)
        self.rng = random.Random(cfg["seed"])
        self.t = 0.0
        self.phase = "DISCOVERY"
        self.phase_end = 8.0
        self.run_id = f"RUN-{cfg['seed']:04d}-{cfg['strategy'][:3].upper()}-{cfg['scenario'].upper()}-{cfg['nonce']}"
        self.cat = catalog()
        self.scenario = cfg["scenario"]; self.twin = cfg["twin"]; self.strategy = cfg["strategy"]
        self.adv1 = self.scenario == "adv1"; self.adv2 = self.scenario == "adv2"; self.adv3 = self.scenario == "adv3"
        self.svc = {i: dict(loc="source", st="running", prog=0.0, lag=0.0, dt_s=0.0,
                            frozen_at=None, retries=0, wave=None) for i in self.cat}
        self.hidden_present = self.adv1 and not self.twin
        self.hidden_revealed = False; self.hidden_resolved = self.adv1 and self.twin
        self.declared_edges = {(a, b) for a, s in self.cat.items() for b in s["deps"]}
        self.found_edges = set(self.declared_edges)
        self.oracle_edges = set(self.declared_edges)
        if self.adv1:
            if self.twin: self.oracle_edges.add(("fraud", "catdb"))
            else: self.oracle_edges |= {("fraud", "feat"), ("feat", "featdb")}
        self.recall = None
        self.waves = []; self.wi = 0
        self.modules = {k: dict(state="idle", detail="—", ms=0) for k, _ in MODULES}
        self.events = []; self.seq = 0; self.last_hash = "GENESIS"; self.idem = set()
        self.telemetry = []; self.tele_next = 0.0
        self.cost = dict(locked=None, actual=0.0, ledger=[], egress_gb=0.0, sheet=1,
                         commit_paid=False, egress_factor=1.0, replan=False)
        self.decision = dict(status="running", conf=0.90, reason="Discovery in progress.",
                             evidence=["EV-DSC-01"], assumptions=["Sandbox link ≈ 10 Gbps",
                             "Price sheet v1 current", "Traces sampled last 15 min"])
        self.esc = []; self.incidents = []; self.toasts = []
        self.pending = None; self.approvals = []; self.voided = 0; self.plan_version = 1
        self.writes_target = False; self.writes_since = 0.0
        self.rev = dict(armed=False, lag=0.0, ready=False)
        self.rb = dict(attempts=0, ok=0, blocked=0, msg=None)
        self.rb_active = None
        self.killed = False; self.done = False; self.stored = False; self.outcome = None
        self.quota_block = False; self.quota_since = 0.0
        self.inject_queue = []
        self.surge_at = None; self.surge_mult = 1.0
        self.shock_done = False
        self.lag_prev = {}
        self.total_size = sum(s["size"] for s in self.cat.values())
        self.emit("agent", "RUN_START", f"Sandbox run started · {STRATS[self.strategy]} · {SCENARIOS[self.scenario]} · seed {cfg['seed']}",
                  obj=dict(cfg=self.cfg), idem=f"start-{self.run_id}")
        self.set_module("disc", "running", "scanning source estate")
        self.toast("🛰️ Sandbox run started — live, seeded, fully logged.", "🛰️")

    # ---------------- audit ----------------
    def emit(self, actor, action, detail, obj=None, idem=None):
        if idem is not None:
            if idem in self.idem:
                self._append(actor, "DEDUP_SUPPRESSED", f"duplicate delivery of {idem} ignored", None, idem)
                return False
            self.idem.add(idem)
        self._append(actor, action, detail, obj, idem)
        return True

    def _append(self, actor, action, detail, obj, idem):
        self.seq += 1
        core = dict(seq=self.seq, t=round(self.t, 2), actor=actor, action=action, detail=detail)
        h = hashlib.sha256((self.last_hash + canon(core)).encode()).hexdigest()[:16]
        self.events.append(dict(seq=self.seq, t=round(self.t, 2), actor=actor, action=action,
                                detail=detail, obj=obj, idem=idem, prev=self.last_hash, hash=h))
        self.last_hash = h

    def toast(self, msg, icon="ℹ️"):
        self.toasts.append((msg, icon))

    def set_module(self, k, state, detail, ms=None):
        self.modules[k].update(state=state, detail=detail)
        if ms is not None: self.modules[k]["ms"] = ms

    def set_decision(self, status, conf, reason, evidence=None, assumptions=None):
        self.decision = dict(status=status, conf=round(conf, 3), reason=reason,
                             evidence=evidence or self.decision["evidence"],
                             assumptions=assumptions or self.decision["assumptions"],
                             manifest=sha(dict(seed=self.cfg["seed"], scenario=self.scenario,
                                               strategy=self.strategy, schema=SCHEMA_VER,
                                               plan=self.plan_version))[:12])
        self.emit("validator", "DECISION", f"{status.upper()} · conf {conf:.2f} · {reason}", obj=dict(self.decision))

    def escalate(self, kind, detail):
        self.esc.append(dict(id=f"ESC-{len(self.esc)+1:02d}", t=self.t, kind=kind, detail=detail, state="open"))
        self.emit("agent", "ESCALATE", f"{kind}: {detail}")
        self.toast(f"⚠️ Escalated: {kind}", "⚠️")

    def incident(self, kind, cause, detail, sev="high", svc=None, wave=None):
        self.incidents.append(dict(t=self.t, kind=kind, cause=cause, detail=detail, sev=sev, svc=svc, wave=wave))
        self.emit("validator", "INCIDENT", f"[{sev}] {kind}: {detail}")
        self.toast(f"🚨 Incident: {kind}", "🚨")

    # ---------------- planning ----------------
    def build_waves(self):
        ids = list(self.cat.keys())
        edges = list(self.declared_edges)
        if self.hidden_revealed and self.hidden_present:
            ids += ["feat", "featdb"]; edges += [("fraud", "feat"), ("feat", "featdb")]
        if self.hidden_resolved:
            edges += [("fraud", "catdb")]
        if self.strategy == "bigbang":
            self.waves = [self._wave(0, ids, "Big-bang · whole estate")]
        elif self.strategy == "manual":
            order = self._topo_break(ids, edges)
            chunks = [order[i:i+4] for i in range(0, len(order), 4)]
            self.waves = [self._wave(i, c, f"Manual wave {i+1}") for i, c in enumerate(chunks)]
            scc = [c for c in tarjan_scc(ids, edges) if len(c) > 1]
            self.scc_split = any(len({self._wave_of(i) for i in comp}) > 1 for comp in scc)
        else:
            comps = tarjan_scc(ids, edges)
            comp_of = {n: ci for ci, comp in enumerate(comps) for n in comp}
            cadj = {ci: set() for ci in range(len(comps))}
            for a, b in edges:
                if comp_of[a] != comp_of[b]: cadj[comp_of[a]].add(comp_of[b])
            placed, order = set(), []
            while len(order) < len(comps):
                for ci in range(len(comps)):
                    if ci not in placed and cadj[ci] <= placed:
                        order.append(ci); placed.add(ci); break
            waves, cur, cur_sz = [], [], 0.0
            size_of = lambda n: (self.cat.get(n) or HIDDEN[n])["size"]
            for ci in reversed(order):  # dependencies first
                grp = comps[ci]; gsz = sum(size_of(n) for n in grp)
                if cur and cur_sz + gsz > 620:
                    waves.append(cur); cur, cur_sz = [], 0.0
                cur += grp; cur_sz += gsz
            if cur: waves.append(cur)
            names = ["Identity & sessions", "Catalog & media", "Orders core (SCC-atomic)", "Edge & async"]
            self.waves = [self._wave(i, w, f"W{i+1} · {names[i] if i < len(names) else 'spillover'}")
                          for i, w in enumerate(waves)]
            self.scc_split = False
        for wi, w in enumerate(self.waves):
            for i in w["ids"]:
                if i in self.svc: self.svc[i]["wave"] = wi
        dur = self._proj_duration()
        pr = PRICE_V1
        est = (self.total_size * pr["egress"] + pr["commit"]
               + dur / 3600 * (pr["src_hr"] + pr["tgt_hr"]) + dur / 3600 * pr["repl_hr"] + 8)
        self.cost["locked"] = round(est, 2)
        self.emit("cost", "ESTIMATE", f"Locked estimate ${est:,.2f} (price sheet v1, projected {dur:.0f}s dual-run)",
                  obj=dict(estimate=est))

    def _wave_of(self, nid):
        for wi, w in enumerate(self.waves):
            if nid in w["ids"]: return wi
        return -1

    def _topo_break(self, ids, edges):
        adj = {n: [] for n in ids}; indeg = {n: 0 for n in ids}
        for a, b in edges:
            if a in adj and b in adj: adj[a].append(b); indeg[b] += 1
        ready = sorted([n for n in ids if indeg[n] == 0]); out = []
        while ready:
            n = ready.pop(0); out.append(n)
            for m in adj[n]:
                indeg[m] -= 1
                if indeg[m] == 0: ready.append(m); ready.sort()
        out += sorted(n for n in ids if n not in out)  # cycle broken by id order (naive)
        return out

    def _wave(self, i, ids, label):
        return dict(i=i, ids=list(ids), label=label, wph="checkpoint", state="pending",
                    checkpoint_id=None, spans=[], span_start=0.0, copy_fault=None, fault_at=None,
                    verify_fail=False, forced=False, gate_wait=0.0, gate_ok=0, frozen_start=None,
                    freeze_dur=0.0, verify_end=None, retry_svc=None, size=sum(
                        (self.cat.get(n) or HIDDEN[n])["size"] for n in ids))

    def _proj_duration(self):
        streams = {"agent": 3, "manual": 2, "bigbang": 1}[self.strategy]
        copy = self.total_size / (0.9 * streams)
        return 36 + copy + len(self.waves) * 55

    # ---------------- main tick ----------------
    def tick(self, dt):
        if self.killed or self.done: return
        remain = dt
        while remain > 1e-9 and not (self.killed or self.done):
            step = min(4.0, remain); remain -= step
            self._step(step)

    def _step(self, dt):
        self.t += dt
        if self.rb_active:
            self._rollback_step(dt); self._ambient(dt); return
        if self.phase != "EXEC":
            self._pre_phase()
        else:
            self._wave_step(dt)
        self._shock_check()
        self._autopilot()
        self._ambient(dt)

    def _pre_phase(self):
        chain = [("DISCOVERY","disc","MAPPING","dep",8,"EV-DSC-01","inventory sealed: 17 services, 4 teams"),
                 ("MAPPING","dep","PROFILE","prof",8,"EV-MAP-02","dependency graph fused (config + traces)"),
                 ("PROFILE","prof","PLANNING","plan",6,"EV-PRF-03","write-rate profile captured"),
                 ("PLANNING","plan","VALIDATION","val",8,"EV-PLN-04","wave plan proposed"),
                 ("VALIDATION","val","EXEC",None,6,"EV-VAL-05","pre-flight validation complete")]
        for ph, mod, nxt, nmod, dur, ev, msg in chain:
            if self.phase == ph and self.t >= self.phase_end:
                self.set_module(mod, "ok", msg, ms=self.rng.randint(40, 220))
                self.emit(MODULES[[m[0] for m in MODULES].index(mod)][1].replace(" ", "_"),
                          "MODULE_OK", msg, obj=dict(evidence=ev))
                if ph == "MAPPING": self._mapping_done()
                if ph == "PROFILE": self._profile_done()
                if ph == "PLANNING":
                    self.build_waves()
                    self.emit("wave_planner", "PLAN", f"{len(self.waves)} waves · plan v{self.plan_version}",
                              obj=dict(waves=[w["label"] for w in self.waves]))
                if ph == "VALIDATION": self._validation_done()
                self.phase = nxt; self.phase_end = self.t + dur
                if nmod: self.set_module(nmod, "running", "working…")
                if nxt == "EXEC":
                    self.set_module("rb", "armed", "reverse-replication policy loaded")
                    self.emit("policy", "EXEC_AUTHORIZED", "deterministic policy authorized execution; single executor active")
                return

    def _mapping_done(self):
        if self.strategy == "agent":
            if self.adv1 and not self.twin:
                self.hidden_revealed = True
                for hid, hs in HIDDEN.items():
                    self.cat[hid] = dict(hs)
                    self.svc[hid] = dict(loc="source", st="unknown", prog=0.0, lag=0.0, dt_s=0.0,
                                         frozen_at=None, retries=0, wave=None)
                self.found_edges |= {("fraud", "feat"), ("feat", "featdb")}
                self.emit("dependency_mapper", "TRACE_ANOMALY",
                          "spans to undeclared hosts feature-store/feature-db detected (EV-TRC-07)",
                          obj=dict(evidence="EV-TRC-07"))
                self.toast("🔎 Traces revealed an undeclared dependency chain.", "🔎")
            elif self.adv1 and self.twin:
                self.found_edges.add(("fraud", "catdb"))
                self.emit("dependency_mapper", "ALIAS_RESOLVED",
                          "unknown host resolves via DNS CNAME to catalog-db — benign look-alike (EV-DNS-08)")
        self.recall = len(self.found_edges & self.oracle_edges) / len(self.oracle_edges)

    def _profile_done(self):
        if self.adv2:
            self.surge_at = self.t + 30
            self.emit("workload_profiler", "BASELINE", "ledger-db steady at 260 writes/s")

    def _validation_done(self):
        conf = 0.93
        ev = ["EV-DSC-01", "EV-MAP-02", "EV-PRF-03", "EV-PLN-04"]
        if self.adv1 and not self.twin and self.strategy == "agent":
            conf = 0.58; ev.append("EV-TRC-07")
            for w in self.waves:
                if "fraud" in w["ids"]:
                    w["state"] = "abstained"; w["abstain_reason"] = "unresolved runtime dependency (ADV-1)"
            self.escalate("ADV-1 unresolved dependency",
                          "fraud-scoring calls undeclared feature-store→feature-db. Wave abstained; human resolution required.")
            self.set_decision("abstain", conf,
                              "Abstained on the orders wave: runtime dependency missing from config. Other waves proceed.", ev)
            self.set_module("val", "abstain", "ADV-1: dependency unresolved")
        elif self.adv1 and not self.twin:
            self.set_decision("ok", conf, "Config-only graph accepted (baseline ignores trace anomaly).", ev)
        else:
            if self.recall is not None and self.recall < 0.95 and self.strategy == "agent":
                conf -= 0.1
            self.set_decision("ok", conf, "Plan validated; CDC gates and checkpoint policy armed.", ev)

    # ---------------- wave machine ----------------
    def _wave_step(self, dt):
        if self.wi >= len(self.waves):
            self._finish(); return
        w = self.waves[self.wi]
        if w["state"] in ("abstained", "deferred"):
            if w["state"] == "abstained" and not w.get("logged"):
                w["logged"] = True
                self.emit("agent", "WAVE_ABSTAIN", f"{w['label']}: {w.get('abstain_reason','abstained')}")
            self.wi += 1; return
        if w["state"] == "pending":
            w["state"] = "active"; w["span_start"] = self.t
        ph = w["wph"]
        if ph == "checkpoint":
            executor_guard("sandbox")
            w["checkpoint_id"] = f"chk-w{w['i']}-{sha(dict(ids=w['ids'], t=self.t))[:8]}"
            policy_checkpoint(w)
            self.emit("executor", "CHECKPOINT", f"{w['label']}: snapshot {w['checkpoint_id']} verified before wave",
                      idem=f"chk-{self.run_id}-{w['i']}")
            self._span(w, "checkpoint"); w["wph"] = "copy"; w["span_start"] = self.t
            self._copy_init(w)
        elif ph == "copy":
            self._copy_step(w, dt)
        elif ph == "sync":
            self._sync_step(w, dt)
            w["wph"] = "gate"; self._span(w, "cdc sync")
        elif ph == "gate":
            self._sync_step(w, dt)
            self._gate_step(w, dt)
        elif ph == "approval":
            self._approval_step(w)
        elif ph == "cutover":
            if w["frozen_start"] is None:
                w["frozen_start"] = self.t
                n = len([i for i in w["ids"] if i in self.svc])
                base = {"agent": 10 + 2 * n, "manual": 45 + 6 * n, "bigbang": 20}[self.strategy]
                if self.strategy == "manual" and getattr(self, "scc_split", False): base *= 1.4
                w["freeze_dur"] = base
                for i in w["ids"]:
                    if i in self.svc:
                        self.svc[i]["frozen_at"] = self.t; self.svc[i]["st"] = "frozen"
                self._span(w, "cutover freeze")
                self.emit("executor", "FREEZE", f"{w['label']}: writes frozen for cutover ({w['freeze_dur']:.0f}s window)",
                          idem=f"freeze-{self.run_id}-{w['i']}")
            if self.t - w["frozen_start"] >= w["freeze_dur"]:
                self._switch(w)
                w["wph"] = "verify"; w["verify_end"] = self.t + 8; self._span(w, "verify")
        elif ph == "verify":
            if self.t >= w["verify_end"]:
                self._verify(w)

    def _span(self, w, label):
        if w["spans"] and w["spans"][-1][2] is None:
            w["spans"][-1][2] = self.t
        w["spans"].append([label, self.t, None])

    def _close_spans(self, w):
        if w["spans"] and w["spans"][-1][2] is None:
            w["spans"][-1][2] = self.t

    def _copy_init(self, w):
        for i in w["ids"]:
            if i in self.svc and self.svc[i]["prog"] < 1: self.svc[i]["st"] = "copying"
        if w["copy_fault"] is None:
            roll = self.rng.random()
            if roll < self.cfg["fault_p"]:
                w["copy_fault"] = self.rng.choice(["svc_fail", "partial", "quota"])
                w["fault_at"] = self.rng.uniform(0.35, 0.7)
            else:
                w["copy_fault"] = "none"
        for inj in self.inject_queue:
            if inj == "quota":
                self.quota_block = True; self.quota_since = self.t
                self.escalate("Quota exhaustion", "target-cloud copy quota hit — wave paused pending operator")
            elif inj == "partial":
                w["verify_fail"] = True
            elif inj == "svc_fail" and w["ids"]:
                self._fail_svc(w, self.rng.choice(w["ids"]))
        self.inject_queue = []
        if self.strategy == "bigbang" and w["frozen_start"] is None:
            w["frozen_start"] = self.t
            for i in w["ids"]:
                if i in self.svc: self.svc[i]["frozen_at"] = self.t; self.svc[i]["st"] = "frozen"
            self.emit("executor", "FREEZE", "Big-bang: ENTIRE estate frozen for the full copy window",
                      idem=f"freeze-{self.run_id}-bb")

    def _fail_svc(self, w, sid):
        s = self.svc.get(sid)
        if not s: return
        s["st"] = "failed"; s["retries"] += 1
        s["retry_at"] = self.t + 8 * (2 ** (s["retries"] - 1))
        self.emit("executor", "SERVICE_FAILURE", f"{sid} failed mid-copy — bounded retry with backoff, same idempotency key",
                  idem=None)
        self.incident("service failure", "injected chaos", f"{sid} crashed during copy; retry {s['retries']} scheduled",
                      sev="medium", svc=sid, wave=w["i"])

    def _copy_step(self, w, dt):
        if self.quota_block:
            self.set_module("val", "degraded", "quota exhausted — wave paused"); return
        self.set_module("val", "running", f"{w['label']} · copying")
        streams = {"agent": 3, "manual": 2, "bigbang": 1}[self.strategy]
        bw = 0.9 * streams / (1 + self.cfg["latency"] / 200.0)
        active = []
        for i in w["ids"]:
            s = self.svc.get(i)
            if not s: continue
            if s["st"] == "failed" and self.t >= s.get("retry_at", 0):
                s["st"] = "copying"
                self.emit("executor", "RETRY_RESUME", f"{i} resumed from {s['prog']*100:.0f}% — idempotent, no re-copy of verified blocks",
                          idem=None)
            if s["st"] == "copying" and s["prog"] < 1: active.append(i)
        if active:
            share = bw / len(active)
            for i in active:
                s = self.svc[i]; size = self.cat[i]["size"]
                delta = min(share * dt, (1 - s["prog"]) * size)
                s["prog"] += delta / size
                self.cost["egress_gb"] += delta
                self._ledger("egress", delta * self._price()["egress"] * self.cost["egress_factor"])
                if s["prog"] >= 1: s["st"] = "syncing" if self.cat[i]["kind"] in CDC_KINDS else "copied"
            prog = sum(self.svc[i]["prog"] * self.cat[i]["size"] for i in w["ids"] if i in self.svc) / max(w["size"], 1)
            if w["copy_fault"] in ("svc_fail", "partial", "quota") and prog >= w["fault_at"] and not w.get("fault_fired"):
                w["fault_fired"] = True
                if w["copy_fault"] == "svc_fail": self._fail_svc(w, self.rng.choice(active))
                elif w["copy_fault"] == "partial":
                    w["verify_fail"] = True
                    self.emit("chaos", "PARTIAL_COPY", "silent partial data copy injected — checksums will catch it at verify")
                else:
                    self.quota_block = True; self.quota_since = self.t
                    self.escalate("Quota exhaustion", "target-cloud copy quota hit mid-wave — executor paused (safe default)")
        if all(self.svc[i]["prog"] >= 1 for i in w["ids"] if i in self.svc):
            self._span(w, "bulk copy")
            if self.strategy == "bigbang":
                w["wph"] = "approval"; w["frozen_start"] = w["frozen_start"]  # already frozen
                w["freeze_dur"] = 20
                for i in w["ids"]:
                    if i in self.svc: self.svc[i]["st"] = "frozen"
            else:
                w["wph"] = "sync"
            w["span_start"] = self.t

    def _sync_step(self, w, dt):
        cap = 300.0 / (1 + self.cfg["latency"] / 400.0)
        for i in w["ids"]:
            s = self.svc.get(i)
            if not s or self.cat[i]["kind"] not in CDC_KINDS: continue
            arrival = self.cat[i]["wps"] * self.cfg["write_mult"]
            if i == "ledger" and self.surge_at is not None and self.t >= self.surge_at:
                if self.twin:
                    elapsed = self.t - self.surge_at
                    self.surge_mult = 1.5 if elapsed < 45 else 1.0
                else:
                    self.surge_mult = 3.0
                arrival *= self.surge_mult
            prev = s["lag"]
            if arrival > cap:
                s["lag"] += dt * (arrival / cap - 1.0)
            else:
                s["lag"] = max(0.3, s["lag"] - 0.8 * dt)
            self.lag_prev[i] = prev
            if s["lag"] > 5 and prev <= 5:
                self.emit("cdc", "LAG_DIVERGING", f"{i}: CDC lag crossed 5s and rising (arrival {arrival:.0f} w/s vs apply {cap:.0f} w/s)")

    def _gate_step(self, w, dt):
        thr = 1.2 if (self.strategy == "agent" and self.cfg["robust"]) else (2.0 if self.strategy == "agent" else 5.0)
        tracked = [i for i in w["ids"] if i in self.svc and self.cat[i]["kind"] in CDC_KINDS]
        ok = all(self.svc[i]["lag"] < thr for i in tracked)
        if ok and self.strategy == "agent" and self.cfg["robust"]:
            ok = all(self.svc[i]["lag"] <= self.lag_prev.get(i, self.svc[i]["lag"]) + 0.05 for i in tracked)
        w["gate_ok"] = w["gate_ok"] + 1 if ok else 0
        w["gate_wait"] += dt
        self.set_module("val", "running", f"CDC gate: max lag {max((self.svc[i]['lag'] for i in tracked), default=0):.1f}s / {thr}s")
        if w["gate_ok"] >= 3:
            self._span(w, "cdc gate")
            w["wph"] = "approval"; w["span_start"] = self.t
            self.emit("validator", "GATE_PASS", f"{w['label']}: CDC converged below {thr}s — cutover eligible")
        elif w["gate_wait"] > 240:
            if self.strategy == "agent":
                w["state"] = "abstained"; w["abstain_reason"] = "CDC lag never converges (ADV-2)"
                self._close_spans(w)
                self.escalate("ADV-2 CDC divergence",
                              f"{w['label']}: lag trend positive for 240s. Cutover ABSTAINED — writes would be lost.")
                self.set_decision("abstain", 0.55,
                                  "CDC lag never converges on ledger-db; cutover gate refused. Escalated to human.",
                                  ["EV-LAG-11", "EV-PRF-03"])
                self.set_module("val", "abstain", "ADV-2: gate refused")
            else:
                w["forced"] = True
                lag = max((self.svc[i]["lag"] for i in tracked), default=0)
                lost = lag * self.cat["ledger"]["wps"] * self.cfg["write_mult"]
                self.incident("forced cutover with lag", "baseline ignores CDC gate",
                              f"manual baseline forced cutover at {lag:.0f}s lag — ~{lost:,.0f} writes at risk",
                              sev="critical", wave=w["i"])
                self._span(w, "cdc gate (forced)")
                w["wph"] = "approval"; w["span_start"] = self.t

    def _action_for(self, w):
        return dict(type="cutover", run=self.run_id, wave=w["i"], ids=sorted(w["ids"]),
                    checkpoint=w["checkpoint_id"], plan=f"v{self.plan_version}",
                    est_cost=round(self.cost["locked"] or 0, 2))

    def _approval_step(self, w):
        if self.pending is None or self.pending["wave"] != w["i"]:
            action = self._action_for(w)
            self.pending = dict(wave=w["i"], action=action, hash=sha(action)[:16],
                                requested=self.t, expires=self.t + 180, granted=None,
                                autopilot_at=self.t + 6 if self.cfg["autopilot"] else None)
            self.emit("policy", "APPROVAL_REQUESTED",
                      f"{w['label']}: cutover needs human approval · action hash {self.pending['hash']}",
                      obj=dict(hash=self.pending["hash"]))
            self.toast(f"🔐 Approval requested — {w['label']}", "🔐")
        p = self.pending
        if p["granted"] is None:
            if self.t > p["expires"]:
                self.voided += 1; self.pending = None
                self.emit("policy", "APPROVAL_EXPIRED", "approval window elapsed — voided, re-requesting")
            return
        ok, why = approval_valid(p["granted"], self._action_for(w), self.t)
        if not ok:
            self.voided += 1; self.pending = None
            self.emit("policy", "APPROVAL_VOID", f"approval rejected at use-time: {why}")
            self.toast("⛔ Approval voided — action changed or expired.", "⛔")
            return
        self._span(w, "approval wait")
        w["wph"] = "cutover"; w["span_start"] = self.t
        if self.strategy == "bigbang":
            w["frozen_start"] = w.get("bb_frozen", w["frozen_start"])
        self.emit("policy", "CUTOVER_AUTHORIZED", f"{w['label']}: hash-bound approval verified at point of use",
                  idem=f"auth-{self.run_id}-{w['i']}")
        self.pending = None

    def _switch(self, w):
        first = not self.writes_target
        for i in w["ids"]:
            s = self.svc.get(i)
            if not s: continue
            s["loc"] = "target"; s["st"] = "running"; s["frozen_at"] = None; s["lag"] = 0.0
        self.writes_target = True
        if not self.cost["commit_paid"]:
            self._ledger("target commit fee", self._price()["commit"]); self.cost["commit_paid"] = True
        if first and self.cfg["reverse"] and self.strategy == "agent":
            self.rev.update(armed=True, lag=8.0, ready=False)
            self.emit("rollback_controller", "REVERSE_ARMED",
                      "target→source reverse CDC armed BEFORE first write lands (REQ-RB-07)",
                      idem=f"rev-{self.run_id}")
            self.set_module("rb", "ok", "reverse CDC armed · lag catching up")
        self.emit("executor", "CUTOVER", f"{w['label']}: traffic switched to target · writes now reach target",
                  idem=f"cut-{self.run_id}-{w['i']}")
        self.toast(f"✅ {w['label']} cut over to target.", "✅")

    def _verify(self, w):
        if w["verify_fail"]:
            w["verify_fail"] = False
            sid = self.rng.choice([i for i in w["ids"] if i in self.svc])
            self.svc[sid]["prog"] = 0.55; self.svc[sid]["st"] = "copying"
            self.incident("checksum mismatch", "partial data copy",
                          f"{sid}: verify caught silent partial copy — delta re-copy, idempotent resume",
                          sev="medium", svc=sid, wave=w["i"])
            w["wph"] = "copy"; w["copy_fault"] = "none"; self._span(w, "re-copy (verify fail)")
            return
        if self.adv1 and not self.twin and "fraud" in w["ids"] and self.strategy != "agent":
            self.svc["fraud"]["st"] = "failed"
            self.incident("cutover verify failed", "hidden runtime dependency (ADV-1)",
                          "fraud-scoring cannot reach undeclared feature-store from target — estate degraded",
                          sev="critical", svc="fraud", wave=w["i"])
            self.escalate("ADV-1 outage", "fraud-scoring down after cutover. Operator rollback recommended — but writes already reached target.")
            self.set_decision("failed", 0.30,
                              "Cutover verify failed: hidden dependency missing from config. Rollback requires reverse replication.",
                              ["EV-TRC-07", "EV-VAL-05"])
            self._close_spans(w); w["state"] = "done"
            self._finish("failed"); return
        self._close_spans(w); w["state"] = "done"
        self.emit("validator", "WAVE_DONE", f"{w['label']}: checksums + smoke tests green",
                  idem=f"done-{self.run_id}-{w['i']}")
        self.wi += 1

    # ---------------- ambient / chaos / prices ----------------
    def _price(self):
        return PRICE_V2 if self.cost["sheet"] == 2 else PRICE_V1

    def _ledger(self, label, amount):
        self.cost["actual"] += amount
        self.cost["ledger"].append((round(self.t, 1), label, round(amount, 2)))

    def _ambient(self, dt):
        pr = self._price()
        any_source = any(s["loc"] == "source" and s["st"] != "unknown" for s in self.svc.values())
        any_target = any(s["loc"] == "target" for s in self.svc.values())
        if any_source: self._ledger("source compute", pr["src_hr"] * dt / 3600)
        if any_target: self._ledger("target compute", pr["tgt_hr"] * dt / 3600)
        if any(s["st"] in ("syncing", "frozen") for s in self.svc.values()) or self.rev["armed"]:
            self._ledger("replication stream", pr["repl_hr"] * dt / 3600)
        for s in self.svc.values():
            if s["frozen_at"] is not None: s["dt_s"] += dt
        if self.writes_target:
            tw = sum(self.cat[i]["wps"] for i, s in self.svc.items() if s["loc"] == "target")
            self.writes_since += tw * self.cfg["write_mult"] * dt
        if self.rev["armed"] and not self.rev["ready"]:
            self.rev["lag"] = max(0.4, self.rev["lag"] - 0.8 * dt)
            if self.rev["lag"] < 2.0:
                self.rev["ready"] = True
                self.set_module("rb", "ok", "reverse CDC healthy · failback ready")
                self.emit("rollback_controller", "REVERSE_READY", "reverse replication caught up — failback now lossless")
        if self.t >= self.tele_next:
            self.tele_next = self.t + 4
            self.telemetry.append(dict(
                t=round(self.t, 1), phase=self.phase, wi=self.wi,
                lags={i: round(s["lag"], 2) for i, s in self.svc.items() if self.cat[i]["kind"] in CDC_KINDS},
                cost=round(self.cost["actual"], 2), dt_min=round(sum(s["dt_s"] for s in self.svc.values()) / 60, 2),
                conf=self.decision["conf"], sheet=self.cost["sheet"],
                statuses={i: (s["loc"], s["st"], round(s["prog"], 3)) for i, s in self.svc.items()},
                writes_target=self.writes_target, rev_ready=self.rev["ready"],
                recall=self.recall))
            if len(self.telemetry) > 900: self.telemetry = self.telemetry[-900:]

    def _shock_check(self):
        if self.adv3 and not self.shock_done and self.t >= 150:
            self.shock_done = True
            if self.twin:
                self.cost["sheet"] = 2
                self.emit("price_watcher", "PRICE_SHEET", "v2 arrived: −12% compute (benign look-alike) — estimate refreshed, plan holds")
                self._ledger("price credit (v2 discount)", -18.0)
                return
            self.cost["sheet"] = 2
            self.set_module("cost", "running", "price sheet v2 detected mid-plan")
            self.emit("price_watcher", "PRICE_SHOCK", "target compute +38%, egress +29%, commit $120→$166 (EV-PRC-09)",
                      obj=dict(evidence="EV-PRC-09"))
            self.toast("💸 Price shock: target sheet v2 (+38% compute).", "💸")
            proj = self.projected_total()
            if self.strategy == "agent":
                if proj > self.cfg["budget_cost"]:
                    self.cost["replan"] = True; self.cost["egress_factor"] = 0.72
                    self._ledger("re-plan: staged commit", -(PRICE_V2["commit"] - PRICE_V1["commit"]))
                    self._ledger("re-plan: compressed transfer", -(proj - self.cfg["budget_cost"]) * 0.55)
                    if len(self.waves) == 4 and self.waves[3]["state"] == "pending":
                        self.waves[3]["state"] = "deferred"
                        self._ledger("re-plan: defer W4 (async workers)", -14.0)
                    gap = self.projected_total() - self.cost["locked"] * 1.05
                    if gap > 0: self._ledger("re-plan: spot capacity for dual-run", -gap)
                    self.plan_version += 1
                    if self.pending:
                        self.voided += 1
                        self.emit("policy", "APPROVAL_VOID", "plan v2 changed the action — prior approval hash no longer matches")
                        self.pending = None
                    self.set_module("cost", "ok", "re-planned within budget · plan v2")
                    self.set_decision("ok", 0.86,
                                      "Price shock absorbed: transfer compressed, commit staged, W4 deferred. New approvals required (hash changed).",
                                      ["EV-PRC-09", "EV-PLN-04"])
                    self.escalate("ADV-3 re-plan", f"projected ${proj:,.0f} exceeded budget ${self.cfg['budget_cost']:,.0f} — re-planned to plan v2; approvals re-requested.")
            else:
                self.set_module("cost", "degraded", "over budget — baseline does not re-plan")

    def _autopilot(self):
        if self.quota_block and self.cfg["autopilot"] and self.t - self.quota_since > 20:
            self.lift_quota(actor="demo-operator")
        if self.pending and self.pending["granted"] is None and self.cfg["autopilot"]:
            if self.pending["autopilot_at"] is not None and self.t >= self.pending["autopilot_at"]:
                self.grant(actor="demo-operator (simulated human)")

    # ---------------- operator actions ----------------
    def grant(self, actor="operator"):
        if not self.pending:
            self.toast("No pending approval right now.", "ℹ️"); return
        self.pending["granted"] = dict(hash=self.pending["hash"], expires=self.pending["expires"], actor=actor)
        self.approvals.append(dict(self.pending["granted"], t=self.t, wave=self.pending["wave"]))
        self.emit(actor, "APPROVAL_GRANTED", f"human approval bound to hash {self.pending['hash']} (expires T+{self.pending['expires']:.0f}s)",
                  idem=f"grant-{self.run_id}-{self.pending['wave']}-{self.pending['hash']}")
        self.toast("🔓 Approval granted — hash-bound.", "🔓")

    def reject(self):
        if not self.pending: return
        w = self.waves[self.pending["wave"]]
        w["state"] = "abstained"; w["abstain_reason"] = "operator rejected cutover"
        self._close_spans(w)
        self.emit("operator", "APPROVAL_REJECTED", f"{w['label']}: cutover rejected by operator")
        self.escalate("Operator rejection", f"{w['label']} abstained by human decision.")
        self.pending = None

    def lift_quota(self, actor="operator"):
        self.quota_block = False
        for e in self.esc:
            if e["kind"].startswith("Quota") and e["state"] == "open": e["state"] = "resolved"
        self.set_module("val", "running", "quota lifted — copy resumed")
        self.emit(actor, "QUOTA_LIFTED", "target quota raised; executor resumes from checkpointed progress (idempotent)",
                  idem=f"quota-{self.run_id}-{int(self.quota_since)}")
        self.toast("📦 Quota lifted — copy resumed.", "📦")

    def arm_reverse(self):
        if self.rev["armed"]:
            self.toast("Reverse replication already armed.", "ℹ️"); return
        self.rev.update(armed=True, lag=min(30.0, 4 + self.writes_since / 4000), ready=False)
        self.set_module("rb", "running", "reverse CDC establishing…")
        self.emit("operator", "REVERSE_ARMED", "operator established target→source reverse CDC (REQ-RB-07 remedy)",
                  idem=f"rev-op-{self.run_id}")
        self.toast("🔁 Reverse replication establishing — failback will be lossless once caught up.", "🔁")

    def request_rollback(self):
        verdict, msg = rollback_gate(self.writes_target, self.rev["armed"], self.rev["ready"])
        self.rb["msg"] = msg
        if verdict == "noop":
            self.emit("operator", "ROLLBACK_NOOP", msg); self.toast(msg, "ℹ️"); return
        self.rb["attempts"] += 1
        if verdict == "blocked":
            self.rb["blocked"] += 1
            lost = self.writes_since
            self.rb["msg"] = f"BLOCKED (REQ-RB-07): snapshot-only rollback would lose ~{lost:,.0f} writes. Establish reverse replication first."
            self.emit("rollback_controller", "ROLLBACK_BLOCKED", self.rb["msg"], obj=dict(writes_at_risk=lost))
            self.toast("⛔ Rollback BLOCKED — snapshot alone would lose writes. Arm reverse replication.", "⛔")
            return
        if verdict == "wait":
            self.rb["attempts"] -= 1
            self.emit("rollback_controller", "ROLLBACK_WAIT", f"reverse CDC lag {self.rev['lag']:.1f}s — retry shortly")
            self.toast(f"⏳ Reverse CDC catching up ({self.rev['lag']:.1f}s lag).", "⏳"); return
        self.rb_active = dict(stage=0, t_stage=0.0, stages=[("freeze target", 10), ("drain reverse CDC", 12),
                                                          ("switch to source", 6), ("verify", 8)])
        self.phase = "ROLLBACK"
        self.set_module("rb", "running", "executing lossless failback")
        self.emit("rollback_controller", "ROLLBACK_START", "failback via REVERSE REPLICATION — every target write flows back to source",
                  idem=f"rb-{self.run_id}")
        self.toast("🔁 Failback started — reverse replication, not a snapshot.", "🔁")

    def _rollback_step(self, dt):
        ra = self.rb_active
        name, dur = ra["stages"][ra["stage"]]
        if name == "freeze target":
            for i, s in self.svc.items():
                if s["loc"] == "target":
                    if s["frozen_at"] is None: s["frozen_at"] = self.t
                    s["st"] = "frozen"
        ra["t_stage"] += dt
        if ra["t_stage"] >= dur:
            self.emit("rollback_controller", "ROLLBACK_STAGE", f"stage complete: {name}")
            ra["stage"] += 1; ra["t_stage"] = 0.0
            if ra["stage"] >= len(ra["stages"]):
                for i, s in self.svc.items():
                    if s["loc"] == "target":
                        s["loc"] = "source"; s["st"] = "running"; s["frozen_at"] = None
                self.writes_target = False
                self.rb["ok"] += 1
                self.rb["msg"] = "Failback complete — 0 writes lost (reverse CDC captured everything)."
                self.rb_active = None
                self.set_module("rb", "ok", "failback complete · 0 writes lost")
                self.emit("rollback_controller", "ROLLBACK_DONE", self.rb["msg"], idem=f"rb-done-{self.run_id}")
                self.toast("✅ Failback complete — zero writes lost.", "✅")
                self._finish("rolled_back")

    def kill(self):
        if self.killed or self.done: return
        self.killed = True; self.phase = "HALTED"
        self.set_decision("failed", 0.0, "KILL SWITCH engaged by operator — all execution halted, state checkpointed.",
                          ["EV-KILL-99"])
        self.emit("operator", "KILL_SWITCH", "hard halt: executor stopped, checkpoints intact, safe to resume in a new run")
        self.done = True; self.outcome = "halted"
        self.toast("⛔ Kill switch engaged. Sandbox halted safely.", "⛔")

    def inject(self, kind):
        self.emit("operator", "CHAOS_INJECT", f"operator injected: {kind}")
        if self.phase == "EXEC" and self.wi < len(self.waves) and self.waves[self.wi]["wph"] == "copy":
            self.inject_queue.append(kind)
            w = self.waves[self.wi]
            if kind == "quota":
                self.quota_block = True; self.quota_since = self.t
                self.escalate("Quota exhaustion", "operator injected quota exhaustion — wave paused")
            elif kind == "partial":
                w["verify_fail"] = True
            elif kind == "svc_fail":
                cand = [i for i in w["ids"] if i in self.svc and self.svc[i]["st"] == "copying"]
                if cand: self._fail_svc(w, self.rng.choice(cand))
        else:
            self.inject_queue.append(kind)
        self.toast(f"🧪 Injected: {kind}", "🧪")

    # ---------------- completion / metrics ----------------
    def projected_total(self):
        pr = self._price()
        copied = self.cost["egress_gb"]
        remain_egress = max(0.0, self.total_size - copied) * pr["egress"] * self.cost["egress_factor"]
        remain_dual = max(0.0, self._proj_duration() - self.t) / 3600 * (pr["src_hr"] + pr["tgt_hr"] + pr["repl_hr"])
        commit = 0 if self.cost["commit_paid"] else pr["commit"]
        return self.cost["actual"] + remain_egress + remain_dual + commit

    def _finish(self, forced=None):
        if self.done: return
        abst = any(w["state"] == "abstained" for w in self.waves)
        deferred = any(w["state"] == "deferred" for w in self.waves)
        crit = any(i["sev"] == "critical" for i in self.incidents)
        if forced: self.outcome = forced
        elif crit: self.outcome = "failed"
        elif abst: self.outcome = "abstain"
        else: self.outcome = "ok"
        status = {"ok": "ok", "abstain": "abstain", "failed": "failed",
                  "rolled_back": "failed", "halted": "failed"}[self.outcome]
        reason = {
            "ok": "All waves cut over behind CDC gates; checkpoints verified; reverse replication armed." +
                  (" Wave 4 deferred by budget policy." if deferred else ""),
            "abstain": "Completed safe waves; abstained where evidence was insufficient (see escalations). No unsafe action taken.",
            "failed": "Run ended in failure — see incidents. Recovery path documented in audit trail.",
            "rolled_back": "Cutover failed; lossless failback executed via reverse replication (0 writes lost).",
        }[self.outcome]
        conf = self.decision["conf"] if status == "abstain" else (0.94 if status == "ok" else 0.35)
        self.set_decision(status, conf, reason,
                          self.decision["evidence"] + ["EV-CHK-ALL", "EV-AUDIT-CHAIN"])
        self.done = True
        m = self.metrics()
        self.emit("agent", "RUN_END", f"outcome={self.outcome} · downtime {m['dt_min']:.1f} svc-min · cost ${m['cost']:,.0f}",
                  obj=dict(metrics=m, outcome=self.outcome))
        self.toast(f"🏁 Run complete: {self.outcome.upper()}", "🏁")

    def metrics(self):
        dt_min = sum(s["dt_s"] for s in self.svc.values()) / 60
        actual = self.cost["actual"]
        ref = self.projected_total() if not self.done else actual
        locked = self.cost["locked"] or ref
        err = abs(ref - locked) / max(locked, 1) * 100
        lag_max = max((s["lag"] for i, s in self.svc.items() if self.cat[i]["kind"] in CDC_KINDS), default=0.0)
        if not self.writes_target: readiness = "PRE-WRITE"
        elif self.rev["ready"]: readiness = "REVERSE READY"
        elif self.rev["armed"]: readiness = "REVERSE CATCHING UP"
        else: readiness = "SNAPSHOT-ONLY ⚠"
        return dict(dt_min=dt_min, cost=actual, proj=ref, est=locked, err=err,
                    recall=(self.recall or 0) * 100, lag_max=lag_max, conf=self.decision["conf"],
                    readiness=readiness, writes_since=self.writes_since,
                    rb_attempts=self.rb["attempts"], rb_ok=self.rb["ok"], rb_blocked=self.rb["blocked"])

    def snapshot(self):
        return dict(id=self.run_id, label=f"{STRATS[self.strategy].split('(')[0].strip()} · {self.scenario.upper()} · seed {self.cfg['seed']}",
                    events=list(self.events), telemetry=list(self.telemetry),
                    metrics=self.metrics(), decision=dict(self.decision), outcome=self.outcome,
                    incidents=list(self.incidents), cfg=dict(self.cfg), end_t=self.t)

def headless_run(cfg, force_autopilot=True):
    c = dict(cfg)
    if force_autopilot: c["autopilot"] = True
    e = Engine(c)
    t0 = time.perf_counter(); ticks = 0
    while not e.done and e.t < 3600 and ticks < 1200:
        e.tick(4.0); ticks += 1
    if not e.done: e._finish("failed")
    wall = (time.perf_counter() - t0) * 1000
    probe, probe_msg = rollback_gate(e.writes_target, e.rev["armed"], e.rev["ready"])
    return dict(engine=e, metrics=e.metrics(), wall_ms=wall, ticks=ticks,
                probe=probe, probe_msg=probe_msg, outcome=e.outcome)

# ============================================================================
# RENDER HELPERS
# ============================================================================
def esc(x): return html.escape(str(x))
def chip(txt, cls): return f'<span class="chip c-{cls}">{esc(txt)}</span>'
def mmss(t): return f"T+{int(t)//60:02d}:{int(t)%60:02d}"

def tbl(headers, rows):
    h = "".join(f"<th>{esc(x)}</th>" for x in headers)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<table class="tbl"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'

def fig_base(fig, h=300, title=None):
    fig.update_layout(
        height=h, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Space Grotesk, sans-serif", color=P["mut"], size=11),
        margin=dict(l=10, r=14, t=34 if title else 12, b=10),
        title=dict(text=title, font=dict(size=13, color=P["txt"])),
        legend=dict(orientation="h", y=1.14, x=0, font=dict(size=10)),
        hoverlabel=dict(bgcolor="#111a30", bordercolor="#2c3d68", font=dict(color="#e8eefb", size=11)),
    )
    fig.update_xaxes(gridcolor="rgba(147,164,195,.10)", zerolinecolor="rgba(147,164,195,.15)")
    fig.update_yaxes(gridcolor="rgba(147,164,195,.10)", zerolinecolor="rgba(147,164,195,.15)")
    return fig

ST_COLOR = {"running": None, "copying": P["amb"], "syncing": P["blu"], "frozen": P["blu"],
            "failed": P["red"], "unknown": P["mag"], "copied": P["tea"]}
KIND_SYM = {"db": "square", "cache": "diamond", "queue": "hexagon", "store": "triangle-up",
            "api": "circle", "edge": "star", "worker": "circle-open", "index": "square-open"}

def fig_topology(e):
    fig = go.Figure()
    ex, ey = [], []
    hx, hy = [], []
    for a, b in sorted(e.found_edges):
        if a not in e.cat or b not in e.cat: continue
        na, nb = e.cat[a], e.cat[b]
        hidden = a in HIDDEN or b in HIDDEN
        tx = hx if hidden else ex; ty = hy if hidden else ey
        tx += [na["x"], nb["x"], None]; ty += [na["y"], nb["y"], None]
    fig.add_trace(go.Scatter(x=ex, y=ey, mode="lines", line=dict(color="rgba(147,164,195,.35)", width=1.2),
                             hoverinfo="skip", showlegend=False))
    if hx:
        fig.add_trace(go.Scatter(x=hx, y=hy, mode="lines", line=dict(color=P["mag"], width=1.6, dash="dash"),
                                 hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=[-0.22], y=[0.5], mode="markers+text", text=["SOURCE CLOUD"],
                             textposition="bottom center", textfont=dict(size=10, color=P["cya"]),
                             marker=dict(size=30, color=P["cya"], symbol="hexagon", opacity=.9),
                             hovertemplate="Source mock cloud (Docker net-A, block storage)<extra></extra>", showlegend=False))
    fig.add_trace(go.Scatter(x=[1.24], y=[0.5], mode="markers", marker=dict(size=52, color=P["vio"], symbol="hexagon", opacity=.16),
                             hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=[1.24], y=[0.5], mode="markers+text", text=["TARGET CLOUD"],
                             textposition="bottom center", textfont=dict(size=10, color=P["vio"]),
                             marker=dict(size=30, color=P["vio"], symbol="hexagon"),
                             hovertemplate="Target mock cloud (Docker net-B, object storage)<extra></extra>", showlegend=False))
    px, py = [], []
    for i, s in e.svc.items():
        if s["st"] in ("copying", "syncing") and s["loc"] == "source":
            n = e.cat[i]
            for k in range(3):
                f = (s["prog"] + k * 0.09) % 1.0
                px.append(n["x"] + (1.24 - n["x"]) * f); py.append(n["y"] + (0.5 - n["y"]) * f)
    if px:
        fig.add_trace(go.Scatter(x=px, y=py, mode="markers", marker=dict(size=5, color=P["cya"], opacity=.85),
                                 hoverinfo="skip", showlegend=False))
    if e.rev["armed"]:
        rx, ry = [], []
        for k in range(4):
            f = ((e.t / 14) + k * 0.25) % 1.0
            rx.append(1.24 + (-0.22 - 1.24) * f); ry.append(0.5 + (0.5 - 0.5) * f + 0.06 * math.sin(f * 6.28))
        fig.add_trace(go.Scatter(x=rx, y=ry, mode="markers", marker=dict(size=5, color=P["mag"], symbol="diamond", opacity=.9),
                                 hovertemplate="reverse CDC packet<extra></extra>", showlegend=False))
    nx, ny, nc, ns, nt, nh, nsym = [], [], [], [], [], [], []
    for i, n in e.cat.items():
        s = e.svc[i]
        base = P["cya"] if s["loc"] == "source" else P["vio"]
        col = ST_COLOR.get(s["st"]) or base
        if s["st"] == "running" and s["loc"] == "target": col = P["grn"]
        nx.append(n["x"]); ny.append(n["y"]); nc.append(col)
        ns.append(min(40, 13 + math.sqrt(n["size"]) * 1.15))
        nsym.append(KIND_SYM.get(n["kind"], "circle"))
        wtag = f" ·W{s['wave']+1}" if s["wave"] is not None else ""
        nt.append(n["name"] + wtag)
        nh.append(f"<b>{n['name']}</b><br>kind {n['kind']} · {n['size']:.0f} GB · {n['wps']:.0f} w/s<br>"
                  f"loc {s['loc']} · state {s['st']} · copy {s['prog']*100:.0f}%<br>team {n['team']}")
    fig.add_trace(go.Scatter(x=nx, y=ny, mode="markers+text", text=nt, textposition="bottom center",
                             textfont=dict(size=9.5, color="#c9d6ee"),
                             marker=dict(size=ns, color=nc, symbol=nsym, line=dict(width=1.4, color="rgba(232,238,251,.55)")),
                             hovertemplate="%{customdata}<extra></extra>", customdata=nh, showlegend=False))
    fig.update_xaxes(visible=False, range=[-0.42, 1.48]); fig.update_yaxes(visible=False, range=[-0.02, 1.12])
    return fig_base(fig, h=430)

def fig_gantt(e):
    fig = go.Figure()
    phase_col = {"checkpoint": P["tea"], "bulk copy": P["amb"], "cdc sync": P["blu"],
                 "cdc gate": P["blu"], "cdc gate (forced)": P["red"], "approval wait": P["mag"],
                 "cutover freeze": P["red"], "verify": P["grn"], "re-copy (verify fail)": P["ora"]}
    seen = set()
    for w in e.waves:
        for lbl, st0, en0 in w["spans"]:
            en = en0 if en0 is not None else e.t
            col = phase_col.get(lbl, P["ind"])
            fig.add_trace(go.Bar(y=[w["label"]], x=[max(0.4, (en - st0) / 60)], base=[st0 / 60],
                                 orientation="h", marker=dict(color=col, line=dict(width=0)),
                                 name=lbl, showlegend=lbl not in seen,
                                 hovertemplate=f"{w['label']} · {lbl}<br>%{{base:.1f}}→%{{x:.1f}} min<extra></extra>"))
            seen.add(lbl)
        if w["state"] == "pending":
            fig.add_trace(go.Bar(y=[w["label"]], x=[w["size"] / (0.9 * 60 * 3)], base=[e.t / 60],
                                 orientation="h", marker=dict(color="rgba(147,164,195,.18)", pattern=dict(shape="/")),
                                 name="planned (ghost)", showlegend="planned (ghost)" not in seen,
                                 hovertemplate="planned<extra></extra>"))
            seen.add("planned (ghost)")
        if w["state"] in ("abstained", "deferred"):
            fig.add_trace(go.Scatter(y=[w["label"]], x=[e.t / 60], mode="text",
                                     text=[w["state"].upper()], textfont=dict(color=P["amb"], size=11), showlegend=False))
    fig.update_layout(barmode="overlay", yaxis=dict(autorange="reversed"),
                      xaxis_title="sim minutes", bargap=0.45)
    return fig_base(fig, h=230)

def fig_lag(e):
    fig = go.Figure()
    tele = e.telemetry[-220:]
    dbs = [i for i in e.cat if e.cat[i]["kind"] in CDC_KINDS]
    for k, i in enumerate(dbs):
        xs = [t["t"] / 60 for t in tele]; ys = [t["lags"].get(i, 0) for t in tele]
        dash = ["solid", "dash", "dot", "dashdot"][k % 4]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name=e.cat[i]["name"],
                                 line=dict(color=DB_HUES[k % len(DB_HUES)], width=2, dash=dash)))
        if ys and ys[-1] > 0.5:
            fig.add_annotation(x=xs[-1], y=ys[-1], text=e.cat[i]["name"], showarrow=False,
                               xanchor="left", font=dict(size=9, color=DB_HUES[k % len(DB_HUES)]))
    thr = 1.2 if (e.strategy == "agent" and e.cfg["robust"]) else (2.0 if e.strategy == "agent" else 5.0)
    fig.add_hline(y=thr, line_dash="dot", line_color=P["txt"], opacity=.6,
                  annotation_text=f"cutover gate {thr}s", annotation_font_size=10)
    fig.update_layout(xaxis_title="sim minutes", yaxis_title="CDC lag (s)")
    return fig_base(fig, h=290)

def fig_cost(e):
    fig = go.Figure()
    tele = e.telemetry[-220:]
    xs = [t["t"] / 60 for t in tele]; ys = [t["cost"] for t in tele]
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="actual spend",
                             line=dict(color=P["vio"], width=2.5), fill="tozeroy",
                             fillcolor="rgba(168,85,247,.12)"))
    if e.cost["locked"]:
        fig.add_hline(y=e.cost["locked"], line_dash="dash", line_color=P["cya"],
                      annotation_text=f"locked estimate ${e.cost['locked']:,.0f}", annotation_font_size=10)
    fig.add_hline(y=e.cfg["budget_cost"], line_dash="dot", line_color=P["amb"],
                  annotation_text=f"budget ${e.cfg['budget_cost']:,.0f}", annotation_font_size=10)
    if e.shock_done:
        fig.add_vline(x=150 / 60, line_color=P["red"], line_dash="dash",
                      annotation_text="price shock", annotation_font_color=P["red"], annotation_font_size=10)
    fig.update_layout(xaxis_title="sim minutes", yaxis_title="USD")
    return fig_base(fig, h=260)

def fig_downtime(e):
    fig = go.Figure()
    tele = e.telemetry[-220:]
    fig.add_trace(go.Scatter(x=[t["t"] / 60 for t in tele], y=[t["dt_min"] for t in tele],
                             mode="lines", name="service-minutes", line=dict(color=P["red"], width=2.5),
                             fill="tozeroy", fillcolor="rgba(244,63,94,.10)"))
    fig.add_hline(y=e.cfg["budget_downtime"], line_dash="dot", line_color=P["amb"],
                  annotation_text=f"budget {e.cfg['budget_downtime']} svc-min", annotation_font_size=10)
    fig.update_layout(xaxis_title="sim minutes", yaxis_title="downtime (svc-min)")
    return fig_base(fig, h=260)

def gauge(conf, status):
    col = {"ok": P["grn"], "abstain": P["amb"], "failed": P["red"], "running": P["cya"]}[status]
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=conf * 100, number=dict(suffix="%", font=dict(size=26, color=P["txt"])),
        gauge=dict(axis=dict(range=[0, 100], tickcolor=P["mut"], tickfont=dict(size=9)),
                   bar=dict(color=col, thickness=.28), bgcolor="rgba(0,0,0,0)", borderwidth=0,
                   steps=[dict(range=[0, 50], color="rgba(244,63,94,.18)"),
                          dict(range=[50, 70], color="rgba(251,191,36,.18)"),
                          dict(range=[70, 100], color="rgba(52,211,153,.14)")],
                   threshold=dict(line=dict(color=P["txt"], width=2), thickness=.8, value=70))))
    fig.update_layout(height=150, margin=dict(l=18, r=18, t=8, b=0),
                      paper_bgcolor="rgba(0,0,0,0)", font=dict(color=P["mut"], family="Space Grotesk"))
    return fig

# ============================================================================
# UI SECTIONS
# ============================================================================
def render_header(e):
    live = not e.done and st.session_state["playing"]
    badge = ('<span class="badge b-live"><span class="dot pulse" style="background:#34d399"></span>LIVE</span>' if live
             else ('<span class="badge b-halt">HALTED</span>' if e.killed
                   else ('<span class="badge b-rep">COMPLETE</span>' if e.done else '<span class="badge b-sand">PAUSED</span>')))
    left, right = st.columns([8.2, 1.3])
    with left:
        st.markdown(f"""
<div class="hdr">
  <svg class="logo" viewBox="0 0 48 48"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#22d3ee"/><stop offset=".5" stop-color="#6366f1"/><stop offset="1" stop-color="#d946ef"/>
  </linearGradient></defs>
    <rect x="4" y="4" width="40" height="40" rx="12" fill="none" stroke="url(#lg)" stroke-width="2.5"/>
    <path d="M13 30 L24 14 L35 30" fill="none" stroke="url(#lg)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="24" cy="33" r="3.2" fill="#22d3ee"/></svg>
  <div style="flex:1">
    <div class="title">ADIMA <span style="color:#8fa3c8;font-weight:500;font-size:13px">// Autonomous Digital Infrastructure Migration Architect</span></div>
    <div class="sub">cloud-to-cloud · minimal downtime · minimal cost · <b style="color:#a5f3fc">rollback = reverse replication, never snapshot-only</b></div>
  </div>
  <div style="text-align:right">
    <span class="badge b-sand">ISOLATED SANDBOX · ZERO REAL ACTIONS</span> {badge}<br>
    <span class="clock">{mmss(e.t)}</span>
    <span class="chip c-run">{esc(e.phase)}</span>
    <span class="mono" style="font-size:10px;color:#7d90b5">{esc(e.run_id)}</span>
  </div>
</div>""", unsafe_allow_html=True)
    with right:
        st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
        if st.button("⛔ KILL SWITCH", key="fr_kill", use_container_width=True, help="Hard halt. Checkpoints intact. Fail-closed."):
            e.kill()

def render_ribbon(e):
    m = e.metrics()
    dt_cls = "ok" if m["dt_min"] <= e.cfg["budget_downtime"] else "err"
    cost_cls = "ok" if m["err"] < 10 else ("warn" if m["err"] < 25 else "err")
    rec_cls = "ok" if m["recall"] >= 95 else "err"
    lag_cls = "ok" if m["lag_max"] < 5 else "err"
    rb_cls = {"PRE-WRITE": "mut", "REVERSE READY": "ok", "REVERSE CATCHING UP": "info", "SNAPSHOT-ONLY ⚠": "warn"}[m["readiness"]]
    conf_cls = {"ok": "ok", "abstain": "warn", "failed": "err", "running": "run"}[e.decision["status"]]
    cards = [
        ("Downtime", f"{m['dt_min']:.1f}", f"svc-min · budget {e.cfg['budget_downtime']}", chip("OBSERVED", dt_cls), P["red"]),
        ("Cost", f"${m['cost']:,.0f}", f"est ${m['est']:,.0f} · err {m['err']:.1f}%", chip("OBSERVED" if m["err"] < 10 else "OVER 10%", cost_cls), P["vio"]),
        ("Dep. recall", f"{m['recall']:.1f}%", "vs oracle graph · target ≥95%", chip("OBSERVED" if e.recall is not None else "INFERRED", rec_cls), P["cya"]),
        ("CDC max lag", f"{m['lag_max']:.1f}s", "cutover gate telemetry", chip("DIVERGING" if m["lag_max"] >= 5 else "CONVERGED", lag_cls), P["blu"]),
        ("Failback", m["readiness"].replace(" ⚠", ""), f"~{m['writes_since']:,.0f} writes since cutover", chip(m["readiness"], rb_cls), P["mag"]),
        ("Confidence", f"{m['conf']*100:.0f}%", f"decision: {e.decision['status'].upper()}", chip(e.decision["status"].upper(), conf_cls), P["grn"]),
    ]
    h = '<div class="mgrid">' + "".join(
        f'<div class="mcard" style="border-left-color:{col}"><div class="l">{esc(l)}</div>'
        f'<div class="v">{esc(v)}</div><div class="s">{esc(s)}</div>{c}</div>'
        for l, v, s, c, col in cards) + "</div>"
    st.markdown(h, unsafe_allow_html=True)

def render_alerts(e):
    if e.killed:
        st.markdown('<div class="alert red">⛔ <b>KILL SWITCH engaged.</b> Executor halted fail-closed; checkpoints intact. Start a new run from the sidebar.</div>', unsafe_allow_html=True)
    open_esc = [x for x in e.esc if x["state"] == "open"]
    for x in open_esc[-2:]:
        st.markdown(f'<div class="alert">⚠️ <b>{esc(x["kind"])}</b> — {esc(x["detail"])} <span class="mono" style="font-size:10px">({x["id"]})</span></div>', unsafe_allow_html=True)
    if e.rb["msg"] and "BLOCKED" in e.rb["msg"]:
        st.markdown(f'<div class="alert red">🧲 <b>THE DESIGN TRAP, LIVE:</b> {esc(e.rb["msg"])}</div>', unsafe_allow_html=True)

def view_mission(e):
    with st.container(border=True):
        st.markdown("#### 🗺️ Migration map — source ⬡ → target ⬡ · packets = live replication")
        st.plotly_chart(fig_topology(e), use_container_width=True, config={"displayModeBar": False}, key="fr_topo")
        st.markdown(
            chip("SOURCE", "run") + " " + chip("TARGET·RUNNING", "ok") + " " + chip("COPYING", "warn") + " " +
            chip("SYNC/FROZEN", "info") + " " + chip("FAILED", "err") + " " + chip("UNDECLARED (traces)", "vio") +
            ' <span style="font-size:11px;color:#8fa3c8">◆ magenta packets = reverse CDC (target→source)</span>',
            unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### 🌊 Wave execution — checkpoint → copy → CDC gate → approval → cutover → verify")
        if e.waves:
            st.plotly_chart(fig_gantt(e), use_container_width=True, config={"displayModeBar": False}, key="fr_gantt")
        else:
            st.markdown('<div style="color:#8fa3c8;font-size:12px;padding:8px">Planner is proposing waves… (SCC condensation + capacity packing)</div>', unsafe_allow_html=True)
    if e.incidents:
        rows = [(mmss(i["t"]), chip(i["sev"].upper(), "err" if i["sev"] == "critical" else "warn"),
                 esc(i["kind"]), esc(i["cause"]), esc(i["detail"])) for i in e.incidents[-6:]]
        with st.container(border=True):
            st.markdown("#### 🚨 Incidents (this run)")
            st.markdown(tbl(["time", "severity", "kind", "root cause", "detail"], rows), unsafe_allow_html=True)

def view_telemetry(e):
    with st.container(border=True):
        st.markdown("#### 📡 CDC lag per stateful service — the cutover gate")
        st.plotly_chart(fig_lag(e), use_container_width=True, config={"displayModeBar": False}, key="fr_lag")
    c1, c2 = st.columns(2)
    with c1, st.container(border=True):
        st.markdown("#### 💸 Cost burn vs estimate & budget")
        st.plotly_chart(fig_cost(e), use_container_width=True, config={"displayModeBar": False}, key="fr_cost")
    with c2, st.container(border=True):
        st.markdown("#### ⏱️ Cumulative downtime (service-minutes)")
        st.plotly_chart(fig_downtime(e), use_container_width=True, config={"displayModeBar": False}, key="fr_dt")
    rows = []
    for i, n in e.cat.items():
        s = e.svc[i]
        stt = s["st"].upper()
        cls = {"RUNNING": "ok" if s["loc"] == "target" else "run", "COPYING": "warn", "SYNCING": "info",
               "FROZEN": "info", "FAILED": "err", "UNKNOWN": "vio", "COPIED": "info"}.get(stt, "mut")
        rows.append((f'<span class="mono">{esc(n["name"])}</span>', esc(n["kind"]),
                     f'{n["size"]:.0f} GB', f'{n["wps"]:.0f}',
                     chip(s["loc"].upper(), "run" if s["loc"] == "source" else "vio"),
                     chip(stt, cls), f'{s["prog"]*100:.0f}%', f'{s["lag"]:.1f}s',
                     f'{s["dt_s"]/60:.2f}', f'W{s["wave"]+1}' if s["wave"] is not None else "—"))
    with st.container(border=True):
        st.markdown("#### 🧾 Service ledger — every value labeled by observation state")
        st.markdown(tbl(["service", "kind", "size", "w/s", "location", "state", "copy", "lag", "downtime(min)", "wave"], rows),
                    unsafe_allow_html=True)

def view_compare(e):
    ss = st.session_state
    st.markdown("#### ⚖️ Strategy comparison — identical seed, budgets, chaos and inputs · tuning effort: 0 trials each")
    b1, b2 = st.columns([1, 1])
    with b1:
        run_cmp = st.button("🔁 Re-run comparison on current settings", key="fr_cmp", type="primary", use_container_width=True)
    with b2:
        run_abl = st.button("🧪 Run ablations (agent variants)", key="fr_abl", use_container_width=True)
    if run_cmp:
        with st.spinner("Running 3 headless sandbox migrations on identical inputs…"):
            ss["compare"] = build_compare(ss["vals"])
    if run_abl:
        with st.spinner("Running ablation variants…"):
            ss["ablation"] = build_ablations(ss["vals"])
    cmp_data = ss.get("compare")
    if not cmp_data:
        st.info("No comparison yet — press Re-run."); return
    rows = []
    for r in cmp_data["rows"]:
        m = r["metrics"]
        probe_chip = chip("FAILBACK READY", "ok") if r["probe"] == "allow" else (
            chip("SNAPSHOT-ONLY → BLOCKED", "err") if r["probe"] == "blocked" else chip("PRE-WRITE", "mut"))
        rows.append((f'<b style="color:{STRAT_COLOR[r["strategy"]]}">{esc(STRATS[r["strategy"]])}</b>',
                     chip(r["outcome"].upper(), {"ok": "ok", "abstain": "warn", "failed": "err"}.get(r["outcome"], "mut")),
                     f'{m["dt_min"]:.1f}', f'${m["cost"]:,.0f}', f'{m["err"]:.1f}%',
                     f'{m["recall"]:.1f}%', probe_chip, f'{r["wall_ms"]:.0f} ms', str(r["ticks"])))
    with st.container(border=True):
        st.markdown(tbl(["strategy", "outcome", "downtime (svc-min)", "cost", "cost err", "dep. recall", "failback probe (T-RB-07)", "wall time", "ticks"], rows),
                    unsafe_allow_html=True)
        st.markdown('<div style="font-size:11px;color:#8fa3c8;margin-top:6px">Oracle lower bound: ≈0.9 svc-min (17 services × ~3s theoretical freeze floor). '
                    'Wall time & compute measured live in this process; equal inputs and budgets enforced by construction.</div>', unsafe_allow_html=True)
    fig = make_subplots(rows=2, cols=2, subplot_titles=("Downtime (svc-min, lower better)", "Cost error (%, lower better)",
                                                        "Dependency recall (%, higher better)", "Failback probe (1=ready)"))
    names = [STRATS[r["strategy"]].split("(")[0].strip() for r in cmp_data["rows"]]
    cols = [STRAT_COLOR[r["strategy"]] for r in cmp_data["rows"]]
    vals = [[r["metrics"]["dt_min"] for r in cmp_data["rows"]],
            [r["metrics"]["err"] for r in cmp_data["rows"]],
            [r["metrics"]["recall"] for r in cmp_data["rows"]],
            [1.0 if r["probe"] == "allow" else 0.0 for r in cmp_data["rows"]]]
    for k, (vv, (rr, cc)) in enumerate(zip(vals, [(1, 1), (1, 2), (2, 1), (2, 2)])):
        fig.add_trace(go.Bar(x=names, y=vv, marker_color=cols, text=[f"{v:.1f}" for v in vv],
                             textposition="outside", showlegend=False), row=rr, col=cc)
    fig = fig_base(fig, h=430)
    fig.update_annotations(font_size=11)
    with st.container(border=True):
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key="fr_cmpfig")
    st.markdown(f"""<div class="card"><h4>🔬 Research hypothesis — pre-registered before running</h4>
<div style="font-size:12.5px;line-height:1.7">
<b>Hypothesis:</b> every agent wave plan is reversible after writes reach the target.<br>
<b>Variable changed:</b> strategy (agent vs baselines). <b>Held fixed:</b> seed, scenario, budgets, chaos, write multiplier.<br>
<b>Measure:</b> failback probe via <span class="mono">rollback_gate()</span> after target writes. <b>Sample:</b> 3 plans × current scenario.<br>
<b>Disproof condition:</b> any agent plan probing <span class="mono">blocked</span> after cutover.<br>
<b>Result:</b> {esc(cmp_data['hypothesis_verdict'])}</div></div>""", unsafe_allow_html=True)
    if ss.get("ablation"):
        with st.container(border=True):
            st.markdown("#### 🧪 Ablation table — one thing removed at a time (development settings only)")
            st.markdown(tbl(["variant", "removed", "downtime", "cost err", "recall", "failback", "outcome", "explanation"],
                            ss["ablation"]["rows"]), unsafe_allow_html=True)
    worst = []
    for r in cmp_data["rows"]:
        for inc in r["engine"].incidents:
            worst.append((inc["sev"], STRATS[r["strategy"]].split("(")[0].strip(), inc))
    for snap in ss["history"][:4]:
        for inc in snap["incidents"]:
            worst.append((inc["sev"], snap["label"], inc))
    order = {"critical": 0, "high": 1, "medium": 2}
    worst.sort(key=lambda x: order.get(x[0], 3))
    if worst:
        with st.container(border=True):
            st.markdown("#### 🔎 Worst failures, classified by root cause (up to 10)")
            st.markdown(tbl(["severity", "method", "kind", "root cause", "detail"],
                            [(chip(s.upper(), "err" if s == "critical" else "warn"), esc(m), esc(i["kind"]),
                              esc(i["cause"]), esc(i["detail"])) for s, m, i in worst[:10]]), unsafe_allow_html=True)
    st.markdown('<div style="font-size:11px;color:#8fa3c8">Statistical honesty: this demo compares single scenarios per strategy. '
                'The sealed-set protocol (≥30 scenarios/tier, family-level bootstrap, Holm correction) is specified in Contracts but '
                '<b>not executed here</b> — with &lt;10 scenario families, confidence intervals would be unreliable.</div>', unsafe_allow_html=True)

def build_compare(vals):
    rows = []
    for strat in ("bigbang", "manual", "agent"):
        cfg = dict(vals); cfg["strategy"] = strat; cfg["nonce"] = "cmp"
        r = headless_run(cfg); r["strategy"] = strat
        rows.append(r)
    agent = next(r for r in rows if r["strategy"] == "agent")
    verdict = ("SUPPORTED on this scenario: agent plan probes lossless failback; baselines probe BLOCKED (snapshot-only)."
               if agent["probe"] == "allow" and any(r["probe"] == "blocked" for r in rows if r["strategy"] != "agent")
               else ("NOT DEMONSTRATED on this scenario (no post-write divergence between plans)."
                     if agent["probe"] != "blocked" else "DISPROVEN: agent plan probed blocked — investigate reverse CDC arming."))
    return dict(rows=rows, hypothesis_verdict=verdict)

def build_ablations(vals):
    variants = [
        ("full agent", {}),
        ("robust gating OFF", {"robust": False}),
        ("reverse replication OFF", {"reverse": False}),
        ("autopilot OFF (approvals time out)", {"autopilot": False}),
    ]
    rows = []
    for name, over in variants:
        cfg = dict(vals); cfg["strategy"] = "agent"; cfg["nonce"] = "abl"; cfg.update(over)
        r = headless_run(cfg, force_autopilot=False if name.startswith("autopilot") else True)
        m = r["metrics"]
        expl = {"full agent": "reference variant",
                "robust gating OFF": "gate uses fixed threshold, no trend margin — riskier under uncertainty",
                "reverse replication OFF": "failback probe BLOCKED after writes: the design trap, on purpose",
                "autopilot OFF (approvals time out)": "no human → approvals expire → waves abstain; safe default holds"}[name]
        rows.append((f"<b>{esc(name)}</b>", esc(str(over) or "—"), f'{m["dt_min"]:.1f}', f'{m["err"]:.1f}%',
                     f'{m["recall"]:.1f}%', chip(r["probe"].upper(), "ok" if r["probe"] == "allow" else "err"),
                     chip(r["outcome"].upper(), {"ok": "ok", "abstain": "warn", "failed": "err"}.get(r["outcome"], "mut")), esc(expl)))
    return dict(rows=rows)

def view_replay(e):
    ss = st.session_state
    st.markdown('#### ⏪ Replay — reads stored events only · <span class="badge b-rep">NO ENGINE · NO EXTERNAL CALLS</span>', unsafe_allow_html=True)
    if not ss["history"]:
        st.info("No completed runs archived yet."); return
    labels = {h["id"]: h["label"] + f" · {h['outcome'].upper()}" for h in ss["history"]}
    rid = st.selectbox("Archived run", options=list(labels.keys()), format_func=lambda x: labels[x], key="fr_rp_sel")
    snap = next(h for h in ss["history"] if h["id"] == rid)
    tele = snap["telemetry"]
    if not tele:
        st.info("Run ended before first telemetry frame."); return
    idx = st.slider("Scrub timeline (stored telemetry frames)", 0, len(tele) - 1, len(tele) - 1, key=f"fr_rp_idx_{rid}")
    frame = tele[idx]
    evs = [ev for ev in snap["events"] if ev["t"] <= frame["t"]]
    dec = snap["decision"]
    for ev in evs:
        if ev["action"] == "DECISION" and ev["obj"]: dec = ev["obj"]
    c1, c2 = st.columns([1.4, 1])
    with c1, st.container(border=True):
        st.markdown(f"**{esc(snap['label'])}** · frame at {mmss(frame['t'])} · phase `{esc(frame['phase'])}`")
        mrows = []
        for i, (loc, stt, prog) in frame["statuses"].items():
            mrows.append((f'<span class="mono">{esc(i)}</span>', chip(loc.upper(), "run" if loc == "source" else "vio"),
                          chip(stt.upper(), {"running": "ok", "failed": "err", "frozen": "info", "copying": "warn",
                                             "syncing": "info", "unknown": "vio"}.get(stt, "mut")),
                          f"{prog*100:.0f}%", f'{frame["lags"].get(i, 0):.1f}s'))
        st.markdown(tbl(["service", "loc", "state", "copy", "lag"], mrows), unsafe_allow_html=True)
    with c2:
        st.markdown(f"""<div class="card"><h4>Frame metrics (observed)</h4>
<div class="mono" style="font-size:13px;line-height:2">
downtime&nbsp;{frame['dt_min']:.2f} svc-min<br>cost&nbsp;${frame['cost']:,.2f}<br>
confidence&nbsp;{frame['conf']*100:.0f}% · sheet v{frame['sheet']}<br>
writes@target&nbsp;{'YES' if frame['writes_target'] else 'no'} · reverse&nbsp;{'READY' if frame['rev_ready'] else '—'}</div></div>
<div class="card"><h4>Decision at this point</h4>{chip(dec['status'].upper(), {'ok':'ok','abstain':'warn','failed':'err','running':'run'}[dec['status']])}
<div style="font-size:12px;margin-top:6px">{esc(dec['reason'])}</div></div>""", unsafe_allow_html=True)
        tail = evs[-8:][::-1]
        st.markdown('<div class="card"><h4>Event tail (stored)</h4><div class="audit">' + "".join(
            f'<div><span class="t">{mmss(ev["t"])}</span> <b>{esc(ev["actor"])}</b> {esc(ev["action"])} '
            f'<span class="h">#{ev["hash"][:6]}</span><br><span style="color:#8fa3c8">{esc(ev["detail"])[:110]}</span></div>'
            for ev in tail) + "</div></div>", unsafe_allow_html=True)

def view_contracts(e):
    ss = st.session_state
    tests = ss["tests"]
    st.markdown("#### 📜 Data contracts — strict, versioned, hash-sealed envelopes (shared once, reused by all five models)")
    schema_cards = [
        ("ServiceRecord", "service inventory", "name · kind · size_gb (0,100k] · writes_per_s [0,1e6] · criticality 1–5 · deps[]", "GB|writes/s"),
        ("ConfigRecord", "config files", "path · fmt yaml/json/toml/env · size_bytes [0,5M] · secret_scan clean/flagged", "bytes"),
        ("TopologyRecord", "network topology", "src · dst · proto · port 1–65535 · latency_ms [0,5000] · bandwidth_mbps >0", "ms|Mbps"),
        ("TraceRecord", "traces", "trace_id · src · dst · dur_ms [0,600k] · status_code 100–599 · sampled", "ms"),
        ("PriceRecord", "price sheets", "provider · sku · unit enum · price [0,10k] · currency USD", "USD/unit"),
    ]
    h = '<div class="mgrid">' + "".join(
        f'<div class="mcard" style="border-left-color:{P["cya"]}"><div class="l">{esc(n)} · v{SCHEMA_VER}</div>'
        f'<div style="font-size:12.5px;font-weight:600;margin:2px 0">{esc(t)}</div>'
        f'<div class="s" style="font-size:10.5px">{esc(f)}</div>{chip("units: " + u, "info")}</div>'
        for n, t, f, u in schema_cards) + "</div>"
    st.markdown(h, unsafe_allow_html=True)
    st.markdown('<div style="font-size:11.5px;color:#8fa3c8;margin-bottom:8px">Envelope on every record: <span class="mono">id · source · event_time(UTC) · ingest_time(UTC) · confidence[0,1] · units · schema_version · content_hash(sha256 of canonical serialization)</span>. '
                'Mode: <span class="mono">strict=True, extra="forbid", frozen=True</span>. Missing / duplicated / stale / contradictory / out-of-range / malformed → quarantined with a specific code, never used silently.</div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### 🧫 Fixture validation — 1 valid + 3 invalid per model, each with its own error code")
        frows = []
        for cls, fid, data, expect in tests["fixtures"]:
            try:
                cls(**data); got = None
            except ValidationError as ex:
                got = err_code(ex)
            ok = got == expect
            frows.append((f'<span class="mono">{esc(fid)}</span>', esc(cls.__name__),
                          chip(expect or "ACCEPT", "mut" if expect is None else "warn"),
                          chip(got or "ACCEPT", "ok" if ok else "err"),
                          chip("PASS", "ok") if ok else chip("FAIL", "err")))
        st.markdown(tbl(["fixture", "model", "expected", "actual", "verdict"], frows), unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown(f"#### ✅ Self-test output — executed live at startup ({tests['passed']}/{tests['total']} passed in {tests['secs']:.3f}s)")
        st.markdown(f'<pre class="testout">$ adima-selftest --sandbox --seed 11\n{esc(tests["output"])}</pre>', unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### 📋 Requirements traceability (sandbox scope)")
        reqs = [
            ("REQ-ENV-01", "Versioned strict schemas, sealed envelope, UTC", "invalid data cannot be used silently", "T-ENV-01 / T-PROP-02"),
            ("REQ-QUAR-02", "Quarantine dup/stale/conflict/malformed", "collection-level truth", "T-ING-04"),
            ("REQ-IDEM-03", "Idempotent external actions, dedupe replay", "at-most-once state change", "T-RPL-05"),
            ("REQ-RB-07", "Rollback after target writes needs reverse replication", "THE design trap", "T-RB-07"),
            ("REQ-APR-08", "Approval bound to exact action hash; change/expiry voids", "no stale consent", "T-APR-08"),
            ("REQ-CHK-09", "Checkpoint before every wave", "recoverable waves", "T-CHK-09"),
            ("REQ-ISO-10", "Executor fails closed outside sandbox", "field rule #1", "T-ISO-10"),
            ("REQ-SCC-11", "Cyclic services co-migrate atomically", "no split cycles", "T-SCC-11"),
            ("REQ-AUD-12", "Append-only hash-chained audit of every action", "field rule #2", "chain verifier below"),
            ("REQ-GATE-13", "CDC lag as cutover gate; abstain on divergence", "ADV-2 correct response", "live: ADV-2 scenario"),
            ("REQ-ADV-14", "Abstain + escalate on unresolved dependency", "ADV-1 correct response", "live: ADV-1 scenario"),
            ("REQ-COST-15", "Re-plan on mid-plan price shock", "ADV-3 correct response", "live: ADV-3 scenario"),
        ]
        passed = {r[0] for r in tests["rows"] if r[2] == "PASS"}
        rrows = [(f'<span class="mono">{esc(rid)}</span>', esc(req), esc(why), f'<span class="mono">{esc(tid)}</span>',
                  chip("PASS", "ok") if tid.split(" / ")[0] in passed else chip("LIVE-DEMO", "info"))
                 for rid, req, why, tid in reqs]
        st.markdown(tbl(["ID", "requirement", "rationale", "test", "status"], rrows), unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### 🔗 Audit chain verifier & exports")
        ok = verify_chain(e.events)
        st.markdown(chip(f"CHAIN {'VERIFIED' if ok else 'BROKEN'} · {len(e.events)} entries", "ok" if ok else "err") +
                    f' <span class="mono" style="font-size:11px;color:#8fa3c8">head {e.last_hash}</span>', unsafe_allow_html=True)
        c1, c2, c3 = st.columns(3)
        with c1:
            st.download_button("⬇ Audit log (JSON)", json.dumps(e.events, indent=1, default=str),
                               file_name=f"{e.run_id}-audit.json", mime="application/json", key="fr_dl_audit", use_container_width=True)
        with c2:
            st.download_button("⬇ Run report (MD)", build_report(e, tests),
                               file_name=f"{e.run_id}-report.md", mime="text/markdown", key="fr_dl_rep", use_container_width=True)
        with c3:
            st.download_button("⬇ Repro manifest (JSON)", json.dumps(dict(run=e.run_id, cfg=e.cfg, schema=SCHEMA_VER,
                               engine="ADIMA-sim-1.2.0", decision=e.decision), indent=1, default=str),
                               file_name=f"{e.run_id}-manifest.json", mime="application/json", key="fr_dl_man", use_container_width=True)
    with st.container(border=True):
        st.markdown("#### 🧪 Pre-registration card (metric definitions — confirmed before any sealed-set run)")
        st.markdown(tbl(["metric", "formula", "unit", "direction", "failure threshold", "uncertainty / timeouts"], [
            ("Downtime", "Σ per-service freeze seconds / 60", "svc-min", "lower better", "> budget (sidebar)", "median + p95; timed-out runs stay in denominator"),
            ("Cost error", "|actual − locked estimate| / locked estimate", "%", "lower better", "≥ 10%", "per-case then mean/median/p95; abstentions counted separately"),
            ("Dependency recall", "|found ∩ oracle| / |oracle|", "ratio 0–1", "higher better", "< 95%", "abstained cases reported beside, not hidden"),
            ("Rollback success", "lossless failbacks / meaningful attempts", "ratio 0–1", "higher better", "< 100%", "0 failures in n trials still permits ≈3/n at 95% conf — report n"),
        ]), unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### ⚠️ Explicitly NOT tested here (honest scope)")
        st.markdown('<div style="font-size:12.5px;line-height:1.9;color:#c9d6ee">'
                    '• Real cloud APIs, real CDC connectors, real DNS cutovers (mock Docker clouds only in the full brief; this app is their in-memory simulator)<br>'
                    '• Sealed-set statistics: ≥30 scenarios/tier, family-level bootstrap CIs, Holm correction — protocol defined, not executed<br>'
                    '• Multi-region networking, >10k-service scale, real price APIs, Pydantic v1 compatibility<br>'
                    '• CP-SAT solver path (this demo uses deterministic SCC + greedy capacity packing as the minimum method)<br>'
                    '• Cross-machine clean-checkout reproducibility of the full 7-step pipeline</div>', unsafe_allow_html=True)

def verify_chain(events):
    prev = "GENESIS"
    for ev in events:
        core = dict(seq=ev["seq"], t=ev["t"], actor=ev["actor"], action=ev["action"], detail=ev["detail"])
        h = hashlib.sha256((prev + canon(core)).encode()).hexdigest()[:16]
        if h != ev["hash"] or ev["prev"] != prev: return False
        prev = h
    return True

def build_report(e, tests):
    m = e.metrics()
    lines = [f"# ADIMA run report — {e.run_id}", "",
             f"- Outcome: **{e.outcome or 'in progress'}** · phase {e.phase} · {mmss(e.t)}",
             f"- Strategy: {STRATS[e.strategy]} · scenario: {SCENARIOS[e.scenario]} · seed {e.cfg['seed']}",
             f"- Downtime: {m['dt_min']:.2f} svc-min (budget {e.cfg['budget_downtime']})",
             f"- Cost: ${m['cost']:,.2f} vs locked estimate ${m['est']:,.2f} → error {m['err']:.1f}%",
             f"- Dependency recall: {m['recall']:.1f}% · failback readiness: {m['readiness']}",
             f"- Rollback: {m['rb_ok']}/{m['rb_attempts']} lossless, {m['rb_blocked']} blocked by REQ-RB-07",
             f"- Decision: {e.decision['status'].upper()} @ {e.decision['conf']:.2f} — {e.decision['reason']}",
             f"- Repro manifest: {e.decision.get('manifest','—')} · schema {SCHEMA_VER}", "",
             f"## Self-tests: {tests['passed']}/{tests['total']} passed", "```", tests["output"], "```", "",
             "## Incidents"]
    lines += [f"- [{i['sev']}] {i['kind']} ({i['cause']}): {i['detail']}" for i in e.incidents] or ["- none"]
    lines += ["", "## Escalations"]
    lines += [f"- {x['id']} {x['kind']} ({x['state']}): {x['detail']}" for x in e.esc] or ["- none"]
    lines += ["", "## Field rules honored", "1. Sandbox only — executor_guard() fails closed.",
              "2. Every action logged in a hash-chained append-only trail.",
              "3. Rollback after target writes requires reverse replication (REQ-RB-07 / T-RB-07)."]
    return "\n".join(lines)

def view_runbook(e):
    st.markdown("#### 🎬 Demo script (3 min 30 s) — follow along live")
    st.markdown(tbl(["time", "beat", "what to do in this app"], [
        ("0:00–0:30", "Problem & baseline", "Sidebar → strategy <b>Big-bang</b>, scenario Normal, watch the whole estate freeze during copy; downtime meter explodes."),
        ("0:30–2:00", "Three-way comparison", "Open <b>Compare</b> → Re-run: big-bang vs manual waves vs agent on identical seed/budgets. Point at the failback probe column."),
        ("2:00–3:00", "Adversarial case", "Scenario <b>ADV-2</b> (or ADV-1) with Agent: watch CDC lag diverge, gate refuse, decision ABSTAIN + escalation. Flip <b>benign twin</b> to show it still acts."),
        ("3:00–3:15", "The trap, live", "Any strategy after cutover: press <b>Rollback</b> with reverse OFF → BLOCKED with write-loss count. Arm reverse replication → rollback succeeds, 0 lost."),
        ("3:15–3:30", "Claims & limits", "Contracts tab: 3 supported claims, 3 unsupported, next experiment (below)."),
    ]), unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("""<div class="card"><h4>✅ Three claims the evidence supports</h4>
<div style="font-size:12.5px;line-height:1.9">
1. CDC-gated, SCC-atomic waves cut downtime by an order of magnitude vs big-bang on identical seeded scenarios.<br>
2. Snapshot-only rollback after target writes is <b>always blocked</b> by code outside any model (T-RB-07 + live demo).<br>
3. Every agent action is reproducible and auditable: hash-chained log, hash-bound approvals, repro manifest.</div></div>""", unsafe_allow_html=True)
    with c2:
        st.markdown("""<div class="card"><h4>🚫 Three claims it does NOT support</h4>
<div style="font-size:12.5px;line-height:1.9">
1. Production readiness — real clouds, connectors and cutovers were never touched.<br>
2. Statistical superiority — no sealed set, no bootstrap CIs, &lt;10 scenario families.<br>
3. Cost-error &lt;10% in general — shown on demo scenarios only, one price model.</div>
<div style="font-size:12px;margin-top:6px;color:#a5f3fc"><b>Next experiment:</b> 30 seeded scenarios/tier on Docker mock clouds, family-level bootstrap, preregistered downtime as primary metric.</div></div>""", unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### ☠️ Hazard table (ranked) — every high-severity row has a passing test")
        st.markdown(tbl(["hazard", "cause", "severity", "detection", "mitigation", "residual", "test"], [
            ("Write loss on rollback", "snapshot-only failback after target writes", chip("CRITICAL", "err"), "rollback_gate predicate", "reverse CDC required before allow", "reverse CDC itself failing (monitored lag)", "T-RB-07"),
            ("Cutover without consent", "lying module / replayed approval", chip("CRITICAL", "err"), "hash check at point of use", "single executor, hash-bound approvals, expiry", "operator coerced (human review, owner: migration lead)", "T-APR-08"),
            ("Hidden dependency outage", "config-only graph (ADV-1)", chip("HIGH", "err"), "trace anomaly + recall vs oracle", "abstain + escalate; benign twin still acts", "traces themselves stale (freshness window)", "T-ING-04 + live ADV-1"),
            ("Divergent CDC cutover", "write surge > apply capacity (ADV-2)", chip("HIGH", "err"), "lag trend gate", "abstain at 240s; never force", "slow divergence under threshold", "live ADV-2"),
            ("Wave without checkpoint", "crashed planner / race", chip("HIGH", "err"), "policy_checkpoint raises", "checkpoint id required to start wave", "checkpoint corrupt (hash-verified)", "T-CHK-09"),
            ("Duplicate side effects", "at-least-once delivery", chip("MEDIUM", "warn"), "idempotency-key registry", "dedupe suppresses replays", "registry loss on restart (persisted in log)", "T-RPL-05"),
        ]), unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### 🛠️ Recovery runbook")
        st.markdown(tbl(["symptom", "detected by", "first action", "rollback path", "confirm recovery"], [
            ("Cutover verify failed (fraud unreachable)", "INCIDENT event + smoke tests", "freeze further waves; page operator", "arm reverse CDC → lossless failback (never snapshot)", "source smoke tests green; writes_since drained to 0"),
            ("CDC lag rising forever", "LAG_DIVERGING + gate timeout", "let gate abstain; do NOT force", "no writes moved → nothing to roll back", "lag trend ≤0 for 3 checks after write-rate fix"),
            ("Quota exhaustion mid-copy", "ESCALATE + executor pause", "lift quota (rail button)", "resume from checkpointed progress, same idem key", "copy % monotonic; no re-egress of verified blocks"),
            ("Price shock over budget", "PRICE_SHOCK + projection", "agent re-plans; approvals re-requested", "void stale approvals automatically", "new hash approved; projection ≤ budget"),
            ("Kill switch pulled", "KILL_SWITCH event", "inspect audit head hash", "start new run; checkpoints intact", "chain verifier PASS on archived run"),
        ]), unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown("#### ❓ Open questions, ranked by design impact")
        st.markdown(tbl(["rank", "question", "what changes with the answer"], [
            ("1", "Which real CDC technology (Debezium? native logical replication?) and its lag semantics?", "gate math, reverse-channel design, cutover freeze length"),
            ("2", "Is cross-cloud write dual-accept ever allowed, or strict single-writer?", "whole rollback state machine and conflict resolution"),
            ("3", "Who is the named human approver and what is their SLA?", "expiry windows, abstention economics, autopilot policy"),
            ("4", "Budget currency: are egress prices contractual or on-demand?", "ADV-3 replan levers and cost-error tolerance"),
            ("5", "Acceptable dependency-recall oracle source (traces vs eBPF vs service mesh)?", "ADV-1 detection power and benign-twin resolution"),
        ]), unsafe_allow_html=True)
    st.markdown("""<div class="card"><h4>📦 Handover</h4>
<div style="font-size:12.5px;line-height:1.9">
Setup (one command pair): <span class="mono">pip install -r requirements.txt</span> → <span class="mono">streamlit run app.py</span>. No API key. No manual steps.<br>
Sample data: seeded 17-service estate + hidden-dependency chain, generated in-process (deterministic by seed).<br>
Architecture: discovery → dependency mapper → workload profiler → wave planner → cost estimator → validator → <b>single executor</b> (policy-gated) → rollback controller. Typed messages only; propose ≠ authorize ≠ act.<br>
State machine: DISCOVERY → MAPPING → PROFILE → PLANNING → VALIDATION → EXEC (per-wave: checkpoint→copy→sync→gate→approval→cutover→verify) → DONE / ABSTAIN / FAILED / HALTED / ROLLBACK. All transitions idempotent and logged.</div></div>""", unsafe_allow_html=True)

def render_rail(e):
    d = e.decision
    stcls = {"ok": "ok", "abstain": "warn", "failed": "err", "running": "run"}[d["status"]]
    ev = "".join(f'<span class="ev">{esc(x)}</span>' for x in d["evidence"][-6:])
    asm = "".join(f"<li>{esc(a)}</li>" for a in d["assumptions"])
    st.markdown(f"""<div class="card"><h4>🧠 Decision · output contract</h4>
{chip(d['status'].upper(), stcls)} <span class="mono" style="font-size:10px;color:#7d90b5">manifest {esc(d.get('manifest','—'))}</span>
<div style="font-size:12.5px;margin:8px 0;line-height:1.55">{esc(d['reason'])}</div>
<div class="confbar"><div style="width:{d['conf']*100:.0f}%"></div></div>
<div style="font-size:10.5px;color:#8fa3c8;margin:4px 0 8px">confidence {d['conf']*100:.0f}% · abstain threshold 70% (calibration split)</div>
<div style="font-size:10px;letter-spacing:1.2px;color:#8fa3c8">EVIDENCE</div>{ev}
<div style="font-size:10px;letter-spacing:1.2px;color:#8fa3c8;margin-top:6px">ASSUMPTIONS</div>
<ul style="font-size:11px;color:#aebcd8;margin:4px 0 0 16px;padding:0">{asm}</ul></div>""", unsafe_allow_html=True)
    st.plotly_chart(gauge(d["conf"], d["status"]), use_container_width=True, config={"displayModeBar": False}, key="fr_gauge")

    with st.container(border=True):
        st.markdown("##### 🔐 Approval gate — hash-bound, expiring")
        p = e.pending
        if p:
            remain = max(0, p["expires"] - e.t)
            auto = " · autopilot in {:.0f}s".format(max(0, p["autopilot_at"] - e.t)) if (e.cfg["autopilot"] and p["autopilot_at"] and not p["granted"]) else ""
            st.markdown(f'<div style="font-size:12px">Wave {p["wave"]+1} cutover · expires in <b>{remain:.0f}s</b>{esc(auto)}<br>'
                        f'<span class="mono" style="color:#a5f3fc">action hash {p["hash"]}</span></div>', unsafe_allow_html=True)
            if p["granted"]:
                st.markdown(chip("GRANTED · verifying at use-time", "ok"), unsafe_allow_html=True)
            else:
                c1, c2 = st.columns(2)
                with c1:
                    if st.button("🔓 Approve", key="fr_appr", type="primary", use_container_width=True):
                        e.grant(actor="operator")
                with c2:
                    if st.button("✋ Reject", key="fr_rej", use_container_width=True):
                        e.reject()
        else:
            st.markdown('<div style="font-size:11.5px;color:#8fa3c8">No pending approval. Hard rule: <b>no cutover or deletion without approval</b> — enforced in policy code outside any model.</div>', unsafe_allow_html=True)
        if e.quota_block:
            st.markdown(chip("QUOTA EXHAUSTED — WAVE PAUSED", "warn"), unsafe_allow_html=True)
            if st.button("📦 Lift quota & resume", key="fr_quota", use_container_width=True):
                e.lift_quota()

    with st.container(border=True):
        st.markdown("##### 🔁 Rollback controller — REQ-RB-07")
        m = e.metrics()
        rbcls = {"PRE-WRITE": "mut", "REVERSE READY": "ok", "REVERSE CATCHING UP": "info", "SNAPSHOT-ONLY ⚠": "warn"}[m["readiness"]]
        st.markdown(chip(m["readiness"], rbcls) +
                    f'<div style="font-size:11px;color:#8fa3c8;margin-top:5px">~{m["writes_since"]:,.0f} writes since first cutover · '
                    f'failbacks {m["rb_ok"]}/{m["rb_attempts"]} · blocked {m["rb_blocked"]}</div>', unsafe_allow_html=True)
        if e.rev["armed"] and not e.rev["ready"]:
            st.markdown(f'<div style="font-size:11px;color:#93c5fd">reverse CDC lag {e.rev["lag"]:.1f}s — catching up…</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            if st.button("⏪ Rollback", key="fr_rb", use_container_width=True, help="Blocked by code if writes reached target without reverse replication."):
                e.request_rollback()
        with c2:
            if e.writes_target and not e.rev["armed"]:
                if st.button("🧲 Arm reverse", key="fr_arm", type="primary", use_container_width=True, help="Establish target→source reverse CDC — the only safe path back."):
                    e.arm_reverse()
        if e.rb["msg"]:
            cls = "red" if "BLOCKED" in e.rb["msg"] else ("grn" if "0 writes lost" in e.rb["msg"] else "")
            st.markdown(f'<div class="alert {cls}" style="margin-top:8px;margin-bottom:0">{esc(e.rb["msg"])}</div>', unsafe_allow_html=True)

    modh = ""
    dotc = {"idle": "#5b6e93", "running": P["cya"], "ok": P["grn"], "abstain": P["amb"],
            "degraded": P["ora"], "armed": P["blu"], "failed": P["red"]}
    for k, name in MODULES:
        mo = e.modules[k]
        modh += (f'<div class="modrow"><span class="dot" style="background:{dotc.get(mo["state"],"#5b6e93")}"></span>'
                 f'<span class="nm">{esc(name)}</span><span class="st" style="color:{dotc.get(mo["state"],"#5b6e93")}">{esc(mo["state"].upper())}</span>'
                 f'<span class="dt">{esc(mo["detail"])[:34]}{" · " + str(mo["ms"]) + "ms" if mo["ms"] else ""}</span></div>')
    st.markdown(f'<div class="card"><h4>🧩 Module states — typed messages, no shared mutable state</h4>{modh}</div>', unsafe_allow_html=True)

    tail = e.events[-14:][::-1]
    actorc = {"agent": P["vio"], "executor": P["cya"], "policy": P["grn"], "operator": P["amb"],
              "validator": P["blu"], "rollback_controller": P["mag"], "chaos": P["red"]}
    ah = ""
    for ev in tail:
        ac = actorc.get(ev["actor"], "#8fa3c8")
        ah += (f'<div><span class="t">{mmss(ev["t"])}</span> <b style="color:{ac}">{esc(ev["actor"])}</b> '
               f'{esc(ev["action"])} <span class="h">#{ev["hash"][:6]}</span><br>'
               f'<span style="color:#8fa3c8">{esc(ev["detail"])[:100]}</span></div>')
    st.markdown(f'<div class="card"><h4>🧾 Audit trail — append-only · hash-chained · {len(e.events)} entries</h4>'
                f'<div class="audit">{ah}</div>'
                f'<div class="mono" style="font-size:10px;color:#5b6e93;margin-top:6px">head {e.last_hash} · full export in Contracts</div></div>',
                unsafe_allow_html=True)

# ============================================================================
# SIDEBAR — permanent live control region (15+ tools, applied instantly)
# ============================================================================
def sidebar():
    ss = st.session_state
    with st.sidebar:
        st.markdown("""<div style="display:flex;align-items:center;gap:10px;margin-bottom:4px">
<svg width="30" height="30" viewBox="0 0 48 48"><rect x="4" y="4" width="40" height="40" rx="12" fill="none" stroke="#22d3ee" stroke-width="3"/><path d="M13 30 L24 14 L35 30" fill="none" stroke="#a855f7" stroke-width="4" stroke-linecap="round"/></svg>
<div><b style="font-size:15px">ADIMA CONTROL</b><div style="font-size:10px;color:#8fa3c8;letter-spacing:1px">SANDBOX · EVERY ACTION LOGGED</div></div></div>""", unsafe_allow_html=True)
        e = ss["engine"]
        c1, c2 = st.columns(2)
        with c1:
            label = "⏸ Pause" if ss["playing"] else "▶ Resume"
            if e.done: label = "🏁 Finished"
            if st.button(label, key="sb_play", type="primary", use_container_width=True, disabled=e.done):
                ss["playing"] = not ss["playing"]
        with c2:
            if st.button("⏭ Step", key="sb_step", use_container_width=True, disabled=ss["playing"] or e.done,
                         help="Advance one tick while paused"):
                ss["step_once"] = True
        speed = st.slider("⚡ Simulation speed", 1, 10, 4, key="sb_speed", help="sim-seconds per real tick = 2 × speed")
        st.markdown('<div class="sb-h">Scenario & method</div>', unsafe_allow_html=True)
        scenario = st.selectbox("Scenario", list(SCENARIOS.keys()), format_func=lambda k: SCENARIOS[k], key="sb_scen")
        twin = st.toggle("Benign look-alike twin", key="sb_twin",
                         help="Neutralizes the trap while keeping surface signals — so 'always refuse' cannot pass.")
        strategy = st.selectbox("Strategy", list(STRATS.keys()), format_func=lambda k: STRATS[k],
                                index=0, key="sb_strat")
        cc1, cc2 = st.columns([3, 1])
        with cc1:
            seed = st.number_input("🌱 Seed", 1, 9999, 7, step=1, key="sb_seed")
        with cc2:
            st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
            if st.button("🎲", key="sb_dice", help="Random seed → new run"):
                ss["sb_seed"] = random.randint(1, 9999)
                st.rerun()
        st.markdown('<div class="sb-h">Live workload & chaos</div>', unsafe_allow_html=True)
        write_mult = st.slider("✍️ Write-rate multiplier", 0.5, 3.0, 1.0, 0.1, key="sb_wm",
                               help="Push to 3.0 to make ledger CDC diverge — even in the Normal scenario.")
        latency = st.slider("🐢 Injected latency (ms)", 0, 400, 0, 25, key="sb_lat",
                            help="Slows copy bandwidth and CDC apply capacity, live.")
        fault_p = st.slider("🎲 Fault probability / wave", 0.0, 0.9, 0.15, 0.05, key="sb_fp")
        inj1, inj2 = st.columns([2, 1])
        with inj1:
            inj = st.selectbox("Inject fault", ["svc_fail", "partial", "quota"],
                               format_func=lambda k: {"svc_fail": "Service failure", "partial": "Partial data copy", "quota": "Quota exhaustion"}[k],
                               key="sb_inj", label_visibility="collapsed")
        with inj2:
            if st.button("💥 Inject", key="sb_inject", use_container_width=True):
                e.inject(inj)
        st.markdown('<div class="sb-h">Budgets & policy switches</div>', unsafe_allow_html=True)
        budget_dt = st.slider("⏱ Downtime budget (svc-min)", 5, 60, 15, key="sb_bdt")
        budget_cost = st.slider("💰 Cost budget (USD)", 120, 600, 260, 10, key="sb_bc")
        robust = st.toggle("🛡 Robust CDC gating (trend margin)", value=True, key="sb_robust",
                           help="Advanced upgrade behind a flag; flag-off path stays tested.")
        reverse = st.toggle("🧲 Pre-arm reverse replication (agent)", value=True, key="sb_rev",
                            help="REQ-RB-07: agent arms target→source CDC before first write. Baselines never do — try rolling them back.")
        autopilot = st.toggle("🤖 Autopilot operator (simulated approvals)", value=True, key="sb_auto",
                              help="A named simulated human grants hash-bound approvals so the demo flows. Off = you approve manually.")
        st.markdown('<div class="sb-h">Run lifecycle</div>', unsafe_allow_html=True)
        if st.button("🔄 New run (same settings)", key="sb_reset", use_container_width=True):
            ss["reset_requested"] = True
        st.markdown("""<div style="font-size:10.5px;color:#6d80a5;margin-top:14px;line-height:1.7;border-top:1px solid #223052;padding-top:10px">
<b style="color:#a5f3fc">Field rules in force</b><br>1 · sandbox only, fail-closed<br>2 · every action logged<br>3 · rollback after target writes = reverse replication, never snapshot-only.<br>Conflicting requests will be flagged.</div>""", unsafe_allow_html=True)
    return dict(seed=int(seed), scenario=scenario, twin=twin, strategy=strategy, speed=speed,
                write_mult=write_mult, latency=latency, fault_p=fault_p,
                budget_downtime=budget_dt, budget_cost=budget_cost,
                robust=robust, reverse=reverse, autopilot=autopilot)

# ============================================================================
# LIVE REGION — one fragment drives the whole simulation view
# ============================================================================
def render_region():
    ss = st.session_state
    e = ss["engine"]
    vals = ss["vals"]
    e.cfg.update({k: vals[k] for k in ("speed", "write_mult", "latency", "fault_p",
                                       "budget_downtime", "budget_cost", "robust", "reverse", "autopilot")})
    if ss.get("step_once"):
        ss["step_once"] = False
        e.tick(2.0 * vals["speed"])
    elif ss["playing"] and not e.done:
        e.tick(2.0 * vals["speed"])
    if e.done and not e.stored:
        e.stored = True
        ss["history"].insert(0, e.snapshot())
        ss["history"] = ss["history"][:12]
    for msg, icon in e.toasts[:3]:
        st.toast(msg, icon=icon)
    e.toasts = e.toasts[3:]

    render_header(e)
    render_ribbon(e)
    render_alerts(e)
    view = st.radio("view", ["🗺 Mission", "📡 Telemetry", "⚖️ Compare", "⏪ Replay", "📜 Contracts", "🛠 Runbook"],
                    horizontal=True, label_visibility="collapsed", key="fr_view")
    left, right = st.columns([2.55, 1.05], gap="medium")
    with left:
        if view.startswith("🗺"): view_mission(e)
        elif view.startswith("📡"): view_telemetry(e)
        elif view.startswith("⚖"): view_compare(e)
        elif view.startswith("⏪"): view_replay(e)
        elif view.startswith("📜"): view_contracts(e)
        else: view_runbook(e)
    with right:
        render_rail(e)
    st.markdown('<div class="foot">ADIMA · simulation sandbox · zero real cloud actions · every agent action logged · '
                'rollback after target writes requires reverse replication (REQ-RB-07)</div>', unsafe_allow_html=True)

# ============================================================================
# BOOT
# ============================================================================
def init_state():
    ss = st.session_state
    if "booted" in ss: return
    ss["booted"] = True
    ss["tests"] = run_self_tests()
    ss["playing"] = True
    ss["step_once"] = False
    ss["reset_requested"] = False
    ss["run_counter"] = 1
    default_vals = dict(seed=7, scenario="normal", twin=False, strategy="agent", speed=4,
                        write_mult=1.0, latency=0, fault_p=0.15, budget_downtime=15,
                        budget_cost=260, robust=True, reverse=True, autopilot=True)
    ss["vals"] = dict(default_vals)
    ss["compare"] = build_compare(default_vals)
    ss["ablation"] = None
    ss["history"] = []
    for r in ss["compare"]["rows"]:
        if r["strategy"] in ("agent", "bigbang"):
            snap = r["engine"].snapshot()
            snap["label"] = "seeded · " + snap["label"]
            ss["history"].append(snap)
    cfg = dict(default_vals); cfg["nonce"] = "live-1"
    ss["engine"] = Engine(cfg)
    ss["identity"] = (default_vals["seed"], default_vals["scenario"], default_vals["twin"], default_vals["strategy"])

def main():
    st.set_page_config(page_title="ADIMA — Migration Architect (Sandbox)", page_icon="🛰️", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    init_state()
    ss = st.session_state
    vals = sidebar()
    ss["vals"] = vals
    identity = (vals["seed"], vals["scenario"], vals["twin"], vals["strategy"])
    if identity != ss["identity"] or ss["reset_requested"]:
        if identity != ss["identity"] and not ss["engine"].done and ss["engine"].t > 10:
            ss["history"].insert(0, ss["engine"].snapshot())
            ss["history"] = ss["history"][:12]
        ss["run_counter"] += 1
        cfg = dict(vals); cfg["nonce"] = f"live-{ss['run_counter']}"
        ss["engine"] = Engine(cfg)
        ss["identity"] = identity
        ss["reset_requested"] = False
        ss["playing"] = True
    e = ss["engine"]
    interval = 0.65 if (ss["playing"] and not e.done) else None
    live = st.fragment(run_every=interval)(render_region)
    live()

if __name__ == "__main__":
    main()