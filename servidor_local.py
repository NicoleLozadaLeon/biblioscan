"""Prueba la aplicación en la PC: python servidor_local.py  ->  http://127.0.0.1:8000"""
import base64, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "despliegue/app"))
import lambda_function as app

class H(BaseHTTPRequestHandler):
    def atender(self, metodo):
        cuerpo = self.rfile.read(int(self.headers.get("content-length") or 0))
        r = app.lambda_handler({"requestContext": {"http": {"method": metodo}}, "rawPath": self.path,
                                "body": base64.b64encode(cuerpo).decode(), "isBase64Encoded": True}, None)
        self.send_response(r["statusCode"])
        for k, v in r["headers"].items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(r["body"].encode())
    def do_GET(self): self.atender("GET")
    def do_POST(self): self.atender("POST")

print("Abre http://127.0.0.1:8000")
ThreadingHTTPServer(("127.0.0.1", 8000), H).serve_forever()
