"""Dummy market data: one stock quoted on two exchanges."""
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class MarketConfig:
    ticks: int = 5000
    start_price: float = 1000.0
    volatility: float = 0.0002      # per-tick volatility of the shared fair price
    gap_volatility: float = 0.25    # per-tick noise in each exchange's own price gap (Rs)
    gap_reversion: float = 0.08     # how fast each gap closes (0 = never, 1 = at once)
    quoted_spread: float = 0.40     # ask minus bid (Rs)
    max_size: int = 200             # largest quantity available at the best price
    seed: int = 7


def simulate_quotes(cfg: MarketConfig) -> pd.DataFrame:
    """Return bid, ask and size per tick for exchanges A and B.

    Both exchanges follow the same random-walk fair price. Each one also has its own
    small gap from it that keeps closing, which is what creates arbitrage.
    """
    rng = np.random.default_rng(cfg.seed)
    fair = cfg.start_price * np.exp(np.cumsum(rng.normal(0, cfg.volatility, cfg.ticks)))
    data = {"fair": fair}
    for venue in ("A", "B"):
        noise = rng.normal(0, cfg.gap_volatility, cfg.ticks)
        gap = np.zeros(cfg.ticks)
        for t in range(1, cfg.ticks):
            gap[t] = gap[t - 1] * (1 - cfg.gap_reversion) + noise[t]
        mid = fair + gap
        data[f"bid_{venue}"] = np.round(mid - cfg.quoted_spread / 2, 2)
        data[f"ask_{venue}"] = np.round(mid + cfg.quoted_spread / 2, 2)
        data[f"bid_size_{venue}"] = rng.integers(1, cfg.max_size + 1, cfg.ticks)
        data[f"ask_size_{venue}"] = rng.integers(1, cfg.max_size + 1, cfg.ticks)
    return pd.DataFrame(data)
