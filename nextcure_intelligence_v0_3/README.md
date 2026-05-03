# NextCure Intelligence System v0.3

Iteration 3 Step 1 adds the first real backend market-data layer while preserving the one-button CEO experience.

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## What v0.3 adds

- Real 6-month daily market data fetch through `yfinance`
- Safe partial-success behavior if a ticker fails
- Modular peer/ADC landscape config in `config/peer_channels.py`
- Real return table generation for 1D, 5D, 1M, and 3M periods
- Real relative performance index for NXTC vs XBI vs QQQ
- Real technical indicators for available tickers:
  - EMA20
  - EMA50
  - RSI14
  - MACD / signal / histogram
- Prototype fallback if required benchmark data is unavailable

## Architecture

```text
app.py
config/
  peer_channels.py
  settings.py
  tickers.py
data/
  mock_market_data.py
engines/
  market_data_engine.py
  relative_performance_engine.py
  real_analysis_runner.py
  prototype_runner.py
ui/
  charts.py
  layout.py
  styles.py
```

## CTO notes

The dashboard remains intentionally opinionated. There are no exposed system toggles for Michael. The app decides the ticker set, lookback period, indicators, and fallback path on the backend.

The next iteration should add the classification and channel-level intelligence layer:

- NXTC vs XBI attribution
- NXTC vs peer basket positioning
- ADC capital-flow scoring
- Ovarian / CDH6 / B7-H4 channel scoring
- CEO-readable insight generator v1
