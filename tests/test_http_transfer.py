from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from unixdrop.http_transfer import post_file


class _FakeResponse:
    def __init__(self, status: int, reason: str, body: bytes) -> None:
        self.status = status
        self.reason = reason
        self._body = body

    def read(self) -> bytes:
        return self._body


class _FakeConnection:
    def __init__(self, response: _FakeResponse) -> None:
        self.response = response
        self.closed = False

    def putrequest(self, _method: str, _path: str) -> None:
        return None

    def putheader(self, _name: str, _value: str) -> None:
        return None

    def endheaders(self) -> None:
        return None

    def send(self, _chunk: bytes) -> None:
        return None

    def getresponse(self) -> _FakeResponse:
        return self.response

    def close(self) -> None:
        self.closed = True


class HttpTransferTests(unittest.TestCase):
    def test_post_file_rejects_empty_success_response_with_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "report.txt"
            source.write_text("hello", encoding="utf-8")
            conn = _FakeConnection(_FakeResponse(204, "No Content", b""))

            with mock.patch("unixdrop.http_transfer._connection", return_value=conn):
                with self.assertRaisesRegex(ValueError, "empty success response"):
                    post_file(
                        url="http://receiver:8765/api/file",
                        file_path=source,
                        headers={},
                        timeout_seconds=15,
                    )

        self.assertTrue(conn.closed)

    def test_post_file_rejects_non_json_success_response_with_clear_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "report.txt"
            source.write_text("hello", encoding="utf-8")
            conn = _FakeConnection(_FakeResponse(200, "OK", b"saved"))

            with mock.patch("unixdrop.http_transfer._connection", return_value=conn):
                with self.assertRaisesRegex(ValueError, "non-JSON success response"):
                    post_file(
                        url="http://receiver:8765/api/file",
                        file_path=source,
                        headers={},
                        timeout_seconds=15,
                    )

        self.assertTrue(conn.closed)

    def test_post_file_requires_json_object_response(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "report.txt"
            source.write_text("hello", encoding="utf-8")
            conn = _FakeConnection(_FakeResponse(200, "OK", b"[]"))

            with mock.patch("unixdrop.http_transfer._connection", return_value=conn):
                with self.assertRaisesRegex(ValueError, "expected object"):
                    post_file(
                        url="http://receiver:8765/api/file",
                        file_path=source,
                        headers={},
                        timeout_seconds=15,
                    )

        self.assertTrue(conn.closed)


if __name__ == "__main__":
    unittest.main()
