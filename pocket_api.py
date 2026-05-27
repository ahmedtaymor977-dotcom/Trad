# pocket_api.py
import asyncio
import json
import logging
import websockets
import uuid
import random
from pathlib import Path
from typing import Dict, List, Optional, Callable, Awaitable

logger = logging.getLogger(__name__)

class PocketOptionAPI:
    def __init__(self, ssid: str = None, session_file: str = "sessions/session.json"):
        self.ssid = ssid or self._load_ssid(session_file)
        self.session_file = Path(session_file)
        self.websocket = None
        self.connected = False
        self.balance = 0.0
        self.assets_map: Dict[str, int] = {}
        self.candles: Dict[str, List[dict]] = {}
        self.pending_trades: Dict[str, Callable] = {}
        self.listen_task = None
        self.keepalive_task = None
        self.subscribed_assets = set()
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 20
        self.base_delay = 2
        self.ws_uri = "wss://ws.pocketoption.com/ws"

    def _load_ssid(self, session_file):
        if Path(session_file).exists():
            try:
                with open(session_file, 'r') as f:
                    data = json.load(f)
                    return data.get('ssid')
            except:
                pass
        return None

    def _save_ssid(self):
        self.session_file.parent.mkdir(exist_ok=True)
        with open(self.session_file, 'w') as f:
            json.dump({'ssid': self.ssid}, f)

    async def connect(self, uri: str = None):
        if uri:
            self.ws_uri = uri
        if not self.ssid:
            logger.error("No SSID provided and no saved session")
            return False

        delay = self.base_delay ** min(self.reconnect_attempts, 6)
        jitter = random.uniform(0, delay * 0.3)
        wait_time = delay + jitter
        if self.reconnect_attempts > 0:
            logger.info(f"Reconnecting in {wait_time:.2f}s (attempt {self.reconnect_attempts})")
            await asyncio.sleep(wait_time)

        try:
            self.websocket = await websockets.connect(
                self.ws_uri,
                extra_headers={'Cookie': f'ssid={self.ssid}'},
                ping_interval=20,
                ping_timeout=10,
                close_timeout=5
            )
            self.connected = True
            self.reconnect_attempts = 0
            logger.info("WebSocket connected successfully")
            
            self.listen_task = asyncio.create_task(self._listen())
            self.keepalive_task = asyncio.create_task(self._send_keepalive())
            await self._send({"name": "ssid", "msg": {"ssid": self.ssid, "type": "auth"}})
            return True
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            self.connected = False
            return False

    async def _listen(self):
        while self.connected:
            try:
                message = await self.websocket.recv()
                data = json.loads(message)
                await self._handle_message(data)
            except websockets.exceptions.ConnectionClosed:
                logger.warning("Connection closed unexpectedly")
                self.connected = False
                asyncio.create_task(self._reconnect_loop())
                break
            except Exception as e:
                logger.error(f"Listen error: {e}")
                self.connected = False
                asyncio.create_task(self._reconnect_loop())
                break

    async def _reconnect_loop(self):
        while not self.connected and self.reconnect_attempts < self.max_reconnect_attempts:
            self.reconnect_attempts += 1
            if await self.connect():
                for asset in self.subscribed_assets:
                    await self.subscribe_candles(asset, 60)
                return
        if self.reconnect_attempts >= self.max_reconnect_attempts:
            logger.critical("Max reconnection attempts reached. Manual intervention needed.")

    async def _send_keepalive(self):
        while self.connected:
            await asyncio.sleep(25)
            if self.connected:
                await self._send({"name": "ping"})

    async def _send(self, msg: dict):
        if self.connected and self.websocket:
            try:
                await self.websocket.send(json.dumps(msg))
            except:
                pass

    async def _handle_message(self, msg: dict):
        name = msg.get("name")
        if name == "auth_reply":
            if msg.get("msg", {}).get("status") == "success":
                logger.info("Authentication successful")
                self._save_ssid()
                await self._send({"name": "get-balances"})
                await self._send({"name": "get-assets"})
            else:
                logger.error("Authentication failed")
                self.connected = False
        elif name == "assets":
            for asset in msg.get("msg", []):
                self.assets_map[asset["name"]] = asset["id"]
            logger.info(f"Assets loaded: {len(self.assets_map)}")
        elif name == "get-balances":
            for bal in msg.get("msg", []):
                if bal["type"] in ("real", "demo"):
                    self.balance = bal["amount"]
                    logger.info(f"Balance ({bal['type']}): {self.balance}")
        elif name == "candle":
            asset = msg["msg"]["asset"]
            if asset not in self.candles:
                self.candles[asset] = []
            self.candles[asset].append(msg["msg"])
            if len(self.candles[asset]) > 200:
                self.candles[asset] = self.candles[asset][-200:]
        elif name == "trade":
            trade_id = msg["msg"]["id"]
            logger.info(f"Trade sent: id={trade_id}")
        elif name == "trade_result":
            trade_id = msg["msg"]["id"]
            win = msg["msg"].get("win", False)
            if trade_id in self.pending_trades:
                callback = self.pending_trades.pop(trade_id)
                if callback:
                    await callback(win)
            logger.info(f"Trade result: id={trade_id}, win={win}")
        elif name == "ping":
            await self._send({"name": "pong"})

    async def subscribe_candles(self, asset: str, timeframe: int):
        if asset not in self.subscribed_assets:
            await self._send({
                "name": "subscribe",
                "msg": {"asset": asset, "timeframe": timeframe, "type": "candle"}
            })
            self.subscribed_assets.add(asset)
            logger.info(f"Subscribed to {asset} TF={timeframe}")

    async def place_trade(self, asset: str, amount: float, direction: str, duration: int,
                          result_callback: Optional[Callable[[bool], Awaitable[None]]] = None) -> bool:
        asset_id = self.assets_map.get(asset)
        if not asset_id:
            logger.error(f"Asset not found: {asset}")
            return False
        request_id = str(uuid.uuid4())
        action = 1 if direction.lower() == "call" else 0
        msg = {
            "name": "trade",
            "msg": {
                "active_id": asset_id,
                "amount": amount,
                "action": action,
                "time": duration,
                "type": "binary",
                "option_type": "digital",
                "request_id": request_id
            }
        }
        if result_callback:
            self.pending_trades[request_id] = result_callback
        await self._send(msg)
        logger.info(f"Trade placed: {asset} {direction} ${amount} for {duration}s")
        return True

    def get_candles_df(self, asset: str, count: int = 50):
        if asset not in self.candles or len(self.candles[asset]) < count:
            return None
        import pandas as pd
        df = pd.DataFrame(self.candles[asset][-count:])
        for col in ['open', 'high', 'low', 'close', 'volume']:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col])
        return df

    async def close(self):
        self.connected = False
        if self.listen_task:
            self.listen_task.cancel()
        if self.keepalive_task:
            self.keepalive_task.cancel()
        if self.websocket:
            await self.websocket.close()
        logger.info("Disconnected")