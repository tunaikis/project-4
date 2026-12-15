"""Web sayfalarının hatasız açıldığını ve temel etkileşimleri doğrular.

Gerçek veritabanının geçici bir kopyasıyla çalışır; pipeline hiç
çalıştırılmadıysa bu testler atlanır.
"""

import shutil
import sqlite3
from contextlib import closing

import pytest
from streamlit.testing.v1 import AppTest

from src import config

REAL_DB = config.DB_PATH
APP_DIR = config.ROOT_DIR / "app"
PAGES = ["Home.py", *sorted(f"pages/{path.name}" for path in (APP_DIR / "pages").glob("*.py"))]

pytestmark = pytest.mark.skipif(not REAL_DB.exists(), reason="önce python run_pipeline.py")


@pytest.fixture(autouse=True)
def app_database(isolated_environment, monkeypatch):
    """Gerçek veritabanını geçici konuma kopyalar."""
    shutil.copy(REAL_DB, config.DB_PATH)
    monkeypatch.syspath_prepend(str(APP_DIR))


def open_page(page):
    """Uygulamayı açar ve istenen sayfaya gider."""
    app = AppTest.from_file(str(APP_DIR / "Home.py"), default_timeout=60).run()
    return app if page == "Home.py" else app.switch_page(page).run()


def scalar(sql):
    """Geçici veritabanından tek değer okur."""
    with closing(sqlite3.connect(config.DB_PATH)) as conn:
        return conn.execute(sql).fetchone()[0]


def test_six_pages_exist():
    assert len(PAGES) == 6


@pytest.mark.parametrize("page", PAGES)
def test_page_opens_without_error(page):
    app = open_page(page)
    assert not app.exception
    assert not app.error
    assert app.title


def test_dashboard_filters_change_results():
    app = open_page("pages/4_Dashboard.py")
    total = app.metric[0].value
    country = next(box for box in app.sidebar.multiselect if box.label == "Ülke")
    country.select("Iran").run()
    assert not app.exception
    assert app.metric[1].value == "1"
    assert app.metric[0].value != total
    expected = scalar("SELECT COUNT(*) FROM objects JOIN countries USING (country_id) WHERE name = 'Iran'")
    assert app.metric[0].value.replace(".", "") == str(expected)


def test_dashboard_empty_result_is_explained():
    app = open_page("pages/4_Dashboard.py")
    boxes = {box.label: box for box in app.sidebar.multiselect}
    boxes["Ülke"].select("Japan")
    boxes["Ana malzeme"].select("stucco").run()
    assert not app.exception
    assert "uyan eser yok" in app.info[0].value


def test_rule_can_be_created():
    app = open_page("pages/5_Bildirimler.py")
    before = scalar("SELECT COUNT(*) FROM alert_rules")
    app.text_input[0].input("Deneme kuralı")
    next(button for button in app.button if button.label == "Kuralı kaydet").click().run()
    assert not app.exception
    assert scalar("SELECT COUNT(*) FROM alert_rules") == before + 1


def test_missing_telegram_settings_are_explained():
    app = open_page("pages/5_Bildirimler.py")
    assert any("ayarlı değil" in warning.value for warning in app.warning)
    assert not any("Telegram" in button.label for button in app.button)
