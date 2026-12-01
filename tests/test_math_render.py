"""Tests for the Typst maths renderer (skipped when Typst is unavailable)."""

import unittest

try:
    import typst  # noqa: F401
    HAS_TYPST = True
except Exception:
    HAS_TYPST = False

from app.services.math_render import have_typst, render_math


@unittest.skipUnless(HAS_TYPST and have_typst(), "typst not installed")
class RenderMathTests(unittest.TestCase):
    """Every required maths category must typeset to a real image."""

    CASES = {
        "arithmetic": "3 times 4 + 5 div 2 = 22.5",
        "algebra": "3 x + 3 = 3",
        "quadratic": "x = frac(-b plus.minus sqrt(b^2 - 4 a c), 2 a)",
        "fractions": "frac((3 x + 1), (2 x - 5))",
        "simultaneous": "3 x + 2 y = 7 , x - y = 1",
        "trigonometry": "sin^2 theta + cos^2 theta = 1",
        "calculus": "integral_0^1 x^2 dif x = frac(1, 3)",
        "summation": "sum_(i=1)^(n) i = frac(n (n + 1), 2)",
        "matrix": "M = mat(-2, 0, 4; 0, -1, 6; 5, 6, 3)",
        "inequality": "-2 <= x < 5",
    }

    def test_renders_all_categories(self):
        for name, src in self.CASES.items():
            img = render_math(src, em_px=28.0, dpr=2.0)
            self.assertIsNotNone(img, f"{name} failed to render")
            self.assertGreater(img.width, 4, name)
            self.assertGreater(img.ascent, 4, name)
            self.assertGreaterEqual(img.descent, 0, name)
            self.assertTrue(img.png.startswith(b"\x89PNG"), name)

    def test_baseline_splits_ascent_descent(self):
        # a fraction hangs below the baseline: descent must be real
        img = render_math("frac(1, 2)", em_px=28.0, dpr=2.0)
        self.assertIsNotNone(img)
        self.assertGreater(img.descent, 4)
        self.assertGreater(img.ascent, 4)

    def test_bad_source_returns_none_not_error(self):
        self.assertIsNone(render_math("sqrt(unclosed{", em_px=20.0, dpr=1.0))
        self.assertIsNone(render_math("", em_px=20.0, dpr=1.0))

    def test_cache_returns_same_result(self):
        a = render_math("x^2 + 1", em_px=20.0, dpr=1.0)
        b = render_math("x^2 + 1", em_px=20.0, dpr=1.0)
        self.assertIs(a, b)

    def test_high_dpr_produces_larger_pixels(self):
        lo = render_math("x = 3", em_px=16.0, dpr=1.0)
        hi = render_math("x = 3", em_px=32.0, dpr=2.0)
        self.assertIsNotNone(lo)
        self.assertIsNotNone(hi)
        self.assertGreater(hi.width, lo.width)


if __name__ == "__main__":
    unittest.main()
