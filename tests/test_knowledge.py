"""Strict document mode and opt-in model / web explanations."""
import unittest
from unittest.mock import patch

from izlek.web import create_app
from izlek.ollama import Ollama, ModelError
from izlek.reference import ReferenceError
if __package__:
    from .fake_ollama import FakeOllama
else:
    from fake_ollama import FakeOllama

WRITE = {"X-Izlek": "1"}
ARTICLE = dict(title="Ankara", language="tr", text="Ankara Türkiye'nin başkentidir.",
               url="https://tr.wikipedia.org/wiki/Ankara")


class FreeChat(FakeOllama):
    def chat(self, system, prompt):
        self.prompts.append((system, prompt))
        return "Serbest model cevabı."


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.llm = FreeChat()
        self.client = create_app(llm=self.llm).test_client()
        self.patch = patch("izlek.reference.lookup", return_value=ARTICLE)
        self.search = self.patch.start()
        self.addCleanup(self.patch.stop)

    def ask(self, question="Konu nedir?", **kwargs):
        return self.client.post("/api/ask", headers=WRITE, json=dict(question=question, **kwargs))

    def test_unchanged_strict_mode(self):
        self.assertEqual(self.ask().status_code, 409)
        self.client.post("/api/example", headers=WRITE)
        r = self.ask("Bütçe nedir?").json
        self.assertEqual(r["mode"], "document")
        self.assertFalse(r["supported"])
        self.assertNotIn("Serbest", r["answer"])
        self.search.assert_not_called()

    def test_general_works_without_any_upload(self):
        r = self.ask("What is an algorithm?", mode="general").json
        self.assertEqual(r["answer"], "Serbest model cevabı.")
        self.assertFalse(r["supported"])
        self.assertEqual(r["sources"], [])
        self.assertEqual(r["context"], [])
        self.assertFalse(self.llm.batches)
        self.assertIn("English",self.llm.prompts[0][0])
        self.search.assert_not_called()

    def test_document_is_local_context_not_proof(self):
        self.client.post("/api/example", headers=WRITE)
        r=self.ask(mode="general").json
        self.assertFalse(r["supported"])
        self.assertTrue(r["context"])
        self.assertIn("Atölye", self.llm.prompts[0][1])
        self.assertIsNone(r["reference"])
        self.search.assert_not_called()

    def test_web_without_confirmation_or_mixed_mode_rejected(self):
        for payload in [dict(mode="unknown"),dict(mode=[]), dict(mode="web"),
                        dict(mode="general",web_topic="Ankara"),
                        dict(mode="web",web_topic="Ankara",web_confirmed=1),
                        dict(mode="web",web_topic="",web_confirmed=True),
                        dict(mode="web",web_topic="Ankara",web_confirmed="true")]:
            with self.subTest(payload=payload):
                self.assertEqual(self.ask(**payload).status_code,400)
        self.search.assert_not_called()

    def test_only_confirmed_topic_leaves_the_app(self):
        self.client.post("/api/example",headers=WRITE)
        result=self.ask("Özel soru?", mode="web", web_topic="Ankara", web_confirmed=True,
                        history=[dict(question="Özel geçmiş",answer="test")]).json
        self.search.assert_called_once_with("Ankara", "auto")
        self.assertEqual(result["reference"]["url"], ARTICLE["url"])
        self.assertNotIn("text",result["reference"])
        self.assertIn(ARTICLE["text"], self.llm.prompts[0][1])
        self.assertIn("Özel geçmiş",self.llm.prompts[0][1])
        self.assertEqual(result["sources"], [])

    def test_does_not_substitute_a_web_result_when_network_fails(self):
        self.search.side_effect = ReferenceError("Vikipedi çevrimdışı.")
        response=self.ask(mode="web",web_topic="Ankara",web_confirmed=True)
        self.assertEqual(response.status_code,422)
        self.assertFalse(self.llm.prompts)

    def test_definition_uses_matching_english_section_then_local_translation(self):
        self.search.return_value = dict(ARTICLE, language="en", title="Sorting", section="Merge algorithm")
        with patch.object(self.llm, "chat", side_effect=["A short definition.", "Kısa tanım."]) as chat:
            r = self.ask("Megre algoritması nedir?", mode="web", web_topic="Megre algoritması",
                         web_confirmed=True).json
        self.assertIn("What is Merge algorithm?", chat.call_args_list[0].args[1])
        self.assertEqual(chat.call_args_list[1].args[1], "A short definition.")
        self.assertEqual(r["original"], "A short definition.")
        self.assertEqual(r["answer"], "Kısa tanım.")
        self.assertEqual(r["reference"]["section"], "Merge algorithm")
        self.assertFalse(r["supported"])
        self.search.assert_called_once()

    def test_edited_topic_does_not_replace_question(self):
        self.search.return_value = dict(ARTICLE, language="en")
        r = self.ask("Bu yöntemin avantajı nedir?", mode="web", web_topic="Ankara",
                     web_confirmed=True).json
        self.assertIsNone(r["original"])
        self.assertIn("Bu yöntemin avantajı nedir?", self.llm.prompts[0][1])

    def test_remove_only_consecutive_identical_sentences(self):
        with patch.object(self.llm, "chat", return_value="Bir. İki. İki. İki.\nBir."):
            self.assertEqual(self.ask(mode="general").json["answer"], "Bir. İki.\nBir.")

    def test_wrong_document_scope_blocks_model_and_web(self):
        r=self.ask(mode="web",document_id="unknown",web_topic="Ankara",web_confirmed=True)
        self.assertEqual(r.status_code,404)
        self.search.assert_not_called()

    def test_free_chat_transport(self):
        llm=Ollama()
        with patch.object(llm,"_call",return_value={"message":{"content":"One. Two"},"done_reason":"length"}) as call:
            self.assertEqual(llm.chat("system","question"),"One.")
            self.assertNotIn("format",call.call_args.args[1])
        for response in ({}, {"message":{}},{"message":{"content":None}}):
            with patch.object(llm,"_call",return_value=response), self.assertRaises(ModelError):
                llm.chat("system","question")
