from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from unixdrop.deskflow_setup import _client_script_body, _install_linux_autostart, _write_server


class DeskflowSetupTests(unittest.TestCase):
    def test_client_launcher_probes_tcp_without_nc_and_fails_fast(self) -> None:
        body = _client_script_body(
            server_ip="192.0.2.10:24800",
            config_dir=Path("/tmp/deskflow"),
            settings_file=Path("/tmp/deskflow/client.conf"),
            client_name="thinkpad",
            command=("/usr/bin/deskflow", "legacy"),
        )

        self.assertIn("socket.create_connection", body)
        self.assertIn("No Deskflow server is accepting TCP connections", body)
        self.assertNotIn("first_endpoint", body)

    def test_client_launcher_cleans_lock_and_validates_existing_pid(self) -> None:
        body = _client_script_body(
            server_ip="192.0.2.10:24800",
            config_dir=Path("/tmp/deskflow"),
            settings_file=Path("/tmp/deskflow/client.conf"),
            client_name="thinkpad",
            command=("/usr/bin/deskflow", "client"),
        )

        self.assertIn("cleanup_client_lock_runtime", body)
        self.assertIn("trap cleanup_client_lock_runtime EXIT INT TERM", body)
        self.assertIn("pid_is_deskflow_runtime", body)
        self.assertIn("ps -p", body)
        self.assertIn("pgrep -f 'deskflow-core.*client'", body)
        self.assertNotIn("exec /usr/bin/deskflow", body)

    def test_linux_autostart_routes_deskflow_logs_to_state_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            start_script = root / "Deskflow Scripts" / "start-deskflow-client.sh"
            start_script.parent.mkdir()
            start_script.write_text("#!/usr/bin/env bash\n", encoding="utf-8")

            with (
                mock.patch.dict(os.environ, {"HOME": str(root)}),
                mock.patch("unixdrop.deskflow_setup.subprocess.run") as run_mock,
            ):
                _install_linux_autostart("client", start_script)

            service_file = root / ".config" / "systemd" / "user" / "deskflow-client.service"
            log_file = root / ".local" / "state" / "unixdrop" / "deskflow-client.log"
            text = service_file.read_text(encoding="utf-8")
            self.assertIn(f'ExecStart="{start_script}"', text)
            self.assertIn(f"StandardOutput=append:{log_file}", text)
            self.assertIn(f"StandardError=append:{log_file}", text)
            self.assertTrue(log_file.parent.exists())
            self.assertEqual(run_mock.call_count, 2)

    def test_server_launcher_checks_lsof_command_column_for_existing_listener(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            args = SimpleNamespace(client_name="thinkpad", server_name=None, direction="right", autostart=False)
            _write_server("linux", args, ("/usr/bin/deskflow", "server"), root)
            body = (root / "start-deskflow-server.sh").read_text(encoding="utf-8")
            server_config = (root / "deskflow-server.conf").read_text(encoding="utf-8")

        self.assertIn("awk 'NR > 1 {print $1}'", body)
        self.assertNotIn("grep -Eiq 'deskflow|barrier|synergy'", body)
        self.assertIn("relativeMouseMoves = false", server_config)
        self.assertIn("deskbridge-deskflow-server-", body)
        self.assertIn("skipping duplicate start", body)
        self.assertIn("export PYTHONPATH=", body)


if __name__ == "__main__":
    unittest.main()
