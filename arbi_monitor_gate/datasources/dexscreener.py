from decimal import Decimal
from typing import Optional, Dict, Any, List, Tuple
import requests

HEADERS = {"User-Agent": "arbi-monitor/1.0", "Accept": "application/json"}
PREFERRED_QUOTES = ("USDT", "USDC", "WETH", "WBTC")  # приоритет котировок

def _get_json(url: str, params: Optional[dict] = None, timeout: int = 6, retries: int = 2) -> dict:
    last_exc = None
    for _ in range(retries + 1):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            last_exc = e
    raise RuntimeError(f"DexScreener HTTP error: {last_exc}")

def _norm(s: str) -> str:
    return (s or "").strip().lower()

def _liq_usd(p: Dict[str, Any]) -> Decimal:
    liq = p.get("liquidity") or {}
    try:
        return Decimal(str(liq.get("usd")))
    except Exception:
        return Decimal("0")

def _pick_pair_exact(pairs: List[Dict[str, Any]], chain: str, addr: str) -> Optional[Dict[str, Any]]:
    c = _norm(chain); a = _norm(addr)
    for p in pairs:
        if _norm(p.get("chainId")) == c and _norm(p.get("pairAddress")) == a:
            return p
    return None

def _quote_symbol(p: Dict[str, Any]) -> str:
    qt = p.get("quoteToken") or {}
    return (qt.get("symbol") or "").upper()

def _score_pair(p: Dict[str, Any]) -> Tuple[int, Decimal]:
    # приоритизируем по типу котировки и ликвидности
    qsym = _quote_symbol(p)
    prio = len(PREFERRED_QUOTES) - 1 - PREFERRED_QUOTES.index(qsym) if qsym in PREFERRED_QUOTES else -1
    return (prio, _liq_usd(p))

def get_price_dex(
    chain: str,
    pair_or_token_address: str,
    *,
    timeout: int = 6,
    retries: int = 2,
    min_liq_usd: Optional[Decimal] = None,
    silent_debug: bool = True,
) -> Decimal:
    """
    Возвращает priceUsd по адресу ПАРЫ или ТОКЕНА.

    Логика:
      1) /latest/dex/pairs/{chain}/{addr}  → если это адрес ПАРЫ — вернёт цену
      2) /latest/dex/search?q={addr}       → строгая фильтрация по chain+pairAddress
      3) /token-pairs/v1/{chain}/{token}   → если это адрес ТОКЕНА, берём «лучшую» пару
         (приоритет USDT/USDC/WETH/WBTC + max ликвидность, можно задать min_liq_usd)
    """
    addr = pair_or_token_address

    # 1) как ПАРА
    data = _get_json(f"https://api.dexscreener.com/latest/dex/pairs/{chain}/{addr}",
                     timeout=timeout, retries=retries)
    pairs = data.get("pairs") or []
    if pairs:
        p = _pick_pair_exact(pairs, chain, addr) or pairs[0]
        if p.get("priceUsd") is not None:
            return Decimal(str(p["priceUsd"]))

    # 2) поиск пары по адресу (строгая фильтрация)
    data2 = _get_json("https://api.dexscreener.com/latest/dex/search",
                      params={"q": addr}, timeout=timeout, retries=retries)
    cands = data2.get("pairs") or []
    cands = [p for p in cands
             if _norm(p.get("chainId")) == _norm(chain)
             and _norm(p.get("pairAddress")) == _norm(addr)]
    if min_liq_usd is not None:
        cands = [p for p in cands if _liq_usd(p) >= min_liq_usd]
    if cands:
        cands.sort(key=_liq_usd, reverse=True)
        if cands[0].get("priceUsd") is not None:
            return Decimal(str(cands[0]["priceUsd"]))

    # 3) как ТОКЕН — берём пулы токена (НОВЫЙ правильный эндпоинт)
    data3 = _get_json(f"https://api.dexscreener.com/token-pairs/v1/{chain}/{addr}",
                      timeout=timeout, retries=retries)
    tpairs = data3 if isinstance(data3, list) else (data3.get("pairs") or [])
    # фильтры
    tpairs = [p for p in tpairs if p.get("priceUsd") is not None]
    if min_liq_usd is not None:
        tpairs = [p for p in tpairs if _liq_usd(p) >= min_liq_usd]
    if not tpairs:
        if not silent_debug:
            print(f"[debug] DexScreener: no token pairs for {chain}/{addr}")
        raise RuntimeError(f"DexScreener: pair not found {chain}/{addr}")

    # приоритезируем по котировке и ликвидности
    tpairs.sort(key=_score_pair, reverse=True)
    return Decimal(str(tpairs[0]["priceUsd"]))
