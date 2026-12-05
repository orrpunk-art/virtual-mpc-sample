"""lab.qmp against a fake QMP server: error replies raise, a closed socket is not 'off' garbage."""
import json, os, socket, sys, threading, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pathlib import Path
import lab  # noqa: E402


def serve(replies):
    srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
    def run():
        c, _ = srv.accept(); f = c.makefile("rw")
        f.write('{"QMP": {}}\n'); f.flush()
        for r in replies:
            f.readline()
            if r is None:
                break
            f.write(json.dumps(r) + "\n"); f.flush()
        f.close(); c.close(); srv.close()
    threading.Thread(target=run, daemon=True).start()
    return srv.getsockname()[1]


class QmpTests(unittest.TestCase):
    def test_error_reply_raises_unless_unchecked(self):
        err = {"error": {"class": "GenericError", "desc": "no medium"}}
        with self.assertRaisesRegex(RuntimeError, "no medium"):
            lab.qmp("eject", port=serve([{"return": {}}, err]))
        self.assertIn("error", lab.qmp("eject", port=serve([{"return": {}}, err]), check=False))

    def test_closed_socket_is_connection_error(self):
        with self.assertRaises(ConnectionError):
            lab.qmp("query-status", port=serve([{"return": {}}, None]))

    def test_card_size_counts_cluster_slack(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for i in range(600):
                (Path(d) / f"f{i}").write_bytes(b"x")
            # 600 one-byte files occupy 600 clusters (75 MiB), more than their 600 bytes
            self.assertGreaterEqual(lab.card_size_for(d), 128 << 20)


if __name__ == "__main__":
    unittest.main()
