import threading
import time


class RateLimit:
    """Не больше limit заявок с одного IP за window секунд."""

    def __init__(self, limit=5, window=600, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self.clock = clock
        self.hits = {}
        self.lock = threading.Lock()

    def allow(self, key):
        now = self.clock()
        with self.lock:
            fresh = [t for t in self.hits.get(key, []) if now - t < self.window]
            ok = len(fresh) < self.limit
            if ok:
                fresh.append(now)
            self.hits[key] = fresh
            # старые IP выкидываем, чтобы словарь не рос вечно
            if len(self.hits) > 10_000:
                self.hits = {k: v for k, v in self.hits.items() if v and now - v[-1] < self.window}
            return ok
