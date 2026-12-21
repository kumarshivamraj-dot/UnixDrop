from __future__ import annotations

import errno
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

from unixdrop.discovery import _read_cache, _reachable_hostname, _valid_reply, _write_cache, serve


class DiscoveryTests(unittest.TestCase):
    def test_discovery_prefers_name_only_when_it_resolves_to_responder(self) -> None:
        with mock.patch("unixdrop.discovery.socket.getaddrinfo", return_value=[(None, None, None, None, ("192.168.1.50", 0))]):
            self.assertEqual(_reachable_hostname("Kumars-MacBook-Pro.local", "192.168.1.50"), "Kumars-MacBook-Pro.local")
            self.assertEqual(_reachable_hostname("Kumars-MacBook-Pro.local", "192.168.1.51"), "192.168.1.51")

    def test_valid_reply(self) -> None:
        payload = _valid_reply(
            b'{"protocol":"unixdrop-discovery-v1","service":"deskflow","name":"mac","port":24800}'
        )
        self.assertIsNotNone(payload)
        self.assertEqual(payload["port"], 24800)

    def test_rejects_wrong_service_and_invalid_port(self) -> None:
        self.assertIsNone(_valid_reply(b'{"protocol":"unixdrop-discovery-v1","service":"other","port":24800}'))
        self.assertIsNone(_valid_reply(b'{"protocol":"unixdrop-discovery-v1","service":"deskflow","port":70000}'))

    def test_cache_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "discovery.json"
            _write_cache(path, "192.168.1.10:24800", "macbook")
            self.assertEqual(_read_cache(path), "192.168.1.10:24800")
            self.assertEqual(json.loads(path.read_text())["name"], "macbook")

    def test_serve_warns_when_discovery_port_is_in_use(self) -> None:
        sock = mock.Mock()
        sock.bind.side_effect = OSError(errno.EADDRINUSE, "address already in use")

        stderr = io.StringIO()
        with (
            mock.patch("unixdrop.discovery.socket.socket", return_value=sock),
            redirect_stderr(stderr),
        ):
            serve("macbook", 24800)

        sock.close.assert_called_once()
        self.assertIn("already in use", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
