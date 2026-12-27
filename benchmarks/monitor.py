"""Serve only the synthetic results and auto-refreshing local dashboard."""
from http.server import HTTPServer, BaseHTTPRequestHandler
import json, sys
from scoring import BASE, state
def page(obj):
    template=(BASE/'report.html').read_text(encoding='utf8')
    return template.replace("__DATA__",json.dumps(obj,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c"))

class Dashboard(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        route=self.path.split("?")[0]
        if route not in ("/","/state.json") or self.headers.get('Host') not in ("localhost:8771","127.0.0.1:8771"):
            self.send_error(404)
            return
        data=state()
        body=(page(data) if route=="/" else json.dumps(data,ensure_ascii=False)).encode("utf8")
        self.send_response(200)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Type",("text/html" if route=="/" else "application/json")+"; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)
if __name__=="__main__":
    server=HTTPServer(("127.0.0.1",8771),Dashboard)
    print('http://localhost:8771/',flush=True)
    server.serve_forever()
