"""Tüm pipeline'ı tek komutla çalıştırır.

    python run_pipeline.py            indir -> temizle -> yükle -> raporla
    python run_pipeline.py --update   API güncellemesi + bildirim kuralları
"""

import argparse
import sys
import time
from contextlib import closing
from html import escape

from src import alerts, clean, download, load, report, update
from src.notifier import notify
from src.report import number


def send(kind: str, message: str) -> None:
    """Pipeline bildirimini veritabanına yazar ve Telegram'a gönderir."""
    with closing(load.connect()) as conn:
        load.create_schema(conn)
        notify(conn, kind, message)


def run_full() -> None:
    """Dört aşamayı sırayla çalıştırır, sonunda özet bildirim gönderir."""
    start, started_at = time.perf_counter(), load.now()
    stage = "başlangıç"
    try:
        stage = "indirme"
        print("[1/4] İndirme")
        download.download_raw_csv()
        stage = "temizleme"
        print("[2/4] Temizleme")
        clean.main()
        stage = "yükleme"
        print("[3/4] Veritabanına yükleme")
        result = load.main(started_at)
        stage = "rapor"
        print("[4/4] Rapor")
        report.main()
    except Exception as error:
        with closing(load.connect()) as conn:
            load.create_schema(conn)
            with conn:
                load.write_run(
                    conn, started_at=started_at, finished_at=load.now(), status="failed",
                    source="full", error=f"{stage}: {error}"[:500],
                )
        send(
            "pipeline_error",
            f"❌ <b>Pipeline hata verdi</b>\nAşama: {stage}\n{escape(str(error)[:500])}",
        )
        raise

    seconds = time.perf_counter() - start
    send(
        "pipeline_success",
        "✅ <b>Pipeline tamamlandı</b>\n"
        f"Ham satır: {number(result['rows_raw'])}\nTemiz satır: {number(result['rows_clean'])}\n"
        f"Yüklenen satır: {number(result['rows_loaded'])}\nTemizlik adımı: {len(result['steps'])}\n"
        f"Süre: {seconds:.0f} sn",
    )
    with closing(load.connect()) as conn:
        alerts.evaluate_data_quality(conn)
    print(f"Pipeline tamamlandı: {seconds:.0f} sn")


def run_update() -> None:
    """API güncellemesini çalıştırır, sonucu bildirir."""
    try:
        summary = update.main()
    except Exception as error:
        send("pipeline_error", f"❌ <b>API güncellemesi hata verdi</b>\n{escape(str(error)[:500])}")
        raise
    send(
        "api_update",
        f"🔄 <b>API güncellemesi bitti</b>\n{summary['since']} tarihinden beri: "
        f"{summary['new']} yeni, {summary['changed']} değişen eser",
    )


if __name__ == "__main__":
    # Windows konsolunda Türkçe karakterler için
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Met İslam Sanatı veri pipeline'ı")
    parser.add_argument("--update", action="store_true", help="API güncellemesi + bildirimler")
    if parser.parse_args().update:
        run_update()
    else:
        run_full()
