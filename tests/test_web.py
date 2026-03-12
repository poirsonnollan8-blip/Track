import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode

from app import create_server


class WebAppTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        storage = Path(self.tmp.name) / "store.json"
        self.server = create_server("127.0.0.1", 0, storage)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def test_home_page_renders_html(self):
        conn = HTTPConnection("127.0.0.1", self.port)
        conn.request("GET", "/")
        response = conn.getresponse()
        body = response.read().decode("utf-8")
        conn.close()

        self.assertEqual(response.status, 200)
        self.assertIn("Suivi opérationnel (HTML)", body)

    def test_create_case_from_html_form(self):
        conn = HTTPConnection("127.0.0.1", self.port)
        payload = urlencode({"title": "Vol", "description": "Centre-ville"})
        conn.request(
            "POST",
            "/add-case",
            body=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        response = conn.getresponse()
        location = response.getheader("Location")
        response.read()
        conn.close()

        self.assertEqual(response.status, 303)
        self.assertIn("Dossier+cr%C3%A9%C3%A9", location)


if __name__ == "__main__":
    unittest.main()
