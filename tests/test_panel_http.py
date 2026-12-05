"""Panel HTTP edge cases: bad input must get a reply, never a dropped connection."""
import json, os, sys, tempfile, threading, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "panel"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import server  # noqa: E402


class Stub:
    def __getattr__(self, name):
        return lambda *a, **k: {}


class Sent(Stub):
    sent = None
    def send(self, data):
        self.sent = data
        return True


class PanelHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = Sent()
        H = server.make_handler(cls.panel, Stub(), Stub(), Stub(), Stub(), Stub(), Stub(), Stub())
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def post(self, path, body):
        req = urllib.request.Request(self.url + path, data=body, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            with e:
                return e.code

    def test_bad_json_is_400(self):
        self.assertEqual(self.post("/control", b"not json"), 400)
        self.assertEqual(self.post("/control", b"[1]"), 400)

    def test_pad_press_defaults_velocity(self):
        self.assertEqual(self.post("/control", b'{"name":"PAD 1","action":"press"}'), 200)
        self.assertEqual(self.panel.sent, bytes([0x99, 37, 100]))

    def test_bad_since_is_not_a_crash(self):
        try:
            with urllib.request.urlopen(self.url + "/state?since=abc", timeout=5) as r:
                self.assertEqual(r.status, 200)
        except urllib.error.HTTPError as e:
            self.fail(e.code)


class Framing(unittest.TestCase):
    def test_system_common_lengths(self):
        f, rest = server.take_frame(bytearray([0xF1, 0x05, 0x90, 0x3C, 0x64]))
        self.assertEqual((f, bytes(rest)), (bytes([0xF1, 0x05]), bytes([0x90, 0x3C, 0x64])))
        f, rest = server.take_frame(bytearray([0xF7, 0x90, 0x3C, 0x64]))
        self.assertEqual((f, bytes(rest)), (bytes([0xF7]), bytes([0x90, 0x3C, 0x64])))

    def test_frame_with_whitespace_first_pixel(self):
        q = server.Qmp()
        q.call = lambda *a, **k: {"return": {}}
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        q.ppm = os.path.join(temp.name, "screen.ppm")
        with open(q.ppm, "wb") as f:
            f.write(b"P6\n2 1\n255\n" + bytes([0x20, 1, 2, 3, 4, 5]))
        out = q.frame()
        self.assertEqual(out, bytes([2, 0, 1, 0]) + bytes([0x20, 1, 2, 0, 3, 4, 5, 0]))


if __name__ == "__main__":
    unittest.main()
