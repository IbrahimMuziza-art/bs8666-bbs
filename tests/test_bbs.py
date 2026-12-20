"""Tests for bs8666_bbs (stdlib unittest, no extra installs)."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from bs8666_bbs.cli import main
from bs8666_bbs.schedule import BarItem, BarSchedule
from bs8666_bbs.shapes import cutting_length, round_up_25
from bs8666_bbs.standards import mandrel_radius, mass_per_metre

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


class TestStandards(unittest.TestCase):
    def test_mandrel_radius(self):
        self.assertEqual(mandrel_radius(12), 24)   # 2*d, d <= 16
        self.assertEqual(mandrel_radius(16), 32)
        self.assertEqual(mandrel_radius(20), 70)   # 3.5*d, d >= 20
        self.assertEqual(mandrel_radius(32), 112)

    def test_mass_per_metre(self):
        self.assertEqual(mass_per_metre(10), 0.617)
        self.assertEqual(mass_per_metre(25), 3.854)
        with self.assertRaises(ValueError):
            mass_per_metre(14)


class TestShapes(unittest.TestCase):
    def test_00_straight(self):
        self.assertEqual(cutting_length("00", 16, {"A": 5800}), 5800)

    def test_11_l_bar(self):
        # 2400 + 600 - 0.5*24 - 12 = 2976 -> 3000 rounded
        self.assertEqual(
            cutting_length("11", 12, {"A": 2400, "B": 600}, round_up=False),
            2976,
        )
        self.assertEqual(cutting_length("11", 12, {"A": 2400, "B": 600}), 3000)

    def test_21_u_bar(self):
        # 900 + 1800 + 900 - 24 - 24 = 3552 -> 3575 rounded
        dims = {"A": 900, "B": 1800, "C": 900}
        self.assertEqual(cutting_length("21", 12, dims, round_up=False), 3552)
        self.assertEqual(cutting_length("21", 12, dims), 3575)

    def test_51_closed_link(self):
        # 2*(300+300) + 12*10 = 1320 -> 1325 rounded
        self.assertEqual(
            cutting_length("51", 10, {"A": 300, "B": 300}, round_up=False),
            1320,
        )
        self.assertEqual(cutting_length("51", 10, {"A": 300, "B": 300}), 1325)

    def test_63_closed_link_135_hooks(self):
        # 2*(350+350) + 14*10 = 1540 -> 1550 rounded
        self.assertEqual(
            cutting_length("63", 10, {"A": 350, "B": 350}, round_up=False),
            1540,
        )
        self.assertEqual(cutting_length("63", 10, {"A": 350, "B": 350}), 1550)

    def test_12_l_bar_with_hook(self):
        # 3200 + 700 - 0.5*32 + 9*16 = 4028 -> 4050 rounded
        dims = {"A": 3200, "B": 700}
        self.assertEqual(cutting_length("12", 16, dims, round_up=False), 4028)
        self.assertEqual(cutting_length("12", 16, dims), 4050)

    def test_26_z_bar(self):
        # 1200 + 800 + 1200 - 24 - 24 = 3152 -> 3175 rounded
        dims = {"A": 1200, "B": 800, "C": 1200}
        self.assertEqual(cutting_length("26", 12, dims, round_up=False), 3152)
        self.assertEqual(cutting_length("26", 12, dims), 3175)

    def test_31_double_bend(self):
        # 1500+900+2400+900 - 1.5*70 - 3*20 = 5535 -> 5550 rounded
        dims = {"A": 1500, "B": 900, "C": 2400, "D": 900}
        self.assertEqual(cutting_length("31", 20, dims, round_up=False), 5535)
        self.assertEqual(cutting_length("31", 20, dims), 5550)

    def test_75_circular_link(self):
        import math
        expected = math.pi * (900 - 12) + 12 * 12
        self.assertAlmostEqual(
            cutting_length("75", 12, {"A": 900}, round_up=False), expected
        )
        self.assertEqual(cutting_length("75", 12, {"A": 900}), 2950)

    def test_new_shape_invalid_dimensions(self):
        with self.assertRaises(ValueError):  # 31 missing D
            cutting_length("31", 20, {"A": 1, "B": 1, "C": 1})
        with self.assertRaises(ValueError):  # 26 negative C
            cutting_length("26", 12, {"A": 100, "B": 100, "C": -1})
        with self.assertRaises(ValueError):  # 75 diameter <= bar dia
            cutting_length("75", 12, {"A": 12})
        with self.assertRaises(ValueError):  # 12 missing B
            cutting_length("12", 16, {"A": 1000})

    def test_rounding(self):
        self.assertEqual(round_up_25(3000), 3000)
        self.assertEqual(round_up_25(3001), 3025)
        self.assertEqual(
            cutting_length("00", 16, {"A": 5810}, round_up=False), 5810
        )
        self.assertEqual(cutting_length("00", 16, {"A": 5810}), 5825)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):  # invalid shape code
            cutting_length("99", 12, {"A": 1000})
        with self.assertRaises(ValueError):  # missing dimension
            cutting_length("11", 12, {"A": 1000})
        with self.assertRaises(ValueError):  # negative dimension
            cutting_length("11", 12, {"A": 1000, "B": -50})
        with self.assertRaises(ValueError):  # zero dimension
            cutting_length("00", 12, {"A": 0})
        with self.assertRaises(ValueError):  # bad diameter
            cutting_length("00", 0, {"A": 1000})


class TestSchedule(unittest.TestCase):
    def test_sample_csv_parses_and_validates(self):
        schedule = BarSchedule.from_csv(EXAMPLES / "sample_bbs.csv")
        self.assertEqual(len(schedule.items), 14)
        codes = {item.shape_code for item in schedule.items}
        self.assertEqual(codes, {"00", "11", "12", "21", "26", "31", "51", "63", "75"})
        self.assertEqual(schedule.validate(), [])

    def test_weights(self):
        item = BarItem("T01", 10, "00", 10, {"A": 6000})
        self.assertEqual(item.total_length_m, 60.0)
        self.assertAlmostEqual(item.weight_kg, 60 * 0.617)

    def test_summary_grouped_by_diameter(self):
        schedule = BarSchedule([
            BarItem("T01", 10, "00", 10, {"A": 6000}),
            BarItem("T02", 10, "51", 20, {"A": 300, "B": 300}),
            BarItem("T03", 20, "00", 4, {"A": 5000}),
        ])
        rows = schedule.summary_by_diameter()
        self.assertEqual([r["diameter_mm"] for r in rows], [10, 20])
        self.assertEqual(rows[0]["bars"], 30)
        self.assertAlmostEqual(
            schedule.total_weight_kg,
            sum(r["weight_kg"] for r in rows),
            places=2,
        )
        self.assertAlmostEqual(
            schedule.total_weight_tonnes, schedule.total_weight_kg / 1000
        )

    def test_validation_errors_and_warnings(self):
        schedule = BarSchedule([
            BarItem("E01", 14, "00", 1, {"A": 1000}),       # bad diameter
            BarItem("E02", 12, "99", 1, {"A": 1000}),       # bad shape
            BarItem("E03", 12, "11", 1, {"A": 1000}),       # missing B
            BarItem("E04", 12, "00", -2, {"A": 1000}),      # bad quantity
            BarItem("W01", 20, "00", 1, {"A": 13500}),      # > 12 m
        ])
        issues = schedule.validate()
        errors = [i for i in issues if i.severity == "error"]
        warnings = [i for i in issues if i.severity == "warning"]
        self.assertEqual(len(errors), 4)
        self.assertEqual(len(warnings), 1)
        self.assertIn("12000", warnings[0].message)


class TestCli(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_calc(self):
        code, out, _ = self.run_cli(
            ["calc", "--shape-code", "11", "--diameter", "12",
             "-A", "2400", "-B", "600", "--quantity", "10"]
        )
        self.assertEqual(code, 0)
        self.assertIn("Cutting length: 3000 mm", out)

    def test_validate_pass(self):
        code, out, _ = self.run_cli(
            ["validate", str(EXAMPLES / "sample_bbs.csv")]
        )
        self.assertEqual(code, 0)
        self.assertIn("PASS", out)

    def test_validate_fail(self):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False
        ) as fh:
            fh.write("mark,diameter,shape_code,quantity,A,B,C\n")
            fh.write("X01,14,00,1,1000,,\n")
            path = fh.name
        code, out, _ = self.run_cli(["validate", path])
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)

    def test_schedule_export_formats(self):
        sample = str(EXAMPLES / "sample_bbs.csv")
        code, out, _ = self.run_cli(["schedule", sample, "--format", "table"])
        self.assertEqual(code, 0)
        self.assertIn("Cut (mm)", out)
        self.assertIn("P01", out)
        self.assertIn("TOTAL", out)

        code, out, _ = self.run_cli(["schedule", sample, "--format", "json"])
        self.assertEqual(code, 0)
        rows = json.loads(out)
        self.assertEqual(len(rows), 14)
        self.assertEqual(
            set(rows[0]),
            {"mark", "shape_code", "diameter_mm", "quantity",
             "cutting_length_mm", "total_length_m", "weight_kg"},
        )

        code, out, _ = self.run_cli(["schedule", sample, "--format", "csv"])
        self.assertEqual(code, 0)
        self.assertIn("mark,shape_code,diameter_mm", out)
        self.assertIn("B07,31,20", out)

    def test_summary_formats(self):
        sample = str(EXAMPLES / "sample_bbs.csv")
        code, out, _ = self.run_cli(["summary", sample, "--format", "table"])
        self.assertEqual(code, 0)
        self.assertIn("TOTAL", out)

        code, out, _ = self.run_cli(["summary", sample, "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertGreater(data["total_weight_kg"], 0)

        code, out, _ = self.run_cli(["summary", sample, "--format", "csv"])
        self.assertEqual(code, 0)
        self.assertIn("diameter_mm,bars", out)


if __name__ == "__main__":
    unittest.main()
