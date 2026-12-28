import http.server, os, time, threading, functools
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith('/slow/'):
            data = open(os.path.join(self.directory, self.path.split('?')[0][len('/slow/'):]), 'rb').read()
            self.send_response(200); self.send_header('Content-Type','application/dash+xml' if '.mpd' in self.path else 'video/mp4'); self.send_header('Content-Length', str(len(data))); self.end_headers()
            try:
                for i in range(0, len(data), 16384):
                    self.wfile.write(data[i:i+16384]); time.sleep(0.12)
            except OSError: pass
            return
        super().do_GET()
def start(directory, port=8765):
    s = http.server.ThreadingHTTPServer(('127.0.0.1', port), functools.partial(H, directory=directory))
    s.handle_error = lambda *a: None
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s
