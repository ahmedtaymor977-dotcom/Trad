# database.py
import sqlite3
import json
from config import Config
from datetime import datetime

class Database:
    def __init__(self):
        self.conn = sqlite3.connect(Config.DB_FILE, check_same_thread=False)
        self.create_tables()
    
    def create_tables(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                ssid TEXT,
                balance REAL DEFAULT 0,
                trade_type TEXT DEFAULT 'real',
                auto_trade INTEGER DEFAULT 0,
                amount REAL DEFAULT ?,
                accuracy REAL DEFAULT ?,
                payout REAL DEFAULT ?,
                expiration INTEGER DEFAULT ?,
                limit_balance REAL DEFAULT ?,
                lang TEXT DEFAULT 'ar',
                selected_assets TEXT DEFAULT '[]',
                timeframe INTEGER DEFAULT ?,
                entry_logic TEXT DEFAULT ?,
                is_active INTEGER DEFAULT 0,
                daily_loss_limit REAL DEFAULT 5.0,
                daily_profit_limit REAL DEFAULT 10.0,
                max_consecutive_losses INTEGER DEFAULT 3,
                daily_pnl REAL DEFAULT 0.0,
                consecutive_losses INTEGER DEFAULT 0,
                last_reset_date TEXT DEFAULT CURRENT_DATE
            )
        ''', (Config.DEFAULT_AMOUNT, Config.DEFAULT_ACCURACY, Config.DEFAULT_PAYOUT,
              Config.DEFAULT_EXPIRATION, Config.DEFAULT_LIMIT_BALANCE,
              Config.DEFAULT_TIMEFRAME, Config.DEFAULT_ENTRY_LOGIC))
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                asset TEXT,
                direction TEXT,
                amount REAL,
                status TEXT,
                profit REAL,
                opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                closed_at TIMESTAMP
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                date TEXT,
                total_trades INTEGER DEFAULT 0,
                winning_trades INTEGER DEFAULT 0,
                losing_trades INTEGER DEFAULT 0,
                total_profit REAL DEFAULT 0.0,
                UNIQUE(user_id, date)
            )
        ''')
        self.conn.commit()
    
    def get_user(self, user_id):
        cursor = self.conn.cursor()
        cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = cursor.fetchone()
        if row:
            columns = [desc[0] for desc in cursor.description]
            return dict(zip(columns, row))
        return None
    
    def create_user(self, user_id):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO users (user_id, ssid, balance, trade_type, auto_trade, amount, accuracy, payout, expiration, limit_balance, lang, selected_assets, timeframe, entry_logic, is_active, daily_loss_limit, daily_profit_limit, max_consecutive_losses, daily_pnl, consecutive_losses, last_reset_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, "", 0.0, Config.DEFAULT_TRADE_TYPE, 0, Config.DEFAULT_AMOUNT,
              Config.DEFAULT_ACCURACY, Config.DEFAULT_PAYOUT, Config.DEFAULT_EXPIRATION,
              Config.DEFAULT_LIMIT_BALANCE, "ar", "[]", Config.DEFAULT_TIMEFRAME,
              Config.DEFAULT_ENTRY_LOGIC, 0, 5.0, 10.0, 3, 0.0, 0, datetime.now().strftime("%Y-%m-%d")))
        self.conn.commit()
        return self.get_user(user_id)
    
    def update_user(self, user_id, **kwargs):
        cursor = self.conn.cursor()
        for key, value in kwargs.items():
            if key == "selected_assets" and isinstance(value, list):
                value = json.dumps(value)
            cursor.execute(f"UPDATE users SET {key} = ? WHERE user_id = ?", (value, user_id))
        self.conn.commit()
    
    def update_balance(self, user_id, new_balance):
        self.update_user(user_id, balance=new_balance)
    
    def add_trade(self, user_id, asset, direction, amount, status, profit=0.0):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO trades (user_id, asset, direction, amount, status, profit)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (user_id, asset, direction, amount, status, profit))
        self.conn.commit()
        return cursor.lastrowid
    
    def close_trade(self, trade_id, profit):
        cursor = self.conn.cursor()
        cursor.execute("UPDATE trades SET status='closed', profit=?, closed_at=CURRENT_TIMESTAMP WHERE id=?", (profit, trade_id))
        self.conn.commit()
    
    def get_user_selected_assets(self, user_id):
        user = self.get_user(user_id)
        if user and user.get('selected_assets'):
            return json.loads(user['selected_assets'])
        return []
    
    def reset_daily_pnl_if_needed(self, user_id):
        user = self.get_user(user_id)
        today = datetime.now().strftime("%Y-%m-%d")
        if user and user.get('last_reset_date') != today:
            self.update_user(user_id, daily_pnl=0.0, consecutive_losses=0, last_reset_date=today)
            return True
        return False
    
    def update_daily_stats(self, user_id, profit, is_win):
        today = datetime.now().strftime("%Y-%m-%d")
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO daily_stats (user_id, date, total_trades, winning_trades, losing_trades, total_profit)
            VALUES (?, ?, 1, ?, ?, ?)
            ON CONFLICT(user_id, date) DO UPDATE SET
                total_trades = total_trades + 1,
                winning_trades = winning_trades + ?,
                losing_trades = losing_trades + ?,
                total_profit = total_profit + ?
        ''', (user_id, today, 1 if is_win else 0, 1 if not is_win else 0, profit,
              1 if is_win else 0, 1 if not is_win else 0, profit))
        self.conn.commit()
    
    def get_daily_stats(self, user_id, period='day'):
        cursor = self.conn.cursor()
        if period == 'day':
            cursor.execute("SELECT * FROM daily_stats WHERE user_id = ? AND date = ?", (user_id, datetime.now().strftime("%Y-%m-%d")))
        elif period == 'week':
            cursor.execute("SELECT * FROM daily_stats WHERE user_id = ? AND date >= date('now', '-7 days')", (user_id,))
        elif period == 'month':
            cursor.execute("SELECT * FROM daily_stats WHERE user_id = ? AND date >= date('now', '-30 days')", (user_id,))
        else:
            cursor.execute("SELECT * FROM daily_stats WHERE user_id = ?", (user_id,))
        return cursor.fetchall()
    
    def close(self):
        self.conn.close()