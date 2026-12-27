"""Start one local Waitress process. Multiple workers would not share this store."""
import argparse
from http.client import HTTPConnection
import json
from threading import Thread, Event, Timer
import webbrowser

from waitress import create_server
from .web import create_app


def running(port):
    """Only reuse an existing local İzlek instance, never an unrelated application."""
    connection = HTTPConnection("127.0.0.1", port, timeout=1)
    try:
        connection.request("GET", "/api/health")
        response = connection.getresponse()
        if response.status != 200 or response.read(32) != b"izlek-ready":
            return False
        connection.close()
        connection = HTTPConnection("127.0.0.1", port, timeout=15)
        connection.request("GET", "/api/model")
        model = connection.getresponse()
        if model.status != 200:
            raise SystemExit("Eski İzlek sunucusunu kapatın. Ardından Baslat.cmd dosyasını tekrar açın.")
        state = json.loads(model.read(4096))
        return isinstance(state, dict) and "model" in state and "embedding" in state
    except OSError:
        return False
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description="İzlek • Yerel belge asistanı")
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--host", choices=("127.0.0.1", "0.0.0.0"), default="127.0.0.1")
    parser.add_argument("--open", action="store_true", help="Tarayıcıda aç")
    args = parser.parse_args()
    if args.open and args.port and running(args.port):
        webbrowser.open(f"http://localhost:{args.port}/")
        return
    app = create_app()
    server = create_server(app, host=args.host, port=args.port, threads=4,
                           max_request_body_size=16 * 1024**2, inbuf_overflow=16 * 1024**2,
                           outbuf_overflow=16 * 1024**2, expose_tracebacks=False)
    stop = Event()

    def expire():
        while not stop.wait(60):
            app.extensions["store"].purge()

    Thread(target=expire, daemon=True).start()
    url = f"http://localhost:{server.effective_port}/"
    print(f"İzlek  |  {url}  |  Durdurmak için Ctrl+C", flush=True)
    if args.open:
        Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.run()
    finally:
        stop.set()
        server.close()


if __name__ == "__main__":
    main()
