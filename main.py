"""Long-running service: scheduled morning digest + alert watcher."""
import os
import time
import traceback
import subprocess
import sys
import threading
import schedule
from http.server import HTTPServer, BaseHTTPRequestHandler
from alerts.watcher import AlertWatcher
from renderer import layout
from printer.device import Printer
from ai import client as ai_client
from ai import summarize as ai_summarize
import digest
import settings

PRINT_NOW = "--print-now"   # print one digest at startup; used when restarting after an update

# One digest at a time, whether it was scheduled or triggered over HTTP.
_print_lock = threading.Lock()


def print_alert(message: str, printer: Printer, ai, ai_conf: dict):
    if ai_conf.get("summarize_alerts", True):
        message = ai_summarize.summarize_alert(ai, message)
    printer.reset()
    printer.write(layout.alert_banner(message))


def _git(*args: str, timeout: int = 60) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def self_update(printer: Printer) -> bool:
    """Pull latest code and reinstall dependencies. Returns True if updated.

    If the new version can't be installed or doesn't even import, go back to the old one
    so the service still starts after a reboot; the update is tried again next time.
    """
    local = None
    pulled = False
    try:
        _git("fetch", "origin", timeout=30)
        local = _git("rev-parse", "HEAD")
        # Track whatever branch is checked out (the repo uses master, not main).
        remote = _git("rev-parse", "@{upstream}")
        # Nothing to pull if we have everything upstream has (local-only commits are fine).
        if _git("merge-base", local, remote) == remote:
            print("[update] already up to date")
            return False

        print(f"[update] updating {local[:7]} -> {remote[:7]}")
        _git("pull", "--ff-only")
        pulled = True
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt"],
            check=True, timeout=600
        )
        check = subprocess.run([sys.executable, "-c", "import main"],
                               capture_output=True, text=True, timeout=120)
        if check.returncode != 0:
            raise RuntimeError(f"new version does not start:\n{check.stderr.strip()}")
        print("[update] done")
        return True

    except Exception as e:
        print(f"[update] failed: {e}")
        report = traceback.format_exc()
        if pulled:
            try:
                _git("reset", "--keep", local)   # --keep leaves uncommitted edits alone
                print(f"[update] went back to {local[:7]}")
            except Exception as re:
                print(f"[update] could not go back to {local[:7]}: {re}")
                report += f"\nCould not go back to {local[:7]}: {re}"
        try:
            printer.reset()
            printer.write(layout.error_page([("Self-Update", report)]))
        except Exception:
            pass
        return False


def restart_and_print():
    """Replace this process with a fresh one running the new code, which prints right away.

    The process id stays the same, so systemd just sees the service keep running.
    """
    print("[update] restarting to load the new code")
    sys.stdout.flush()
    sys.stderr.flush()
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), PRINT_NOW])


def print_digest(printer: Printer, config_path: str = "config.yaml"):
    try:
        digest.run(config_path)
    except Exception as e:
        print(f"[main] fatal digest error: {e}")
        try:
            printer.reset()
            printer.write(layout.error_page([("Digest", traceback.format_exc())]))
        except Exception as pe:
            print(f"[main] could not print error page: {pe}")


def update_and_print(printer: Printer):
    if self_update(printer):
        try:
            restart_and_print()   # does not return
        except OSError as e:
            print(f"[update] restart failed, printing with the old code: {e}")
    print_digest(printer)


def scheduled_print(printer: Printer):
    with _print_lock:
        update_and_print(printer)


def start_http_trigger(printer: Printer, port: int = 8080):
    """Tiny HTTP server — GET /print retriggers the digest."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/print":
                if _print_lock.acquire(blocking=False):
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"Printing digest...\n")
                    threading.Thread(
                        target=lambda: (update_and_print(printer), _print_lock.release()),
                        daemon=True,
                    ).start()
                else:
                    self.send_response(429)
                    self.end_headers()
                    self.wfile.write(b"Already printing, please wait.\n")
            else:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"Not found. Try GET /print\n")

        def log_message(self, fmt, *args):
            print(f"[http] {fmt % args}")

    server = HTTPServer(("0.0.0.0", port), Handler)
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    print(f"[http] trigger listening on port {port}  →  http://<pi-ip>:{port}/print")


def main():
    config = settings.load()

    printer = Printer(
        device=config["printer"]["device"],
        columns=config["printer"].get("columns", 80),
        encoding=config["printer"].get("encoding", "ascii"),
    )

    ai = ai_client.from_config(config)
    ai_conf = config.get("ai", {})
    if ai.enabled:
        print(f"[ai] enabled (model: {ai.model})")
    else:
        print("[ai] disabled — set ai.api_key in config.local.yaml to enable")

    morning_time = config["schedule"].get("morning_time", "07:00")
    schedule.every().day.at(morning_time).do(lambda: scheduled_print(printer))
    print(f"[scheduler] morning digest scheduled at {morning_time}")

    if config.get("alerts", {}).get("enabled", False):
        watcher = AlertWatcher(
            config["alerts"],
            on_alert=lambda msg: print_alert(msg, printer, ai, ai_conf),
        )
        watcher.start()
        print("[alerts] watcher started")

    http_port = config.get("http", {}).get("port", 8080)
    start_http_trigger(printer, port=http_port)

    if PRINT_NOW in sys.argv[1:]:
        with _print_lock:
            print_digest(printer)

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
