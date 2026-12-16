import os
import sys
from email.message import Message
from urllib.error import ContentTooShortError, HTTPError

import pytest

from geowrangler.datasets import utils
from geowrangler.datasets.utils import urlretrieve


class FakeResponse:
    """Stands in for the response `urlopen` returns."""

    def __init__(
        self,
        body,
        content_length=None,
        fail_after=None,
        on_read=None,
        error=ConnectionResetError("connection reset by peer"),
    ):
        self.body = body
        self.pos = 0
        self.fail_after = fail_after  # raise `error` once this many bytes have been read
        self.error = error
        self.on_read = on_read  # called once, before the first read
        self.headers = Message()
        if content_length is not None:
            self.headers["Content-Length"] = str(content_length)

    def info(self):
        return self.headers

    def read(self, n):
        if self.on_read is not None:
            on_read, self.on_read = self.on_read, None
            on_read()
        if self.fail_after is not None and self.pos >= self.fail_after:
            raise self.error
        block = self.body[self.pos : self.pos + n]
        self.pos += len(block)
        return block

    def close(self):
        pass


@pytest.fixture
def fake_urlopen(monkeypatch):
    def install(*responses):
        # each urlopen call gets the next response; an exception is raised instead
        queue = list(responses)

        def urlopen(*args, **kwargs):
            response = queue.pop(0)
            if isinstance(response, BaseException):
                raise response
            return response

        monkeypatch.setattr(utils, "urlopen", urlopen)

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


def test_urlretrieve_ctrl_c_leaves_no_file(fake_urlopen, tmp_path):
    fake_urlopen(
        FakeResponse(
            b"x" * 100, content_length=100, fail_after=40, error=KeyboardInterrupt()
        )
    )
    dest = tmp_path / "data.parquet"

    with pytest.raises(KeyboardInterrupt):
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


def test_urlretrieve_without_content_length(fake_urlopen, tmp_path):
    body = b"x" * 100
    fake_urlopen(FakeResponse(body))
    dest = tmp_path / "data.parquet"

    urlretrieve("https://example.com/data.parquet", dest, chunksize=8)

    assert dest.read_bytes() == body
    assert list(tmp_path.iterdir()) == [dest]


def test_urlretrieve_http_error_creates_no_file(fake_urlopen, tmp_path):
    url = "https://example.com/data.parquet"
    fake_urlopen(HTTPError(url, 404, "Not Found", Message(), None))
    dest = tmp_path / "data.parquet"

    with pytest.raises(HTTPError):
        urlretrieve(url, dest)

    assert list(tmp_path.iterdir()) == []


def test_urlretrieve_leaves_other_part_files_alone(fake_urlopen, tmp_path):
    dest = tmp_path / "data.parquet"
    other = tmp_path / "data.parquet.part"
    other.write_bytes(b"not ours")
    fake_urlopen(FakeResponse(b"x" * 40, content_length=100))

    with pytest.raises(ContentTooShortError):
        urlretrieve("https://example.com/data.parquet", dest, chunksize=8)

    assert other.read_bytes() == b"not ours"
    assert list(tmp_path.iterdir()) == [other]


def test_urlretrieve_concurrent_downloads_of_same_file(fake_urlopen, tmp_path):
    dest = tmp_path / "data.parquet"
    url = "https://example.com/data.parquet"
    # longer than the first, so a shared file would end up with a mix of both
    second = FakeResponse(b"b" * 150, content_length=150)
    # a second download of the same file starts and finishes while the first is
    # still reading
    first = FakeResponse(
        b"a" * 100,
        content_length=100,
        on_read=lambda: urlretrieve(url, dest, chunksize=8),
    )
    fake_urlopen(first, second)

    urlretrieve(url, dest, chunksize=8)

    assert dest.read_bytes() == b"a" * 100  # the last one to finish wins, intact
    assert list(tmp_path.iterdir()) == [dest]


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX file modes")
def test_urlretrieve_file_has_default_permissions(fake_urlopen, tmp_path):
    fake_urlopen(FakeResponse(b"x" * 10, content_length=10))
    dest = tmp_path / "data.parquet"
    reference = tmp_path / "reference"
    reference.write_bytes(b"")

    urlretrieve("https://example.com/data.parquet", dest)

    assert os.stat(dest).st_mode == os.stat(reference).st_mode
