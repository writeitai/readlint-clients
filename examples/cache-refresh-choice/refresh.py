"""Compare two stipulated preview policies with a logical clock."""

import json
from dataclasses import dataclass


@dataclass
class Clock:
    second: int = 0


@dataclass
class Shelf:
    clock: Clock
    source: str = "v1"
    manual: str = "v1"
    timed: str = "v1"
    loaded_at: int = 0

    def read_manual(self) -> str:
        return self.manual

    def read_timed(self) -> str:
        if self.clock.second - self.loaded_at >= 5:
            self.timed = self.source
            self.loaded_at = self.clock.second
        return self.timed

    def refresh_manual(self) -> None:
        self.manual = self.source


def run_demo() -> list[dict[str, int | str]]:
    clock = Clock()
    shelf = Shelf(clock)
    rows: list[dict[str, int | str]] = []

    def observe(action: str) -> None:
        rows.append(
            {
                "second": clock.second,
                "action": action,
                "source": shelf.source,
                "manual": shelf.read_manual(),
                "timed": shelf.read_timed(),
            }
        )

    observe("initial read")
    clock.second = 2
    shelf.source = "v2"
    observe("source edit, then read")
    clock.second = 4
    observe("read before expiry")
    clock.second = 5
    observe("read at expiry")
    clock.second = 6
    shelf.refresh_manual()
    observe("explicit refresh, then read")
    return rows


if __name__ == "__main__":
    for row in run_demo():
        print(json.dumps(row, sort_keys=True))
