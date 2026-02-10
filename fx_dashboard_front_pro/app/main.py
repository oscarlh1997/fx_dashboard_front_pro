# -*- coding: utf-8 -*-
import os, json, asyncio, io
from fastapi import FastAPI, Query, HTTPException, Response
from fastapi.responses import HTMLResponse, StreamingResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

APP_ROOT = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(APP_ROOT, ".."))
DEFAULT_LOG_DIRS = [os.environ.get("FRONT_LOG_DIR", ""), os.path.join(PROJECT_ROOT, "logs"), os.path.join(APP_ROOT, "logs")]
DEFAULT_CFG_PATHS = [os.environ.get("FRONT_CONFIG_YAML", ""), os.path.join(PROJECT_ROOT, "config", "config.yaml"), os.path.join(APP_ROOT, "config", "config.yaml")]

def resolve_logs_dir():
    for p in DEFAULT_LOG_DIRS:
        if p and os.path.isdir(p):
            return p
    return os.path.join(PROJECT_ROOT, "logs")

def resolve_cfg_path():
    for p in DEFAULT_CFG_PATHS:
        if p and os.path.isfile(p):
            return p
    return os.path.join(PROJECT_ROOT, "config", "config.yaml")

LOG_DIR = resolve_logs_dir()
CFG_PATH = resolve_cfg_path()

# ------ Helpers de lectura ------
def read_csv(name):
    path = os.path.join(LOG_DIR, name)
    if not os.path.exists(path):
        cols = {
            "trades.csv": ["entry_ts","exit_ts","pair","side","units","entry_price","exit_price","initial_sl","initial_tp","pnl_usd","r_multiple","hold_days","reason_exit","trade_id"],
            "equity.csv": ["ts","nav"],
            "signals.csv":["ts","pair","side","kind","close","ema50","ema200","adx","dch","dcl","rsi2"],
            "orders.csv":["ts","pair","side","kind","units","sl","tp","atr","entry_hint","order_response_json"],
            "fills.csv":["ts","tradeID","pair","side","units","price","fill_json"]
        }.get(name, [])
        return pd.DataFrame(columns=cols)
    return pd.read_csv(path)

def read_config():
    if os.path.exists(CFG_PATH):
        import yaml
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    return {}

# ------ App & estáticos ------
app = FastAPI(title="FX Dashboard Front — PRO")
app.mount("/static", StaticFiles(directory=os.path.join(APP_ROOT, "static")), name="static")

@app.get("/", response_class=HTMLResponse)
def index():
    with open(os.path.join(APP_ROOT, "templates", "index.html"), "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())

@app.get("/api/config")
def api_config():
    return {"config": read_config(), "log_dir": LOG_DIR}

# ------ Métricas base ------
@app.get("/api/metrics")
def api_metrics():
    trades = read_csv("trades.csv")
    equity = read_csv("equity.csv")
    out = {}

    if not trades.empty:
        trades["pnl_usd"] = pd.to_numeric(trades["pnl_usd"], errors="coerce").fillna(0.0)
        trades["r_multiple"] = pd.to_numeric(trades["r_multiple"], errors="coerce")
        out["trades_count"] = int(len(trades))
        out["win_rate"] = float((trades["pnl_usd"]>0).mean())
        wins = trades.loc[trades["pnl_usd"]>0, "pnl_usd"].sum()
        losses = trades.loc[trades["pnl_usd"]<0, "pnl_usd"].sum()
        out["profit_factor"] = float(wins/abs(losses)) if losses!=0 else None
        out["avg_R"] = float(trades["r_multiple"].mean()) if "r_multiple" in trades else None
        out["median_R"] = float(trades["r_multiple"].median()) if "r_multiple" in trades else None
        out["by_pair_R_mean"] = trades.groupby("pair")["r_multiple"].mean().dropna().to_dict()
        out["avg_hold_days"] = float(pd.to_numeric(trades.get("hold_days", pd.Series()), errors="coerce").fillna(0).mean())
    else:
        out["trades_count"] = 0

    if not equity.empty:
        equity["ts"] = pd.to_datetime(equity["ts"], errors="coerce")
        equity = equity.dropna(subset=["ts"]).sort_values("ts")
        equity["nav"] = pd.to_numeric(equity["nav"], errors="coerce")
        R = equity["nav"].pct_change().dropna()
        if not R.empty:
            sharpe = (R.mean()/(R.std()+1e-12))*(252**0.5)
            roll_max = equity["nav"].cummax()
            dd = equity["nav"]/roll_max - 1.0
            out["last_nav"] = float(equity["nav"].iloc[-1])
            out["sharpe"] = float(sharpe)
            out["max_drawdown"] = float(dd.min())
        else:
            out["last_nav"] = float(equity["nav"].iloc[-1]) if not equity.empty else None
    return out

# ------ Trades CRUD-like ------
def filter_trades(tr, pair=None, side=None, start=None, end=None):
    if tr.empty: return tr
    for col in ("entry_ts","exit_ts"):
        if col in tr.columns:
            tr[col] = pd.to_datetime(tr[col], errors="coerce")
    if pair: tr = tr[tr["pair"]==pair]
    if side: tr = tr[tr["side"]==side]
    if start: tr = tr[tr["exit_ts"]>=pd.to_datetime(start)]
    if end: tr = tr[tr["exit_ts"]<=pd.to_datetime(end)]
    return tr

@app.get("/api/trades")
def api_trades(pair: str|None=None, side: str|None=None, start: str|None=None, end: str|None=None,
               sort: str="exit_ts", order: str="desc", limit: int=200, offset: int=0):
    tr = read_csv("trades.csv")
    if tr.empty: return {"total": 0, "items": []}
    tr = filter_trades(tr, pair, side, start, end)
    if sort in tr.columns:
        tr = tr.sort_values(sort, ascending=(order=="asc"))
    total = int(len(tr))
    tr = tr.iloc[offset:offset+limit]
    tr["entry_ts"] = tr["entry_ts"].astype(str)
    tr["exit_ts"] = tr["exit_ts"].astype(str)
    return {"total": total, "items": tr.to_dict(orient="records")}

@app.get("/api/trades/export")
def api_trades_export(pair: str|None=None, side: str|None=None, start: str|None=None, end: str|None=None):
    tr = read_csv("trades.csv")
    tr = filter_trades(tr, pair, side, start, end)
    csv_bytes = tr.to_csv(index=False).encode("utf-8")
    headers = {"Content-Disposition": "attachment; filename=trades_filtered.csv"}
    return Response(content=csv_bytes, media_type="text/csv", headers=headers)

@app.get("/api/signals")
def api_signals(limit: int=50):
    df = read_csv("signals.csv")
    if df.empty: return {"items": []}
    df = df.sort_values("ts", ascending=False).head(limit)
    return {"items": df.to_dict(orient="records")}

@app.get("/api/orders")
def api_orders(limit: int=50):
    df = read_csv("orders.csv")
    if df.empty: return {"items": []}
    df = df.sort_values("ts", ascending=False).head(limit)
    return {"items": df.to_dict(orient="records")}

@app.get("/api/fills")
def api_fills(limit: int=50):
    df = read_csv("fills.csv")
    if df.empty: return {"items": []}
    df = df.sort_values("ts", ascending=False).head(limit)
    return {"items": df.to_dict(orient="records")}

@app.get("/api/performance/by_pair")
def api_perf_by_pair():
    tr = read_csv("trades.csv")
    if tr.empty: return {"items": []}
    grp = tr.groupby("pair")["r_multiple"].mean().dropna().reset_index().sort_values("r_multiple", ascending=False)
    return {"items": grp.to_dict(orient="records")}

# ------ Gráficos ------
def _fig_to_png_response(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return Response(content=buf.read(), media_type="image/png")

@app.get("/api/charts/equity.png")
def chart_equity():
    eq = read_csv("equity.csv")
    if eq.empty:
        fig = plt.figure(figsize=(8,3))
        plt.title("Equity (sin datos)")
        return _fig_to_png_response(fig)
    eq["ts"] = pd.to_datetime(eq["ts"], errors="coerce")
    eq = eq.dropna(subset=["ts"]).sort_values("ts")
    eq["nav"] = pd.to_numeric(eq["nav"], errors="coerce").fillna(method="ffill")
    fig = plt.figure(figsize=(10,3))
    plt.plot(eq["ts"], eq["nav"])
    plt.xlabel("Fecha"); plt.ylabel("NAV"); plt.title("Equity")
    return _fig_to_png_response(fig)

@app.get("/api/charts/monthly_returns.png")
def chart_monthly_returns():
    eq = read_csv("equity.csv")
    if eq.empty:
        fig = plt.figure(figsize=(8,3))
        plt.title("Retornos mensuales (sin datos)")
        return _fig_to_png_response(fig)
    eq["ts"] = pd.to_datetime(eq["ts"], errors="coerce")
    eq = eq.dropna(subset=["ts"]).sort_values("ts")
    eq["nav"] = pd.to_numeric(eq["nav"], errors="coerce").fillna(method="ffill")
    eq_mon = eq.set_index("ts")["nav"].resample("M").last().pct_change().dropna()
    fig = plt.figure(figsize=(10,3))
    plt.bar(eq_mon.index.astype(str), eq_mon.values)
    plt.xticks(rotation=45, ha="right")
    plt.title("Retornos mensuales"); plt.xlabel("Mes"); plt.ylabel("Retorno")
    return _fig_to_png_response(fig)

@app.get("/api/charts/monthly_heatmap.png")
def chart_monthly_heatmap():
    eq = read_csv("equity.csv")
    if eq.empty:
        fig = plt.figure(figsize=(6,3))
        plt.title("Heatmap mensual (sin datos)")
        return _fig_to_png_response(fig)
    eq["ts"] = pd.to_datetime(eq["ts"], errors="coerce")
    eq = eq.dropna(subset=["ts"]).sort_values("ts")
    eq["nav"] = pd.to_numeric(eq["nav"], errors="coerce").fillna(method="ffill")
    m = eq.set_index("ts")["nav"].resample("M").last().pct_change().dropna()
    df = m.to_frame("ret")
    df["year"] = df.index.year; df["month"] = df.index.month
    piv = df.pivot(index="year", columns="month", values="ret").sort_index(ascending=True)
    fig = plt.figure(figsize=(8,4))
    ax = plt.gca()
    im = ax.imshow(piv.values, aspect="auto")
    ax.set_yticks(range(len(piv.index))); ax.set_yticklabels(piv.index.astype(str))
    ax.set_xticks(range(12)); ax.set_xticklabels(["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"])
    plt.title("Heatmap — retornos mensuales"); plt.xlabel("Mes"); plt.ylabel("Año")
    return _fig_to_png_response(fig)

@app.get("/api/charts/weekday_returns.png")
def chart_weekday_returns():
    eq = read_csv("equity.csv")
    if eq.empty:
        fig = plt.figure(figsize=(6,3))
        plt.title("Retornos por día de la semana (sin datos)")
        return _fig_to_png_response(fig)
    eq["ts"] = pd.to_datetime(eq["ts"], errors="coerce")
    eq = eq.dropna(subset=["ts"]).sort_values("ts")
    eq["nav"] = pd.to_numeric(eq["nav"], errors="coerce").fillna(method="ffill")
    ret = eq["nav"].pct_change().dropna()
    wday = eq.loc[ret.index, "ts"].dt.dayofweek
    df = pd.DataFrame({"ret": ret.values, "wday": wday.values})
    grp = df.groupby("wday")["ret"].mean()
    names = ["Lun","Mar","Mié","Jue","Vie","Sáb","Dom"]
    fig = plt.figure(figsize=(6,3))
    plt.bar([names[i] for i in grp.index], grp.values)
    plt.title("Media de retornos por día de la semana")
    plt.xlabel("Día"); plt.ylabel("Retorno medio")
    return _fig_to_png_response(fig)

@app.get("/api/charts/weekly_returns.png")
def chart_weekly_returns():
    eq = read_csv("equity.csv")
    if eq.empty:
        fig = plt.figure(figsize=(10,3))
        plt.title("Retornos semanales (sin datos)")
        return _fig_to_png_response(fig)
    eq["ts"] = pd.to_datetime(eq["ts"], errors="coerce")
    eq = eq.dropna(subset=["ts"]).sort_values("ts")
    eq["nav"] = pd.to_numeric(eq["nav"], errors="coerce").fillna(method="ffill")
    wr = eq.set_index("ts")["nav"].resample("W-FRI").last().pct_change().dropna()
    fig = plt.figure(figsize=(10,3))
    plt.bar(wr.index.astype(str), wr.values)
    plt.xticks(rotation=45, ha="right")
    plt.title("Retornos semanales"); plt.xlabel("Semana"); plt.ylabel("Retorno")
    return _fig_to_png_response(fig)

# ------ SSE (Server-Sent Events) ------
@app.get("/api/sse")
async def sse():
    async def event_gen():
        while True:
            try:
                payload = {
                    "metrics": api_metrics(),
                    "signals": api_signals(10),
                    "orders": api_orders(10),
                    "fills": api_fills(10),
                }
                yield f"data: {json.dumps(payload)}\n\n"
            except Exception as e:
                yield f"data: {json.dumps({'error': str(e)})}\n\n"
            await asyncio.sleep(5)
    return StreamingResponse(event_gen(), media_type="text/event-stream")

# ------ OANDA Open Positions (opcional) ------
def oanda_available():
    return bool(os.environ.get("OANDA_TOKEN") and os.environ.get("OANDA_ACCOUNT"))

@app.get("/api/open_positions")
def api_open_positions():
    if not oanda_available():
        return {"available": False, "items": [], "note": "Define OANDA_TOKEN / OANDA_ACCOUNT / OANDA_ENV"}
    try:
        import oandapyV20
        from oandapyV20.endpoints.trades import TradeList
        from oandapyV20.endpoints.accounts import AccountSummary

        token = os.environ["OANDA_TOKEN"]
        env = os.environ.get("OANDA_ENV","practice")
        account = os.environ["OANDA_ACCOUNT"]
        api = oandapyV20.API(access_token=token, environment=env)

        # NAV
        rsum = AccountSummary(account); api.request(rsum)
        nav = float(rsum.response["account"]["NAV"])

        # Trades abiertos
        r = TradeList(account); api.request(r)
        trades = r.response.get("trades", [])
        items = []
        for t in trades:
            ins = t["instrument"]
            side = "long" if float(t.get("currentUnits",0))>0 else "short"
            items.append({
                "instrument": ins,
                "side": side,
                "units": float(t.get("currentUnits",0)),
                "entry_price": float(t.get("price",0)),
                "unrealizedPL": float(t.get("unrealizedPL",0)),
                "id": t.get("id")
            })
        return {"available": True, "nav": nav, "items": items}
    except Exception as e:
        return {"available": False, "items": [], "error": str(e)}

