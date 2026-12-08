from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

from chotto.sandbox.models import FetchResult, Hop

FIX = Path(__file__).resolve().parent / "fixtures"


def page(name: str, url: str, final_url: str | None = None, hops: tuple[Hop, ...] | None = None) -> FetchResult:
    html = (FIX / name).read_text(encoding="utf-8")
    final = final_url or url
    return FetchResult(requested_url=url, final_url=final, hops=hops or (Hop(final, 200, "start"),),
                       status=200, content_type="text/html",
                       headers=MappingProxyType({"content-type": "text/html; charset=utf-8"}),
                       body=html.encode(), text=html)


class FakeFetcher:
    def __init__(self, result: FetchResult) -> None:
        self.result = result
        self.calls = 0

    def fetch(self, url: str, *, deadline: float | None = None) -> FetchResult:
        self.calls += 1
        return self.result
