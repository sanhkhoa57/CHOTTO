import unittest

from chotto.sandbox import netguard


class NetguardTest(unittest.TestCase):
    def test_is_public(self) -> None:
        blocked = ["127.0.0.1", "10.1.2.3", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1",
                   "198.18.0.1", "0.0.0.0", "224.0.0.1", "::1", "fe80::1", "fc00::1", "::ffff:127.0.0.1",
                   "::ffff:10.0.0.1", "2002:0a00:0001::1", "64:ff9b::a00:1", "not-an-ip"]
        allowed = ["8.8.8.8", "1.1.1.1", "113.160.1.1", "2606:4700:4700::1111", "::ffff:8.8.8.8"]
        for ip in blocked:
            self.assertFalse(netguard.is_public(ip), ip)
        for ip in allowed:
            self.assertTrue(netguard.is_public(ip), ip)

    def test_resolve_picks_first_public(self) -> None:
        ip = netguard.resolve_public("x.test", 80, resolver=lambda h, p: ["10.0.0.1", "8.8.8.8"])
        self.assertEqual(ip, "8.8.8.8")

    def test_resolve_all_private_blocked(self) -> None:
        with self.assertRaises(netguard.BlockedAddress):
            netguard.resolve_public("x.test", 80, resolver=lambda h, p: ["10.0.0.1", "127.0.0.1"])

    def test_ip_literal_not_resolved(self) -> None:
        def boom(h: str, p: int) -> list[str]:
            raise AssertionError("không được phân giải IP literal")
        with self.assertRaises(netguard.BlockedAddress):
            netguard.resolve_public("127.0.0.1", 80, resolver=boom)

    def test_allow_ips_for_tests(self) -> None:
        self.assertEqual(netguard.resolve_public("127.0.0.1", 80, allow_ips={"127.0.0.1"}), "127.0.0.1")


if __name__ == "__main__":
    unittest.main()
