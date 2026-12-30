"""1.45.0: found beside the built 1.44 (2026-12-30): the processor has one name on every page, however Windows writes it."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lmonitor.engine import SystemInfo
from lmonitor.hardware import hardware_layout as H


class Name(unittest.TestCase):
    def test_registry_name_has_no_marks(self):
        raw = "12th Gen Intel(R) Core(TM) i7-12700H"
        with mock.patch("lmonitor.hardware.intro_info._reg", lambda *a: {"ProcessorNameString": raw}):
            self.assertEqual(H._cpu_registry(), "12th Gen Intel Core i7-12700H")

    def test_system_info(self):
        import winreg
        real = winreg.QueryValueEx
        with mock.patch.object(winreg, "QueryValueEx", lambda k, n: ("AMD Ryzen(TM) 7 5800H ", 1) if n == "ProcessorNameString" else real(k, n)):
            i = SystemInfo(mock.MagicMock(), mock.MagicMock()); i._windows()
            self.assertEqual(i.cpu_registry, "AMD Ryzen 7 5800H")


if __name__ == "__main__":
    unittest.main()
