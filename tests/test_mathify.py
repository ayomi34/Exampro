"""Tests for the plain-text maths converter (no Qt required)."""

import unittest

from app.utils.mathify import Segment, segment_text


def kinds(text):
    return [(s.kind, s.content) for s in segment_text(text)]


def math_src(text):
    return " ".join(s.content for s in segment_text(text) if s.kind == "math")


def has_math(text):
    return any(s.kind == "math" for s in segment_text(text))


class MathDetectionTests(unittest.TestCase):
    """The required test categories must be detected and converted."""

    def test_simple_arithmetic(self):
        src = math_src("Simple arithmetic: 3 × 4 + 5 ÷ 2 = 22.5")
        self.assertIn("times", src)
        self.assertIn("div", src)
        self.assertIn("= 22.5", src)

    def test_algebra(self):
        src = math_src("If 3x + 3 = 3, find the value of x")
        self.assertIn("3 x + 3 = 3", src)

    def test_quadratic_equation(self):
        src = math_src("Solve the equation 3x2 − 4x − 5 = 0")
        self.assertIn("3 x^2 - 4 x - 5 = 0", src)

    def test_fractions_vertical(self):
        src = math_src("Simplify (3x + 1)/(2x - 5)")
        self.assertIn("frac(", src)

    def test_simultaneous_equations(self):
        src = math_src("Solve the simultaneous equations 3x + 2y = 7, x - y = 1")
        self.assertIn("3 x + 2 y = 7", src)
        self.assertIn("x - y = 1", src)

    def test_trigonometry(self):
        src = math_src("Prove that sin2 θ + cos2 θ = 1")
        self.assertIn("sin^2 theta", src)
        self.assertIn("cos^2 theta", src)

    def test_calculus_integral(self):
        src = math_src(r"Evaluate \(\int_0^1 x^2 dx\)")
        self.assertIn("integral", src)
        self.assertIn("_0^1", src)

    def test_calculus_summation(self):
        src = math_src(r"Show that \(\sum_{i=1}^{n} i = n(n+1)/2\)")
        self.assertIn("sum", src)
        self.assertIn("_(i=1)^(n)", src)
        self.assertIn("(n+1)/2", src)

    def test_square_roots(self):
        src = math_src("Make L the subjects of the formula if d =√(42w/5l)")
        self.assertIn("sqrt(", src)
        self.assertIn("frac(", src)

    def test_matrices(self):
        src = math_src("Given matrix M = |-2 0 4; 0 -1 6; 5 6 3|, find M^T + 2M")
        self.assertIn("mat(-2, 0, 4; 0, -1, 6; 5, 6, 3)", src)

    def test_inequalities(self):
        src = math_src("Solve the inequality -2 ≤ x < 5")
        self.assertIn("<=", src)

    def test_scientific_notation(self):
        src = math_src("The mass is 2.9x105kg")
        self.assertIn("2.9 times 10^(5)", src)

    def test_chemistry_subscripts(self):
        src = math_src("The percentage of water of crystallization in ZnSO4.7H2O")
        self.assertIn('"ZnSO"_4', src)          # one upright run, not letter-spaced
        self.assertIn("H_2", src)
        self.assertNotIn('"Zn" "S"', src)

    def test_explicit_latex_passthrough(self):
        src = math_src(r"In the reaction \(2H_2(g) + O_2(g) \to 2H_2O(g)\), volume?")
        self.assertIn("H_2", src)
        self.assertIn("->", src)

    def test_explicit_integral_is_typst_safe(self):
        # "dx" must never survive as a bare word (typst: unknown variable)
        src = math_src(r"Evaluate \(\int_0^1 x^2 dx\)")
        self.assertIn("dif x", src)
        self.assertNotIn("dx", src.replace("dif x", ""))

    def test_unicode_minus_and_root(self):
        src = math_src("Given t=√(pq/r−r2q), make q the subject")
        self.assertIn("sqrt(", src)
        self.assertIn("r^2 q", src)


class ConservativeTests(unittest.TestCase):
    """Prose must stay prose - conservative detection."""

    def test_plain_question_is_text_only(self):
        segs = segment_text("What is the SI unit of force?")
        self.assertEqual([s.kind for s in segs], ["text"])

    def test_prose_with_letter_mention(self):
        segs = segment_text("The term 'x' refers to which of the following?")
        self.assertEqual([s.kind for s in segs], ["text"])

    def test_percentage_prose(self):
        self.assertFalse(has_math("A class has 3 students in the score band [0%,25)."))

    def test_empty_and_garbage(self):
        self.assertEqual(segment_text(""), [])
        self.assertTrue(segment_text("§§§ ??? !!")[0].kind == "text")

    def test_segments_carry_raw_for_fallback(self):
        for seg in segment_text("If 3x + 3 = 3, find x"):
            self.assertIsInstance(seg, Segment)
            if seg.kind == "math":
                self.assertIn("=", seg.raw)


class ConversionSafetyTests(unittest.TestCase):
    """Emitted Typst source must be well-formed enough to compile."""

    def test_no_unbalanced_dollars(self):
        for text in (r"Solve \(x^2 = 4\)", "2.9x105kg", "x = 1.75 or − 0.15"):
            self.assertNotIn("$", math_src(text))

    def test_percent_is_escaped_in_math(self):
        src = math_src(r"The yield is \(25\%\)")
        self.assertIn("\\%", src)

    def test_percent_in_prose_stays_text(self):
        segs = segment_text("The yield is 25% when x = 0.25")
        self.assertEqual(segs[0].kind, "text")
        self.assertIn("25%", segs[0].content)

    def test_words_never_leak_unquoted_in_math_runs(self):
        src = math_src("If 3x + 3 = 3, find the value of x")
        self.assertNotIn("find", src)


if __name__ == "__main__":
    unittest.main()
