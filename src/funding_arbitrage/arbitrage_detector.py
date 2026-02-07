"""Funding rate arbitrage opportunity detector.

Strategy: For each symbol, find the exchange with the highest funding rate (short pays long)
and the exchange with the lowest (or most negative) funding rate.
Go LONG on the high-funding exchange (collect funding) and SHORT on the low-funding exchange,
or vice versa depending on direction.

Delta-neutral: long perp on exchange A + short perp on exchange B = 0 net exposure.
Profit = funding rate spread (collected every 8h).
"""

from dataclasses import dataclass


@dataclass
class ArbitrageOpportunity:
    symbol: str
    long_exchange: str  # Go long here (receive funding if rate > 0)
    short_exchange: str  # Go short here (receive funding if rate < 0)
    long_rate_bps: float
    short_rate_bps: float
    spread_bps: float  # Absolute spread between the two rates
    annualized_return_pct: float
    direction: str  # "long_A_short_B" description

    def __str__(self) -> str:
        return (
            f"{self.symbol}: LONG {self.long_exchange} ({self.long_rate_bps:+.2f} bps) | "
            f"SHORT {self.short_exchange} ({self.short_rate_bps:+.2f} bps) | "
            f"Spread: {self.spread_bps:.2f} bps | "
            f"Annualized: {self.annualized_return_pct:.1f}%"
        )


def detect_opportunities(
    funding_rates: list[dict],
    min_spread_bps: float = 5.0,
    min_annualized_pct: float = 10.0,
) -> list[ArbitrageOpportunity]:
    """Detect funding rate arbitrage opportunities.

    For each symbol, compare funding rates across exchanges.
    A positive funding rate means longs pay shorts.
    A negative funding rate means shorts pay longs.

    Strategy:
    - SHORT on the exchange with the HIGHEST rate (shorts receive from longs)
    - LONG on the exchange with the LOWEST rate (longs pay less, or receive from shorts)

    Args:
        funding_rates: List of dicts with keys: symbol, exchange, rate, rate_bps, annualized_pct
        min_spread_bps: Minimum spread in basis points to trigger opportunity
        min_annualized_pct: Minimum annualized return % to trigger opportunity

    Returns:
        Sorted list of ArbitrageOpportunity (best first)
    """
    # Group by symbol
    by_symbol: dict[str, list[dict]] = {}
    for fr in funding_rates:
        sym = fr["symbol"]
        by_symbol.setdefault(sym, []).append(fr)

    opportunities: list[ArbitrageOpportunity] = []

    for symbol, rates in by_symbol.items():
        if len(rates) < 2:
            continue

        # Sort by rate: lowest first
        sorted_rates = sorted(rates, key=lambda x: x["rate_bps"])

        # Best arb: highest rate exchange vs lowest rate exchange
        lowest = sorted_rates[0]
        highest = sorted_rates[-1]

        spread_bps = highest["rate_bps"] - lowest["rate_bps"]

        if spread_bps < min_spread_bps:
            continue

        # Annualized: spread per 8h period * 3 periods/day * 365 days
        annualized = spread_bps * 3 * 365 / 100  # convert bps to %

        if annualized < min_annualized_pct:
            continue

        opp = ArbitrageOpportunity(
            symbol=symbol,
            long_exchange=lowest["exchange"],  # Long where rate is lowest (pay less)
            short_exchange=highest["exchange"],  # Short where rate is highest (receive more)
            long_rate_bps=lowest["rate_bps"],
            short_rate_bps=highest["rate_bps"],
            spread_bps=round(spread_bps, 2),
            annualized_return_pct=round(annualized, 2),
            direction=f"LONG {lowest['exchange']} + SHORT {highest['exchange']}",
        )
        opportunities.append(opp)

    # Sort by annualized return (best first)
    opportunities.sort(key=lambda x: x.annualized_return_pct, reverse=True)
    return opportunities


def format_opportunities_table(opportunities: list[ArbitrageOpportunity]) -> str:
    """Format opportunities as a readable table."""
    if not opportunities:
        return "No arbitrage opportunities found above thresholds."

    header = (
        f"{'Symbol':<8} {'Long Exchange':<14} {'Short Exchange':<14} "
        f"{'Long Rate':>10} {'Short Rate':>11} {'Spread':>8} {'Annual%':>8}"
    )
    sep = "-" * len(header)
    lines = [sep, header, sep]

    for opp in opportunities:
        line = (
            f"{opp.symbol:<8} {opp.long_exchange:<14} {opp.short_exchange:<14} "
            f"{opp.long_rate_bps:>+9.2f}bp {opp.short_rate_bps:>+9.2f}bp "
            f"{opp.spread_bps:>7.2f}bp {opp.annualized_return_pct:>7.1f}%"
        )
        lines.append(line)

    lines.append(sep)
    return "\n".join(lines)
