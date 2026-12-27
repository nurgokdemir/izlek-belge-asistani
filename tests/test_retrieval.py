"""Hybrid ranking and source integrity tests. No model or network is needed."""
from dataclasses import FrozenInstanceError
from types import SimpleNamespace
import unittest

from izlek.retrieval import BATCH_SIZE, CHUNK_SIZE, build_index, retrieve


class Embeddings:
    """Predictable semantic directions independent of language and vector magnitude."""

    def __init__(self):
        self.calls = []

    def __call__(self, texts):
        self.calls.append(texts)
        rows = []
        for text in texts:
            if "bütçem" in text or "admission" in text:
                rows.append([1., 0.])
            elif "konum" in text or "address" in text:
                rows.append([0., 1.])
            else:
                rows.append([20., 20.])
        return rows


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.embed = Embeddings()

    def doc(self, key, *texts):
        pages = [dict(page=i, text=text, method="text") for i, text in enumerate(texts, 1)]
        return SimpleNamespace(id=key, name=key + ".pdf", pages=pages,
                               index=build_index(pages, self.embed))

    def test_dense_match_needs_no_shared_word_and_index_reused(self):
        doc = self.doc("report", "address London", "other", "admission £55")
        for _ in range(2):
            hits = retrieve("bütçem yeter mi?", {doc.id: doc}, self.embed, limit=1)
            self.assertEqual(hits, [dict(document_id="report", name="report.pdf", page=3,
                                         method="text", quote="admission £55")])
        self.assertEqual(len(self.embed.calls), 3)
        self.assertTrue(all(s.startswith("search_document: ") for s in self.embed.calls[0]))
        self.assertEqual(self.embed.calls[1], ["search_query: bütçem yeter mi?"])
        self.assertEqual(doc.index.nbytes, 3 * 2 * 4)
        self.assertFalse(doc.index.matrix().flags.writeable)
        with self.assertRaises(FrozenInstanceError):
            doc.index.chunks = ()

    def test_equal_embeddings_allow_turkish_suffixes_and_identifier_search(self):
        doc = self.doc("shop", "Sandalye | HK-440 | 20 TL", "kütüphaneler saat 10'da açılır.",
                       "Bilet | HK-445 | 90 TL")
        for q, n in (("KÜTÜPHANENİN açılışı?", 2), ("HK-445", 3)):
            with self.subTest(q=q):
                self.assertEqual(retrieve(q, {doc.id: doc}, self.embed, limit=1)[0]["page"], n)

    def test_small_inputs_reconstruct_full_original_pages_without_overlap(self):
        text = "Paylaşılan rapor. " * 103
        doc = self.doc("a", text, "Öğrenci bileti | 250 TL")
        self.assertGreater(len(doc.index), 2)
        hits = retrieve("Öğrenci bileti?", {"a": doc}, self.embed)
        self.assertEqual([x["quote"] for x in hits], [doc.pages[1]["text"], text])

    def test_batched_unbroken_text_covers_tail_and_never_crosses_pages(self):
        doc = self.doc("a", "x" * 20_000 + "z", "  \n", "Second page.")
        self.assertGreater(len(self.embed.calls), 1)
        self.assertLessEqual(max(map(len, self.embed.calls)), BATCH_SIZE)
        cursor = 0
        for chunk in doc.index.chunks[:-1]:
            self.assertEqual(chunk.page_index, 0)
            self.assertLessEqual(chunk.end - chunk.start, CHUNK_SIZE)
            self.assertLessEqual(chunk.start, cursor)
            self.assertGreater(chunk.end, cursor)
            cursor = chunk.end
        self.assertEqual(cursor, 20_001)
        self.assertEqual(doc.index.chunks[-1].page_index, 2)

    def test_empty_and_tiny_image_documents(self):
        empty = self.doc("blank", "", "  \n")
        self.assertEqual(retrieve("question", {"blank": empty}, self.embed), [])
        self.assertEqual(self.embed.calls, [])
        pages = [dict(page=1, text="0", kind="digit", method="ocr")]
        image = SimpleNamespace(id="d", name="d.png", pages=pages,
                                index=build_index(pages, self.embed))
        hits = retrieve("rakam?", {"d": image, "blank": empty}, self.embed)
        self.assertEqual(hits, [dict(document_id="d", name="d.png", page=1,
                                     method="ocr", kind="digit", quote="0")])

    def test_scoped_history_guides_ranking_without_becoming_evidence(self):
        doc = self.doc("one", "address London", "admission £55")
        hits = retrieve("Ya diğeri?", {"one": doc}, self.embed, limit=1,
                        history=[dict(question="bütçem yeter mi?", answer="EXTERNAL")])
        self.assertEqual(hits[0]["quote"], "admission £55")
        self.assertNotIn("EXTERNAL", self.embed.calls[-1][0])

    def test_summary_diversifies_documents_and_pages(self):
        docs = {"a": self.doc("a", "admission " * 220, "admission rules."),
                "b": self.doc("b", "address Ankara")}
        hits = retrieve("Summarize admission", docs, self.embed)
        self.assertEqual(len(hits), 3)
        self.assertEqual(len({(x["document_id"], x["page"]) for x in hits}), 3)
        self.assertLessEqual(sum(len(x["quote"]) for x in hits), 2500)

    def test_topic_includes_opening_and_drops_unrelated_history(self):
        doc = self.doc("report", "Başlık\n" + "Giriş paragrafı. " * 98, "admission £55")
        hits = retrieve("Bu belge neyle alakalı?", {doc.id: doc}, self.embed, limit=1,
                        history=[dict(question="admission", answer="£55")])
        self.assertTrue(hits[0]["quote"].startswith("Başlık"))
        self.assertNotIn("admission", self.embed.calls[-1][0])

    def test_table_cell_and_page_survive_clipping(self):
        row = "Çilekli | Bireysel | 37 TL"
        text = "Ürün | Tip | Fiyat\n" + "Portakal | Standart | 28 TL\n" * 18 + row
        doc = self.doc("a", text)
        hits = retrieve("Çilekli?", {"a": doc}, self.embed, budget=32)
        self.assertEqual(hits[0]["quote"], row)
        self.assertIn(hits[0]["quote"], text)
        self.assertEqual(retrieve("test", {"a": doc}, self.embed, budget=0), [])

    def test_compact_table_keeps_its_header_across_a_boundary(self):
        table = "Ürün | Fiyat\n" + "Şeftalili | 18 TL\n" * 8 + "Çilekli | 37 TL"
        text = "a" * 589 + "\n" + table + "\n" + "b" * 2700
        doc = self.doc("list", text)
        hits = retrieve("Çilekli?", {"list": doc}, self.embed, limit=1)
        self.assertIn(table, hits[0]["quote"])
        self.assertIn(hits[0]["quote"], text)

    def test_invalid_vectors_fail_before_ranking(self):
        for broken in ([], [[float("nan")]], [[0., 0.]], [[1.], [2.]]):
            with self.subTest(vectors=broken), self.assertRaises(ValueError):
                build_index([dict(text="Metin")], lambda _: broken)
