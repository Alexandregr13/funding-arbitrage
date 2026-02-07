"""Coinglass API client for funding rate data.

API docs: https://coinglass.com/pricing (Open API v3)
Free tier: 30 req/min
"""

import httpx

from .config import Config


class CoinglassClient:
    """Client for Coinglass Open API v3."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self.base_url = config.coinglass_base_url
        self.headers = {
            "accept": "application/json",
            "CG-API-KEY": config.coinglass_api_key,
        }

    async def _get(self, endpoint: str, params: dict | None = None) -> dict:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{self.base_url}{endpoint}",
                headers=self.headers,
                params=params or {},
            )
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") != "0":
                raise ValueError(f"Coinglass API error: {data.get('msg', 'unknown')}")
            return data.get("data", {})

    async def get_funding_rates(self) -> list[dict]:
        """Get current funding rates across all exchanges.

        Returns list of:
        {
            "symbol": "BTC",
            "exchange": "Binance",
            "rate": 0.0001,          # funding rate (e.g., 0.01%)
            "next_funding_time": ...,
            "annualized_rate": ...
        }
        """
        raw = await self._get("/futures/funding/current-funding-rate")
        results = []

        if not isinstance(raw, list):
            return results

        for item in raw:
            symbol = item.get("symbol", "")
            margin_list = item.get("uMarginList", []) or []
            for entry in margin_list:
                exchange = entry.get("exchangeName", "")
                rate = entry.get("rate")
                if rate is None or exchange not in self.config.exchanges:
                    continue
                annualized = float(rate) * 3 * 365 * 100  # 3 funding periods/day * 365 days
                results.append({
                    "symbol": symbol,
                    "exchange": exchange,
                    "rate": float(rate),
                    "rate_bps": float(rate) * 10_000,
                    "annualized_pct": round(annualized, 2),
                    "next_funding_time": entry.get("nextFundingTime"),
                })

        return results

    async def get_funding_rate_history(self, symbol: str, exchange: str) -> list[dict]:
        """Get historical funding rates for a symbol on an exchange."""
        raw = await self._get(
            "/futures/funding/history",
            params={"symbol": symbol, "exchange": exchange, "limit": 100},
        )
        return raw if isinstance(raw, list) else []

    async def get_oi_data(self, symbol: str) -> dict:
        """Get open interest data (useful for liquidity assessment)."""
        return await self._get(
            "/futures/openInterest/chart",
            params={"symbol": symbol, "interval": "h1"},
        )
