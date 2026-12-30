"""Proves the universal_memory test package is discovered by ``manage.py test``.

Owner seat: M4. Not tied to a roadmap criterion; keep it passing.
"""
import pkgutil

from django.test import SimpleTestCase

from universal_memory import tests as tests_pkg


class SkeletonHealthTests(SimpleTestCase):
    def test_skeleton_modules_are_discoverable(self):
        """Every test module in this package imports and is named test_*.py (05-CONVENTIONS.md section 5)."""
        names = sorted(m.name for m in pkgutil.iter_modules(tests_pkg.__path__))
        self.assertIn("test_sec_negative", names)
        self.assertIn("test_e2e_flow_a_basic_import", names)
        self.assertIn("test_r9_access_gateway", names)
        self.assertTrue(all(n.startswith("test_") for n in names), names)
