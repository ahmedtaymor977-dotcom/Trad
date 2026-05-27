# config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "YOUR_BOT_TOKEN_HERE")
    WS_URL = "wss://ws.pocketoption.com/ws"
    
    # Default settings
    DEFAULT_AMOUNT = 10.0
    DEFAULT_ACCURACY = 90.0
    DEFAULT_PAYOUT = 80.0
    DEFAULT_EXPIRATION = 60
    DEFAULT_TRADE_TYPE = "real"
    DEFAULT_LIMIT_BALANCE = 5.0
    DEFAULT_TIMEFRAME = 60
    DEFAULT_ENTRY_LOGIC = "smart"
    
    DB_FILE = "trading_bot.db"
    ANALYSIS_CANDLES_COUNT = 50
    
    # Weak market filters
    MIN_VOLUME = 1000
    MAX_ATR_PERCENT = 5.0
    MIN_STABILITY = 0.4
    MIN_ADX = 20
    MIN_CONFIDENCE_TO_TRADE = 0.90