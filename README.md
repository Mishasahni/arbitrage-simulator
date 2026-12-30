# Cross-Exchange Arbitrage Simulator

Simulates one stock quoted on two exchanges and trades the price gap between them. **All prices are dummy data.**

- `market.py`: shared random-walk price, plus a gap on each exchange that keeps closing (mean reversion)
- `engine.py`: buys at the lower ask and sells at the higher bid when the gap beats fees and slippage; handles latency, available size and position limits
- `app.py`: Streamlit page with P&L, costs, win rate, drawdown, a latency comparison and a trade log
- `tests/`: 10 pytest tests

## Run
```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
.venv/bin/pytest
```

## Limits
Fills are simplified: both legs always fill together, only one order pair is open at a time, and leftover positions are not closed or revalued at the end. Results show how the strategy behaves on simulated prices, not real profit.
