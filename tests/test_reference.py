"""Wikipedia transport and selection tests, without making external requests."""
import json
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from izlek.reference import lookup, ReferenceError


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        transport = patch("izlek.reference.HTTPSConnection")
        self.addCleanup(transport.stop)
        self.https = transport.start()
        self.conn = self.https.return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200

    def pages(self, *entries):
        self.response.read.return_value = json.dumps({"query": {"pages": entries}}).encode()

    def test_turkish_request_and_origin_pinned_url(self):
        self.pages({"title": "Diğer", "index": 3, "extract": "Other"},
                   {"title": "Anlam ayrımı", "index": 1, "extract": "Disambiguation",
                    "pageprops": {"disambiguation": ""}},
                   {"title": "Örnek madde", "index": 2, "extract": "Birinci\n  cümle.",
                    "fullurl": "https://example.invalid"})
        result = lookup("Örnek madde nedir?")
        self.assertEqual(result, {"title": "Örnek madde", "text": "Birinci cümle.", "language": "tr",
                                  "url": "https://tr.wikipedia.org/wiki/%C3%96rnek_madde"})
        self.https.assert_called_once_with("tr.wikipedia.org", timeout=8)
        method, path = self.conn.request.call_args.args
        self.assertEqual((method, urlsplit(path).path), ("GET", "/w/api.php"))
        self.assertEqual(parse_qs(urlsplit(path).query)["gsrsearch"], ["Örnek madde"])
        self.conn.close.assert_called_once()

    def test_english_and_length_bound(self):
        self.pages({"title": "A & B", "extract": "a" * 2000})
        result = lookup("What is A & B?", "en")
        self.assertEqual(len(result["text"]), 1800)
        self.assertEqual(result["url"], "https://en.wikipedia.org/wiki/A_%26_B")
        query = parse_qs(urlsplit(self.conn.request.call_args.args[1]).query)
        self.assertEqual(query["gsrsearch"], ["A & B"])
        self.assertEqual(query["gsrlimit"], ["3"])
        self.assertLessEqual(int(query["exchars"][0]), 1200)

    def test_invalid_input_never_opens_connection(self):
        for value in [None, [], "  ", "?", "x"*161, "foo@bar.test", "example\ntext", "https://test.org"]:
            with self.subTest(value=value), self.assertRaises(ReferenceError):
                lookup(value)
        for language in (None, [], "example.invalid", "fr"):
            with self.subTest(language=language), self.assertRaises(ReferenceError):
                lookup("Test", language)
        self.https.assert_not_called()

    def test_no_matches_and_unusable_results(self):
        for payload in [b'{"batchcomplete":true}', b'{"query":{"pages":[]}}',
                        b'{"query":{"pages":[{"title":"Test","extract":""}]}}']:
            self.response.read.return_value = payload
            with self.assertRaisesRegex(ReferenceError, "bulunamadı"):
                lookup("Test")

    def test_auto_uses_verified_english_section_only_after_unrelated_turkish_lead(self):
        def response(title, text):
            return json.dumps({"query": {"pages": [{"title": title, "extract": text}]}}).encode()

        self.response.read.side_effect = [
            response("Bisiklet", "Alakasız bir giriş paragrafı"),
            response("Sorting", "Overview of sorting methods."),
            response("Sorting", "Intro\n=== Insertion algorithm ===\nMove each element in turn."
                                "\n=== Another section ===\nUnrelated content."),
        ]
        result = lookup("Insertion algoritması nedir?", "auto")
        self.assertEqual(result["language"], "en")
        self.assertEqual(result["title"], "Sorting")
        self.assertEqual(result["url"], "https://en.wikipedia.org/wiki/Sorting#Insertion_algorithm")
        self.assertEqual(result["section"], "Insertion algorithm")
        self.assertEqual(result["text"], "Insertion algorithm Move each element in turn.")
        self.assertEqual([call.args[0] for call in self.https.call_args_list],
                         ["tr.wikipedia.org", "en.wikipedia.org", "en.wikipedia.org"])
        query = parse_qs(urlsplit(self.conn.request.call_args_list[1].args[1]).query)
        self.assertEqual(query["gsrsearch"], ["Insertion algorithm"])

    def test_adjacent_typo_can_use_alternative_search_without_unrelated_hits(self):
        self.response.read.side_effect = [
            b'{"batchcomplete":true}',
            b'{"query":{"pages":[{"title":"Merge algorithm","extract":"Plain text."}]}}',
        ]
        self.assertEqual(lookup("Megre algorithm", "en")["title"], "Merge algorithm")
        self.assertEqual(self.conn.request.call_count, 2)

    def test_unrelated_hit_is_rejected_even_when_search_succeeded(self):
        self.pages({"title": "Nearly related", "extract": "Study about a different algorithm."})
        with self.assertRaisesRegex(ReferenceError, "bulunamadı"):
            lookup("Example algorithm", "en")

    def test_only_one_request_on_redirect_or_failure(self):
        for status in [302, 403, 429, 500]:
            with self.subTest(status=status), self.assertRaises(ReferenceError):
                self.response.status = status
                lookup("Test")
        self.assertEqual(self.conn.request.call_count, 4)
        self.response.read.assert_not_called()

    def test_invalid_response_or_timeout_is_sanitized(self):
        self.response.read.side_effect = [b"null", b"<secret>", b'{"error":"secret"}',
                                          b"a"*135000, TimeoutError("secret"), OSError("secret")]
        for _ in range(6):
            with self.assertRaises(ReferenceError) as caught:
                lookup("Test")
            self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(self.conn.close.call_count, 6)
