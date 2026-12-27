"""Offline tests for the opt-in search result reader."""
from email.message import Message
import socket
from threading import Event
from time import monotonic
import unittest
from unittest.mock import patch

from izlek.page_reader import read_passage, safe_url


def address(ip):
    if ":" in ip:
        return socket.AF_INET6, socket.SOCK_STREAM, 6, "", (ip, 443, 0, 0)
    return socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 443)


class PageReaderTests(unittest.TestCase):
    url = "https://www.example.org/özet?q=a+b#part"

    def setUp(self):
        def stub(name):
            return self.enterContext(patch("izlek.page_reader." + name))

        self.resolve = stub("socket.getaddrinfo")
        self.resolve.return_value = [address("93.184.216.34")]
        self.sock = stub("socket.socket").return_value.__enter__.return_value
        self.context = stub("ssl.create_default_context").return_value
        self.conn = stub("HTTPSConnection").return_value
        self.response = self.conn.getresponse.return_value.__enter__.return_value
        self.response.status = 200
        self.response.headers = Message()
        self.response.headers["Content-Type"] = "text/html; charset=UTF-8"
        self.response.read.return_value = b"<p>An example of a detailed paragraph with enough content.</p>"

    def test_link_validation_is_offline(self):
        for link in (self.url, "http://example.org:80/", "https://EXAMPLE.ORG:443/",
                     "https://xn--e1afmkfd.xn--p1ai/page"):
            self.assertTrue(safe_url(link), link)
        for link in (None, "", [], "data:text/plain,hello", "javascript:alert(0)", "//example.org",
                     "https://user:password@example.org", "https://example.org@localhost",
                     "https://127.0.0.1", "https://[::1]", "https://2130706433", "https://127.1",
                     "https://0x7f.0x01", "https://[bad", "https://example%2eorg",
                     "https://.example.org", "http://example.org:443", "https://example.org:80",
                     "https://example.org:other", "http://gateway.local", "https://www.internal",
                     "https://printer.home.arpa", "https://example.org/\t", "https://example.org\\x",
                     "https://example.org/" + "a"*2048):
            self.assertFalse(safe_url(link), link)
            self.assertEqual(read_passage(link, "example"), "")
        self.assertEqual(read_passage("http://example.org", "example"), "")
        self.resolve.assert_not_called()

    def test_private_reserved_or_mixed_addresses_are_never_connected(self):
        for ip in ("127.0.0.1", "10.0.0.1", "100.64.0.1", "172.16.0.1", "192.168.0.1",
                   "169.254.169.254", "168.63.129.16", "192.0.2.1", "224.0.0.1", "240.0.0.1",
                   "::1", "fe80::1", "fc00::1", "ff02::1", "::ffff:127.0.0.1",
                   "2002:7f00:1::1", "64:ff9b::7f00:1"):
            with self.subTest(ip=ip):
                self.resolve.return_value = [address("93.184.216.34"), address(ip)]
                self.assertEqual(read_passage(self.url, "example"), "")
        self.sock.connect.assert_not_called()
        self.conn.request.assert_not_called()

    def test_pinned_socket_tls_host_and_no_fragment_or_other_requests(self):
        self.response.read.return_value = (
            "<nav><p>Example at the university, but in a menu.</p></nav>"
            "<script>Example at the university, in JavaScript.</script>"
            "<p>Another example in a less relevant paragraph.</p>"
            "<p>Example at the <b>university</b> &amp; its library.</p>"
            "<img src='https://other.org/track'>"
        ).encode()
        self.assertEqual(read_passage(self.url, "example university"),
                         "Example at the university & its library.")
        self.resolve.assert_called_once_with("www.example.org.", 443, type=socket.SOCK_STREAM)
        self.sock.connect.assert_called_once_with(("93.184.216.34", 443))
        self.context.wrap_socket.assert_called_once_with(self.sock, server_hostname="www.example.org")
        self.assertEqual(self.conn.request.call_count, 1)
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/%C3%B6zet?q=a+b"))
        self.response.read.assert_called_once_with(512 * 1024)
        self.conn.close.assert_called_once()

    def test_turkish_charset_and_output_bound(self):
        self.response.headers.replace_header("Content-Type", "text/html; charset=windows-1254")
        self.response.read.return_value = ("<p>İzmir tarihi " + "öğrenci " * 200 + "</p>").encode("cp1254")
        output = read_passage(self.url, "izmir")
        self.assertTrue(output.startswith("İzmir tarihi öğrenci"))
        self.assertLessEqual(len(output), 950)
        self.assertEqual(read_passage(self.url, "unrelated"), "")
        self.response.read.return_value = b"<p>Example describes a procedure for sorting inputs.</p>"
        self.assertIn("Example", read_passage(self.url, "Exmaple konusu"))

    def test_redirects_bad_content_and_errors_do_not_produce_text(self):
        for status in (301, 302, 307, 403, 500):
            self.response.status = status
            self.assertEqual(read_passage(self.url, "example"), "")
        self.response.status = 200
        self.response.headers.replace_header("Content-Type", "image/png")
        self.assertEqual(read_passage(self.url, "example"), "")
        self.response.headers.replace_header("Content-Type", "text/html")
        self.response.headers["Content-Encoding"] = "gzip"
        self.assertEqual(read_passage(self.url, "example"), "")
        self.response.read.assert_not_called()
        self.context.wrap_socket.side_effect = OSError("bad certificate")
        self.assertEqual(read_passage(self.url, "example"), "")
        self.resolve.side_effect = socket.gaierror()
        self.assertEqual(read_passage(self.url, "example"), "")

    def test_timeout_bounds_slow_dns(self):
        done = Event()
        self.resolve.side_effect = lambda *args, **kwargs: done.wait(2) and []
        start = monotonic()
        try:
            self.assertEqual(read_passage(self.url, "example", timeout=0.03), "")
            self.assertLess(monotonic() - start, 1)
        finally:
            done.set()
        self.sock.connect.assert_not_called()
