"""Small single-process sliding-window limit for expensive local model requests."""
from collections import deque
from threading import Lock
from time import monotonic
from project4.contracts import Problem

class RateLimiter:
    def __init__(self, clock=monotonic):
        self.clock = clock
        self.events = {}
        self.lock = Lock()

    def check(self, user_id, operation, limit):
        now = self.clock()
        with self.lock:
            # Remove inactive users/operations so the in-memory table stays bounded.
            for key, queue in list(self.events.items()):
                while queue and queue[0] <= now-60:
                    queue.popleft()
                if not queue:
                    del self.events[key]
            queue = self.events.setdefault((user_id, operation), deque())
            if len(queue) >= limit:
                raise Problem(429, "Too many requests. Retry in a minute.")
            queue.append(now)
