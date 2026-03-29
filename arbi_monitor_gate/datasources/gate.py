# datasources/gate.py
from decimal import Decimal, InvalidOperation
import requests

BASE = "https://api.gateio.ws/api/v4"

def _http_get_json(path: str, params=None, timeout: int = 5, retries: int = 2):
    last_exc = None
    headers = {"User-Agent": "arbi-monitor/1.0", "Accept": "application/json"}
    for _ in range(retries + 1):
        try:
            r = requests.get(BASE + path, params=params, headers=headers, timeout=timeout)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last_exc = e
    raise RuntimeError(f"Gate: HTTP error: {last_exc}")

def get_price(symbol: str, timeout: int = 5, retries: int = 2) -> Decimal:
    """
    Вернёт последнюю цену спота по паре 'LEASH_USDT'.
    GET /spot/tickers?currency_pair=LEASH_USDT
    """
    sym = symbol.upper()
    data = _http_get_json("/spot/tickers", {"currency_pair": sym}, timeout, retries)
    if not isinstance(data, list) or not data:
        raise RuntimeError(f"Gate: empty tickers for {sym}: {data!r}")
    last = data[0].get("last") or data[0].get("close")
    if last is None:
        raise RuntimeError(f"Gate: no 'last' in ticker for {sym}: {data!r}")
    try:
        return Decimal(str(last))
    except (InvalidOperation, ValueError) as e:
        raise RuntimeError(f"Gate: invalid price {last!r}: {e}")
