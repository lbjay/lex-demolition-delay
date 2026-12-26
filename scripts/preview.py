"""Serve a live layout preview on loopback using the last build's downloads."""
import argparse
import html
import mimetypes
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import ROOT, build, revisions_for
from documents import parse_prose
from validate import EXPECTED
from website import page

OUT = ROOT / "dist"
CONTENT = ROOT / "citizen-petition"
CSS = ROOT / "assets/style.css"
WATCH = [CSS, ROOT / "templates/index.html", ROOT / "templates/chart.html",
         CONTENT / "warrant-article.md", CONTENT / "motion.md", CONTENT / "summary.md",
         CONTENT / "revisions.json", OUT / "index.html"]

# Only the local response gets a reload script. Keep it alive through editing errors.
RELOAD = """
<script>
setInterval(async () => {
  try {
    const version = await fetch("/version");
    if (version.ok && await version.text() !== "VERSION") location.reload();
  } catch {}
}, 500);
</script>
"""


def version():
    stamps = []
    for path in WATCH:
        try:
            stamps.append(str(path.stat().st_mtime_ns))
        except FileNotFoundError:
            stamps.append("0")
    return "-".join(stamps)


def preview_html():
    script = RELOAD.replace("VERSION", version())
    try:
        summary = parse_prose(CONTENT / "summary.md", summary=True)
        source = page(ROOT, OUT, summary, revisions_for(ROOT))
    except (OSError, KeyError, ValueError, SystemExit) as error:
        source = f"<pre>{html.escape(str(error))}</pre>"
        return source + script
    return source.replace("</body>", script + "</body>")


class Preview(BaseHTTPRequestHandler):
    def log_request(self, *args):
        pass

    def do_GET(self):
        name = self.path.partition("?")[0].removeprefix("/") or "index.html"
        if name == "version":
            self.respond("text/plain", version().encode())
        elif name == "index.html":
            self.respond("text/html; charset=utf-8", preview_html().encode())
        elif name in EXPECTED:
            path = CSS if name == "style.css" else OUT / name
            if path.is_file() and path.resolve() == path:
                self.respond(mimetypes.guess_type(name)[0], path.read_bytes())
            else:
                self.send_error(404)
        else:
            self.send_error(404)

    def respond(self, mime, data):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8002)
    args = parser.parse_args()
    if not OUT.exists():
        build(OUT)
    with ThreadingHTTPServer(("127.0.0.1", args.port), Preview) as server:
        print(f"Layout preview at http://127.0.0.1:{server.server_port}/ (Ctrl+C to stop)", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
