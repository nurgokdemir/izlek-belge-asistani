"""Browser UI and same-origin JSON API. The server is meant for loopback use."""
from __future__ import annotations

from time import perf_counter
from hashlib import sha256
import secrets
import unicodedata
from urllib.parse import unquote

from flask import Flask, Response, abort, jsonify, request, session
from werkzeug.exceptions import HTTPException

from . import ROOT
from .extract import ExtractionError, MAX_BYTES, extract, ocr_ready, preview
from .grounded import answer
from . import google_search, research
from .knowledge import explain
from .reference import ReferenceError
from .ollama import ModelError, Ollama
from .retrieval import build_index, retrieve
from .store import CapacityError, Store


def safe_name(raw):
    name = unicodedata.normalize("NFC", unquote(raw)).replace("\\", "/").split("/")[-1]
    name = "".join(c for c in name if not unicodedata.category(c).startswith("C")).strip()
    if not name or len(name) > 180:
        abort(400, "Dosya adı 1 ile 180 karakter arasında olmalı.")
    return name


def create_app(store=None, *, llm=None):
    llm = Ollama() if llm is None else llm
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(32), SESSION_COOKIE_NAME="izlek",
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Strict",
                      TRUSTED_HOSTS=["127.0.0.1", "localhost", "[::1]"], MAX_CONTENT_LENGTH=MAX_BYTES)
    store = store if store is not None else Store()
    app.extensions["store"] = store

    @app.before_request
    def validate():
        if request.path in {"/api/health", "/api/model"}:
            return
        if request.path == "/" and "sid" not in session:
            # Assign the workspace before an immediate upload can race the initial file list.
            session["sid"] = secrets.token_hex(24)
        if not request.path.startswith("/api/"):
            return
        if request.method not in {"GET", "HEAD"}:
            if request.headers.get("X-Izlek") != "1" or request.headers.get("Sec-Fetch-Site") == "cross-site":
                abort(403, "İstek uygulama içinden yapılmalı.")
        if "sid" not in session:
            session["sid"] = secrets.token_hex(24)

    @app.after_request
    def headers(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; "
            "object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store" if request.path.startswith("/api/") else "no-cache"
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        message = {413: "Dosya en fazla 15 MB olabilir.", 404: "Belge veya sayfa bulunamadı.",
                   415: "Geçerli bir JSON isteği gerekli."}.get(error.code, error.description)
        return jsonify(error=message), error.code

    @app.errorhandler(ExtractionError)
    @app.errorhandler(CapacityError)
    def invalid(error):
        return jsonify(error=str(error)), 422

    @app.get("/")
    def home():
        return app.send_static_file("index.html")

    @app.get("/api/health")
    def health():
        return Response("izlek-ready", mimetype="text/plain")

    @app.get("/api/model")
    def model():
        return jsonify(llm.status())

    @app.errorhandler(ModelError)
    def model_error(error):
        return jsonify(error=str(error)), 503

    @app.errorhandler(ReferenceError)
    def reference_error(error):
        return jsonify(error=str(error)), 422

    @app.get("/api/documents")
    def documents():
        return jsonify(documents=[d.info() for d in store.snapshot(session["sid"]).values()],
                       google_configured=google_search.configured(),
                       ocr=ocr_ready(), ttl=store.ttl)

    @app.post("/api/documents")
    @app.post("/api/example")
    def upload():
        example = request.path == "/api/example"
        if example:
            name = "Kiyi-Atolyesi.pdf"
            data = (ROOT / "examples" / name).read_bytes()
        else:
            name = safe_name(request.headers.get("X-Filename", ""))
            data = request.get_data(cache=False)
        digest = sha256(data).digest()
        for existing in store.snapshot(session["sid"]).values():
            if existing.digest == digest:
                return jsonify(document=existing.info(), added=False)
        pages = extract(data, name)
        try:
            index = build_index(pages, llm.embed)
        except ValueError as exc:
            raise ModelError("Ollama belge vektörlerini oluşturamadı.") from exc
        doc, added = store.put(session["sid"], name, data, pages, example, index=index)
        return jsonify(document=doc.info(), added=added), 201 if added else 200

    @app.delete("/api/documents")
    @app.delete("/api/documents/<key>")
    def remove(key=None):
        if not store.delete(session["sid"], key):
            abort(404)
        return "", 204

    @app.get("/api/documents/<key>/pages/<int:number>")
    def page(key, number):
        doc = store.snapshot(session["sid"]).get(key)
        if not doc or not 1 <= number <= len(doc.pages):
            abort(404)
        if request.args.get("image") == "1":
            return Response(preview(doc.data, doc.name, number), mimetype="image/png")
        return jsonify(doc.pages[number - 1])

    @app.post("/api/ask")
    def ask():
        if request.content_length and request.content_length > 16_384:
            abort(400, "Soru çok uzun.")
        body = request.get_json(silent=True)
        if not isinstance(body, dict) or not isinstance(body.get("question"), str):
            abort(400, "Bir soru yazın.")
        question = body["question"].strip()
        if not 2 <= len(question) <= 500:
            abort(400, "Soru 2 ile 500 karakter arasında olmalı.")
        mode = body.get("mode", "document")
        if mode not in ("document", "general", "web"):
            abort(400, "Geçersiz yanıt modu.")
        topic = body.get("web_topic")
        provider = body.get("web_provider", "wikipedia")
        key_override = request.headers.get("X-Izlek-Search-Key")
        if mode == "web":
            if not isinstance(topic, str) or not topic.strip() or body.get("web_confirmed") is not True:
                abort(400, "Önce arama ifadesini onaylayın.")
            if provider not in research.PROVIDERS or (key_override and provider != "google"):
                abort(400, "Geçersiz arama kaynağı.")
        elif any(k in body for k in ("web_topic", "web_confirmed", "web_provider")) or key_override:
            abort(400, "Web araması yalnızca web modunda yapılabilir.")
        docs = store.snapshot(session["sid"])
        key = body.get("document_id")
        if key is not None:
            if not isinstance(key, str) or key not in docs:
                abort(404)
            docs = {key: docs[key]}
        if not docs and mode == "document":
            abort(409, "Önce bir belge yükleyin. Oturumunuz sona ermiş olabilir.")
        history = body.get("history", [])
        if not isinstance(history, list) or len(history) > 2 or any(
                not isinstance(turn, dict) or set(turn) != {"question", "answer"} or any(
                    not isinstance(turn[k], str) or len(turn[k]) > limit
                    for k, limit in (("question", 500), ("answer", 700))) for turn in history):
            abort(400, "Son iki soru ve yanıtı kontrol edin.")
        started = perf_counter()
        try:
            chunks = retrieve(question, docs, llm.embed, history=history)
        except ValueError as exc:
            raise ModelError("Ollama sorgu vektörünü oluşturamadı.") from exc
        if mode == "document":
            result = answer(llm, question, chunks, history)
        else:
            result = explain(llm, question, chunks, history, web_topic=topic,
                             provider=provider, api_key=key_override)
        return jsonify(**result, mode=mode, engine="ollama", model=llm.model,
                       elapsed_ms=round((perf_counter() - started) * 1000))

    return app
