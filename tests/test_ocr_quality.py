import unittest

from izlek.extract import _credible, _tsv_text


class OCRQualityTests(unittest.TestCase):
    def test_weak_recognition_does_not_supply_evidence(self):
        for text, confidence in [("", 95), ("e", 73), ("---", 97), ("x\nx\ne\n1\n2", 69),
                                 ("nonsense page", 22), ("£ * !", 95), ("21", 91),
                                 ("x x x x x x x x x x word", 64)]:
            with self.subTest(text=text):
                self.assertFalse(_credible(text, confidence))
        self.assertTrue(_credible("B3", 95))
        self.assertTrue(_credible("Ders saati 11.30", 86))

    def test_command_line_reassembles_words_and_lines(self):
        header = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        rows = ("5\t1\t1\t1\t1\t1\t50\t4\t52\t23\t95.3\tKayıt\n"
                "5\t1\t1\t1\t1\t2\t105\t4\t52\t23\t96.1\tkodu\n"
                "5\t1\t1\t1\t2\t1\t50\t28\t57\t21\t87.6\tAK-129\n")
        self.assertEqual(_tsv_text(header + rows), "Kayıt kodu\nAK-129")
        self.assertFalse(_tsv_text(header + rows.replace("95.3", "5.1").replace("96.1", "11")))
        self.assertFalse(_tsv_text(header))

    def test_tsv_is_not_returned_as_plain_text(self):
        result = _tsv_text("level\tpage_num\n1\t0\n")
        self.assertEqual(result, "")
