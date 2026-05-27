# telegram_bot.py
import logging
import json
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
from config import Config
from database import Database
from assets_list import get_assets_by_category
from trading_executor import TradingExecutor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

db = Database()
active_executors = {}

# ------------------- Keyboards -------------------
def main_keyboard():
    keyboard = [
        [InlineKeyboardButton("🚀 Start Bot", callback_data="start_bot"),
         InlineKeyboardButton("🛑 Stop Bot", callback_data="stop_bot")],
        [InlineKeyboardButton("💰 Balance", callback_data="balance"),
         InlineKeyboardButton("💳 Deposit", callback_data="deposit")],
        [InlineKeyboardButton("⚙️ Settings", callback_data="settings"),
         InlineKeyboardButton("📊 Last Analysis", callback_data="last_analysis")],
        [InlineKeyboardButton("📋 My Settings", callback_data="my_settings"),
         InlineKeyboardButton("📊 Report", callback_data="report")],
        [InlineKeyboardButton("🔄 Status", callback_data="status"),
         InlineKeyboardButton("🔌 Disconnect", callback_data="disconnect")],
        [InlineKeyboardButton("❌ Close", callback_data="close")]
    ]
    return InlineKeyboardMarkup(keyboard)

def settings_keyboard():
    keyboard = [
        [InlineKeyboardButton("💰 Amount", callback_data="set_amount"),
         InlineKeyboardButton("🎯 Auto Trade", callback_data="set_auto_trade")],
        [InlineKeyboardButton("📊 Trade Type", callback_data="set_trade_type"),
         InlineKeyboardButton("📈 Accuracy %", callback_data="set_accuracy")],
        [InlineKeyboardButton("💸 Payout %", callback_data="set_payout"),
         InlineKeyboardButton("⏱️ Expiration", callback_data="set_expiration")],
        [InlineKeyboardButton("⏱️ Timeframe", callback_data="set_timeframe"),
         InlineKeyboardButton("⏰ Entry Logic", callback_data="set_entry_logic")],
        [InlineKeyboardButton("📊 Select Assets", callback_data="set_assets"),
         InlineKeyboardButton("🛑 Stop Limit", callback_data="set_limit")],
        [InlineKeyboardButton("🛡️ Risk Limits", callback_data="risk_limits"),
         InlineKeyboardButton("🌐 Language", callback_data="set_lang")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(keyboard)

def timeframe_keyboard():
    keyboard = [
        [InlineKeyboardButton("1 min", callback_data="tf_60"),
         InlineKeyboardButton("5 min", callback_data="tf_300")],
        [InlineKeyboardButton("15 min", callback_data="tf_900"),
         InlineKeyboardButton("30 min", callback_data="tf_1800")],
        [InlineKeyboardButton("1 hour", callback_data="tf_3600"),
         InlineKeyboardButton("2 hours", callback_data="tf_7200")],
        [InlineKeyboardButton("🔙 Back", callback_data="settings")]
    ]
    return InlineKeyboardMarkup(keyboard)

def entry_logic_keyboard():
    keyboard = [
        [InlineKeyboardButton("⚡ Immediate", callback_data="entry_immediate"),
         InlineKeyboardButton("🕯️ Candle Open", callback_data="entry_candle_open")],
        [InlineKeyboardButton("📉 Candle Close", callback_data="entry_candle_close"),
         InlineKeyboardButton("🧠 Smart", callback_data="entry_smart")],
        [InlineKeyboardButton("🔙 Back", callback_data="settings")]
    ]
    return InlineKeyboardMarkup(keyboard)

def assets_category_keyboard():
    keyboard = [
        [InlineKeyboardButton("💰 Forex", callback_data="cat_forex")],
        [InlineKeyboardButton("₿ Crypto", callback_data="cat_crypto")],
        [InlineKeyboardButton("🥇 Commodities", callback_data="cat_commodities")],
        [InlineKeyboardButton("📈 Stocks", callback_data="cat_stocks")],
        [InlineKeyboardButton("📊 Indices", callback_data="cat_indices")],
        [InlineKeyboardButton("🔙 Back", callback_data="settings")]
    ]
    return InlineKeyboardMarkup(keyboard)

def risk_limits_keyboard():
    keyboard = [
        [InlineKeyboardButton("📉 Daily Loss Limit", callback_data="set_daily_loss"),
         InlineKeyboardButton("📈 Daily Profit Limit", callback_data="set_daily_profit")],
        [InlineKeyboardButton("⚠️ Max Consecutive Losses", callback_data="set_max_losses")],
        [InlineKeyboardButton("🔙 Back", callback_data="settings")]
    ]
    return InlineKeyboardMarkup(keyboard)

def report_period_keyboard():
    keyboard = [
        [InlineKeyboardButton("Today", callback_data="report_day"),
         InlineKeyboardButton("This Week", callback_data="report_week")],
        [InlineKeyboardButton("This Month", callback_data="report_month")],
        [InlineKeyboardButton("🔙 Back", callback_data="main_menu")]
    ]
    return InlineKeyboardMarkup(keyboard)

# ------------------- Helper Functions -------------------
async def show_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = db.get_user(query.from_user.id)
    if not user:
        user = db.create_user(query.from_user.id)
    selected = json.loads(user.get('selected_assets', '[]'))
    timeframe_min = user.get('timeframe', 60) // 60
    text = (f"⚙️ *Current Settings*\n"
            f"💰 Amount: ${user['amount']}\n"
            f"🎯 Auto Trade: {'ON' if user['auto_trade'] else 'OFF'}\n"
            f"📊 Trade Type: {user['trade_type']}\n"
            f"📈 Min Accuracy: {user['accuracy']}%\n"
            f"💸 Min Payout: {user['payout']}%\n"
            f"⏱️ Expiration: {user['expiration']} sec\n"
            f"⏱️ Timeframe: {timeframe_min} min\n"
            f"⏰ Entry Logic: {user.get('entry_logic', 'smart')}\n"
            f"🛑 Stop Limit: ${user['limit_balance']}\n"
            f"📉 Daily Loss Limit: {user.get('daily_loss_limit',5)}%\n"
            f"📈 Daily Profit Limit: {user.get('daily_profit_limit',10)}%\n"
            f"⚠️ Max Consecutive Losses: {user.get('max_consecutive_losses',3)}\n"
            f"📊 Assets selected: {len(selected)}\n")
    await query.edit_message_text(text, reply_markup=settings_keyboard(), parse_mode="Markdown")

async def show_assets_category(update: Update, context: ContextTypes.DEFAULT_TYPE, category: str):
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    selected = json.loads(user.get('selected_assets', '[]'))
    assets = get_assets_by_category(category)
    if not assets:
        await update.callback_query.answer("No assets in this category")
        return
    keyboard = []
    row = []
    for a in assets[:30]:
        text = f"{'✅ ' if a in selected else ''}{a[:20]}"
        row.append(InlineKeyboardButton(text, callback_data=f"toggle_{a}"))
        if len(row) == 2:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="set_assets")])
    await update.callback_query.edit_message_text(f"Select from {category}:", reply_markup=InlineKeyboardMarkup(keyboard))

async def show_last_analysis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    executor = active_executors.get(user_id)
    if not executor:
        await update.callback_query.answer("Bot not running")
        return
    selected = db.get_user_selected_assets(user_id)
    if not selected:
        await update.callback_query.answer("No assets selected")
        return
    analysis = executor.get_last_analysis(selected[0])
    if not analysis:
        await update.callback_query.answer("No analysis available yet")
        return
    text = (f"📊 *Last Analysis for {selected[0]}*\n"
            f"Signal: {analysis.get('signal', 'wait')}\n"
            f"Confidence: {analysis.get('confidence', 0)*100:.1f}%\n"
            f"Market Regime: {analysis.get('market_regime', 'unknown')}\n"
            f"Call Conditions: {analysis.get('call_conditions', 0)}/12\n"
            f"Put Conditions: {analysis.get('put_conditions', 0)}/12\n"
            f"RSI: {analysis.get('rsi', 0):.1f}\n"
            f"ADX: {analysis.get('adx', 0):.1f}\n"
            f"ATR%: {analysis.get('atr_pct', 0):.2f}%\n"
            f"MFI: {analysis.get('mfi', 0):.1f}\n"
            f"OBV Trend: {analysis.get('obv_trend', 'unknown')}\n"
            f"AR Forecast Δ: {analysis.get('forecast_diff', 0):.2f}%\n"
            f"Aroon: {analysis.get('aroon',{}).get('signal','neutral')}\n"
            f"Elder Bull: {analysis.get('elder_ray',{}).get('bull_power',0):.2f}\n"
            f"Reason: {analysis.get('reason', '')[:100]}")
    await update.callback_query.edit_message_text(text, parse_mode="Markdown")

async def generate_report(user_id, period):
    if period == 'day':
        rows = db.get_daily_stats(user_id, 'day')
        period_name = "Today"
    elif period == 'week':
        rows = db.get_daily_stats(user_id, 'week')
        period_name = "Last 7 days"
    else:
        rows = db.get_daily_stats(user_id, 'month')
        period_name = "Last 30 days"
    if not rows:
        return f"No data for {period_name}."
    total_trades = 0
    winning = 0
    losing = 0
    total_profit = 0.0
    for row in rows:
        total_trades += row[3]
        winning += row[4]
        losing += row[5]
        total_profit += row[6]
    win_rate = (winning / total_trades * 100) if total_trades > 0 else 0
    report = (f"📊 *Report ({period_name})*\n"
              f"Total Trades: {total_trades}\n"
              f"Winning: {winning}\n"
              f"Losing: {losing}\n"
              f"Win Rate: {win_rate:.1f}%\n"
              f"Net Profit: ${total_profit:.2f}\n")
    return report

# ------------------- Command Handlers -------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    if not user:
        user = db.create_user(user_id)
    if not user.get('ssid'):
        await update.message.reply_text("🔑 *Send your SSID* to connect to Pocket Option.\n\nHow to get SSID:\n1. Login to Pocket Option Web\n2. F12 → Application → Cookies\n3. Copy `ssid` value\n\nSend it here:", parse_mode="Markdown")
        context.user_data['awaiting_ssid'] = True
    else:
        await update.message.reply_text(f"Welcome back {update.effective_user.first_name}!", reply_markup=main_keyboard())

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if context.user_data.get('awaiting_ssid'):
        ssid = update.message.text.strip()
        db.update_user(user_id, ssid=ssid)
        context.user_data['awaiting_ssid'] = False
        await update.message.reply_text("✅ SSID saved! Use /start to see menu.")
        await start_bot(update, context)
    else:
        await update.message.reply_text("Use buttons or /help", reply_markup=main_keyboard())

async def start_bot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = db.get_user(user_id)
    if not user or not user.get('ssid'):
        await update.message.reply_text("❌ Please provide SSID first via /start")
        return
    if user_id in active_executors:
        await update.message.reply_text("Bot already running")
        return
    executor = TradingExecutor(user_id, user['ssid'], db)
    executor.set_status_callback(lambda text: update.message.reply_text(text, parse_mode="Markdown"))
    if executor.start():
        active_executors[user_id] = executor
        db.update_user(user_id, auto_trade=1)
        await update.message.reply_text("✅ Bot started. Trading active on selected assets.")
    else:
        await update.message.reply_text("❌ Failed to connect. Check SSID or network.")

async def stop_bot_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in active_executors:
        active_executors[user_id].stop()
        del active_executors[user_id]
    db.update_user(user_id, auto_trade=0)
    await update.message.reply_text("🛑 Bot stopped.")

async def balance(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = db.get_user(update.effective_user.id)
    bal = user['balance'] if user else 0
    await update.message.reply_text(f"💰 Balance: ${bal:.2f}")

async def deposit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("💳 Deposit via Pocket Option website:\nhttps://pocketoption.com")

async def my_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = db.get_user(update.effective_user.id)
    if not user:
        user = db.create_user(update.effective_user.id)
    selected = json.loads(user.get('selected_assets', '[]'))
    timeframe_min = user.get('timeframe', 60) // 60
    text = (f"📋 *Your Settings*\n"
            f"💰 Amount: ${user['amount']}\n"
            f"🎯 Auto Trade: {'ON' if user['auto_trade'] else 'OFF'}\n"
            f"📊 Trade Type: {user['trade_type']}\n"
            f"📈 Min Accuracy: {user['accuracy']}%\n"
            f"💸 Min Payout: {user['payout']}%\n"
            f"⏱️ Expiration: {user['expiration']} sec\n"
            f"⏱️ Timeframe: {timeframe_min} min\n"
            f"⏰ Entry Logic: {user.get('entry_logic', 'smart')}\n"
            f"🛑 Stop Limit: ${user['limit_balance']}\n"
            f"📉 Daily Loss Limit: {user.get('daily_loss_limit',5)}%\n"
            f"📈 Daily Profit Limit: {user.get('daily_profit_limit',10)}%\n"
            f"⚠️ Max Consecutive Losses: {user.get('max_consecutive_losses',3)}\n"
            f"📊 Assets: {', '.join(selected[:5])}{'...' if len(selected)>5 else ''}")
    await update.message.reply_text(text, parse_mode="Markdown")

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    executor = active_executors.get(user_id)
    if not executor:
        await update.message.reply_text("Bot is not running.")
        return
    status_text = await executor.get_detailed_status()
    await update.message.reply_text(status_text, parse_mode="Markdown")

# ------------------- Callback Handlers -------------------
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    user_id = query.from_user.id

    if data == "main_menu":
        await query.edit_message_text("Main Menu:", reply_markup=main_keyboard())
    elif data == "start_bot":
        await start_bot(update, context)
    elif data == "stop_bot":
        await stop_bot_command(update, context)
    elif data == "balance":
        user = db.get_user(user_id)
        bal = user['balance'] if user else 0
        await query.answer(f"Balance: ${bal:.2f}", show_alert=True)
    elif data == "deposit":
        await query.answer("Deposit via website", show_alert=True)
    elif data == "settings":
        await show_settings(update, context)
    elif data == "last_analysis":
        await show_last_analysis(update, context)
    elif data == "my_settings":
        await my_settings(update, context)
    elif data == "status":
        await status_command(update, context)
    elif data == "report":
        await query.edit_message_text("Select report period:", reply_markup=report_period_keyboard())
    elif data == "report_day":
        report = await generate_report(user_id, 'day')
        await query.edit_message_text(report, parse_mode="Markdown")
    elif data == "report_week":
        report = await generate_report(user_id, 'week')
        await query.edit_message_text(report, parse_mode="Markdown")
    elif data == "report_month":
        report = await generate_report(user_id, 'month')
        await query.edit_message_text(report, parse_mode="Markdown")
    elif data == "disconnect":
        db.update_user(user_id, ssid="", auto_trade=0)
        if user_id in active_executors:
            active_executors[user_id].stop()
            del active_executors[user_id]
        await query.edit_message_text("🔌 Disconnected. SSID removed.")
    elif data == "close":
        await query.edit_message_text("👋 Goodbye! Use /start to reopen.")
    elif data == "set_auto_trade":
        user = db.get_user(user_id)
        new_val = 0 if user['auto_trade'] else 1
        db.update_user(user_id, auto_trade=new_val)
        await query.answer(f"Auto Trade {'ON' if new_val else 'OFF'}")
        await show_settings(update, context)
    elif data == "risk_limits":
        await query.edit_message_text("Risk Limits Settings:", reply_markup=risk_limits_keyboard())
    elif data == "set_daily_loss":
        context.user_data['awaiting_setting'] = 'daily_loss_limit'
        await query.edit_message_text("Enter daily loss limit (e.g., 5 for 5% of balance):")
    elif data == "set_daily_profit":
        context.user_data['awaiting_setting'] = 'daily_profit_limit'
        await query.edit_message_text("Enter daily profit target (e.g., 10 for 10%):")
    elif data == "set_max_losses":
        context.user_data['awaiting_setting'] = 'max_consecutive_losses'
        await query.edit_message_text("Enter max consecutive losses (e.g., 3):")
    elif data == "set_amount":
        context.user_data['awaiting_setting'] = 'amount'
        await query.edit_message_text("💰 Enter the amount per trade (e.g., 10):")
    elif data == "set_accuracy":
        context.user_data['awaiting_setting'] = 'accuracy'
        await query.edit_message_text("📈 Enter minimum accuracy % (e.g., 90):")
    elif data == "set_payout":
        context.user_data['awaiting_setting'] = 'payout'
        await query.edit_message_text("💸 Enter minimum payout % (e.g., 80):")
    elif data == "set_expiration":
        context.user_data['awaiting_setting'] = 'expiration'
        await query.edit_message_text("⏱️ Enter expiration in seconds (e.g., 60):")
    elif data == "set_limit":
        context.user_data['awaiting_setting'] = 'limit'
        await query.edit_message_text("🛑 Enter stop limit balance (e.g., 5):")
    elif data == "set_lang":
        context.user_data['awaiting_setting'] = 'lang'
        await query.edit_message_text("🌐 Enter language (ar/en):")
    elif data == "set_timeframe":
        await query.edit_message_text("Select timeframe:", reply_markup=timeframe_keyboard())
    elif data == "set_entry_logic":
        await query.edit_message_text("Select entry timing logic:", reply_markup=entry_logic_keyboard())
    elif data == "set_trade_type":
        context.user_data['awaiting_setting'] = 'trade_type'
        await query.edit_message_text("📊 Enter trade type (real/demo):")
    elif data.startswith("tf_"):
        tf = int(data[3:])
        db.update_user(user_id, timeframe=tf)
        await query.answer(f"Timeframe set to {tf//60} minutes")
        await show_settings(update, context)
    elif data.startswith("entry_"):
        logic = data[6:]
        db.update_user(user_id, entry_logic=logic)
        await query.answer(f"Entry logic set to {logic}")
        await show_settings(update, context)
    elif data == "set_assets":
        await query.edit_message_text("Select asset category:", reply_markup=assets_category_keyboard())
    elif data.startswith("cat_"):
        category = data[4:]
        mapping = {"forex": "forex", "crypto": "crypto", "commodities": "commodities",
                   "stocks": "stocks", "indices": "indices_otc"}
        cat_key = mapping.get(category, category)
        await show_assets_category(update, context, cat_key)
    elif data.startswith("toggle_"):
        asset = data[7:]
        user = db.get_user(user_id)
        selected = json.loads(user.get('selected_assets', '[]'))
        if asset in selected:
            selected.remove(asset)
            msg = f"Removed {asset}"
        else:
            selected.append(asset)
            msg = f"Added {asset}"
        db.update_user(user_id, selected_assets=json.dumps(selected))
        await query.answer(msg)
        await query.edit_message_text(f"Updated. Total assets: {len(selected)}. Use /my_settings to see list.")
    else:
        await query.answer("Coming soon")

async def setting_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    setting = context.user_data.get('awaiting_setting')
    if not setting:
        return
    value = update.message.text.strip()
    try:
        if setting == 'amount':
            val = float(value)
            db.update_user(user_id, amount=val)
            await update.message.reply_text(f"Amount set to ${val}")
        elif setting == 'accuracy':
            val = float(value)
            db.update_user(user_id, accuracy=val)
            await update.message.reply_text(f"Accuracy set to {val}%")
        elif setting == 'payout':
            val = float(value)
            db.update_user(user_id, payout=val)
            await update.message.reply_text(f"Payout set to {val}%")
        elif setting == 'expiration':
            val = int(value)
            db.update_user(user_id, expiration=val)
            await update.message.reply_text(f"Expiration set to {val} seconds")
        elif setting == 'limit':
            val = float(value)
            db.update_user(user_id, limit_balance=val)
            await update.message.reply_text(f"Stop limit set to ${val}")
        elif setting == 'lang':
            if value in ['ar', 'en']:
                db.update_user(user_id, lang=value)
                await update.message.reply_text(f"Language set to {value}")
            else:
                await update.message.reply_text("Please enter 'ar' or 'en'")
        elif setting == 'trade_type':
            if value in ['real', 'demo']:
                db.update_user(user_id, trade_type=value)
                await update.message.reply_text(f"Trade type set to {value}")
            else:
                await update.message.reply_text("Enter 'real' or 'demo'")
        elif setting == 'daily_loss_limit':
            val = float(value)
            db.update_user(user_id, daily_loss_limit=val)
            await update.message.reply_text(f"Daily loss limit set to {val}%")
        elif setting == 'daily_profit_limit':
            val = float(value)
            db.update_user(user_id, daily_profit_limit=val)
            await update.message.reply_text(f"Daily profit target set to {val}%")
        elif setting == 'max_consecutive_losses':
            val = int(value)
            db.update_user(user_id, max_consecutive_losses=val)
            await update.message.reply_text(f"Max consecutive losses set to {val}")
    except Exception as e:
        await update.message.reply_text(f"Invalid input: {e}")
    context.user_data['awaiting_setting'] = None
    await my_settings(update, context)

# ------------------- Main -------------------
def main():
    app = Application.builder().token(Config.TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("stop", stop_bot_command))
    app.add_handler(CommandHandler("balance", balance))
    app.add_handler(CommandHandler("deposit", deposit))
    app.add_handler(CommandHandler("my_settings", my_settings))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, setting_input))
    logger.info("Telegram bot started")
    app.run_polling()

if __name__ == "__main__":
    main()