"""Testlerin gerçek veritabanına, .env'ye ve Telegram'a dokunmasını engeller."""

import pytest

from src import config


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path, monkeypatch):
    """Her teste geçici veritabanı ve boş Telegram ayarı verir."""
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / ".env")
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
