"""Bildirimler: veritabanındaki notifications tablosu + Telegram grubu.

Telegram'daki hiçbir hata pipeline'ı durdurmaz; bildirim tabloda
telegram_sent = 0 olarak kalır.
"""

import logging
import os
import sqlite3
import time

import requests
from dotenv import dotenv_values

from src import config
from src.load import now

logger = logging.getLogger(__name__)


def telegram_credentials() -> tuple[str, str]:
    """Token ve chat id'yi .env'den (yoksa ortam değişkenlerinden) okur."""
    values = {**os.environ, **dotenv_values(config.ENV_FILE)}
    return (
        (values.get("TELEGRAM_BOT_TOKEN") or "").strip(),
        (values.get("TELEGRAM_CHAT_ID") or "").strip(),
    )


def send_telegram(text: str) -> tuple[bool, str]:
    """Mesajı gruba gönderir; (başarılı mı, açıklama) döndürür ve asla hata fırlatmaz."""
    token, chat_id = telegram_credentials()
    if not token or not chat_id:
        return _failed("Telegram ayarlı değil (.env yok veya boş), gönderim atlandı.")
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        response = requests.post(url, json=payload, timeout=config.TELEGRAM_TIMEOUT_SECONDS)
        if response.status_code == 429:  # hız sınırı: istenen süre kadar bekle, bir kez dene
            wait = response.json().get("parameters", {}).get("retry_after", 5)
            time.sleep(min(wait, config.TELEGRAM_MAX_WAIT_SECONDS))
            response = requests.post(url, json=payload, timeout=config.TELEGRAM_TIMEOUT_SECONDS)
        if response.ok:
            return True, "Gönderildi."
        description = response.json().get("description", "")
        return _failed(f"Telegram {response.status_code}: {description}")
    except (requests.RequestException, ValueError) as error:
        # Hata metni token'lı URL'yi içerebilir; yalnızca hata türü yazılır.
        return _failed(f"Telegram'a ulaşılamadı ({type(error).__name__}).")


def _failed(reason: str) -> tuple[bool, str]:
    """Başarısızlığı loglar ve döndürür."""
    logger.warning(reason)
    return False, reason


def notify(
    conn: sqlite3.Connection,
    kind: str,
    message: str,
    rule_id: int | None = None,
    object_id: int | None = None,
) -> tuple[bool, str]:
    """Bildirimi önce tabloya yazar, sonra Telegram'a gönderip sonucu işaretler."""
    with conn:
        cursor = conn.execute(
            "INSERT INTO notifications (rule_id, object_id, kind, message, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (rule_id, object_id, kind, message, now()),
        )
    sent, reason = send_telegram(message)
    with conn:
        conn.execute(
            "UPDATE notifications SET telegram_sent = ? WHERE notification_id = ?",
            (int(sent), cursor.lastrowid),
        )
    return sent, reason
