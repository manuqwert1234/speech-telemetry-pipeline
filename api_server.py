import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from data_generator import generate_batch

PORT = 8085

class TelemetryAPIHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/telemetry" or self.path == "/api/telemetry/":
            # Generate raw edge telemetry payload batch
            batch = generate_batch(size=100)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(json.dumps(batch).encode("utf-8"))
        elif self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "healthy"}).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Silence default stderr request logging
        return

def run_server(port=PORT):
    server_address = ("", port)
    httpd = HTTPServer(server_address, TelemetryAPIHandler)
    print(f"Telemetry Edge REST API server running on http://localhost:{port}/api/telemetry")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down Telemetry API server.")
        httpd.server_close()

if __name__ == "__main__":
    run_server()
