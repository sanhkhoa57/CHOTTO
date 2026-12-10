"""Run the animated launcher checks in installed Edge, without third-party tools.

Usage: .venv/Scripts/python.exe Launcher/tests/check_scene_browser.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from Launcher.registry import list_apps


def main() -> int:
    edge = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
    if not edge.exists():
        raise SystemExit("Microsoft Edge is required for this browser check.")
    web = ROOT / "Launcher/web"
    data = {"state": {"user": None, "tier": "free", "devices": [], "device_limit": 1,
                      "current_device_name": "Browser QA", "is_current_device_registered": False,
                      "last_token": ""}, "apps": list_apps()}
    boot = ("<script>window.sceneErrors=[];addEventListener('error',e=>sceneErrors.push(e.message));"
            "window.pywebview={api:{bootstrap:async()=> (" + json.dumps(data) + ")}};"
            "addEventListener('load',()=>dispatchEvent(new Event('pywebviewready')));</script>")
    template = (web / "index.html").read_text(encoding="utf-8").replace('<script src="scene.js"></script>', boot + '<script src="scene.js"></script>')
    checks = (ROOT / "Launcher/tests/scene_browser_test.js").read_text(encoding="utf-8")
    reduced_check = """(async()=>{try{
      for(let i=0;i<500&&!launcherScene.scene;i++)await new Promise(r=>setTimeout(r,20));
      if(!launcherScene.scene||!launcherScene.motion.matches||launcherScene.running||
         launcherScene.canvas.dataset.state!=='reduced'||!launcherScene.button.disabled)
        throw new Error('OS reduced-motion check failed');
      document.body.dataset.qa='passed';
    }catch(e){document.body.dataset.qa='failed';document.body.dataset.error=e.message;}})();"""

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(web), **kwargs)

        def log_message(self, *_args):
            pass

        def do_GET(self):
            if self.path.startswith("/__scene_test__"):
                script = reduced_check if "reduced" in self.path else checks
                body = template.replace("</body>", "<script>" + script + "</script></body>").encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                super().do_GET()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        for mode, size in (("normal", "960,700"), ("reduced", "960,700"),
                           ("compact", "760,560"), ("wide", "1920,1080")):
            command = [str(edge), "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                       f"--window-size={size}", "--virtual-time-budget=20000", "--dump-dom"]
            if mode == "reduced":
                command.append("--force-prefers-reduced-motion=reduce")
            command.append(f"http://127.0.0.1:{server.server_port}/__scene_test__{mode}.html")
            result = subprocess.run(command, capture_output=True, timeout=60,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
            html = result.stdout.decode("utf-8", errors="replace")
            if not re.search(r'<body[^>]*data-qa="passed"', html):
                message = re.search(r'<pre id="scene-test-results">(.*?)</pre>', html, re.S)
                print(message.group(1) if message else html[-1800:])
                return 1
            print(f"PASS: {mode} motion browser checks")
        return 0
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    raise SystemExit(main())
