# FX Dashboard Front — PRO (FastAPI)

Incluye TODO lo propuesto:
- **SSE** (actualizaciones en vivo sin polling) en `/api/sse`
- **Open positions** desde OANDA (si defines `OANDA_TOKEN`/`OANDA_ACCOUNT`/`OANDA_ENV`)
- **Export** de trades filtrados a CSV `/api/trades/export`
- **Gráficos extra**:
  - Heatmap de retornos **mensuales** (años × meses)
  - Media de retornos por **día de la semana**
  - Retornos **semanales** en el tiempo
- UI mejorada (tema oscuro/claro, responsive)

## Arranque
```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8008
```

## Variables de entorno
- `FRONT_LOG_DIR` (opcional) — ruta a `logs/` del bot.
- `FRONT_CONFIG_YAML` (opcional) — ruta a `config/config.yaml` del bot.
- `OANDA_TOKEN`, `OANDA_ACCOUNT`, `OANDA_ENV` (opcional, para open positions).

Coloca esta carpeta junto al proyecto del algoritmo para detección automática de `../logs` y `../config/config.yaml`.
