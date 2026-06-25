"""
WebSocket Manager — with message batching to prevent frontend overload.
Buffers rapid events and flushes every 150ms instead of sending one-by-one.
"""

import json
import asyncio
from datetime import datetime
from typing import Any
from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []
        self._lock = asyncio.Lock()
        # Buffer: collect events and flush in batches
        self._buffer: list[dict] = []
        self._flush_task: asyncio.Task | None = None
        self._flush_interval = 0.15   # flush every 150ms

    async def connect(self, ws: WebSocket):
        await ws.accept()
        async with self._lock:
            self.active.append(ws)
        # Start flush loop if not running
        if self._flush_task is None or self._flush_task.done():
            self._flush_task = asyncio.create_task(self._flush_loop())
        print(f"[WS] Client connected. Total: {len(self.active)}")

    async def disconnect(self, ws: WebSocket):
        async with self._lock:
            if ws in self.active:
                self.active.remove(ws)
        print(f"[WS] Client disconnected. Total: {len(self.active)}")

    async def broadcast(self, event: str, data: Any):
        """Buffer event — flushed every 150ms in batches."""
        self._buffer.append({
            "event": event,
            "data": data,
            "ts": datetime.utcnow().isoformat(),
        })

    async def broadcast_immediate(self, event: str, data: Any):
        """Send immediately without buffering — for critical events."""
        message = json.dumps({
            "event": event,
            "data": data,
            "ts": datetime.utcnow().isoformat(),
        }, default=str)
        await self._send_to_all(message)

    async def send_to(self, ws: WebSocket, event: str, data: Any):
        """Send directly to one connection."""
        try:
            await ws.send_text(json.dumps({
                "event": event,
                "data": data,
                "ts": datetime.utcnow().isoformat(),
            }, default=str))
        except Exception:
            await self.disconnect(ws)

    async def _flush_loop(self):
        """Background task: flush buffer every 150ms as a single batch message."""
        while self.active:
            await asyncio.sleep(self._flush_interval)
            if self._buffer:
                batch = self._buffer.copy()
                self._buffer.clear()
                # Send as a single "batch" event containing all messages
                message = json.dumps({
                    "event": "batch",
                    "messages": batch,
                    "ts": datetime.utcnow().isoformat(),
                }, default=str)
                await self._send_to_all(message)

    async def _send_to_all(self, message: str):
        dead = []
        for ws in list(self.active):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            await self.disconnect(ws)


ws_manager = ConnectionManager()
