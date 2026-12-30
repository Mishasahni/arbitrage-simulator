import pandas as pd
import pytest

from engine import StrategyConfig, net_edge, run_strategy
from market import MarketConfig, simulate_quotes

FREE = StrategyConfig(fee_bps=0, slippage=0, min_edge=0.01, latency=0, max_qty=10, max_position=100)


def quotes(*ticks, size=100):
    """Each tick is (bid_A, ask_A, bid_B, ask_B)."""
    frame = pd.DataFrame(ticks, columns=["bid_A", "ask_A", "bid_B", "ask_B"])
    for column in ("bid_size_A", "ask_size_A", "bid_size_B", "ask_size_B"):
        frame[column] = size
    return frame


def test_net_edge_takes_off_fees_and_slippage():
    cfg = StrategyConfig(fee_bps=10, slippage=0.05)
    assert net_edge(100, 102, cfg) == pytest.approx(2 - 0.202 - 0.10)


def test_buys_cheap_and_sells_dear():
    trades, stats = run_strategy(quotes((99, 100, 102, 103)), FREE)
    assert trades.loc[0, ["buy_on", "sell_on", "qty"]].tolist() == ["A", "B", 10]
    assert stats["net_pnl"] == pytest.approx(20)


def test_works_in_the_other_direction():
    trades, _ = run_strategy(quotes((102, 103, 99, 100)), FREE)
    assert trades.loc[0, ["buy_on", "sell_on"]].tolist() == ["B", "A"]


def test_no_trade_when_costs_beat_the_gap():
    cfg = StrategyConfig(fee_bps=100, slippage=0, min_edge=0, latency=0)
    assert run_strategy(quotes((99, 100, 101, 102)), cfg)[1]["trades"] == 0


def test_latency_fills_at_the_later_price():
    cfg = StrategyConfig(fee_bps=0, slippage=0, min_edge=0.01, latency=1, max_qty=10)
    trades, stats = run_strategy(quotes((99, 100, 102, 103), (101, 102, 101, 102)), cfg)
    assert trades.loc[0, "expected_pnl"] == pytest.approx(20)
    assert stats["net_pnl"] == pytest.approx(-10)


def test_position_limit_is_respected():
    cfg = StrategyConfig(fee_bps=0, slippage=0, min_edge=0.01, latency=0, max_qty=10, max_position=25)
    trades, stats = run_strategy(quotes(*[(99, 100, 102, 103)] * 5), cfg)
    assert trades["qty"].tolist() == [10, 10, 5]
    assert (stats["position_A"], stats["position_B"], stats["blocked_by_limit"]) == (25, -25, 2)


def test_quantity_capped_by_available_size():
    trades, _ = run_strategy(quotes((99, 100, 102, 103), size=4), FREE)
    assert trades.loc[0, "qty"] == 4


def test_no_trades_gives_empty_summary():
    trades, stats = run_strategy(quotes((99, 100, 99, 100)), FREE)
    assert trades.empty and stats["net_pnl"] == 0 and stats["max_drawdown"] == 0


def test_simulation_is_repeatable_and_valid():
    first, second = simulate_quotes(MarketConfig(ticks=300)), simulate_quotes(MarketConfig(ticks=300))
    pd.testing.assert_frame_equal(first, second)
    assert (first["ask_A"] > first["bid_A"]).all() and (first["ask_B"] > first["bid_B"]).all()


def test_costs_reconcile_gross_and_net():
    _, stats = run_strategy(simulate_quotes(MarketConfig()), StrategyConfig())
    assert stats["trades"] > 0
    assert stats["gross_pnl"] - stats["costs"] == pytest.approx(stats["net_pnl"])
    assert stats["position_A"] == -stats["position_B"]
