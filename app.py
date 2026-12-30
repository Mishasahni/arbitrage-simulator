import pandas as pd
import streamlit as st

from engine import StrategyConfig, run_strategy
from market import MarketConfig, simulate_quotes

st.set_page_config(page_title="Arbitrage Simulator", layout="wide")
st.title("Cross-Exchange Arbitrage Simulator")
st.caption("One stock on two exchanges. All prices are simulated dummy data, not real market data.")

with st.sidebar:
    st.header("Market")
    seed = st.number_input("Random seed", 0, 9999, 7)
    ticks = st.slider("Ticks", 500, 10000, 5000, 500)
    gap = st.slider("Price gap noise (Rs)", 0.05, 0.60, 0.25, 0.05)
    spread = st.slider("Bid-ask spread (Rs)", 0.10, 1.00, 0.40, 0.05)
    st.header("Strategy")
    fee = st.slider("Fee per leg (bps)", 0.0, 5.0, 1.0, 0.25)
    slippage = st.slider("Slippage per leg (Rs)", 0.0, 0.20, 0.02, 0.01)
    edge = st.slider("Minimum net edge (Rs/share)", 0.0, 1.0, 0.10, 0.05)
    latency = st.slider("Latency (ticks)", 0, 20, 1)
    limit = st.slider("Position limit per exchange", 100, 2000, 500, 100)

quotes = simulate_quotes(MarketConfig(ticks=ticks, gap_volatility=gap, quoted_spread=spread, seed=int(seed)))


def strategy(delay: int) -> StrategyConfig:
    return StrategyConfig(fee_bps=fee, slippage=slippage, min_edge=edge, latency=delay, max_position=limit)


trades, stats = run_strategy(quotes, strategy(latency))
cards = st.columns(5)
cards[0].metric("Net P&L", f"Rs {stats['net_pnl']:,.0f}")
cards[1].metric("Trades", stats["trades"])
cards[2].metric("Win rate", f"{stats['win_rate']:.0%}")
cards[3].metric("Costs", f"Rs {stats['costs']:,.0f}")
cards[4].metric("Max drawdown", f"Rs {stats['max_drawdown']:,.0f}")

left, right = st.columns(2)
left.subheader("Price gap between exchanges (A minus B)")
left.line_chart((quotes["bid_A"] + quotes["ask_A"] - quotes["bid_B"] - quotes["ask_B"]) / 2)
right.subheader("Cumulative net P&L")
if trades.empty:
    right.info("No trades: no gap was large enough to beat the costs.")
else:
    right.line_chart(trades.set_index("exec_tick")["net_pnl"].cumsum())

st.subheader("How latency changes the result")
delays = [0, 1, 2, 5, 10, 20]
st.bar_chart(pd.Series({d: run_strategy(quotes, strategy(d))[1]["net_pnl"] for d in delays}, name="Net P&L"),
             x_label="Latency (ticks)", y_label="Net P&L (Rs)")
st.subheader("Trade log")
st.dataframe(trades.round(2), width="stretch")
st.download_button("Download trades (CSV)", trades.to_csv(index=False), "trades.csv")
