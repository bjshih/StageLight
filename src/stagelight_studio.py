"""Local StageLight Director Studio Server.

Serves the interactive 3D Director's Lighting Studio and handles POST /api/compile
to compile director edits into technician paperwork (.xlsx, .csv) and 2D SVG plot.
"""

from __future__ import annotations

import json
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from stagelight_engine import compile_director_design


BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR / "output"
VENUE_PATH = BASE_DIR / "venues" / "pingtung_art_hall_lighting.json"


class StudioHandler(SimpleHTTPRequestHandler):
    """HTTP handler serving StageLight/output and /api/compile endpoint."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(OUT_DIR), **kwargs)

    def do_POST(self) -> None:
        if self.path != "/api/compile":
            self.send_error(404, "Not Found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            venue_spec = json.loads(VENUE_PATH.read_text(encoding="utf-8"))

            # Persist director's latest design snapshot as well
            (OUT_DIR / "director_design.json").write_text(
                json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            plot_out, _ = compile_director_design(venue_spec, body, OUT_DIR)

            resp = json.dumps({"ok": True, "audit": plot_out["audit"]}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(resp)))
            self.end_headers()
            self.wfile.write(resp)
        except Exception as exc:
            err = json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False).encode("utf-8")
            self.send_response(500)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(err)))
            self.end_headers()
            self.wfile.write(err)


def run_server(port: int = 8765, open_browser: bool = True) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), StudioHandler)
    url = f"http://127.0.0.1:{port}/屏東藝術館_3D燈光預演.html"
    print(f"StageLight 導演互動工作台已啟動：{url}")
    print("在網頁內調整完燈光後，點擊「⚡ 一鍵產出技術報表與 2D 燈圖」即可即時更新所有技術文件。")
    if open_browser:
        webbrowser.open(url)
    server.serve_forever()


if __name__ == "__main__":
    run_server()
