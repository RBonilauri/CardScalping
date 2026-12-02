"""Accès réel à Firebase (Admin SDK). Non testé hors-ligne : validé au test de bout en bout."""
from __future__ import annotations

import asyncio

import firebase_admin
from firebase_admin import credentials, firestore, messaging


class AdminGateway:
    def __init__(self, key_path: str) -> None:
        if not firebase_admin._apps:
            firebase_admin.initialize_app(credentials.Certificate(key_path))
        self._db = firestore.client()

    async def set_document(self, path: str, data: dict, merge: bool = False) -> None:
        await asyncio.to_thread(self._db.document(path).set, data, merge=merge)

    async def add_document(self, collection: str, data: dict) -> str:
        _, ref = await asyncio.to_thread(self._db.collection(collection).add, data)
        return ref.id

    async def send_to_topic(
        self, topic: str, notification: dict, data: dict[str, str], android_channel: str
    ) -> None:
        message = messaging.Message(
            topic=topic,
            notification=messaging.Notification(**notification),
            data=data,
            android=messaging.AndroidConfig(
                priority="high",
                notification=messaging.AndroidNotification(channel_id=android_channel),
            ),
        )
        await asyncio.to_thread(messaging.send, message)
