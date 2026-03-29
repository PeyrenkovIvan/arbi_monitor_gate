# -*- coding: utf-8 -*-
"""
Monitor: LEASH — Shibarium DEX, Ethereum DEX, Gate (три источника)
Вариант A: порог — ДОЛЯ (0.10 = 10%).
Ссылки в тексте (в скобках), без parse_mode в Telegram.
"""

import time
import logging
import argparse
from decimal import Decimal
from typing import Optional, Dict, Tuple

# .env — по желанию
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# ---- Конфиг ----
from config import (
    DEX1_NAME, DEX1_CHAIN, DEX1_PAIR_ADDRESS, DEX1_LINK,
    DEX2_NAME, DEX2_CHAIN, DEX2_PAIR_ADDRESS, DEX2_LINK,
    CEX_NAME, GATE_SYMBOL, GATE_LINK,
    THRESHOLD_FRAC, INTERVAL_SEC, COOLDOWN_SEC,
    USE_TELEGRAM, ALERTS_FILE, SECRETS_FILE,
)

# ---- Источники цен ----
from datasources.dexscreener import get_price_dex as ds_price
from datasources.gate import get_price as gate_price

# ---- Telegram ----
from notifier.telegram import send_telegram

# ---- Утилиты простые ----
def now_utc_iso() -> str:
    import datetime as _dt
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

def append_alert_line(filepath: str, line: str) -> None:
    with open(filepath, "a", encoding="utf-8") as f:
        f.write(line + "\n")

# ===== helpers =====
def percent_diff(a: Decimal, b: Decimal) -> Decimal:
    """ДОЛЯ (0.15 = 15%)."""
    low = min(a, b)
    high = max(a, b)
    if low <= 0:
        return Decimal("0")
    return (high - low) / low

def setup_logger() -> dict:
    fmt = logging.Formatter("%(asctime)s | %(levelname)s %(name)s | %(message)s")
    app = logging.getLogger("app"); alerts = logging.getLogger("alerts")
    if not app.handlers:
        app.setLevel(logging.INFO); h = logging.StreamHandler(); h.setFormatter(fmt); app.addHandler(h)
    if not alerts.handlers:
        alerts.setLevel(logging.WARNING); h2 = logging.StreamHandler(); h2.setFormatter(fmt); alerts.addHandler(h2)
    return {"app": app, "alerts": alerts}

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--interval", type=int, help="секунды между циклами")
    p.add_argument("--threshold", type=float, help="порог (доля), напр. 0.10 = 10%")
    p.add_argument("--cooldown", type=int, help="таймаут алертов, сек")
    return p.parse_args()

def _fmt(x, nd=8):
    s = f"{x:.{nd}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


# ===== main =====
def main():
    logs = setup_logger()
    log = logs["app"]; alog = logs["alerts"]

    args = parse_args()
    interval   = args.interval  if args.interval  is not None else int(INTERVAL_SEC)
    threshold  = Decimal(str(args.threshold)) if args.threshold is not None else Decimal(str(THRESHOLD_FRAC))
    cooldown_s = args.cooldown if args.cooldown is not None else int(COOLDOWN_SEC)

    print("[info] Старт мониторинга: LEASH — три источника (DEX1, DEX2, Gate)")
    print(f"[info] Порог: {threshold*100:.2f}% | Интервал: {interval}s | Таймаут: {cooldown_s}s")

    sources = {
        DEX1_NAME: ("dex",  (DEX1_CHAIN, DEX1_PAIR_ADDRESS), DEX1_LINK),
        DEX2_NAME: ("dex",  (DEX2_CHAIN, DEX2_PAIR_ADDRESS), DEX2_LINK),
        CEX_NAME:  ("gate", (GATE_SYMBOL,),                   GATE_LINK),
    }

    pairs_to_check = [
        (DEX1_NAME, CEX_NAME),
        (DEX2_NAME, CEX_NAME),
        (DEX1_NAME, DEX2_NAME),
    ]

    last_alert: Dict[Tuple[str, str], float] = {}

    while True:
        try:
            # 1) Тянем цены по всем источникам
            prices: Dict[str, Decimal] = {}
            for name, (kind, args_tuple, _link) in sources.items():
                if kind == "dex":
                    chain, addr = args_tuple
                    # фильтр по ликвидности — убираем пыльные клоны
                    prices[name] = ds_price(chain, addr, min_liq_usd=Decimal("10000"), silent_debug=True)
                elif kind == "gate":
                    (sym,) = args_tuple
                    prices[name] = gate_price(sym)
                else:
                    raise RuntimeError(f"Unknown source kind: {kind}")

            log.info(" | ".join(f"{n}={_fmt(p, 8)}" for n, p in prices.items()))

            # 2) Считаем спреды по каждой паре
            now = time.time()
            for left_name, right_name in pairs_to_check:
                left  = prices[left_name]
                right = prices[right_name]
                spread = percent_diff(left, right)  # ДОЛЯ

                log.info(f"{left_name} ↔ {right_name} | Δ={(spread*100):.2f}%")

                key = tuple(sorted((left_name, right_name)))  # cooldown для пары (без направления)
                can_alert = (last_alert.get(key) is None) or (now - last_alert[key] >= cooldown_s)

                if spread >= threshold and can_alert:
                    direction  = f"{left_name} → {right_name}" if left > right else f"{right_name} → {left_name}"
                    abs_pct    = spread * 100
                    left_link  = sources[left_name][2]
                    right_link = sources[right_name][2]

                    msg_lines = [
                        "🚨 ALERT 🚨",
                        "",
                        "🪙 LEASH ↔ USDT",
                        f"📋 Условие: Δ ≥ {(threshold*100):.2f}%",
                        "",
                        f"💵 {left_name}: ${_fmt(left, 8)}",
                        f"💵 {right_name}: ${_fmt(right, 8)}",
                        f"📈 Спред: {('+' if (left-right)>=0 else '−')}{abs_pct:.2f}%",
                        "",
                        f"🕒 {now_utc_iso()}",
                        "",
                        "🔗 Ссылки:",
                        f"• {left_name} ({left_link})",
                        f"• {right_name} ({right_link})",
                        f"⏳ Таймаут: {cooldown_s//60} мин",
                    ]
                    msg = "\n".join(msg_lines)

                    append_alert_line(ALERTS_FILE, f"[ALERT {now_utc_iso()}]\n{msg}")
                    alog.warning(msg)
                    if USE_TELEGRAM:
                        # В notifier/telegram.py НЕТ parse_mode → ссылки в тексте отображаются корректно
                        send_telegram(msg, secrets_file=SECRETS_FILE)
                    last_alert[key] = now

        except Exception as e:
            log.error(f"Ошибка цикла: {e}")

        time.sleep(interval)


if __name__ == "__main__":
    main()
