"""Chotto · Tầng 4 Sandbox: đọc trang trong môi trường cô lập trước khi cho mở.

Chỉ thư viện chuẩn. Chạy trên Python 3.14 và 3.15. Xem LLD.md và INTEGRATION.md.
"""
from .inspector import SandboxInspector
from .integration import apply_sandbox, build_inspector, merge_verdict
from .models import FetchResult, SandboxVerdict, Signal

__all__ = ["FetchResult", "SandboxInspector", "SandboxVerdict", "Signal",
           "apply_sandbox", "build_inspector", "merge_verdict"]
