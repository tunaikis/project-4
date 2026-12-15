"""Projenin tüm yolları, sabitleri ve sütun listeleri."""

from pathlib import Path

# --- Yollar ---
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

RAW_CSV = RAW_DIR / "MetObjects.csv"
CLEAN_PARQUET = PROCESSED_DIR / "clean.parquet"
CLEANING_LOG_JSON = PROCESSED_DIR / "cleaning_log.json"
DB_PATH = DATA_DIR / "met_islamic.db"
SCHEMA_SQL = ROOT_DIR / "db" / "schema.sql"
REPORT_MD = ROOT_DIR / "CLEANING_REPORT.md"

# --- Ham veri indirme ---
RAW_CSV_URL = (
    "https://media.githubusercontent.com/media/metmuseum/openaccess/master/MetObjects.csv"
)
REPO_URL = "https://github.com/metmuseum/openaccess"
# Daha küçük bir dosya, gerçek CSV yerine Git LFS işaretçisi indiğini gösterir.
MIN_RAW_BYTES = 300 * 1000 * 1000
RAW_FIRST_COLUMN = "Object Number"
DOWNLOAD_CHUNK_BYTES = 1024 * 1024
DOWNLOAD_TIMEOUT_SECONDS = (15, 60)  # (bağlanma, okuma)

# --- Odak bölüm ---
DEPARTMENT_NAME = "Islamic Art"
DEPARTMENT_ID = 14

# --- Met Collection API (anahtar gerekmez; /search kullanılmaz) ---
API_BASE_URL = "https://collectionapi.metmuseum.org/public/collection/v1"
API_HEADERS = {"User-Agent": "met-pipeline-student-project/1.0"}
API_PAUSE_SECONDS = 0.1  # saniyede ~10 istek, sınır olan 80'in çok altında
API_TIMEOUT_SECONDS = 60
API_MAX_RETRIES = 4

# --- CSV sütunları ---
# Temizlik, veritabanı ve dashboard'un ihtiyaç duyduğu ham sütunlar.
USED_COLUMNS = [
    "Object Number",
    "Is Highlight",
    "Is Public Domain",
    "Object ID",
    "Gallery Number",
    "Department",
    "AccessionYear",
    "Object Name",
    "Title",
    "Constituent ID",
    "Artist Role",
    "Artist Display Name",
    "Artist Nationality",
    "Artist Begin Date",
    "Artist End Date",
    "Artist Gender",
    "Object Date",
    "Object Begin Date",
    "Object End Date",
    "Medium",
    "Dimensions",
    "Country",
    "Classification",
    "Link Resource",
    "Metadata Date",
]

# --- Telegram (token ve chat id yalnızca .env dosyasındadır, bkz. notifier.py) ---
ENV_FILE = ROOT_DIR / ".env"
TELEGRAM_TIMEOUT_SECONDS = 15
TELEGRAM_MAX_WAIT_SECONDS = 30
ALERT_LISTED_OBJECTS = 5
DATA_QUALITY_DEFAULT_THRESHOLD = 5.0  # yüzde puan

# --- Temizlik ---
CLEAN_ARTISTS_PARQUET = PROCESSED_DIR / "clean_artists.parquet"
EXAMPLES_PER_STEP = 5
CONSTANT_COLUMNS = ["Repository"]  # API partilerinde sabitlik ölçülemez, bu liste kullanılır
YEAR_TOLERANCE = 25
MAX_YEAR = 2100
CM_PER_INCH = 2.54
KG_PER_LB = 0.45359237
KG_PER_OZ = KG_PER_LB / 16
MAX_PLAUSIBLE_CM = 5000
MAX_PLAUSIBLE_KG = 50000
UNIT_MISMATCH_RATIO = 0.2  # inç ile cm bu orandan fazla ayrışıyorsa yazım hatası sayılır
LIVING_ARTIST_END_YEAR = 9999
UNKNOWN_COUNTRY = "Unknown"
UNKNOWN_ARTIST_ID = 0
UNKNOWN_ARTIST_NAME = "Unknown artist"
