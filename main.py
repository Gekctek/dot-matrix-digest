"""Long-running service: scheduled morning digest + alert watcher."""
import time
import traceback
import subprocess
import sys
import threading
import yaml
import schedule
from http.server import HTTPServer, BaseHTTPRequestHandler
from alerts.watcher import AlertWatcher
from renderer import layout
from printer.device import Printer
from ai import client as ai_client
from ai import summarize as ai_summarize
import digest
import tzsetup


def load_config(path: str = "config.yaml") -> dict:
    with open(path) as f:
        config = yaml.safe_load(f)
    tzsetup.apply(config)
    return config


def print_alert(message: str, printer: Printer, ai, ai_conf: dict):
    if ai_conf.get("summarize_alerts", True):
        message = ai_summarize.summarize_alert(ai, message)
    printer.reset()
    printer.write(layout.alert_banner(message))
    printer.feed(3)


def self_update(printer: Printer) -> bool:
    """Pull latest code and reinstall dependencies. Returns True if updated."""
    try:
        result = subprocess.run(
            ["git", "fetch", "origin"],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip())

        local  = subprocess.check_output(["git", "rev-parse", "HEAD"],        text=True).strip()
        # Track whatever branch is checked out (the repo uses master, not main).
        remote = subprocess.check_output(["git", "rev-parse", "@{upstream}"], text=True).strip()

        if local == remote:
            print("[update] already up to date")
            return False

        print(f"[update] updating {local[:7]} -> {remote[:7]}")
        subprocess.run(["git", "pull", "--ff-only"], check=True, timeout=60)
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "-r", "requirements.txt"],
            check=True, timeout=120
        )
        print("[update] done")
        return True

    except Exception as e:
        print(f"[update] failed: {e}")
        try:
            printer.write(layout.error_page([("Self-Update", traceback.format_exc())]))
        except Exception:
            pass
        return False


def run_digest_safe(printer: Printer, config_path: str = "config.yaml"):
    self_update(printer)
    try:
        digest.run(config_path)
    except Exception as e:
        print(f"[main] fatal digest error: {e}")
        try:
            printer.reset()
            printer.write(layout.error_page([("Digest", traceback.format_exc())]))
        except Exception as pe:
            print(f"[main] could not print error page: {pe}")


def start_http_trigger(printer: Printer, port: int = 8080):
    """Tiny HTTP server — GET /print retriggers the digest."""

    # use a lock so rapid requests don't double-print
    print_lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/print":
                if print_lock.acquire(blocking=False):
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b"Printing digest...\n")
                    threading.Thread(
                        target=lambda: (run_digest_safe(printer), print_lock.release()),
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
    config = load_config()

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
        print("[ai] disabled — set ai.api_key in config.yaml to enable")

    morning_time = config["schedule"].get("morning_time", "07:00")
    schedule.every().day.at(morning_time).do(lambda: run_digest_safe(printer))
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

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
