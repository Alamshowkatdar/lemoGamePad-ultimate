from __future__ import annotations

import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

import vpad_server
import wifi_qr


class WifiQrTests(unittest.TestCase):
    def test_escape_reserved_characters(self):
        self.assertEqual(
            wifi_qr.escape('a\\;b,c:d"e'), r'a\\\;b\,c\:d\"e'
        )

    def test_wpa_and_open_payloads(self):
        wifi = wifi_qr.WifiNetwork("Office;5G", "p:a\\ss")
        self.assertEqual(
            wifi.payload(), r"WIFI:T:WPA;S=Office\;5G;P=p\:a\\ss;;"
        )
        open_network = wifi_qr.WifiNetwork("Guest", hidden=True)
        self.assertEqual(open_network.payload(), "WIFI:T:nopass;S=Guest;H=true;;")

    def test_linux_detection_uses_nmcli_without_prompting(self):
        responses = {
            ("nmcli", "-t", "-f", "active,ssid", "dev", "wifi"): "no:Old\nyes:Home Network\n",
            ("nmcli", "-g", "802-11-wireless-security.key-mgmt", "connection", "show", "Home Network"): "wpa-psk\n",
            ("nmcli", "-s", "-g", "802-11-wireless-security.psk", "connection", "show", "Home Network"): "secret\n",
        }

        def fake_run(command, **_kwargs):
            return mock.Mock(stdout=responses[tuple(command)], returncode=0)

        with mock.patch.object(wifi_qr.shutil, "which", return_value="/usr/bin/nmcli"):
            with mock.patch.object(
                wifi_qr.subprocess, "run", side_effect=fake_run
            ) as run:
                network = wifi_qr.detect()
        self.assertEqual(network, wifi_qr.WifiNetwork("Home Network", "secret"))
        commands = [call.args[0] for call in run.call_args_list]
        self.assertTrue(all("--ask" not in command for command in commands))

    def test_enterprise_network_has_no_shareable_key(self):
        responses = {
            ("nmcli", "-t", "-f", "active,ssid", "dev", "wifi"): "yes:Campus\n",
            ("nmcli", "-g", "802-11-wireless-security.key-mgmt", "connection", "show", "Campus"): "802-1x\n",
        }

        def fake_run(command, **_kwargs):
            return mock.Mock(stdout=responses[tuple(command)], returncode=0)

        with mock.patch.object(wifi_qr.shutil, "which", return_value="/usr/bin/nmcli"):
            with mock.patch.object(wifi_qr.subprocess, "run", side_effect=fake_run):
                self.assertIsNone(wifi_qr.detect())

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_private_png_is_restricted_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "wifi.png")
            wifi_qr.prepare_private_png(path)
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
            self.assertEqual(os.path.getsize(path), 0)

    def test_console_wifi_qr_is_printed_without_web(self):
        server = object.__new__(vpad_server.Server)
        server.port = 9876
        server.hostname = "archlinux"
        server.qr_enabled = True
        server.wifi_qr = True
        server.web = None
        network = wifi_qr.WifiNetwork("Home", "super-secret")
        with mock.patch.object(vpad_server, "print_qr"):
            with mock.patch.object(vpad_server, "print_qr_block") as block:
                with mock.patch.object(
                    vpad_server, "detect_wifi", return_value=network
                ) as detect:
                    server._print_qr_codes(["192.0.2.1"])
        detect.assert_called_once_with()
        wifi_calls = [
            call for call in block.call_args_list
            if call.args[2] == "lemoGamePad-wifi-qr.png"
        ]
        self.assertEqual(len(wifi_calls), 1)
        self.assertTrue(wifi_calls[0].kwargs["hide_payload"])

    def test_console_qr_hides_password(self):
        payload = wifi_qr.WifiNetwork("Home", "super-secret").payload()
        qr = mock.Mock()
        qr.make_image.return_value = mock.Mock()
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(vpad_server, "_make_qr", return_value=qr):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    ok = vpad_server.print_qr_block(
                        payload,
                        tmp,
                        "wifi.png",
                        "Wi-Fi join QR",
                        hide_payload=True,
                    )
            self.assertTrue(ok)
            self.assertNotIn("super-secret", output.getvalue())
            self.assertIn("Wi-Fi join QR", output.getvalue())


if __name__ == "__main__":
    unittest.main()
