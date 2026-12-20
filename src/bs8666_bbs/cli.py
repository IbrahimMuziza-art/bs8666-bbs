"""Command-line interface: calc, validate and summary subcommands."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys

from .schedule import BarSchedule
from .shapes import SHAPE_NAMES, cutting_length, normalise_shape_code
from .standards import mass_per_metre


def _add_dimension_flags(parser: argparse.ArgumentParser) -> None:
    for letter in ("A", "B", "C", "D"):
        parser.add_argument(
            f"-{letter}",
            f"--{letter.lower()}",
            type=float,
            default=None,
            dest=letter,
            help=f"scheduled dimension {letter} (mm)",
        )


def _cmd_calc(args: argparse.Namespace) -> int:
    dimensions = {
        letter: value
        for letter, value in (("A", args.A), ("B", args.B), ("C", args.C), ("D", args.D))
        if value is not None
    }
    try:
        code = normalise_shape_code(args.shape_code)
        length = cutting_length(
            code, args.diameter, dimensions, round_up=not args.no_round
        )
        weight = length / 1000 * mass_per_metre(args.diameter) * args.quantity
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Shape code:     {code} ({SHAPE_NAMES[code]})")
    print(f"Diameter:       {args.diameter:g} mm")
    print(f"Cutting length: {length:g} mm")
    print(f"Quantity:       {args.quantity}")
    print(f"Total length:   {length * args.quantity / 1000:.3f} m")
    print(f"Weight:         {weight:.3f} kg ({weight / 1000:.6f} t)")
    return 0


def _load_schedule(path: str) -> BarSchedule | None:
    try:
        return BarSchedule.from_csv(path)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return None


def _cmd_validate(args: argparse.Namespace) -> int:
    schedule = _load_schedule(args.csv_file)
    if schedule is None:
        return 2
    issues = schedule.validate()
    errors = [i for i in issues if i.severity == "error"]
    for issue in issues:
        print(issue)
    if errors:
        print(f"FAIL: {len(errors)} error(s), "
              f"{len(issues) - len(errors)} warning(s) "
              f"across {len(schedule.items)} bar mark(s)")
        return 1
    print(f"PASS: {len(schedule.items)} bar mark(s), "
          f"{len(issues)} warning(s)")
    return 0


def _cmd_summary(args: argparse.Namespace) -> int:
    schedule = _load_schedule(args.csv_file)
    if schedule is None:
        return 2
    errors = [i for i in schedule.validate() if i.severity == "error"]
    if errors:
        for issue in errors:
            print(issue, file=sys.stderr)
        print("error: fix validation errors before summarising",
              file=sys.stderr)
        return 1
    rows = schedule.summary_by_diameter()
    total_kg = schedule.total_weight_kg

    if args.format == "json":
        print(json.dumps(
            {
                "by_diameter": rows,
                "total_weight_kg": round(total_kg, 3),
                "total_weight_tonnes": round(total_kg / 1000, 6),
            },
            indent=2,
        ))
    elif args.format == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            ["diameter_mm", "bars", "total_length_m",
             "weight_kg", "weight_tonnes"]
        )
        for row in rows:
            writer.writerow([row["diameter_mm"], row["bars"],
                             row["total_length_m"], row["weight_kg"],
                             row["weight_tonnes"]])
        writer.writerow(["TOTAL", sum(r["bars"] for r in rows), "",
                         round(total_kg, 3), round(total_kg / 1000, 6)])
        print(buffer.getvalue(), end="")
    else:  # table
        print(f"{'Dia (mm)':>8} {'Bars':>6} {'Length (m)':>12} "
              f"{'Weight (kg)':>12} {'Weight (t)':>11}")
        print("-" * 53)
        for row in rows:
            print(f"{row['diameter_mm']:>8g} {row['bars']:>6} "
                  f"{row['total_length_m']:>12.3f} "
                  f"{row['weight_kg']:>12.3f} "
                  f"{row['weight_tonnes']:>11.6f}")
        print("-" * 53)
        print(f"{'TOTAL':>8} {sum(r['bars'] for r in rows):>6} "
              f"{'':>12} {total_kg:>12.3f} {total_kg / 1000:>11.6f}")
    return 0


def _schedule_rows(schedule: BarSchedule) -> list[dict]:
    return [
        {
            "mark": item.mark,
            "shape_code": normalise_shape_code(item.shape_code),
            "diameter_mm": item.diameter_mm,
            "quantity": item.quantity,
            "cutting_length_mm": item.cutting_length_mm(),
            "total_length_m": round(item.total_length_m, 3),
            "weight_kg": round(item.weight_kg, 3),
        }
        for item in schedule.items
    ]


def _cmd_schedule(args: argparse.Namespace) -> int:
    schedule = _load_schedule(args.csv_file)
    if schedule is None:
        return 2
    errors = [i for i in schedule.validate() if i.severity == "error"]
    if errors:
        for issue in errors:
            print(issue, file=sys.stderr)
        print("error: fix validation errors before exporting", file=sys.stderr)
        return 1
    rows = _schedule_rows(schedule)
    if args.format == "json":
        print(json.dumps(rows, indent=2))
    elif args.format == "csv":
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=list(rows[0]) if rows else
            ["mark", "shape_code", "diameter_mm", "quantity",
             "cutting_length_mm", "total_length_m", "weight_kg"])
        writer.writeheader()
        writer.writerows(rows)
        print(buffer.getvalue(), end="")
    else:
        print(f"{'Mark':<8} {'Shape':>5} {'Dia':>4} {'Qty':>5} "
              f"{'Cut (mm)':>9} {'Length (m)':>11} {'Weight (kg)':>12}")
        print("-" * 60)
        for row in rows:
            print(f"{row['mark']:<8} {row['shape_code']:>5} "
                  f"{row['diameter_mm']:>4g} {row['quantity']:>5} "
                  f"{row['cutting_length_mm']:>9g} "
                  f"{row['total_length_m']:>11.3f} {row['weight_kg']:>12.3f}")
        print("-" * 60)
        print(f"{'TOTAL':<8} {'':>5} {'':>4} "
              f"{sum(r['quantity'] for r in rows):>5} {'':>9} "
              f"{sum(r['total_length_m'] for r in rows):>11.3f} "
              f"{sum(r['weight_kg'] for r in rows):>12.3f}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bs8666-bbs",
        description="BS 8666 bar bending schedule calculations and validation",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    calc = sub.add_parser("calc", help="single bar calculation")
    calc.add_argument("--shape-code", required=True,
                      help="BS 8666 shape code (00, 11, 12, 21, 26, 31, 51, 63, 75)")
    calc.add_argument("--diameter", type=float, required=True,
                      help="bar diameter (mm)")
    calc.add_argument("--quantity", type=int, default=1)
    calc.add_argument("--no-round", action="store_true",
                      help="do not round cutting length up to nearest 25 mm")
    _add_dimension_flags(calc)
    calc.set_defaults(func=_cmd_calc)

    validate = sub.add_parser("validate", help="validate a CSV schedule")
    validate.add_argument("csv_file")
    validate.set_defaults(func=_cmd_validate)

    summary = sub.add_parser("summary", help="steel summary by diameter")
    summary.add_argument("csv_file")
    summary.add_argument("--format", choices=("table", "json", "csv"),
                         default="table")
    summary.set_defaults(func=_cmd_summary)

    schedule_cmd = sub.add_parser(
        "schedule", help="row-by-row BBS export")
    schedule_cmd.add_argument("csv_file")
    schedule_cmd.add_argument("--format", choices=("table", "json", "csv"),
                              default="table")
    schedule_cmd.set_defaults(func=_cmd_schedule)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
