# bs8666-bbs

Zero-dependency Python package and CLI for **BS 8666:2020 bar bending
schedule (BBS)** calculations and validation: cutting lengths, steel
weights by diameter, and schedule checking for reinforcing bar.

All examples in this repository are generic engineering examples.

## Supported BS 8666 shape codes

Dimensions A, B, C are scheduled (out-to-out) dimensions in mm,
`d` is the bar diameter in mm, and `r` is the minimum mandrel radius
(`r = 2*d` for `d <= 16` mm, `r = 3.5*d` for `d >= 20` mm).

| Code | Shape | Cutting-length formula |
|------|-------|------------------------|
| `00` | Straight bar | `A` |
| `11` | 90-degree L-bar | `A + B - 0.5*r - d` |
| `21` | U-bar | `A + B + C - r - 2*d` |
| `51` | Closed rectangular link/stirrup | `2*(A + B) + 12*d` |
| `63` | Closed link with 135-degree hooks | `2*(A + B) + 14*d` |

For closed links (51 and 63) the `12*d` / `14*d` terms are
**simplified hook allowances** closing the link, with A and B as the
out-to-out link dimensions. They are a scheduling approximation of
the exact BS 8666 hook geometry; for fabrication-critical work,
verify against the full standard and your detailer's requirements.

Cutting lengths are rounded up to the nearest 25 mm by default
(BS 8666 scheduling convention); pass `--no-round` / `round_up=False`
to disable.

Standard BS 4449 bar diameters (8, 10, 12, 16, 20, 25, 32, 40 mm)
and nominal mass per metre (kg/m) are built in. Validation flags
invalid shape codes, missing/negative dimensions, non-standard
diameters, and warns when a cutting length exceeds the default
12000 mm maximum stock bar length.

## Install

Requires Python >= 3.10. No third-party runtime dependencies.

```bash
pip install .
```

Or run straight from a checkout without installing:

```bash
PYTHONPATH=src python3 -m bs8666_bbs.cli --help
```

## CLI examples

Single bar calculation:

```bash
bs8666-bbs calc --shape-code 11 --diameter 12 -A 2400 -B 600 --quantity 10
```

```
Shape code:     11 (90-degree L-bar)
Diameter:       12 mm
Cutting length: 3000 mm
Quantity:       10
Total length:   30.000 m
Weight:         26.640 kg (0.026640 t)
```

Validate a CSV schedule (line-by-line errors/warnings):

```bash
bs8666-bbs validate examples/sample_bbs.csv
# PASS: 10 bar mark(s), 0 warning(s)
```

Steel summary by diameter (`--format table|json|csv`):

```bash
bs8666-bbs summary examples/sample_bbs.csv --format table
```

```
Dia (mm)   Bars   Length (m)  Weight (kg)  Weight (t)
-----------------------------------------------------
       8     90      135.000       53.325    0.053325
      10    108      153.900       94.956    0.094956
      12     48      153.200      136.042    0.136042
      16     36      219.000      345.801    0.345801
      20     16       67.200      165.715    0.165715
      25      8       58.800      226.615    0.226615
      32      6       70.800      446.960    0.446960
-----------------------------------------------------
   TOTAL    312                  1469.415    1.469415
```

## CSV schedule format

```csv
mark,diameter,shape_code,quantity,A,B,C
F01,16,00,24,5800,,
F02,12,11,32,2400,600,
C02,10,51,60,300,300,
```

See `examples/sample_bbs.csv` for a full generic example covering
all five shape codes.

## Library use

```python
from bs8666_bbs import BarSchedule, cutting_length

length = cutting_length("11", 12, {"A": 2400, "B": 600})  # 3000 mm

schedule = BarSchedule.from_csv("examples/sample_bbs.csv")
print(schedule.validate())            # [] when clean
print(schedule.summary_by_diameter())
print(schedule.total_weight_tonnes)
```

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## License

MIT — see `LICENSE`.
