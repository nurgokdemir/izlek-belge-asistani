"""Minimal, proxy-free local Ollama transport. No pull or external inference."""
from __future__ import annotations

from http.client import HTTPConnection, HTTPException
import json
import math
import os
import re

MODEL = "qwen2.5:1.5b"
EMBEDDING = "nomic-embed-text"
MAX_RESPONSE = 4 * 1024 * 1024


class ModelError(RuntimeError):
    """User-facing error, never include a prompt, a document or a server body."""


class Ollama:
    def __init__(self):
        # Docker Compose uses an internal service named ollama, never a user URL.
        self.host = "ollama" if os.environ.get("IZLEK_COMPOSE") == "1" else "127.0.0.1"
        self.port = 11434
        self.model = os.environ.get("IZLEK_CHAT_MODEL", MODEL).strip()
        self.embedding = EMBEDDING
        # A small mobile GPU can fail during model warmup. Keep both resident
        # on CPU by default, or allow Ollama to choose using IZLEK_DEVICE=auto.
        self.options = {} if os.environ.get("IZLEK_DEVICE") == "auto" else {"num_gpu": 0}
        if not re.fullmatch(r"[a-zA-Z0-9._-]+(?::[a-zA-Z0-9._-]+)?", self.model) or "cloud" in self.model.lower():
            raise ValueError("Yalnızca yerel Ollama model adı kabul edilir.")

    def _call(self, path, data=None, timeout=120):
        conn = HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            body = None if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
            conn.request("GET" if body is None else "POST", "/api/" + path, body,
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status == 404:
                raise ModelError("Ollama modeli bulunamadı. Kurulum komutlarını Nasıl çalışır bölümünde kontrol edin.")
            if response.status != 200:
                raise ModelError(f"Ollama isteği tamamlayamadı (HTTP {response.status}). Modeli ve boş belleği kontrol edin.")
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise ModelError("Ollama yanıtı boyut sınırını aştı.")
            obj = json.loads(raw)
            if not isinstance(obj, dict) or "error" in obj:
                raise ModelError("Ollama beklenen yanıtı vermedi.")
            return obj
        except TimeoutError as exc:
            raise ModelError("Yerel model zaman aşımına uğradı. Biraz sonra tekrar deneyin.") from exc
        except (ValueError, HTTPException, OSError) as exc:
            raise ModelError("Ollama’ya bağlanılamadı. Ollama’yı açıp bağlantıyı yeniden kontrol edin.") from exc
        finally:
            conn.close()

    def status(self):
        state = dict(ready=False, model=self.model, embedding=self.embedding, compose=self.host == "ollama")
        try:
            models = self._call("tags", timeout=12).get("models", [])
            installed = {str(m.get("name", "")).removesuffix(":latest")
                         for m in models if isinstance(m, dict) and not m.get("remote_host")}
            missing = [name for name in (self.model, self.embedding)
                       if name.removesuffix(":latest") not in installed]
            if missing:
                return {**state, "message": "Eksik model — " + ", ".join(missing)}
            return {**state, "ready": True, "message": "Ollama bağlı. İki model de kurulu."}
        except ModelError as exc:
            return {**state, "message": str(exc)}

    def embed(self, texts):
        response = self._call("embed", {"model": self.embedding, "input": texts,
                                         "truncate": False, "keep_alive": "10m", "options": self.options})
        rows = response.get("embeddings")
        if (not isinstance(rows, list) or len(rows) != len(texts)
                or any(not isinstance(row, list) or len(row) != 768 or not all(
                    isinstance(v, (int, float)) and math.isfinite(v) for v in row) for row in rows)):
            raise ModelError("Ollama geçerli belge vektörleri üretmedi.")
        return rows

    def _chat(self, system, prompt, schema=None):
        body = {
            "model": self.model, "stream": False, "keep_alive": "10m",
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "options": {**self.options, "temperature": 0, "seed": 42, "num_ctx": 4096, "num_predict": 240},
        }
        if schema is not None:
            body["format"] = schema
        return self._call("chat", body, timeout=150)

    def chat(self, system, prompt):
        """Free-form local chat. Keep only complete sentences if the model hits its limit."""
        response = self._chat(system, prompt)
        message = response.get("message")
        text = message.get("content") if isinstance(message, dict) else None
        if not isinstance(text, str) or not text.strip():
            raise ModelError("Model bir açıklama üretmedi. Soruyu farklı bir şekilde yazın.")
        if response.get("done_reason") == "length":
            ends = list(re.finditer(r"(?<!\d)[.!?](?=\s|$)", text))
            if not ends:
                raise ModelError("Yanıt çok uzun. Konuyu daraltıp tekrar deneyin.")
            text = text[:ends[-1].end()]
        return text.strip()

    def generate(self, system, prompt, schema):
        response = self._chat(system, prompt, schema)
        try:
            if response.get("done_reason") == "length":
                raise ModelError("Yanıt uzunluk sınırını aştı. Daha kısa bir soru deneyin.")
            result = json.loads(response["message"]["content"])
            if not isinstance(result, dict):
                raise ValueError()
            return result
        except (KeyError, TypeError, ValueError) as exc:
            raise ModelError("Modelden doğrulanabilir bir yanıt alınamadı. Yeniden deneyin.") from exc
