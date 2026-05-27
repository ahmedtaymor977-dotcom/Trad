# trading_executor.py
import asyncio
import threading
import json
import logging
from typing import Dict, Any, Optional
from datetime import datetime
from config import Config
from market_analyzer import advanced_candle_analysis, smart_entry_logic
from pocket_api import PocketOptionAPI

logger = logging.getLogger(__name__)

class TradingExecutor:
    def __init__(self, user_id: int, ssid: str, db):
        self.user_id = user_id
        self.db = db
        self.api = PocketOptionAPI(ssid)
        self.is_running = False
        self.has_open_trade = False
        self.current_trade_id: Optional[int] = None
        self.user_timeframe = Config.DEFAULT_TIMEFRAME
        self.entry_logic = Config.DEFAULT_ENTRY_LOGIC
        self.loop_thread: Optional[threading.Thread] = None
        self.last_analysis_cache: Dict[str, Any] = {}
        self.status_callback = None

    def set_status_callback(self, callback):
        self.status_callback = callback

    async def send_status(self, text: str):
        if self.status_callback:
            try:
                await self.status_callback(text)
            except:
                pass

    async def check_risk_limits(self, user: dict) -> tuple:
        self.db.reset_daily_pnl_if_needed(self.user_id)
        user = self.db.get_user(self.user_id)
        daily_pnl = user.get('daily_pnl', 0.0)
        daily_loss_limit = user.get('daily_loss_limit', 5.0)
        daily_profit_limit = user.get('daily_profit_limit', 10.0)
        consecutive_losses = user.get('consecutive_losses', 0)
        max_consecutive_losses = user.get('max_consecutive_losses', 3)
        balance = user.get('balance', 0.0)
        if daily_pnl <= -daily_loss_limit:
            return False, f"Daily loss limit reached: {daily_pnl:.2f} (limit -{daily_loss_limit})"
        if daily_pnl >= daily_profit_limit:
            return False, f"Daily profit target reached: {daily_pnl:.2f} (limit {daily_profit_limit})"
        if consecutive_losses >= max_consecutive_losses:
            return False, f"Max consecutive losses reached: {consecutive_losses}"
        if balance <= user.get('limit_balance', Config.DEFAULT_LIMIT_BALANCE):
            return False, f"Balance limit reached: ${balance:.2f}"
        return True, "ok"

    def start(self) -> bool:
        user = self.db.get_user(self.user_id)
        if not user or not user.get('ssid'):
            logger.error(f"User {self.user_id} no SSID")
            return False
        self.user_timeframe = user.get('timeframe', Config.DEFAULT_TIMEFRAME)
        self.entry_logic = user.get('entry_logic', Config.DEFAULT_ENTRY_LOGIC)
        self.loop_thread = threading.Thread(target=self._run_async, daemon=True)
        self.loop_thread.start()
        logger.info(f"TradingExecutor started for user {self.user_id}")
        return True

    def _run_async(self):
        asyncio.run(self._main_loop())

    async def _main_loop(self):
        if not await self.api.connect(Config.WS_URL):
            logger.error("Cannot connect to Pocket Option")
            return
        selected = self.db.get_user_selected_assets(self.user_id)
        if not selected:
            logger.warning(f"No assets selected for user {self.user_id}")
            await asyncio.sleep(10)
            return
        for asset in selected:
            await self.api.subscribe_candles(asset, self.user_timeframe)
        self.is_running = True
        await self.send_status(f"✅ Bot started. Monitoring {len(selected)} assets.")
        while self.is_running:
            try:
                if self.has_open_trade:
                    await asyncio.sleep(5)
                    continue
                user = self.db.get_user(self.user_id)
                if not user.get('auto_trade'):
                    await asyncio.sleep(10)
                    continue
                allowed, reason = await self.check_risk_limits(user)
                if not allowed:
                    if self.is_running:
                        await self.send_status(f"⚠️ Risk limit reached: {reason}")
                        self.is_running = False
                        await self.api.close()
                    break
                selected = self.db.get_user_selected_assets(self.user_id)
                if not selected:
                    await asyncio.sleep(30)
                    continue
                best_signal = None
                best_confidence = 0.0
                best_entry = None
                for asset in selected:
                    df = self.api.get_candles_df(asset, Config.ANALYSIS_CANDLES_COUNT)
                    if df is None:
                        continue
                    analysis = advanced_candle_analysis(df)
                    self.last_analysis_cache[asset] = analysis
                    if analysis['market_regime'] == 'volatile' and analysis['atr_pct'] > 5:
                        continue
                    if analysis['signal'] == 'call' and analysis['call_conditions'] < 6:
                        continue
                    if analysis['signal'] == 'put' and analysis['put_conditions'] < 6:
                        continue
                    required = user.get('accuracy', Config.DEFAULT_ACCURACY) / 100.0
                    if analysis['confidence'] < required:
                        continue
                    entry = smart_entry_logic(df, analysis, self.entry_logic)
                    if entry['action'] == 'wait':
                        continue
                    if analysis['confidence'] > best_confidence:
                        best_confidence = analysis['confidence']
                        best_signal = analysis
                        best_signal['asset'] = asset
                        best_entry = entry
                if best_signal and best_signal['confidence'] >= user.get('accuracy', 90)/100.0:
                    if best_entry['delay_seconds'] > 0:
                        logger.info(f"Waiting {best_entry['delay_seconds']}s: {best_entry['reason']}")
                        await self.send_status(f"⏳ {best_entry['reason']}")
                        await asyncio.sleep(best_entry['delay_seconds'])
                    amount = user.get('amount', Config.DEFAULT_AMOUNT)
                    expiration = user.get('expiration', Config.DEFAULT_EXPIRATION)
                    direction = best_signal['signal']
                    asset = best_signal['asset']
                    await self.send_status(
                        f"🔓 **Trade Opened**\n"
                        f"Asset: {asset}\n"
                        f"Direction: {direction.upper()}\n"
                        f"Amount: ${amount}\n"
                        f"Expiration: {expiration}s\n"
                        f"Confidence: {best_signal['confidence']*100:.1f}%\n"
                        f"Conditions: {best_signal['call_conditions'] if direction=='call' else best_signal['put_conditions']}/12\n"
                        f"Balance before: ${user.get('balance', 0):.2f}"
                    )
                    async def trade_callback(win: bool):
                        payout_pct = user.get('payout', Config.DEFAULT_PAYOUT) / 100.0
                        profit = amount * payout_pct if win else -amount
                        if self.current_trade_id:
                            self.db.close_trade(self.current_trade_id, profit)
                        new_balance = user.get('balance', 0) + profit
                        self.db.update_balance(self.user_id, new_balance)
                        daily_pnl = user.get('daily_pnl', 0) + profit
                        consecutive_losses = 0 if win else user.get('consecutive_losses', 0) + 1
                        self.db.update_user(self.user_id, daily_pnl=daily_pnl, consecutive_losses=consecutive_losses)
                        self.db.update_daily_stats(self.user_id, profit, win)
                        self.has_open_trade = False
                        self.current_trade_id = None
                        status_emoji = "✅ **WIN** 🎉" if win else "❌ **LOSS** 💔"
                        await self.send_status(
                            f"{status_emoji}\n"
                            f"Asset: {asset}\n"
                            f"Profit: ${profit:.2f}\n"
                            f"New Balance: ${new_balance:.2f}\n"
                            f"Daily P&L: ${daily_pnl:.2f}\n"
                            f"Consecutive losses: {consecutive_losses}"
                        )
                    success = await self.api.place_trade(asset, amount, direction, expiration, trade_callback)
                    if success:
                        self.has_open_trade = True
                        trade_id = self.db.add_trade(self.user_id, asset, direction, amount, 'opened')
                        self.current_trade_id = trade_id
                        logger.info(f"Trade opened: {asset} {direction} ${amount}")
                    else:
                        logger.error("Order placement failed")
                else:
                    await asyncio.sleep(15)
            except Exception as e:
                logger.exception(f"Error in main loop: {e}")
                await asyncio.sleep(10)

    def stop(self):
        self.is_running = False
        asyncio.run_coroutine_threadsafe(self.api.close(), asyncio.get_event_loop())
        logger.info(f"TradingExecutor stopped for user {self.user_id}")

    def get_last_analysis(self, asset: str) -> Optional[Dict]:
        return self.last_analysis_cache.get(asset)

    async def get_detailed_status(self) -> str:
        user = self.db.get_user(self.user_id)
        if not user:
            return "User not found"
        today = datetime.now().strftime("%Y-%m-%d")
        text = (
            f"📊 *Bot Status*\n"
            f"Running: {'✅' if self.is_running else '❌'}\n"
            f"Auto Trade: {'ON' if user.get('auto_trade') else 'OFF'}\n"
            f"Open Trade: {'Yes' if self.has_open_trade else 'No'}\n"
            f"Balance: ${user.get('balance', 0):.2f}\n"
            f"Daily P&L: ${user.get('daily_pnl', 0):.2f}\n"
            f"Consecutive Losses: {user.get('consecutive_losses', 0)}/{user.get('max_consecutive_losses', 3)}\n"
            f"Daily Limits: Loss ${user.get('daily_loss_limit', 5)} | Profit ${user.get('daily_profit_limit', 10)}\n"
            f"Selected Assets: {len(json.loads(user.get('selected_assets','[]')))}\n"
        )
        return text