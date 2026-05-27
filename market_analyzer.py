# market_analyzer.py
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from scipy.signal import argrelextrema

# ---------- Basic indicators ----------
def calculate_rsi(close_prices, period=14):
    delta = close_prices.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.rolling(window=period).mean()
    avg_loss = loss.rolling(window=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)

def calculate_atr(df, period=14):
    high_low = df['high'] - df['low']
    high_close = (df['high'] - df['close'].shift()).abs()
    low_close = (df['low'] - df['close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    return atr.fillna(tr.mean())

def calculate_adx(df, period=14):
    high = df['high']
    low = df['low']
    plus_dm = high.diff()
    minus_dm = low.diff()
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm > 0] = 0
    tr = calculate_atr(df, period)
    plus_di = 100 * (plus_dm.rolling(window=period).mean() / tr)
    minus_di = 100 * (minus_dm.abs().rolling(window=period).mean() / tr)
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di)) * 100
    adx = dx.rolling(window=period).mean()
    return adx.fillna(20)

def calculate_macd(close_prices, fast=12, slow=26, signal=9):
    ema_fast = close_prices.ewm(span=fast, adjust=False).mean()
    ema_slow = close_prices.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    histogram = macd_line - signal_line
    return {'macd': macd_line, 'signal': signal_line, 'histogram': histogram}

def calculate_bollinger_bands(close_prices, period=20, std_dev=2):
    sma = close_prices.rolling(window=period).mean()
    std = close_prices.rolling(window=period).std()
    upper = sma + (std * std_dev)
    lower = sma - (std * std_dev)
    return {'upper': upper, 'middle': sma, 'lower': lower}

def detect_candle_patterns(df):
    patterns = []
    last = df.iloc[-1]
    prev = df.iloc[-2]
    body = abs(last['close'] - last['open'])
    upper_wick = last['high'] - max(last['close'], last['open'])
    lower_wick = min(last['close'], last['open']) - last['low']
    
    if body <= (last['high'] - last['low']) * 0.1:
        patterns.append("doji")
    if body < (last['high'] - last['low']) * 0.3 and lower_wick > body * 2:
        patterns.append("hammer")
    if (prev['close'] < prev['open'] and last['close'] > last['open'] and 
        last['open'] < prev['close'] and last['close'] > prev['open']):
        patterns.append("bullish_engulfing")
    if (prev['close'] > prev['open'] and last['close'] < last['open'] and 
        last['open'] > prev['close'] and last['close'] < prev['open']):
        patterns.append("bearish_engulfing")
    return patterns

def stability_score(df):
    atr = calculate_atr(df).iloc[-1]
    avg_price = df['close'].mean()
    volatility = atr / avg_price if avg_price != 0 else 0.1
    price_range = (df['high'].max() - df['low'].min()) / avg_price if avg_price != 0 else 0.1
    returns = df['close'].pct_change().dropna()
    returns_vol = returns.std()
    stability = (1 - min(volatility, 0.1)/0.1) * 0.4 + \
                (1 - min(price_range, 0.1)/0.1) * 0.3 + \
                (1 - min(returns_vol*100, 10)/10) * 0.3
    return max(0, min(1, stability))

def find_support_resistance(df, window=10, order=5):
    highs = df['high'].values
    lows = df['low'].values
    peaks_idx = argrelextrema(highs, np.greater, order=order)[0]
    troughs_idx = argrelextrema(lows, np.less, order=order)[0]
    peaks = highs[peaks_idx]
    troughs = lows[troughs_idx]
    
    def cluster_levels(levels, pct=0.001):
        if len(levels) == 0:
            return []
        levels = np.sort(levels)
        clusters = []
        current_cluster = [levels[0]]
        for l in levels[1:]:
            if (l - current_cluster[-1]) / current_cluster[-1] < pct:
                current_cluster.append(l)
            else:
                clusters.append(np.mean(current_cluster))
                current_cluster = [l]
        clusters.append(np.mean(current_cluster))
        return clusters
    
    resistance = cluster_levels(peaks)
    support = cluster_levels(troughs)
    return support, resistance

# ---------- Advanced indicators ----------
def ichimoku(df, tenkan_period=9, kijun_period=26, senkou_b=52):
    tenkan = (df['high'].rolling(tenkan_period).max() + df['low'].rolling(tenkan_period).min()) / 2
    kijun = (df['high'].rolling(kijun_period).max() + df['low'].rolling(kijun_period).min()) / 2
    senkou_a = ((tenkan + kijun) / 2).shift(kijun_period)
    senkou_b = ((df['high'].rolling(senkou_b).max() + df['low'].rolling(senkou_b).min()) / 2).shift(kijun_period)
    return {'tenkan': tenkan, 'kijun': kijun, 'senkou_a': senkou_a, 'senkou_b': senkou_b}

def stochastic_rsi(df, period=14, stoch_k=3, stoch_d=3):
    rsi = calculate_rsi(df['close'], period)
    min_rsi = rsi.rolling(stoch_k).min()
    max_rsi = rsi.rolling(stoch_k).max()
    stoch = (rsi - min_rsi) / (max_rsi - min_rsi + 1e-8) * 100
    k = stoch.rolling(stoch_k).mean()
    d = k.rolling(stoch_d).mean()
    return {'k': k, 'd': d}

def calculate_vwap(df):
    typical_price = (df['high'] + df['low'] + df['close']) / 3
    cumulative_tp_vol = (typical_price * df['volume']).cumsum()
    cumulative_vol = df['volume'].cumsum()
    vwap = cumulative_tp_vol / cumulative_vol
    return vwap.iloc[-1]

def fibonacci_auto_levels(df):
    high_max = df['high'].max()
    low_min = df['low'].min()
    diff = high_max - low_min
    if diff == 0:
        return {}
    return {
        '0.236': low_min + 0.236 * diff,
        '0.382': low_min + 0.382 * diff,
        '0.5': low_min + 0.5 * diff,
        '0.618': low_min + 0.618 * diff,
        '0.786': low_min + 0.786 * diff,
        'high': high_max,
        'low': low_min
    }

def money_flow_index(df, period=14):
    typical_price = (df['high'] + df['low'] + df['close']) / 3
    raw_money_flow = typical_price * df['volume']
    positive_flow = []
    negative_flow = []
    for i in range(1, len(typical_price)):
        if typical_price.iloc[i] > typical_price.iloc[i-1]:
            positive_flow.append(raw_money_flow.iloc[i])
            negative_flow.append(0)
        elif typical_price.iloc[i] < typical_price.iloc[i-1]:
            positive_flow.append(0)
            negative_flow.append(raw_money_flow.iloc[i])
        else:
            positive_flow.append(0)
            negative_flow.append(0)
    pos_sum = pd.Series(positive_flow).rolling(period).sum().iloc[-1]
    neg_sum = pd.Series(negative_flow).rolling(period).sum().iloc[-1]
    if neg_sum == 0:
        return 100
    mfr = pos_sum / neg_sum
    mfi = 100 - (100 / (1 + mfr))
    return mfi

def on_balance_volume(df):
    obv = 0
    obv_values = []
    for i in range(1, len(df)):
        if df['close'].iloc[i] > df['close'].iloc[i-1]:
            obv += df['volume'].iloc[i]
        elif df['close'].iloc[i] < df['close'].iloc[i-1]:
            obv -= df['volume'].iloc[i]
        obv_values.append(obv)
    if len(obv_values) == 0:
        return {'value': 0, 'trend': 'sideways'}
    current_obv = obv_values[-1]
    trend = "up" if obv_values[-1] > obv_values[-5] if len(obv_values)>=5 else "sideways"
    return {'value': current_obv, 'trend': trend}

def ar_forecast(df, lags=5):
    try:
        from statsmodels.tsa.ar_model import AutoReg
        close_series = df['close'].values
        if len(close_series) < lags + 2:
            return df['close'].iloc[-1]
        model = AutoReg(close_series, lags=lags)
        model_fit = model.fit()
        forecast = model_fit.forecast(steps=1)
        return forecast[0]
    except:
        return df['close'].iloc[-1]

def detect_market_regime(df):
    adx = calculate_adx(df).iloc[-1]
    atr_pct = (calculate_atr(df).iloc[-1] / df['close'].iloc[-1]) * 100
    if adx > 35 and atr_pct > 2:
        regime = "strong_trend"
    elif adx > 25 and atr_pct > 1.5:
        regime = "weak_trend"
    elif adx < 20 and atr_pct < 1.5:
        regime = "ranging"
    elif atr_pct > 4:
        regime = "volatile"
    else:
        regime = "calm"
    return {'regime': regime, 'adx': adx, 'atr_pct': atr_pct}

def aroon(df, period=25):
    high = df['high']
    low = df['low']
    aroon_up = []
    aroon_down = []
    for i in range(period, len(high)):
        days_since_high = period - (high.iloc[i-period:i+1].argmax())
        days_since_low = period - (low.iloc[i-period:i+1].argmin())
        aroon_up.append((period - days_since_high) / period * 100)
        aroon_down.append((period - days_since_low) / period * 100)
    if not aroon_up:
        return {'up': 50, 'down': 50, 'signal': 'neutral'}
    up = aroon_up[-1]
    down = aroon_down[-1]
    if up > 70 and down < 30:
        signal = 'uptrend'
    elif down > 70 and up < 30:
        signal = 'downtrend'
    else:
        signal = 'neutral'
    return {'up': up, 'down': down, 'signal': signal}

def elder_ray_index(df, period=13):
    ema = df['close'].ewm(span=period, adjust=False).mean()
    bull_power = df['high'] - ema
    bear_power = df['low'] - ema
    return {
        'bull_power': bull_power.iloc[-1],
        'bear_power': bear_power.iloc[-1],
        'bull_power_trend': 'positive' if bull_power.iloc[-1] > bull_power.iloc[-2] else 'negative',
        'bear_power_trend': 'positive' if bear_power.iloc[-1] > bear_power.iloc[-2] else 'negative'
    }

def multi_timeframe_analysis(all_dataframes: Dict[str, pd.DataFrame]) -> Dict:
    signals = []
    for tf, df in all_dataframes.items():
        if df is not None and len(df) >= 50:
            analysis = advanced_candle_analysis(df)
            signals.append({
                'timeframe': tf,
                'signal': analysis['signal'],
                'confidence': analysis['confidence'],
                'conditions': analysis['call_conditions'] if analysis['signal'] == 'call' else analysis['put_conditions']
            })
    if not signals:
        return {'consensus': 'neutral', 'strength': 0, 'details': []}
    call_count = sum(1 for s in signals if s['signal'] == 'call')
    put_count = sum(1 for s in signals if s['signal'] == 'put')
    total = len(signals)
    if call_count > total/2:
        consensus = 'call'
        strength = call_count / total
    elif put_count > total/2:
        consensus = 'put'
        strength = put_count / total
    else:
        consensus = 'neutral'
        strength = 0
    return {'consensus': consensus, 'strength': strength, 'details': signals}

# ---------- Combined advanced analysis ----------
def advanced_candle_analysis(df: pd.DataFrame) -> Dict:
    if len(df) < 50:
        return {'signal': 'wait', 'confidence': 0.0, 'reason': 'Insufficient data'}
    
    close = df['close']
    
    # Basic
    rsi = calculate_rsi(close).iloc[-1]
    macd = calculate_macd(close)
    macd_hist = macd['histogram'].iloc[-1]
    bb = calculate_bollinger_bands(close)
    bb_position = (close.iloc[-1] - bb['lower'].iloc[-1]) / (bb['upper'].iloc[-1] - bb['lower'].iloc[-1] + 1e-8)
    adx = calculate_adx(df).iloc[-1]
    atr_pct = (calculate_atr(df).iloc[-1] / close.iloc[-1]) * 100
    stability = stability_score(df)
    patterns = detect_candle_patterns(df)
    avg_volume = df['volume'].tail(20).mean()
    volume_surge = df['volume'].iloc[-1] / avg_volume if avg_volume > 0 else 1.0
    momentum_3 = (close.iloc[-1] - close.iloc[-4]) / close.iloc[-4] * 100 if len(close) >=4 else 0
    momentum_5 = (close.iloc[-1] - close.iloc[-6]) / close.iloc[-6] * 100 if len(close) >=6 else 0
    support, resistance = find_support_resistance(df, window=10, order=3)
    near_support = any(abs(close.iloc[-1] - s) / close.iloc[-1] < 0.001 for s in support)
    near_resistance = any(abs(close.iloc[-1] - r) / close.iloc[-1] < 0.001 for r in resistance)
    
    # Advanced
    ichi = ichimoku(df)
    stoch = stochastic_rsi(df)
    above_cloud = close.iloc[-1] > ichi['senkou_a'].iloc[-1] and close.iloc[-1] > ichi['senkou_b'].iloc[-1]
    below_cloud = close.iloc[-1] < ichi['senkou_a'].iloc[-1] and close.iloc[-1] < ichi['senkou_b'].iloc[-1]
    stoch_k = stoch['k'].iloc[-1]
    stoch_d = stoch['d'].iloc[-1]
    fib = fibonacci_auto_levels(df)
    mfi = money_flow_index(df)
    obv = on_balance_volume(df)
    forecast_price = ar_forecast(df)
    regime = detect_market_regime(df)
    aroon_data = aroon(df)
    elder = elder_ray_index(df)
    
    near_fib_support = any(abs(close.iloc[-1] - fib.get(level, 0)) / close.iloc[-1] < 0.002 for level in ['0.236','0.382','0.5','0.618','0.786'])
    near_fib_resistance = near_fib_support  # نفس المنطق ولكن يمكن استخدام المقاومة
    mfi_oversold = mfi < 30
    mfi_overbought = mfi > 70
    obv_bullish = obv['trend'] == 'up' and volume_surge > 1.2
    obv_bearish = obv['trend'] == 'down' and volume_surge > 1.2
    forecast_bullish = forecast_price > close.iloc[-1] * 1.001
    forecast_bearish = forecast_price < close.iloc[-1] * 0.999
    
    call_conditions = 0
    call_reasons = []
    if rsi < 35:
        call_conditions += 1; call_reasons.append(f"RSI({rsi:.1f})")
    if bb_position < 0.2:
        call_conditions += 1; call_reasons.append("BB lower")
    if macd_hist > 0 and macd_hist > macd['histogram'].iloc[-2]:
        call_conditions += 1; call_reasons.append("MACD up")
    if momentum_3 > 0 and momentum_5 > 0:
        call_conditions += 1; call_reasons.append("mom pos")
    if 'hammer' in patterns or 'bullish_engulfing' in patterns:
        call_conditions += 1; call_reasons.append("bull pattern")
    if volume_surge > 1.5 and close.iloc[-1] > df['open'].iloc[-1]:
        call_conditions += 1; call_reasons.append("vol up")
    if near_support and not near_resistance:
        call_conditions += 1; call_reasons.append("near support")
    if above_cloud and stoch_k < 30 and stoch_k > stoch_d:
        call_conditions += 1; call_reasons.append("Ichi+Stoch")
    if near_fib_support:
        call_conditions += 1; call_reasons.append("Fib sup")
    if mfi_oversold:
        call_conditions += 1; call_reasons.append("MFI os")
    if obv_bullish:
        call_conditions += 1; call_reasons.append("OBV up")
    if forecast_bullish:
        call_conditions += 1; call_reasons.append("AR up")
    if aroon_data['signal'] == 'uptrend':
        call_conditions += 1; call_reasons.append("Aroon up")
    if elder['bull_power'] > 0 and elder['bull_power_trend'] == 'positive':
        call_conditions += 1; call_reasons.append("Bull power")
    
    put_conditions = 0
    put_reasons = []
    if rsi > 65:
        put_conditions += 1; put_reasons.append(f"RSI({rsi:.1f})")
    if bb_position > 0.8:
        put_conditions += 1; put_reasons.append("BB upper")
    if macd_hist < 0 and macd_hist < macd['histogram'].iloc[-2]:
        put_conditions += 1; put_reasons.append("MACD down")
    if momentum_3 < 0 and momentum_5 < 0:
        put_conditions += 1; put_reasons.append("mom neg")
    if 'bearish_engulfing' in patterns:
        put_conditions += 1; put_reasons.append("bear pattern")
    if volume_surge > 1.5 and close.iloc[-1] < df['open'].iloc[-1]:
        put_conditions += 1; put_reasons.append("vol down")
    if near_resistance and not near_support:
        put_conditions += 1; put_reasons.append("near res")
    if below_cloud and stoch_k > 70 and stoch_k < stoch_d:
        put_conditions += 1; put_reasons.append("Ichi+Stoch bear")
    if near_fib_resistance:
        put_conditions += 1; put_reasons.append("Fib res")
    if mfi_overbought:
        put_conditions += 1; put_reasons.append("MFI ob")
    if obv_bearish:
        put_conditions += 1; put_reasons.append("OBV down")
    if forecast_bearish:
        put_conditions += 1; put_reasons.append("AR down")
    if aroon_data['signal'] == 'downtrend':
        put_conditions += 1; put_reasons.append("Aroon down")
    if elder['bear_power'] < 0 and elder['bear_power_trend'] == 'negative':
        put_conditions += 1; put_reasons.append("Bear power")
    
    if regime['regime'] == 'volatile' and atr_pct > 5:
        return {'signal': 'wait', 'confidence': 0.0, 'reason': f'Too volatile ATR%={atr_pct:.1f}'}
    
    if call_conditions >= 6:
        confidence = min(0.96, 0.6 + (call_conditions - 5) * 0.08)
        signal = 'call'
        reason = f"Call ({call_conditions}): {', '.join(call_reasons[:4])}"
    elif put_conditions >= 6:
        confidence = min(0.96, 0.6 + (put_conditions - 5) * 0.08)
        signal = 'put'
        reason = f"Put ({put_conditions}): {', '.join(put_reasons[:4])}"
    else:
        confidence = 0.0
        signal = 'wait'
        reason = f"Only {call_conditions}C/{put_conditions}P"
    
    vwap = calculate_vwap(df)
    last_close = close.iloc[-1]
    if signal == 'call' and last_close < vwap:
        confidence *= 1.02
    elif signal == 'put' and last_close > vwap:
        confidence *= 1.02
    confidence = min(0.96, confidence)
    
    return {
        'signal': signal,
        'confidence': confidence,
        'reason': reason,
        'rsi': rsi,
        'adx': adx,
        'stability': stability,
        'atr_pct': atr_pct,
        'market_regime': regime['regime'],
        'mfi': mfi,
        'obv_trend': obv['trend'],
        'forecast_diff': ((forecast_price - last_close) / last_close) * 100,
        'call_conditions': call_conditions,
        'put_conditions': put_conditions,
        'aroon': aroon_data,
        'elder_ray': elder
    }

def smart_entry_logic(df: pd.DataFrame, analysis: Dict, entry_logic: str) -> Dict:
    timeframe_sec = 60
    remaining_sec = timeframe_sec / 2
    if entry_logic == "immediate":
        return {'action': analysis['signal'], 'delay_seconds': 0, 'reason': 'Immediate'}
    elif entry_logic == "candle_open":
        wait = remaining_sec + 1
        return {'action': analysis['signal'], 'delay_seconds': wait, 'reason': f'Wait for new candle ({wait:.0f}s)'}
    elif entry_logic == "candle_close":
        wait = max(0, remaining_sec - 2)
        return {'action': analysis['signal'], 'delay_seconds': wait, 'reason': f'Wait for close ({wait:.0f}s)'}
    elif entry_logic == "smart":
        atr_pct = analysis.get('atr_pct', 0)
        momentum = abs(analysis.get('forecast_diff', 0))
        if atr_pct > 3 or momentum > 0.5:
            return {'action': analysis['signal'], 'delay_seconds': 0, 'reason': 'Smart: immediate'}
        elif analysis.get('stability', 0.5) > 0.7:
            wait = remaining_sec + 1
            return {'action': analysis['signal'], 'delay_seconds': wait, 'reason': f'Smart: wait new candle'}
        else:
            wait = max(0, remaining_sec / 2)
            return {'action': analysis['signal'], 'delay_seconds': wait, 'reason': f'Smart: normal wait'}
    return {'action': 'wait', 'delay_seconds': 0, 'reason': 'Invalid'}