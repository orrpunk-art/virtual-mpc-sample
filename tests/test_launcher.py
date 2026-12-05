import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import lab
from panel.server import AutorunJob


class LauncherTests(unittest.TestCase):
    def test_preload_parser(self):
        for argument in ("--off", "library.so"):
            with self.subTest(argument=argument), patch.object(sys, "argv", ["lab", "preload", argument]), patch.object(lab, "cmd_preload") as dispatch:
                lab.main()
                args = dispatch.call_args.args[0]
                self.assertEqual(args.off, argument == "--off")
                self.assertEqual(args.lib, None if args.off else argument)

    @unittest.skipUnless(shutil.which("sh"), "needs a POSIX shell")
    def test_results_shell(self):
        with patch.object(lab, "guest", return_value=b"report") as guest:
            self.assertEqual(lab.autorun_results(), "report")
        subprocess.run(["sh", "-n"], input=guest.call_args.args[0], text=True, check=True)

    def test_upload_can_retry_after_startup_failure(self):
        with tempfile.TemporaryDirectory() as directory, patch("panel.server.RUN", directory):
            job = AutorunJob()
            for target in ("builtins.open", "panel.server.threading.Thread.start"):
                with self.subTest(target=target), patch(target, side_effect=OSError), self.assertRaises(OSError):
                    job.start(b"test", False, False)
                self.assertFalse(job.snapshot()["running"])
            with patch("panel.server.threading.Thread.start") as start:
                job.start(b"retry", False, False)
                start.assert_called_once()

    def test_launch_needs_current_evidence(self):
        with tempfile.TemporaryDirectory() as root:
            os.mkdir(os.path.join(root, "autorun"))
            for entry in (b"", b"autorun card mounted", b"run script /media/MPCSAMPLE/example"):
                guest = Mock(side_effect=[b"run script old\n-- cursor: bookmark", entry])
                with self.subTest(entry=entry), patch.multiple(lab, guest=guest, unpack_autorun=Mock(return_value=root),
                        guest_off=Mock(return_value=False), make_autorun_card=Mock(return_value=0), card_swap=Mock()), patch("lab.time.sleep"):
                    job = AutorunJob()
                    job.run("test.zip", reboot=False, confirm=False)
                    log = "\n".join(job.snapshot()["log"])
                    self.assertEqual("package launched" in log, entry.startswith(b"run script"))
                    if not entry.startswith(b"run script"):
                        self.assertIn("launch unconfirmed", log)
                        self.assertEqual("error:" in log, lab.LEGACY)
                    self.assertIn("--after-cursor=bookmark", guest.call_args.args[0])

    def test_press_attempts_release_after_timeout(self):
        for replies in ([TimeoutError(), Mock()], [Mock(), TimeoutError()]):
            with patch("lab.urllib.request.urlopen", side_effect=replies) as send:
                with self.assertRaises(TimeoutError):
                    lab.press("SCREEN 3", hold=0)
                actions = [json.loads(call.args[0].data)["action"] for call in send.call_args_list]
                self.assertEqual(actions, ["press", "release"])

    def test_boot_probe_respects_deadline(self):
        for status, reason in [(255, "SSH was unreachable"), (1, "app audio was not running"), (None, "SSH probe timed out"), (0, None)]:
            now = [0.0]

            def advance(seconds):
                now[0] += seconds

            def probe(cmd, capture_output, timeout):
                self.assertLessEqual(timeout, 7 - now[0])
                advance(min(1, timeout))
                if status is None:
                    raise subprocess.TimeoutExpired(cmd, timeout)
                return subprocess.CompletedProcess(cmd, status)

            with self.subTest(status=status), patch("lab.ssh_base", return_value=[]), patch("lab.time.monotonic", side_effect=lambda: now[0]), patch("lab.time.sleep", side_effect=advance), patch("lab.subprocess.run", side_effect=probe):
                if reason:
                    with self.assertRaisesRegex(RuntimeError, reason):
                        lab.wait_app(7)
                else:
                    lab.wait_app(7)
                self.assertEqual(now[0], 7)
