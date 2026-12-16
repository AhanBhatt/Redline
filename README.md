![Redline, CAD revision intelligence](docs/media/banner.svg)

# Did the supplier change only what we asked for?

The buyer asked for a larger center bore. The supplier delivered it and enlarged a mounting hole, too. Redline pairs the buyer’s words with dimensions recovered from two STEP files, so a reviewer can find the extra cut, draft a correction and check the next revision.

![Ten seconds in Redline showing the H2 cut, cross-section and correction draft](docs/media/demo.gif)

[Download v1.0.0](https://github.com/AhanBhatt/Redline/releases/tag/v1.0.0) · [Watch the 60-second walkthrough](docs/media/walkthrough.webm) · [Read the measured results](docs/results.md) · [Check supported geometry](docs/geometry.md)

## Run locally

Use Python 3.13 and a browser with WebGL 2. Create and activate a virtual environment in the repository root.

```sh
python -m venv .venv
# PowerShell
.\.venv\Scripts\Activate.ps1
# On macOS or Linux use . .venv/bin/activate instead
python -m pip install -r requirements.txt
python -m api
```

Open [Redline on port 8000](http://127.0.0.1:8000). Windows users can also start it with `.\Start-Redline.ps1`. The server binds to loopback. The default rules reader works offline. A local language model can extract instructions from prose, with a separate check against the source text. Choose **Rules + local AI** to try rules first or choose **Local AI** for model extraction. See [model setup, CPU settings and adapter instructions](docs/intent.md).

### Try a review

1. Open **As received** on the sample motor mount. Revision B has the requested H5 change from Ø32 to Ø40 mm. Select **H2** in the model or the findings list. The original opening was Ø10 mm. It now measures Ø14 mm. The note says “Keep the four mounting holes unchanged.”
2. Toggle **Section** or drag the comparison slider. Dashed lines show A. Solid lines show the revision. Drag to orbit, use the wheel to zoom, or focus the model and use the arrows, plus, minus and Home.
3. Choose **Draft correction**. Edit the draft, enter a reviewer and a reason, then save. Only the local purchasing simulator receives the event.
4. Open the sample selector and choose **Corrected**. Redline compares C against A. H2 is back to Ø10 mm and H5 is Ø40 mm. Review the PASS, sign off and export the evidence as PDF or JSON.
5. Try **Unclear request** to see CLARIFY. Open **History** to replay the saved measurements or **New review** to import your own pair.

![Revision B in the 3D workspace with the extra mounting-hole edit selected](docs/media/overview.png)

**Inspect the cut.** The section follows the selected hole. The same feature ID links its location, before and after measurements and source text.

![A section through the selected feature with measurement evidence](docs/media/section.png)

**Check the correction.** Only a current PASS can be approved. Redline rejects a stale sign-off with HTTP 409. Approval always requires a human decision.

![Corrected revision C after the unwanted change was removed](docs/media/corrected.png)

**Ask for a dimension.** An unclear target needs a buyer response. A failed reader or unsupported solid blocks approval. An operator can record an interpretation with a literal quotation for manual review.

![Clarification requested because the buyer did not specify the target diameter](docs/media/clarify.png)

[Inspect a circular flange](docs/media/flange.png) · [See the phone layout](docs/media/mobile.png)

### CLI and imports

```sh
python -m api example B local/example
python -m api review local/example --mode rules
```

The first command generates actual STEP files, a note and a ready manifest. The second writes a JSON run. Check the decision even on exit code 0. Use a different data directory for concurrent CLI and server work. The [import contract](docs/import.md) covers multipart requests, the watched folder, retries and [local API explorer](http://127.0.0.1:8000/docs).

## How a recommendation is made

```mermaid
flowchart TD
  A[Original STEP] --> X[Measure original]
  B[Revised STEP] --> Y[Measure revision]
  X --> F[Match holes and check residuals]
  Y --> F
  X --> I[Interpret request]
  N[Buyer note] --> I
  I -->|Quoted targets| R[Reconcile edits]
  F -->|Observed changes| R
  R --> J[(Local journal)]
  J --> V[3D review and reports]
  V --> H[Human decision]
  H --> T[Simulated purchasing inbox]
```

An isolated worker reads trimmed planes, cylinders and edges before rendering. The request reader sees the original inventory and note only. It has no access to the revised file or measured changes. A deterministic comparison identifies extra, missing, incorrect and requested edits. The WebGL viewer reconstructs the measured surfaces. The [design notes](docs/design.md) explain the tradeoffs and comparison products.

| Supported today | Needs engineering review |
|---|---|
| One aligned millimetre solid, centered in XY, base at Z = 0 | Assemblies, uncertain units, transformations or changed outer dimensions |
| Rectangular plates, equal rounded corners, flat circular flanges | Stepped flanges, chamfers, pockets, blind or angled cuts |
| Up to 128 vertical circular through holes | Thread geometry, edge breakouts, competing matches or unexplained material |
| Diameter changes, unique short moves, additions, removals, multiple edits | Arbitrary replacements, ambiguous correspondence, PMI or GD&T |

The numerical gate is 0.001 mm. A specified diameter tolerance such as ±0.2 mm applies to its target independently. The optional Open CASCADE mode can also measure material added and removed on some single solids that require manual feature review. [Geometry checks and known limits](docs/geometry.md)

## What worked and what failed

On the initial frozen set, the geometry reader recovered **48 of 48** observed edit sets. The hybrid reader issued **0 false passes out of 32**, accepted just **5 of 16** valid revisions and held **1 of 8** extra-change cases. The direct model judge correctly classified **32 of 48** revisions versus **15 of 48** for hybrid. The direct judge remains an evaluation control. In the release-source study, hybrid asked for clarification on every case and got **8 of 48** decisions right. The direct judge got **40 of 48** right and passed one revision with an unauthorized change. Use short, explicit instructions and check the evidence.

An early rules reader asked for clarification when the note explicitly prohibited the supplier’s H1 enlargement. That error appeared on four stress designs. The corrected reader got all four right on replay. [AI comparisons and raw results](docs/results.md)

| Geometry CLI on the same eight pairs | Correct trials | p50 | p95 |
|---|---:|---:|---:|
| Redline | 24/24 | 68 ms | 74 ms |
| CADelta | 24/24 | 927 ms | 1,058 ms |
| caddiff | 21/24 | 414 ms | 15,155 ms |

All trials completed. caddiff missed the equal-volume hole exchange on all three repeats. The numbers include CLI startup and required outputs on the same Linux runner. CADelta writes a colored STEP and caddiff generates a FreeCAD report. Redline writes JSON. [Comparison protocol and data](docs/evaluation.md#matched-linux-results)

This is a single-user local application. It has no authenticated identity, tamper-proof journal or live supplier integration. Files and review history remain in plaintext under `local/` by default. Verify the feature IDs, request and datum before taking action.

## Check the build and reproduce measurements

With the virtual environment active, install the pinned development dependencies. Browser testing needs Chromium. Type checking uses Node.js and npm.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
ruff check api eval tests scripts
ruff format --check api eval tests scripts
npx --yes --package typescript@5.9.3 tsc -p web
python -m scripts.build
python -m scripts.browser --out local/screens
```

The [main workflow](.github/workflows/ci.yml) runs the browser journey against the staged application in `dist/redline`. For measurement, choose a new output filename for each execution.

```sh
python -m eval.run --suite dev --mode rules --out local/dev.json
python -m eval.run --suite validation --mode regex --out local/regex.json
python -m eval.run --suite stress --mode rules --out local/stress.json
python -m eval.compare --repeats 3 --out local/geometry.json
# With the local model configured
python -m eval.live --out local/live.json
python -m eval.run --suite validation --mode hybrid --out local/hybrid.json
```

See the [evaluation protocol](docs/evaluation.md) for model baselines, timing boundaries and input digests. The [optional workflows](docs/optional-ci.md) cover independent CAD import and matched third-party CLI trials. [HANDOFF.md](HANDOFF.md) tracks verification and outstanding release work.

## Data and credits

The public samples, screenshots and browser recordings use generated parts. The standard benchmark adapts the Redline starter’s synthetic plate specification. The stress cases and two later request sets are separately generated. [Independent STEP probes](docs/geometry.md) cite FreeCAD library, FoldaRap and jCAE files. No supplier files, external CAD models or model weights are bundled.

The interface uses [Inter](web/fonts/OFLInter.txt) and [IBM Plex Mono](web/fonts/OFLPlex.txt) under the SIL Open Font License.
