"""Start the FB2 Trainer – one command, one terminal.

    uv run run.py              build the frontend if needed, then serve the app
                               on http://127.0.0.1:8000
    uv run run.py dev          development: backend with auto-reload + Vite dev
                               server with hot reload on http://127.0.0.1:5173
                               (Ctrl+C stops both)

Options:
    --port 8000                backend port
    --build / --no-build       always / never rebuild the frontend (default: only
                               when its sources are newer than the last build)
    --open                     open the app in the browser

Progress is stored in var/progress.db (override with FB2_DB=/path/to/file.db).
The servers only listen on 127.0.0.1.
"""

from __future__ import annotations

import argparse
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
DIST_INDEX = FRONTEND / "dist" / "index.html"
VITE_PORT = 5173
sys.path.insert(0, str(BACKEND))


def say(msg: str) -> None:
    print(f"\033[1m[fb2]\033[0m {msg}", flush=True)


def package_manager() -> list[str]:
    for pm in ("pnpm", "npm"):
        if shutil.which(pm):
            return [pm]
    sys.exit("[fb2] Neither pnpm nor npm found. Install Node.js (https://nodejs.org) and pnpm.")


def frontend_cmd(script: str, *args: str) -> list[str]:
    """pnpm passes extra arguments straight to the script; npm needs `run … --`."""
    pm = package_manager()
    if pm[0] == "pnpm":
        return pm + ["--dir", str(FRONTEND), script, *args]
    if script == "install":
        return pm + ["--prefix", str(FRONTEND), "install"]
    return pm + ["--prefix", str(FRONTEND), "run", script] + (["--", *args] if args else [])


def run(cmd: list[str]) -> None:
    say(" ".join(cmd))
    if subprocess.call(cmd, cwd=ROOT) != 0:
        sys.exit(f"[fb2] Command failed: {' '.join(cmd)}")


def ensure_dependencies() -> None:
    if not (FRONTEND / "node_modules").is_dir():
        say("Installing frontend dependencies (first start) …")
        run(frontend_cmd("install"))


def sources_mtime() -> float:
    paths = [FRONTEND / "index.html", FRONTEND / "package.json", FRONTEND / "vite.config.ts", FRONTEND / "tsconfig.json"]
    paths += [p for p in (FRONTEND / "src").rglob("*") if p.is_file()]
    return max(p.stat().st_mtime for p in paths if p.exists())


def ensure_build(force: bool | None) -> None:
    if force is False:
        if not DIST_INDEX.exists():
            sys.exit("[fb2] --no-build, but there is no frontend build yet. Run without --no-build once.")
        return
    stale = not DIST_INDEX.exists() or sources_mtime() > DIST_INDEX.stat().st_mtime
    if force or stale:
        say("Building the frontend …")
        run(frontend_cmd("build"))
    else:
        say("Frontend build is up to date.")


def open_later(url: str) -> None:
    def _open():
        time.sleep(2.0)
        webbrowser.open(url)
    threading.Thread(target=_open, daemon=True).start()


def serve(port: int, reload: bool) -> None:
    import uvicorn

    uvicorn.run("fb2app.main:create_app", factory=True, host="127.0.0.1", port=port,
                reload=reload, reload_dirs=[str(BACKEND)] if reload else None, app_dir=str(BACKEND))


def _vite_child_setup() -> None:
    """Runs in the Vite child before exec: own process group (so we can stop it
    as a whole) and, on Linux, die automatically if this launcher dies – even
    when it is killed without running its cleanup."""
    os.setsid()
    if sys.platform.startswith("linux"):
        try:
            import ctypes
            ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
        except OSError:
            pass


def dev(port: int, open_browser: bool) -> None:
    ensure_dependencies()
    say(f"Starting Vite dev server on http://127.0.0.1:{VITE_PORT} (proxies /api to port {port}) …")
    env = {**os.environ, "FB2_API_PORT": str(port)}
    vite_bin = FRONTEND / "node_modules" / ".bin" / ("vite.cmd" if os.name == "nt" else "vite")
    cmd = [str(vite_bin), "--port", str(VITE_PORT), "--strictPort"] if vite_bin.exists() \
        else frontend_cmd("dev", "--port", str(VITE_PORT), "--strictPort")
    vite = subprocess.Popen(cmd, cwd=FRONTEND, env=env,
                            preexec_fn=_vite_child_setup if os.name == "posix" else None)
    say(f"App: http://127.0.0.1:{VITE_PORT}   (Ctrl+C stops backend and frontend)")
    if open_browser:
        open_later(f"http://127.0.0.1:{VITE_PORT}")
    try:
        serve(port, reload=True)
    finally:
        if vite.poll() is None:
            say("Stopping Vite …")
            try:
                os.killpg(vite.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                vite.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(vite.pid, signal.SIGKILL)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", nargs="?", choices=["serve", "dev"], default="serve")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--build", dest="build", action="store_true", default=None, help="always rebuild the frontend")
    ap.add_argument("--no-build", dest="build", action="store_false", help="never rebuild the frontend")
    ap.add_argument("--reload", action="store_true", help="serve mode: auto-reload the backend on code changes")
    ap.add_argument("--open", action="store_true", help="open the app in the browser")
    args = ap.parse_args()

    if args.mode == "dev":
        dev(args.port, args.open)
        return
    ensure_dependencies()
    ensure_build(args.build)
    url = f"http://127.0.0.1:{args.port}"
    say(f"App: {url}   (progress: {os.environ.get('FB2_DB', ROOT / 'var' / 'progress.db')})")
    if args.open:
        open_later(url)
    serve(args.port, reload=args.reload)


if __name__ == "__main__":
    main()
