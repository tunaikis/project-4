"""Ham MetObjects.csv dosyasını indirir ve doğrular.

Kullanım: python -m src.download
"""

import sys
import time
from pathlib import Path

import requests

from src import config


class DownloadError(RuntimeError):
    """İndirme başarısız olduğunda veya dosya beklenen CSV olmadığında fırlatılır."""


def validate_raw_csv(path: Path, min_bytes: int = config.MIN_RAW_BYTES) -> None:
    """Dosyanın gerçek Met CSV'si olduğunu boyut ve başlık satırıyla kontrol eder."""
    size = path.stat().st_size
    if size < min_bytes:
        raise DownloadError(
            f"{path.name} çok küçük ({size:,} bayt). Gerçek veri yerine Git LFS "
            f"işaretçi dosyası inmiş olabilir. Dosyayı silip tekrar deneyin."
        )
    # utf-8-sig, dosyanın başında BOM varsa onu yok sayar.
    with path.open(encoding="utf-8-sig") as file:
        header = file.readline()
    if not header.startswith(f"{config.RAW_FIRST_COLUMN},"):
        raise DownloadError(f"Beklenmeyen başlık satırı: {header[:80]!r}")


def download_raw_csv(
    url: str = config.RAW_CSV_URL,
    target: Path = config.RAW_CSV,
    min_bytes: int = config.MIN_RAW_BYTES,
) -> bool:
    """CSV'yi akış halinde indirir. İndirdiyse True, dosya zaten varsa False döner.

    Veri önce ".part" uzantılı geçici dosyaya yazılır ve ancak doğrulanınca asıl
    adını alır. Böylece yarım kalan bir indirme geçerli ham veri sanılmaz.
    """
    if target.exists():
        validate_raw_csv(target, min_bytes)
        print(f"Dosya zaten var, indirme atlandı: {target}")
        return False

    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    try:
        with requests.get(
            url, stream=True, timeout=config.DOWNLOAD_TIMEOUT_SECONDS
        ) as response:
            response.raise_for_status()
            expected = int(response.headers.get("Content-Length", 0))
            print(f"İndiriliyor: {url} ({expected / 1e6:.0f} MB)")
            # Ağ (I/O) döngüsü: akış parça parça okunur, veri işleme yapılmaz.
            with part.open("wb") as file:
                for chunk in response.iter_content(config.DOWNLOAD_CHUNK_BYTES):
                    file.write(chunk)
            encoded = "Content-Encoding" in response.headers
        size = part.stat().st_size
        # Sıkıştırılmış yanıtta Content-Length açılmış boyutu göstermez.
        if expected and not encoded and size != expected:
            raise DownloadError(f"İndirme yarım kaldı: {size:,} / {expected:,} bayt")
        validate_raw_csv(part, min_bytes)
        part.replace(target)
    except requests.RequestException as error:
        raise DownloadError(
            f"İndirme başarısız: {error}\n"
            f"Alternatif: dosyayı {config.REPO_URL} sayfasından elle indirip "
            f"{target} konumuna koyun."
        ) from error
    finally:
        part.unlink(missing_ok=True)
    return True


def main() -> None:
    """Komut satırı girişi: indirir, süreyi ve boyutu yazdırır."""
    start = time.perf_counter()
    try:
        downloaded = download_raw_csv()
    except DownloadError as error:
        sys.exit(f"HATA: {error}")
    if downloaded:
        size_mb = config.RAW_CSV.stat().st_size / 1e6
        print(f"Tamamlandı: {size_mb:.0f} MB, {time.perf_counter() - start:.0f} sn")


if __name__ == "__main__":
    main()
