"""Chống SSRF và DNS rebinding: chỉ cho kết nối tới IP công khai đã kiểm.

Phân giải tên miền MỘT lần, lọc IP, rồi fetcher kết nối thẳng tới IP đã kiểm (không phân giải lại).
"""
from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Collection

Resolver = Callable[[str, int], list[str]]


class BlockedAddress(Exception):
    """Tên miền chỉ phân giải ra IP nội bộ / bị cấm."""


class ResolveError(Exception):
    """Không phân giải được."""


def is_public(ip: str) -> bool:
    """True nếu IP được phép kết nối (định tuyến công khai, không phải multicast)."""
    try:
        addr = ipaddress.ip_address(ip.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address):
        mapped = addr.ipv4_mapped or addr.sixtofour
        if mapped is not None:
            return is_public(str(mapped))
        if addr in ipaddress.ip_network("64:ff9b::/96"):  # NAT64 trỏ về IPv4 nhúng
            return is_public(str(ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)))
    # is_global loại private, loopback, link-local, CGNAT 100.64/10, 198.18/15, reserved, unspecified...
    return addr.is_global and not addr.is_multicast


def system_resolver(host: str, port: int) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as exc:
        raise ResolveError(str(exc)) from exc
    seen: list[str] = []
    for _family, _type, _proto, _canon, sockaddr in infos:
        ip = str(sockaddr[0])
        if ip not in seen:
            seen.append(ip)
    return seen


def resolve_public(host: str, port: int, *, resolver: Resolver = system_resolver,
                   allow_ips: Collection[str] = ()) -> str:
    """Trả về IP đầu tiên được phép. `allow_ips` chỉ dùng trong test (mở 127.0.0.1)."""
    try:
        literal = ipaddress.ip_address(host.strip("[]"))
        ips = [str(literal)]
    except ValueError:
        ips = resolver(host, port)
    if not ips:
        raise ResolveError("không có địa chỉ")
    for ip in ips:
        if ip in allow_ips or is_public(ip):
            return ip
    raise BlockedAddress(f"{host} -> {', '.join(ips[:3])}")
