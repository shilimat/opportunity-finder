"""Counts recent attempts. Kept in memory, so the app must run as a single process."""

import ipaddress
import time
from threading import Lock
from typing import NamedTuple


class Rule(NamedTuple):
    key: tuple[str, ...]
    most: int
    seconds: int


class Limiter:
    def __init__(self):
        self._lock = Lock()
        self._until: dict[tuple[str, ...], list[float]] = {}  # when each counted attempt stops counting

    def take(self, *rules: Rule) -> bool:
        """Counts one attempt under every rule, or under none of them if one is used up."""
        now = time.time()
        with self._lock:
            kept = {key: [t for t in times if t > now] for key, times in self._until.items()}
            self._until = {key: times for key, times in kept.items() if times}
            if any(len(self._until.get(rule.key, [])) >= rule.most for rule in rules):
                return False
            for rule in rules:
                self._until.setdefault(rule.key, []).append(now + rule.seconds)
            return True

    def give_back(self, *rules: Rule) -> None:
        with self._lock:
            for rule in rules:
                if self._until.get(rule.key):
                    self._until[rule.key].pop()

    def forget(self, rule: Rule) -> None:
        with self._lock:
            self._until.pop(rule.key, None)


def network(address: str) -> str:
    """One IPv6 customer has a whole /64 of addresses, so those count as one."""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return address
    return str(ipaddress.ip_network(f"{ip}/64", strict=False)) if ip.version == 6 else str(ip)
