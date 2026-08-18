from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        print("\n--- CALLBACK RECEIVED ---")
        try:
            print(json.dumps(json.loads(body), indent=2))
        except json.JSONDecodeError:
            print(body.decode(errors="replace"))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"status":"received"}')

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Callback server: http://127.0.0.1:9000/callback")
    ThreadingHTTPServer(("127.0.0.1", 9000), H).serve_forever()
