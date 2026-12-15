"""download.py testleri. Ağ yerine yerel bir HTTP sunucusu kullanılır."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from src.download import DownloadError, download_raw_csv, validate_raw_csv

CSV_BYTES = b"\xef\xbb\xbfObject Number,Is Highlight\r\n1979.486.1,False\r\n"
LFS_POINTER = b"version https://git-lfs.github.com/spec/v1\noid sha256:abc\nsize 1\n"


@pytest.fixture
def server():
    """Yola göre farklı yanıt veren sunucu; gelen istek sayısını da tutar."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.server.hits += 1
            body = LFS_POINTER if self.path == "/pointer" else CSV_BYTES
            self.send_response(404 if self.path == "/missing" else 200)
            extra = 10 if self.path == "/truncated" else 0
            self.send_header("Content-Length", str(len(body) + extra))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    httpd.hits = 0
    httpd.url = f"http://127.0.0.1:{httpd.server_port}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd
    httpd.shutdown()
    httpd.server_close()


def test_downloads_file_unchanged(server, tmp_path):
    target = tmp_path / "raw" / "MetObjects.csv"
    assert download_raw_csv(f"{server.url}/ok", target, min_bytes=10) is True
    assert target.read_bytes() == CSV_BYTES


def test_existing_file_is_not_downloaded_again(server, tmp_path):
    target = tmp_path / "MetObjects.csv"
    target.write_bytes(CSV_BYTES)
    assert download_raw_csv(f"{server.url}/ok", target, min_bytes=10) is False
    assert server.hits == 0


@pytest.mark.parametrize("path", ["pointer", "missing", "truncated"])
def test_bad_download_leaves_no_file(server, tmp_path, path):
    target = tmp_path / "MetObjects.csv"
    with pytest.raises(DownloadError):
        download_raw_csv(f"{server.url}/{path}", target, min_bytes=10)
    assert list(tmp_path.iterdir()) == []


def test_small_file_is_rejected(tmp_path):
    path = tmp_path / "MetObjects.csv"
    path.write_bytes(CSV_BYTES)
    with pytest.raises(DownloadError, match="LFS"):
        validate_raw_csv(path)


@pytest.mark.parametrize("bom", [b"", b"\xef\xbb\xbf"])
def test_header_accepted_with_and_without_bom(tmp_path, bom):
    path = tmp_path / "MetObjects.csv"
    path.write_bytes(bom + b"Object Number,Is Highlight\n")
    validate_raw_csv(path, min_bytes=1)
