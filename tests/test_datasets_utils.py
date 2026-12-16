from email.message import Message
from urllib.error import ContentTooShortError

import pytest

from geowrangler.datasets import utils
from geowrangler.datasets.utils import urlretrieve


class FakeResponse:
    """Stands in for the response `urlopen` returns."""

    def __init__(self, body, content_length=None, fail_after=None):
        self.body = body
        self.pos = 0
        self.fail_after = fail_after  # raise once this many bytes have been read
        self.headers = Message()
        if content_length is not None:
            self.headers["Content-Length"] = str(content_length)

    def info(self):
        return self.headers

    def read(self, n):
        if self.fail_after is not None and self.pos >= self.fail_after:
            raise ConnectionResetError("connection reset by peer")
        block = self.body[self.pos : self.pos + n]
        self.pos += len(block)
        return block

    def close(self):
        pass


@pytest.fixture
def fake_urlopen(monkeypatch):
    def install(response):
        monkeypatch.setattr(utils, "urlopen", lambda *args, **kwargs: response)

    return install


def test_urlretrieve_writes_file(fake_urlopen, tmp_path):
    body = b"x" * 100
    fake_urlopen(FakeResponse(body, content_length=len(body)))
    dest = tmp_path / "data.parquet"

    filename, headers, _ = urlretrieve("https://example.com/data.parquet", dest, chunksize=8)

    assert filename == dest
    assert headers["Content-Length"] == "100"
    assert dest.read_bytes() == body
    assert list(tmp_path.iterdir()) == [dest]  # no .part file left behind


def test_urlretrieve_short_download_leaves_no_file(fake_urlopen, tmp_path):
    fake_urlopen(FakeResponse(b"x" * 40, content_length=100))
    dest = tmp_path / "data.parquet"

    with pytest.raises(ContentTooShortError):
        urlretrieve("https://example.com/data.parquet", dest, chunksize=8)

    assert list(tmp_path.iterdir()) == []


def test_urlretrieve_interrupted_download_leaves_no_file(fake_urlopen, tmp_path):
    fake_urlopen(FakeResponse(b"x" * 100, content_length=100, fail_after=40))
    dest = tmp_path / "data.parquet"

    with pytest.raises(ConnectionResetError):
        urlretrieve("https://example.com/data.parquet", dest, chunksize=8)

    assert list(tmp_path.iterdir()) == []


def test_urlretrieve_failed_overwrite_keeps_existing_file(fake_urlopen, tmp_path):
    dest = tmp_path / "data.parquet"
    dest.write_bytes(b"previous complete download")
    fake_urlopen(FakeResponse(b"x" * 40, content_length=100))

    with pytest.raises(ContentTooShortError):
        urlretrieve("https://example.com/data.parquet", str(dest), chunksize=8)

    assert dest.read_bytes() == b"previous complete download"
    assert list(tmp_path.iterdir()) == [dest]
