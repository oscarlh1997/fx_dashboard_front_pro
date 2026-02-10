async function fetchJSON(url){ const r = await fetch(url); return await r.json(); }
function fmtPct(x){ if(x==null||isNaN(x)) return "—"; return (x*100).toFixed(1)+"%"; }
function fmtNum(x){ if(x==null||isNaN(x)) return "—"; return Number(x).toFixed(2); }

function setTheme(theme){ document.documentElement.setAttribute('data-theme', theme); localStorage.setItem('theme', theme); const chk=document.getElementById('theme-toggle'); if(chk) chk.checked = theme==='light'; }
function initTheme(){ const s=localStorage.getItem('theme'); if(s){ setTheme(s); return; } const prefersLight = window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches; setTheme(prefersLight?'light':'dark'); }

async function loadKpis(){ const m = await fetchJSON('/api/metrics'); document.getElementById('kpi-trades').textContent = m.trades_count ?? '0'; document.getElementById('kpi-winrate').textContent = fmtPct(m.win_rate); document.getElementById('kpi-pf').textContent = m.profit_factor ? fmtNum(m.profit_factor) : '—'; document.getElementById('kpi-avgR').textContent = m.avg_R ? fmtNum(m.avg_R) : '—'; document.getElementById('kpi-sharpe').textContent = m.sharpe ? fmtNum(m.sharpe) : '—'; document.getElementById('kpi-mdd').textContent = m.max_drawdown ? fmtPct(m.max_drawdown) : '—'; document.getElementById('kpi-nav').textContent = m.last_nav ? fmtNum(m.last_nav) : '—'; }
async function loadTrades(){ const pair = document.getElementById('f-pair').value.trim(); const side = document.getElementById('f-side').value.trim(); const start = document.getElementById('f-start').value; const end = document.getElementById('f-end').value; const qs = new URLSearchParams(); if(pair) qs.set('pair', pair); if(side) qs.set('side', side); if(start) qs.set('start', start); if(end) qs.set('end', end); const url = '/api/trades?' + qs.toString(); const r = await fetchJSON(url); const tbody = document.querySelector('#tbl-trades tbody'); tbody.innerHTML = ''; r.items.forEach(it => { const tr = document.createElement('tr'); tr.innerHTML = `<td>${it.entry_ts||''}</td><td>${it.exit_ts||''}</td><td>${it.pair||''}</td><td>${it.side||''}</td><td>${it.units||''}</td><td>${fmtNum(it.entry_price)}</td><td>${fmtNum(it.exit_price)}</td><td>${fmtNum(it.initial_sl)}</td><td>${fmtNum(it.initial_tp)}</td><td>${fmtNum(it.pnl_usd)}</td><td>${fmtNum(it.r_multiple)}</td><td>${it.hold_days||''}</td><td>${it.reason_exit||''}</td>`; tbody.appendChild(tr); }); const exp = document.getElementById('btn-export'); exp.href = '/api/trades/export?' + qs.toString(); }
async function loadByPair(){ const d = await fetchJSON('/api/performance/by_pair'); const ul = document.getElementById('list-bypair'); ul.innerHTML=''; d.items.forEach(x=>{ const li = document.createElement('li'); li.textContent = `${x.pair}: R medio ${fmtNum(x.r_multiple)}`; ul.appendChild(li); }) }
async function loadSignals(){ const d = await fetchJSON('/api/signals?limit=20'); const ul = document.getElementById('list-signals'); ul.innerHTML=''; d.items.forEach(x=>{ const li = document.createElement('li'); li.textContent = `${x.ts} — ${x.pair} ${x.side} (${x.kind}) C=${fmtNum(x.close)} ADX=${fmtNum(x.adx)}`; ul.appendChild(li); }) }
async function loadOrders(){ const d = await fetchJSON('/api/orders?limit=20'); const ul = document.getElementById('list-orders'); ul.innerHTML=''; d.items.forEach(x=>{ const li = document.createElement('li'); li.textContent = `${x.ts} — ${x.pair} ${x.side} ${x.kind} U=${x.units} SL=${fmtNum(x.sl)} TP=${fmtNum(x.tp)}`; ul.appendChild(li); }) }
async function loadFills(){ const d = await fetchJSON('/api/fills?limit=20'); const ul = document.getElementById('list-fills'); ul.innerHTML=''; d.items.forEach(x=>{ const li = document.createElement('li'); li.textContent = `${x.ts} — ${x.pair} ${x.side} U=${x.units} @ ${fmtNum(x.price)} (id=${x.tradeID})`;
ul.appendChild(li); }) }
async function loadOpenPositions(){ const d = await fetchJSON('/api/open_positions'); const tbody = document.querySelector('#tbl-openpos tbody'); tbody.innerHTML=''; const note = document.getElementById('openpos-note'); if(!d.available){ note.textContent = d.note || d.error || 'Configura credenciales OANDA para ver posiciones'; return; } note.textContent = `NAV: ${fmtNum(d.nav)}`; d.items.forEach(x=>{ const tr = document.createElement('tr'); tr.innerHTML = `<td>${x.id||''}</td><td>${x.instrument||''}</td><td>${x.side||''}</td><td>${x.units||''}</td><td>${fmtNum(x.entry_price)}</td><td>${fmtNum(x.unrealizedPL)}</td>`; tbody.appendChild(tr); }) }
function refreshCharts(){ const ts = Date.now(); document.getElementById('img-equity').src = '/api/charts/equity.png?t='+ts; document.getElementById('img-monthly').src = '/api/charts/monthly_returns.png?t='+ts; document.getElementById('img-rhist').src = '/api/charts/r_hist.png?t='+ts; document.getElementById('img-heatmap').src = '/api/charts/monthly_heatmap.png?t='+ts; document.getElementById('img-wday').src = '/api/charts/weekday_returns.png?t='+ts; document.getElementById('img-weekly').src = '/api/charts/weekly_returns.png?t='+ts; }

function initSSE(){
  try{
    const es = new EventSource('/api/sse');
    es.onmessage = (ev)=>{
      try{
        const d = JSON.parse(ev.data);
        if(d.metrics){
          const m = d.metrics;
          document.getElementById('kpi-trades').textContent = m.trades_count ?? '0';
          document.getElementById('kpi-winrate').textContent = fmtPct(m.win_rate);
          document.getElementById('kpi-pf').textContent = m.profit_factor ? fmtNum(m.profit_factor) : '—';
          document.getElementById('kpi-avgR').textContent = m.avg_R ? fmtNum(m.avg_R) : '—';
          document.getElementById('kpi-sharpe').textContent = m.sharpe ? fmtNum(m.sharpe) : '—';
          document.getElementById('kpi-mdd').textContent = m.max_drawdown ? fmtPct(m.max_drawdown) : '—';
          document.getElementById('kpi-nav').textContent = m.last_nav ? fmtNum(m.last_nav) : '—';
        }
        if(d.signals){ const ul = document.getElementById('list-signals'); ul.innerHTML=''; d.signals.items.forEach(x=>{ const li = document.createElement('li'); li.textContent = `${x.ts} — ${x.pair} ${x.side} (${x.kind}) C=${fmtNum(x.close)}`; ul.appendChild(li); }); }
        if(d.orders){ const ul = document.getElementById('list-orders'); ul.innerHTML=''; d.orders.items.forEach(x=>{ const li = document.createElement('li'); li.textContent = `${x.ts} — ${x.pair} ${x.side} ${x.kind} U=${x.units}`; ul.appendChild(li); }); }
        if(d.fills){ const ul = document.getElementById('list-fills'); ul.innerHTML=''; d.fills.items.forEach(x=>{ const li = document.createElement('li'); li.textContent = `${x.ts} — ${x.pair} ${x.side} U=${x.units} @ ${fmtNum(x.price)}`; ul.appendChild(li); }); }
        refreshCharts();
        loadOpenPositions();
      }catch(e){ console.warn('SSE parse error', e); }
    };
    es.onerror = ()=>{ console.warn('SSE error, fallback to polling'); setInterval(async ()=>{ await loadKpis(); await loadSignals(); await loadOrders(); await loadFills(); refreshCharts(); loadOpenPositions(); }, 60_000); };
  }catch(e){
    console.warn('SSE init error', e);
  }
}

document.addEventListener('DOMContentLoaded', ()=>{
  initTheme();
  document.getElementById('theme-toggle').addEventListener('change', (e)=>{ setTheme(e.target.checked ? 'light' : 'dark'); });
  document.getElementById('btn-refresh').addEventListener('click', async ()=>{ await loadKpis(); await loadTrades(); await loadByPair(); await loadSignals(); await loadOrders(); await loadFills(); refreshCharts(); await loadOpenPositions(); });
  document.getElementById('btn-apply').addEventListener('click', async ()=>{ await loadTrades(); });
  // build export link initially
  document.getElementById('btn-export').addEventListener('click', (e)=>{ /* link ya se reemplaza al filtrar */ });

  (async ()=>{
    await loadKpis(); await loadTrades(); await loadByPair(); await loadSignals(); await loadOrders(); await loadFills(); refreshCharts(); await loadOpenPositions();
    initSSE();
  })();
});
