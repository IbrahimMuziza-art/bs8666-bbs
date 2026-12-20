# Contributing

Thanks for your interest in improving `bs8666-bbs`.

## Running tests

No third-party packages are needed — tests use the standard library
`unittest` framework:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Please make sure all tests pass before opening a pull request. CI runs
the same command on Python 3.11 and 3.12.

## Code style

- Python >= 3.10, standard library only — no new runtime dependencies.
- Type hints on public functions, docstrings explaining formulas and
  the standard they come from.
- Keep modules focused: reference data in `standards.py`, shape-code
  formulas in `shapes.py`, schedule/CSV logic in `schedule.py`, and
  argument parsing in `cli.py`.
- Generic engineering examples only — never commit private, client,
  or company data.

## Adding a new BS 8666 shape code

1. Add the code, its required dimension letters, and its name to
   `SHAPE_DIMENSIONS` / `SHAPE_NAMES` in `src/bs8666_bbs/shapes.py`.
2. Implement the cutting-length formula in `cutting_length()` and
   document it in the module docstring table, including any hook or
   bend allowances and whether they are exact or simplified.
3. Add the formula to the table in `README.md`.
4. Add unit tests in `tests/test_bbs.py` covering the new shape with
   and without 25 mm rounding, plus invalid-input cases.
5. If the shape needs new CLI flags or CSV columns, update `cli.py` /
   `schedule.py` and their tests in the same PR.

## Submitting a pull request

- Fork the repo, create a feature branch, and keep changes focused.
- Describe what changed and why, and reference the BS 8666 clause or
  formula source for any calculation change.
- Confirm the full test suite passes locally.
