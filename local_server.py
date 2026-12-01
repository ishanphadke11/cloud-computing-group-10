"""Run the website and API on your own computer for testing.

Usage:  python local_server.py
Then open http://localhost:8000 in your browser.
"""
import os
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "backend", "sentiment"))

from lambda_function import lambda_handler

PORT = 8000


class LocalHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        path = self.path.split("?")[0]

        if path in ("/", "/index.html"):
            self.send_website()
        elif path.startswith("/sentiment/"):
            self.send_api(path)
        else:
            self.send_error(404)

    def send_website(self):
        with open(os.path.join(ROOT, "website", "index.html"), encoding="utf-8") as f:
            html = f.read()

        # point the page at this server instead of the real API Gateway URL
        html = re.sub(r'const API_URL = ".*?";', 'const API_URL = "";', html)
        self.send_body(200, {"Content-Type": "text/html; charset=utf-8"}, html)

    def send_api(self, path):
        ticker = urllib.parse.unquote(path[len("/sentiment/"):])

        # build the same kind of event API Gateway sends to Lambda
        event = {
            "requestContext": {"http": {"method": "GET"}},
            "pathParameters": {"ticker": ticker},
        }

        result = lambda_handler(event, None)
        self.send_body(result["statusCode"], result["headers"], result["body"])

    def send_body(self, status, headers, text):
        body = text.encode("utf-8")
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"Open http://localhost:{PORT} in your browser (Ctrl+C to stop)")
    # threading so one slow or idle browser connection doesn't block the rest
    ThreadingHTTPServer(("localhost", PORT), LocalHandler).serve_forever()
