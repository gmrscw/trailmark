"""Click tracking. The redirect only queues an event; a thread writes it to the database."""
import atexit
import hashlib
import hmac
import queue
import threading
from urllib.parse import urlsplit

from .models import Click, db, utcnow

BATCH_SIZE = 100


def parse_user_agent(ua):
    ua = (ua or "").lower()
    if any(word in ua for word in ("bot", "crawler", "spider", "curl", "python-")):
        device = "Bot"
    elif "ipad" in ua or "tablet" in ua or ("android" in ua and "mobile" not in ua):
        device = "Tablet"
    elif "mobi" in ua or "iphone" in ua:
        device = "Mobile"
    else:
        device = "Desktop"
    # Order matters: Edge and Opera also claim to be Chrome, Chrome claims to be Safari.
    for token, name in (("edg", "Edge"), ("opr/", "Opera"), ("firefox", "Firefox"),
                        ("fxios", "Firefox"), ("chrome", "Chrome"), ("crios", "Chrome"),
                        ("safari", "Safari")):
        if token in ua:
            return device, name
    return device, "Other"


def country_for(ip, path):
    if not path or not ip:
        return None
    try:
        import maxminddb

        with maxminddb.open_database(path) as reader:
            record = reader.get(ip) or {}
        return record.get("country", {}).get("iso_code")
    except (OSError, ValueError, ImportError):
        return None


def build_event(link_id, request, config):
    ip = request.remote_addr or ""
    ua = request.headers.get("User-Agent", "")
    device, browser = parse_user_agent(ua)
    host = urlsplit(request.referrer or "").hostname
    # A keyed hash counts unique visitors without storing the IP address.
    visitor = hmac.new(config["SECRET_KEY"].encode(), f"{ip}|{ua}".encode(), hashlib.sha256)
    return {
        "link_id": link_id, "clicked_at": utcnow(), "visitor_hash": visitor.hexdigest(),
        "referrer": host[:512] if host else None, "device": device, "browser": browser,
        "country": country_for(ip, config["GEOIP_DB"]),
    }


class ClickLogger:
    def __init__(self, app):
        self.app = app
        self.queue = queue.Queue(maxsize=10_000)
        self.thread = None
        self.lock = threading.Lock()
        atexit.register(self.flush)

    def record(self, event):
        if not self.app.config["CLICK_ASYNC"]:
            self._write([event])
            return
        self._start()
        try:
            self.queue.put_nowait(event)
        except queue.Full:  # better to lose one statistic than to slow the redirect
            self.app.logger.warning("Click queue full, dropping an event")

    def flush(self):
        """Wait until everything queued has been written."""
        if self.thread and self.thread.is_alive():
            self.queue.join()

    def _start(self):
        with self.lock:
            if self.thread is None or not self.thread.is_alive():
                self.thread = threading.Thread(target=self._run, daemon=True)
                self.thread.start()

    def _run(self):
        while True:
            batch = [self.queue.get()]
            while len(batch) < BATCH_SIZE:
                try:
                    batch.append(self.queue.get_nowait())
                except queue.Empty:
                    break
            try:
                self._write(batch)
            finally:
                for _ in batch:
                    self.queue.task_done()

    def _write(self, events):
        with self.app.app_context():
            try:
                db.session.execute(db.insert(Click), events)
                db.session.commit()
                return
            except Exception:
                db.session.rollback()
            # One bad row (for example a just deleted link) must not lose the batch.
            for event in events:
                try:
                    db.session.execute(db.insert(Click), [event])
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                    self.app.logger.warning("Could not save a click for link %s", event["link_id"])
