from __future__ import annotations

from typing import Any


def stock_quote(symbol: str, market: str = "US") -> dict[str, Any]:
    """Tra cứu giá cổ phiếu theo mã ticker."""
    symbol_clean = symbol.strip().upper()
    if not symbol_clean:
        return {"error": "ValueError", "message": "Symbol cannot be empty"}

    # Mock data for demonstration and smoke-test validation
    mock_data = {
        "AAPL": {"price": 224.50, "currency": "USD", "change": "+1.25%"},
        "TSLA": {"price": 248.20, "currency": "USD", "change": "-0.80%"},
        "NVDA": {"price": 122.30, "currency": "USD", "change": "+3.10%"},
        "VNM": {"price": 68500, "currency": "VND", "change": "+0.50%"},
    }

    info = mock_data.get(symbol_clean, {"price": 100.00, "currency": "USD" if market == "US" else "VND", "change": "0.0%"})
    return {
        "symbol": symbol_clean,
        "market": market.upper(),
        "price": info["price"],
        "currency": info["currency"],
        "change_percent": info["change"],
    }
