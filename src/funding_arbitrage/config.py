"""Configuration for funding rate arbitrage."""

import os
from dataclasses import dataclass, field


@dataclass
class Config:
    # API Keys (set via environment variables)
    coinglass_api_key: str = field(default_factory=lambda: os.environ.get("COINGLASS_API_KEY", ""))
    coinalyze_api_key: str = field(default_factory=lambda: os.environ.get("COINALYZE_API_KEY", ""))

    # Exchanges to monitor
    exchanges: list[str] = field(
        default_factory=lambda: ["Binance", "Bybit", "OKX", "dYdX", "Bitget", "HTX"]
    )

    # Symbols to monitor (perpetual futures)
    symbols: list[str] = field(
        default_factory=lambda: [
            "BTC", "ETH", "SOL", "ARB", "OP", "AVAX", "MATIC",
            "DOGE", "XRP", "ADA", "LINK", "DOT", "UNI", "AAVE",
        ]
    )

    # Arbitrage thresholds
    min_funding_spread_bps: float = 5.0  # Minimum spread in bps to trigger alert
    min_annualized_return_pct: float = 10.0  # Minimum annualized return %

    # Polling interval (seconds)
    poll_interval_seconds: int = 60

    # Coinglass API base URL
    coinglass_base_url: str = "https://open-api-v3.coinglass.com/api"

    # Coinalyze API base URL
    coinalyze_base_url: str = "https://api.coinalyze.net/v1"
