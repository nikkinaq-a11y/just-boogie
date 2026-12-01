#!/usr/bin/env python3
"""Local server for the game.

- Tells the browser not to cache, so a normal reload always picks up the latest edits.
- Supports byte-range requests, which the browser needs to seek in the song and the coach
  video (without them, jumping to a time silently restarts playback from 0:00).

    cd game
    python3 serve.py          # http://localhost:8090  (or: python3 serve.py 8091)
"""
import http.server
import os
import re
import sys


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store, must-revalidate")
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def send_head(self):
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        m = re.match(r"bytes=(\d*)-(\d*)$", rng or "")
        if not m or os.path.isdir(path) or not os.path.isfile(path):
            return super().send_head()
        size = os.path.getsize(path)
        if m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        else:  # "bytes=-N": the last N bytes
            start, end = max(0, size - int(m.group(2) or 0)), size - 1
        end = min(end, size - 1)
        if start >= size or start > end:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._remaining = end - start + 1
        return f

    def copyfile(self, source, outputfile):
        remaining = getattr(self, "_remaining", None)
        if remaining is None:
            return super().copyfile(source, outputfile)
        self._remaining = None
        while remaining > 0:
            chunk = source.read(min(64 * 1024, remaining))
            if not chunk:
                break
            try:
                outputfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                break  # the browser cancelled (normal while seeking)
            remaining -= len(chunk)


Handler.extensions_map.update({".webm": "video/webm", ".mp3": "audio/mpeg", ".js": "text/javascript"})
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8090
print(f"Just Boogie on http://localhost:{port}  (Ctrl+C to stop)")
http.server.ThreadingHTTPServer(("", port), Handler).serve_forever()
