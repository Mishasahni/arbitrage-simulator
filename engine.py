"""Find and trade price gaps between two exchanges, after costs, delay and limits."""
from dataclasses import dataclass

import pandas as pd

TRADE_COLUMNS = ["signal_tick", "exec_tick", "buy_on", "sell_on", "qty", "buy_price",
                 "sell_price", "expected_pnl", "gross_pnl", "costs", "net_pnl"]


@dataclass(frozen=True)
class StrategyConfig:
    fee_bps: float = 1.0        # fee on each leg, in basis points of traded value
    slippage: float = 0.02      # extra cost per share on each leg (Rs)
    min_edge: float = 0.10      # smallest net profit per share worth trading (Rs)
    latency: int = 1            # ticks between seeing the gap and both orders filling
    max_qty: int = 100          # largest order
    max_position: int = 500     # largest long or short position on either exchange


def net_edge(ask: float, bid: float, cfg: StrategyConfig) -> float:
    """Profit per share from buying at ask and selling at bid, after both legs' costs."""
    return bid - ask - (ask + bid) * cfg.fee_bps / 10_000 - 2 * cfg.slippage


def run_strategy(quotes: pd.DataFrame, cfg: StrategyConfig) -> tuple[pd.DataFrame, dict]:
    """Return executed trades and a summary.

    Only one order pair is open at a time. The decision uses the prices seen at the
    signal tick, and the fill uses the prices `latency` ticks later, so a gap that
    closes in between can lose money.
    """
    rows = quotes.to_dict("records")
    position = {"A": 0, "B": 0}
    trades, signals, blocked, tick = [], 0, 0, 0
    while tick + cfg.latency < len(rows):
        now = rows[tick]
        buy_on, sell_on = max(
            (("A", "B"), ("B", "A")),
            key=lambda legs: net_edge(now[f"ask_{legs[0]}"], now[f"bid_{legs[1]}"], cfg),
        )
        edge = net_edge(now[f"ask_{buy_on}"], now[f"bid_{sell_on}"], cfg)
        if edge < cfg.min_edge:
            tick += 1
            continue
        signals += 1
        exec_tick = tick + cfg.latency
        fill = rows[exec_tick]
        room = min(cfg.max_position - position[buy_on], cfg.max_position + position[sell_on])
        qty = int(min(cfg.max_qty, room, fill[f"ask_size_{buy_on}"], fill[f"bid_size_{sell_on}"]))
        if qty <= 0:
            blocked += 1
            tick += 1
            continue
        buy, sell = fill[f"ask_{buy_on}"], fill[f"bid_{sell_on}"]
        gross = (sell - buy) * qty
        net = net_edge(buy, sell, cfg) * qty
        position[buy_on] += qty
        position[sell_on] -= qty
        trades.append([tick, exec_tick, buy_on, sell_on, qty, buy, sell,
                       edge * qty, gross, gross - net, net])
        tick = exec_tick + 1

    frame = pd.DataFrame(trades, columns=TRADE_COLUMNS)
    equity = frame["net_pnl"].cumsum()
    drawdown = (equity.cummax().clip(lower=0) - equity).max() if len(frame) else 0.0
    summary = {
        "signals": signals,
        "trades": len(frame),
        "blocked_by_limit": blocked,
        "win_rate": float((frame["net_pnl"] > 0).mean()) if len(frame) else 0.0,
        "expected_pnl": float(frame["expected_pnl"].sum()),
        "gross_pnl": float(frame["gross_pnl"].sum()),
        "costs": float(frame["costs"].sum()),
        "net_pnl": float(frame["net_pnl"].sum()),
        "max_drawdown": float(drawdown),
        "position_A": position["A"],
        "position_B": position["B"],
    }
    return frame, summary
