"""Google adapter contract. All requests use a mocked SerpApi transport."""
import json
import os
import secrets
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from izlek.google_search import configured, search
from izlek.reference import ReferenceError


class GoogleSearchTests(unittest.TestCase):
    def setUp(self):
        self.key = secrets.token_hex(32)
        env = patch.dict(os.environ, SERPAPI_API_KEY=self.key)
        env.start()
        self.addCleanup(env.stop)
        transport = patch("izlek.google_search.HTTPSConnection")
        self.https = transport.start()
        self.addCleanup(transport.stop)
        self.conn = self.https.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def test_missing_key_and_invalid_input_do_not_start_requests(self):
        self.assertTrue(configured())
        for query, language in [("ok", "auto"), ("ok", []), ("", "tr"), (None, "tr"), ("x"*161, "en")]:
            with self.subTest(query=query, language=language), self.assertRaises(ReferenceError):
                search(query, language)
        with self.assertRaises(ReferenceError):
            search("ok", "en", timeout=0)
        os.environ["SERPAPI_API_KEY"] = "  "
        self.assertFalse(configured())
        with self.assertRaisesRegex(ReferenceError, "SERPAPI_API_KEY"):
            search("Ankara", "tr")
        self.https.assert_not_called()

    def test_only_organic_results_from_fixed_endpoint(self):
        row = dict(title="  Çizge", link="https://www.python.org/doc/", snippet="Örnek\n  metin")
        self.response.read.return_value = json.dumps({
            "organic_results": [row, row], "ads": [dict(row, link="https://www.google.com/")],
            "metadata": {"api_key": self.key},
        }).encode()
        result = search("çizge & ağaç", "tr", timeout=4)
        self.assertEqual(result, [dict(title="Çizge", url=row["link"], text="Örnek metin")])
        self.https.assert_called_once_with("serpapi.com", timeout=4)
        method, path = self.conn.request.call_args.args
        self.assertEqual((method, urlsplit(path).path), ("GET", "/search.json"))
        args = parse_qs(urlsplit(path).query)
        self.assertEqual(args["q"], ["çizge & ağaç"])
        self.assertEqual(args["engine"], ["google"])
        self.assertEqual((args["hl"], args["gl"]), (["tr"], ["tr"]))
        self.assertEqual(args["api_key"], [self.key])
        self.conn.close.assert_called_once()

    def test_invalid_links_and_reflected_key_excluded_and_first_eight_kept(self):
        rows = [dict(title="Report", link=url, snippet="Summary") for url in (
            "http://www.python.org", "javascript:alert(1)", "https://127.0.0.1/",
            "https://localhost/", "https://www.python.org/" + self.key)]
        rows.extend([None, {}, dict(title=self.key, link="https://www.python.org/", snippet="Summary")])
        rows.extend(dict(title=str(i), link=f"https://www.python.org/{i}", snippet="x"*1000) for i in range(12))
        self.response.read.return_value = json.dumps({"organic_results": rows}).encode()
        result = search("Report", "en")
        self.assertEqual([r["title"] for r in result], list("01234567"))
        self.assertTrue(all(len(r["text"]) <= 900 for r in result))
        params = parse_qs(urlsplit(self.conn.request.call_args.args[1]).query)
        self.assertEqual((params["hl"], params["gl"]), (["en"], ["us"]))

    def test_empty_organic_results(self):
        self.response.read.return_value = b'{"organic_results":[]}'
        self.assertEqual(search("Report", "en"), [])

    def test_redirect_denied_and_provider_failures_not_exposed(self):
        for status in (301, 302, 401, 403, 429, 500):
            self.response.status = status
            with self.assertRaises(ReferenceError) as raised:
                search("Ankara", "tr")
            self.assertNotIn(self.key, str(raised.exception))
        self.assertEqual(self.conn.request.call_count, 6)
        self.response.read.assert_not_called()

    def test_payload_limit_and_invalid_replies_are_sanitized(self):
        cases = [b"not json", b"null", b'{"organic_results":{}}', b"x"*524289,
                 json.dumps({"error": self.key}).encode(), TimeoutError(self.key), OSError(self.key)]
        self.response.read.side_effect = cases
        for _ in cases:
            with self.assertRaises(ReferenceError) as raised:
                search("Ankara", "tr")
            self.assertNotIn(self.key, str(raised.exception))
        self.assertEqual(self.conn.close.call_count, len(cases))
        self.response.read.assert_called_with(524289)
