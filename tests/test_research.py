"""Wide search, disclosure, optional provider and evidence tests without network access."""
import os
import unittest
from unittest.mock import patch
from urllib.parse import quote

from izlek import research
from izlek.ollama import ModelError
from izlek.reference import ReferenceError
from izlek.web import create_app
if __package__:
    from .test_knowledge import FreeChat
else:
    from test_knowledge import FreeChat

ROW = dict(url="https://www.python.org/doc/", title="Python tutorial", text="Python basics")
NEWS = b"""<rss><channel>
<item><title>Python update</title><link>https://news.google.com/rss/articles/a</link>
<source>Source A</source><pubDate>Mon, 14 Dec 2026 08:30:00 GMT</pubDate></item>
<item><title>Python tutorial</title><link>https://news.google.com/rss/articles/b</link>
<source>Source B</source><pubDate>Tue, 15 Dec 2026 08:30:00 GMT</pubDate></item>
<item><title>Python duplicate</title><link>https://evil.org/b</link><source>C</source></item>
</channel></rss>"""


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.get = self.enterContext(patch("izlek.research._get"))
        self.wiki = self.enterContext(patch("izlek.reference.lookup", return_value=dict(ROW, language="tr")))
        self.page = self.enterContext(patch("izlek.page_reader.read_passage", return_value=""))
        self.google = self.enterContext(patch("izlek.google_search.search", return_value=[ROW]))
        self.llm = FreeChat()
        self.client = create_app(llm=self.llm).test_client()

    def post(self, key=None, **fields):
        body = dict(mode="web", question="Yalnızca yerel olan soru",
                    web_provider="wide", web_topic="Python", web_confirmed=True)
        headers = {"X-Izlek": "1"}
        if key:
            headers["X-Izlek-Search-Key"] = key
        return self.client.post("/api/ask", headers=headers, json={**body, **fields})

    def test_search_parser_and_links(self):
        redirect = "//duckduckgo.com/l/?uddg=" + quote(ROW["url"], safe="") + "&amp;rut=ignored"
        urls = [redirect, "https://python.org/duplicate", "javascript:alert(0)",
                "https://localhost/", "https://docs.example.org/start/"]
        self.get.return_value = "".join(
            f"<a class='result-link' href='{u}'><b>Python</b> &amp; examples</a>"
            "<td class='result-snippet'>An <strong>example</strong> result</td>" for u in urls).encode()
        results = research.search("Python", "tr", "wide")
        self.assertEqual([r["url"] for r in results], [ROW["url"], urls[-1]])
        self.assertEqual(results[0]["title"], "Python & examples")
        self.assertEqual(results[0]["text"], "An example result")
        self.assertEqual(results[0]["kind"], "snippet")
        self.assertEqual(self.page.call_count, 2)

    def test_multiple_sources_and_private_context(self):
        data = [dict(ROW, url=f"https://domain{i}.org/") for i in range(6)]
        self.page.return_value = "A detailed Python article. " * 5
        with patch("izlek.research._duck",return_value=data) as search:
            r = self.post(history=[dict(question="Özel geçmiş",answer="Yanıt")]).json
        search.assert_called_once_with("Python")
        self.google.assert_not_called()
        self.assertEqual(self.page.call_count, 3)
        self.assertEqual(len(r["references"]), 3)
        self.assertEqual(r["references"][0]["kind"], "page")
        self.assertNotIn("text",r["references"][0])
        self.assertFalse(r["supported"])
        self.assertEqual(r["sources"], [])
        self.assertIn("Özel geçmiş",self.llm.prompts[0][1])
        self.assertIn("A detailed Python article",self.llm.prompts[0][1])

    def test_news_headlines_only(self):
        self.get.return_value = NEWS
        results = research.search("Python", "tr", "news")
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["date"], "2026-12-15")
        self.assertEqual(results[0]["publisher"], "Source B")
        self.assertEqual(results[0]["kind"], "headline")
        self.assertEqual(self.get.call_args.args[0], "news.google.com")
        self.page.assert_not_called()

    def test_model_error_keeps_successful_search_results(self):
        with patch.object(self.llm, "chat", side_effect=ModelError("Yanıt çok uzun.")):
            result = self.post(web_provider="google").json
        self.assertTrue(result["search_only"])
        self.assertFalse(result["supported"])
        self.assertIn("Yanıt çok uzun", result["answer"])
        self.assertEqual(result["references"][0]["url"], ROW["url"])

    def test_english_definition_uses_multiple_search_results(self):
        self.google.return_value = [
            dict(ROW, title="Python - Tutorial", text="Python is a language for programming and automation."),
            dict(title="Python basics",url="https://docs.example.org/", text="An introduction to the language."),
        ]
        result = self.post(question="Python nedir?", web_provider="google").json
        self.assertTrue(result["original"])
        self.assertEqual(len(self.llm.prompts), 2)
        self.assertIn("for programming", self.llm.prompts[0][1])
        self.assertIn("An introduction", self.llm.prompts[0][1])

    def test_news_rejects_nonmatching_and_malformed_data(self):
        for value in (NEWS, b"<bad", b'<!DOCTYPE foo><rss/>'):
            self.get.return_value = value
            with self.assertRaises(ReferenceError):
                research.search("Unrelated topic", "en", "news")
        self.wiki.assert_not_called()

    def test_wide_discloses_actual_fallback_service(self):
        self.get.side_effect = [ReferenceError("unavailable"), NEWS]
        result = self.post().json
        self.assertEqual(result["reference"]["engine"], "Google Haberler")
        self.wiki.assert_not_called()
        self.get.side_effect = ReferenceError("unavailable")
        self.assertEqual(self.post().json["reference"]["engine"], "Vikipedi")
        self.wiki.side_effect = ReferenceError("unavailable")
        self.assertEqual(self.post().status_code, 422)

    def test_google_key_is_not_forwarded_to_model_or_reused(self):
        with patch.dict(os.environ, SERPAPI_API_KEY=""):
            r = self.post("oneTimeKey", web_provider="google")
            self.assertEqual(r.status_code,200)
            self.google.assert_called_once_with("Python", "tr", api_key="oneTimeKey")
            self.assertNotIn("oneTimeKey",str(self.llm.prompts))
            self.assertNotIn("oneTimeKey",r.get_data(as_text=True))
            self.assertFalse(self.client.get("/api/documents").json["google_configured"])
            self.post(web_provider="google")
            self.assertIsNone(self.google.call_args.kwargs["api_key"])
        self.get.assert_not_called()

    def test_missing_confirmation_invalid_source_or_wrong_mode_never_search(self):
        for data in (dict(mode="document"),dict(mode="general"),dict(web_provider=[]),
                     dict(web_provider="unsupported"),dict(key="private"),
                     dict(web_provider="google", web_confirmed=False)):
            self.assertEqual(self.post(**data).status_code,400)
        for text in ("https://localhost", "one@example.org", "x"*200):
            self.assertEqual(self.post(web_topic=text).status_code,422)
        self.get.assert_not_called()
        self.wiki.assert_not_called()
        self.google.assert_not_called()
        self.page.assert_not_called()
        self.assertFalse(self.llm.prompts)

    def test_selected_engine_never_switches_to_another_service(self):
        self.google.side_effect = ReferenceError("Hizmet yanıt vermedi.")
        r = self.post(web_provider="google")
        self.assertEqual(r.status_code,422)
        self.get.assert_not_called()
        self.wiki.assert_not_called()
        self.assertFalse(self.llm.prompts)

    def test_no_provider_on_legacy_request_only_contacts_wikipedia(self):
        r = self.client.post("/api/ask", headers={"X-Izlek":"1"},
            json=dict(question="Python?",web_topic="Python",mode="web",web_confirmed=True))
        self.assertEqual(r.status_code,200)
        self.wiki.assert_called_once_with("Python","auto")
        self.get.assert_not_called()
        self.google.assert_not_called()


class TransportTests(unittest.TestCase):
    def test_get_errors_are_bounded(self):
        with patch("izlek.research.HTTPSConnection") as conn:
            res = conn.return_value.getresponse.return_value
            res.status = 200
            res.read.return_value = b"x" * (research._LIMIT + 1)
            with self.assertRaises(ReferenceError):
                research._duck("Python")
            res.read.assert_called_once_with(research._LIMIT+1)
            for status in (301, 403, 429, 503):
                res.status = status
                with self.assertRaises(ReferenceError):
                    research._duck("Python")
            self.assertEqual(conn.return_value.close.call_count, 5)
