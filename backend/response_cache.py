"""Bounded TTL cache; concurrent identical requests share one computation."""
from concurrent.futures import Future
from threading import Lock
from time import monotonic
from copy import deepcopy

class ResponseCache:
    def __init__(self, ttl=900, capacity=100):
        self.ttl,self.capacity=ttl,capacity
        self.entries,self.pending={},{}
        self.lock=Lock()

    def invalidate(self, key):
        with self.lock:
            self.entries.pop(key, None)

    def get(self,key,compute):
        with self.lock:
            now=monotonic()
            self.entries={k:v for k,v in self.entries.items() if now-v[0]<self.ttl}
            if key in self.entries:return deepcopy(self.entries[key][1])
            owner=key not in self.pending
            future=self.pending.setdefault(key,Future())
        if not owner:return deepcopy(future.result(timeout=100))
        try:
            result=compute()
            with self.lock:
                if len(self.entries)>=self.capacity:self.entries.pop(next(iter(self.entries)))
                self.entries[key]=(monotonic(),deepcopy(result))
            future.set_result(result)
            return deepcopy(result)
        except Exception as exc:
            future.set_exception(exc)
            raise
        finally:
            with self.lock:self.pending.pop(key,None)
