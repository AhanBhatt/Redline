# Geometry contract

Redline measures analytic faces and their trimmed boundaries in STEP Part 21 files. The native Python reader intentionally covers a narrow set of B-reps. A part outside this set needs engineering review, even if its shape looks familiar in another viewer.

| Input | Covered | Routes to review |
| --- | --- | --- |
| Product | One directly represented manifold solid, closed shell, explicit SI millimetres, recognized AP203, AP214 or AP242 header | Assemblies, indirect placements, multiple bodies, missing or conversion-based units, declared length uncertainty over 0.001 mm |
| Datum | Centered in XY, base at Z = 0, height along +Z | Offset, tilted or transformed parts |
| Plate | Rectangle with four straight sides and optionally four equal, tangent quarter-round corners | Other outlines, chamfers, face splits beyond the recognized topology |
| Flange | Constant-thickness circular disk | Hubs, tapers and stepped profiles |
| Holes | 0–128 non-overlapping vertical circular through holes, diameter above 0.001 mm | Blind cuts, threads modeled in geometry, bores that break through an edge, offsets between rims |
| Differences | Diameter edits, isolated small XY shifts, one-sided additions or removals, simultaneous edits | Changed envelope, competing matches, unresolved replacements and apparent pattern rotation |

The reader follows the [advanced B-rep representation](https://www.steptools.com/docs/stp_aim/html/t_advanced_face.html) to every face. Each edge must have two uses with opposite orientation. Closed planar rims are traced through oriented edges and vertex references. A circular wire must make one full turn within 0.001 mm of circumference. Each side panel connects one top and one bottom edge with two vertical edge uses, which may share a seam. The supporting plane or cylinder must agree with the boundary. For surface and seam curves the reader uses their 3D geometry. It does not independently validate supplementary 2D parameter curves or certify STEP schema compliance.

For both planar caps the reader integrates signed area from chords and circular segments. It also computes a Boolean symmetric difference between the trimmed profile and a reconstruction from the recovered dimensions. Horizontal sections intersect lines and circular arcs directly. The union of both sets of crossings partitions each scanline into alternating strips of agreement and disagreement. Two-point Gauss quadrature estimates disagreement area between successive vertices and circular extrema. The largest area discrepancy times thickness must stay below or equal to 0.01 mm³. This numerical cross-check is specific to validated straight extrusions. It does not establish the absence of arbitrary 3D features on other parts.

## Matching

The original inventory runs from back to front, then left to right within a row, with a centered opening last. IDs start at H1. The matcher ignores the revised file's ordering, labels and diameters. Unique XY matches within 0.001 mm are fixed first. The remaining candidates must be unique in both directions within 10% of the shorter span, capped at 10 mm. Leftovers on one side represent additions or removals. Leftovers on both sides block comparison. An apparent common rotation of matched centers requires review. Symmetry can make a changed placement indistinguishable from the original. The algorithm does not infer machining history, feature names, materials, PMI or GD&T.

The numerical gates handle coordinate noise. They do not establish acceptable manufacturing tolerances. Reviewers should confirm the datum, units and feature labels before relying on a recommendation.

## Reproduce

Run `python -m pytest -q tests/test_geometry.py` for the geometry suite. The deterministic writer creates AP214 solids with shared edges and explicit product and unit contexts. The parser consumes only STEP bytes. It never receives the generating dimensions or fixture ID.

### Independent STEP checks

The analytic reader measured three unmodified public DIN 125 flat washers from the [FreeCAD library](https://github.com/FreeCAD/FreeCAD-library/tree/abe9eaf5243196137c68b25dda740b30dae6a423/Mechanical%20Parts/Fasteners/Washers/Metric). All three had a centered through hole and a zero numerical residual. These are model measurements rounded for display. They make no claim about compliance with a standard.

| Source | OCCT exporter | Outside Ø (mm) | Bore Ø (mm) | Thickness (mm) | Volume (mm³) |
| --- | --- | ---: | ---: | ---: | ---: |
| [M3](https://github.com/FreeCAD/FreeCAD-library/blob/abe9eaf5243196137c68b25dda740b30dae6a423/Mechanical%20Parts/Fasteners/Washers/Metric/DIN%20125%20class%204%20M3%20Flat%20Washer.step) | 6.8 | 7 | 3.2 | 0.5 | 15.221 |
| [M8](https://github.com/FreeCAD/FreeCAD-library/blob/abe9eaf5243196137c68b25dda740b30dae6a423/Mechanical%20Parts/Fasteners/Washers/Metric/DIN%20125%20class%204%20M8%20Flat%20Washer.step) | 6.5 | 16 | 8.4 | 1.8 | 262.160 |
| [M10](https://github.com/FreeCAD/FreeCAD-library/blob/abe9eaf5243196137c68b25dda740b30dae6a423/Mechanical%20Parts/Fasteners/Washers/Metric/DIN%20125%20class%204%20M10%20Flat%20Washer.step) | 6.7 | 20 | 10.5 | 2.2 | 500.652 |

To reproduce these checks, save each linked raw file under `local/` with its original name. Run this Python snippet from the repository root.

```python
from hashlib import sha256
from pathlib import Path
from api.geometry import extract

for size, digest in [
    (3, "accaf8e883e9584c710a805755f8dbc804c76316565a50d6fb04f8e6ceb693a7"),
    (8, "53b5666c7796144a9c9d8eb3077dfda79a81c8d49535856093ab48d44a25082d"),
    (10, "87c116f0b9ce16a143182f3b8a045dd1c3faf521a113db2d9a4a4994188591e2"),
]:
    data = Path(f"local/DIN 125 class 4 M{size} Flat Washer.step").read_bytes()
    assert sha256(data).hexdigest() == digest
    print(size, extract(data))
```

Two additional public examples exercised the rejection path. The [FoldaRap printer bed plate](https://github.com/xoan/FoldaRap/blob/eaef302dd42ba4b994caa863a3b8f0edb2c05b67/step/parts/bed-plate.step) uses conical surfaces and correctly routed to review. The [jCAE Open CASCADE 6.3 cube](https://github.com/jeromerobert/jCAE/blob/master/occjava/test/input/cube.stp) had a base at −1 mm and also blocked analysis. Translating its solid geometry by +1 mm in Z while leaving the representation frame fixed yielded an aligned 2 × 2 × 2 mm solid with volume 8 mm³ and zero holes. These checks are separate from the generated benchmarks. No third-party CAD data is bundled.

### Additional Open CASCADE validation

Install `cadquery==2.6.1` and set `REDLINE_KERNEL=occt` to require a second check using [CadQuery STEP import](https://cadquery.readthedocs.io/en/latest/importexport.html). The worker reimports the original bytes, validates the solid, rebuilds the component independently, and measures both directed 3D cuts. The sum of residual volumes and the mass-property discrepancy each have a 0.01 mm³ ceiling. If this mode is selected, a missing kernel or failed cut blocks the run. The analytic checks still apply. This mode requires a fresh verification on each supported platform.

Run `python -m pytest -q tests/test_geometry.py::test_bidirectional_cadquery_interoperability` after installation. The optional test imports a generated file into Open CASCADE and reads an independently exported solid back into Redline. A skipped test supplies no interoperability evidence.

### Solid comparison outside the feature matrix

With `REDLINE_KERNEL=occt`, Redline can also measure added and removed volume for an otherwise unsupported pair of directly represented, valid millimetre solids. It keeps the supplied coordinates, computes both directed Boolean cuts and checks agreement between the two implied common volumes. The result remains REVIEW. The volume evidence appears in the review rail, the evidence dialog and both report formats. Feature matching and 3D annotations still use the support matrix above.

We ran the two [CADProps-authored bearing housing samples](https://www.cadprops.com/tools/compare-cad-files/#try-a-comparison-with-one-enlarged-mounting-hole) through Open CASCADE. The original contained 206,474.307 mm³ and the revision 206,021.918 mm³. The two cuts measured 452.389 mm³ removed and zero added. The shape has features outside the supported recognition scope. The public files were downloaded for local verification. Redistribution rights were not established, so the files are omitted.

| Download | SHA-256 |
|---|---|
| [Original](https://www.cadprops.com/samples/bearing-housing.step) | `dd973d9b0d999f8dc7d5482bdb2db8a66246ed28b64c1b3a0bc4402c9487b1b3` |
| [Revision B](https://www.cadprops.com/samples/bearing-housing-rev-b.step) | `46d8df750b903fc27164d3a8fe93bfadb973c3f41688bdb9c720d6d6c804f85` |
