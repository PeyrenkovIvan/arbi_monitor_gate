# config.py
from decimal import Decimal

# ----- DEX #1 (Shibarium) -----
DEX1_NAME         = "Shibarium DEX"
DEX1_CHAIN        = "shibarium"
DEX1_PAIR_ADDRESS = "0x50de494cb6a2e17eea676c5589604dc16386da11"
DEX1_LINK         = "https://dexscreener.com/shibarium/0x50de494cb6a2e17eea676c5589604dc16386da11"

# ----- DEX #2 (Ethereum) -----
DEX2_NAME         = "Ethereum DEX"
DEX2_CHAIN        = "ethereum"
DEX2_PAIR_ADDRESS = "0x27c70cd1946795b66be9d954418546998b546634"
DEX2_LINK         = "https://dexscreener.com/ethereum/0x27c70cd1946795b66be9d954418546998b546634"

# ----- CEX (Gate) -----
CEX_NAME   = "Gate"
GATE_SYMBOL = "LEASH_USDT"
GATE_LINK   = "https://www.gate.com/ru/trade/LEASH_USDT"

# ----- Порог/тайминг (Вариант A: порог — ДОЛЯ) -----
THRESHOLD_FRAC = Decimal("0.10")  # 10%
INTERVAL_SEC   = 5               # частота проверок (сек)
COOLDOWN_SEC   = 1800             # 30 минут

# ----- Telegram -----
USE_TELEGRAM = True               # True — если слать в TG
ALERTS_FILE  = "alerts.txt"
SECRETS_FILE = "tg.json"          # {"TELEGRAM_TOKEN":"...", "TELEGRAM_CHAT_ID":"..."}
