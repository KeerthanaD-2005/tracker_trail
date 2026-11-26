import socket
import sys
import time
import webbrowser
import threading
from pathlib import Path
import uvicorn


def find_available_port(preferred_ports=(8001, 8000, 8080, 5000)):
    for port in preferred_ports:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("0.0.0.0", port))
                return port
            except OSError:
                continue
    # Fallback to ephemeral port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


def get_local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def start_companion_redirect(source_port: int, target_port: int):
    """If companion port (e.g. 8000) is free, redirect it to target_port (8001) so both URLs work!"""
    import http.server
    import socketserver

    class RedirectHandler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{target_port}{self.path}")
            self.end_headers()

        def do_POST(self):
            self.send_response(307)
            self.send_header("Location", f"http://127.0.0.1:{target_port}{self.path}")
            self.end_headers()

        def log_message(self, format, *args):
            pass

    try:
        with socketserver.TCPServer(("0.0.0.0", source_port), RedirectHandler) as httpd:
            httpd.serve_forever()
    except Exception:
        pass


def main():
    port = find_available_port()
    local_ip = get_local_ip()

    # If running on 8001, redirect 8000 to 8001; if running on 8000, redirect 8001 to 8000
    alt_port = 8000 if port == 8001 else (8001 if port == 8000 else None)
    if alt_port:
        threading.Thread(target=start_companion_redirect, args=(alt_port, port), daemon=True).start()

    print("=" * 66)
    print("  MENSTRUAL & ATHLETIC HEALTH TRACKER - SERVER ACTIVE")
    print("=" * 66)
    print()
    print(f"  > PRIMARY URL:      http://127.0.0.1:{port}/")
    print(f"  > ALTERNATIVE URL:  http://localhost:{port}/")
    if alt_port:
        print(f"  > COMPANION URL:    http://127.0.0.1:{alt_port}/  (Auto-redirects to {port})")
    print(f"  > MOBILE ON WI-FI:  http://{local_ip}:{port}/")
    print()
    print("  LOGIN CREDENTIALS:")
    print("    Email:    keerthanad@7947gmail.com   (or demo@university.edu)")
    print("    Password: demopass123")
    print()
    print("=" * 66)
    print("  IMPORTANT: Keep this black window OPEN while using the app.")
    print("  Closing this window will shut down the website!")
    print("=" * 66)
    print()

    # Open browser automatically in a background thread
    def open_browser():
        time.sleep(1.5)
        try:
            webbrowser.open(f"http://127.0.0.1:{port}/")
        except Exception:
            pass

    threading.Thread(target=open_browser, daemon=True).start()

    # Run Uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    main()
