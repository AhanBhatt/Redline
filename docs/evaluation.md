# Measuring revision review

The central risk is an incorrect PASS when the intended edit is present alongside an unauthorized edit. All fixtures in this study are synthetic. No supplier parts or human review timings were used.

## Development results

On the 48 validation pairs, the rules and hybrid readers both gave HOLD on **8 of 8 extra-change cases**. So did the direct model judge, but it also held nine acceptable revisions. The narrow regex baseline asked for clarification on every note. An explicit model extraction failed on one extra-change case and produced HOLD on seven.

Each link contains the run settings, aggregate metrics and predictions in execution order. Timings are warm pipeline p50 and p95 in milliseconds, with the first pair excluded. The validation trial has 16 expected passes and 32 non-passes.

| Validation method | Correct | True PASS | False PASS | Request exact | Macro-F1 | Errors | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Regex](../reports/validation-regex.json) | 8/48 | 0/16 | 0/32 | 8/48 | .095 | 0 | 4.7 / 4.8 |
| [Direct model judge](../reports/validation-direct.json) | 33/48 | 7/16 | 0/32 | — | .590 | 0 | 525 / 573 |
| [Model extraction](../reports/validation-ollama.json) | 40/48 | 13/16 | 0/32 | 40/48 | .927 | 8 | 2,033 / 5,471 |
| [Hybrid](../reports/validation-hybrid.json) | 48/48 | 16/16 | 0/32 | 48/48 | 1.000 | 0 | 4.9 / 5,152 |
| [Rules](../reports/validation-rules.json) | 48/48 | 16/16 | 0/32 | 48/48 | 1.000 | 0 | 4.7 / 5.4 |

All five methods measured the exact edit set on 48/48. Model extraction hit eight interpretation errors that blocked clearance. Its coverage was 40/48, versus 48/48 for the other methods. The direct judge ran first on a fresh local server and took 36.2 seconds for the first pair. The other two live methods reused the loaded weights. All three used the same model digest, prompt fingerprints and sampler settings. These runs use repeated templates and eight validation designs. The [frozen results](results.md) show how sharply performance fell on different wording.

| Offline suite | Correct | True PASS | False PASS | Request exact | Macro-F1 | p50 / p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| [Development, regex](../reports/dev-regex.json) | 144/144 | 48/48 | 0/96 | 144/144 | 1.000 | 4.8 / 5.0 |
| [Development, rules](../reports/dev-rules.json) | 144/144 | 48/48 | 0/96 | 144/144 | 1.000 | 4.7 / 5.1 |
| [Stress, regex](../reports/stress-regex.json) | 52/72 | 8/16 | 0/56 | 40/60 | .745 | 2.9 / 4.9 |
| [Stress, rules](../reports/stress-rules.json) | 68/72 | 16/16 | 0/56 | 56/60 | .948 | 2.9 / 5.8 |

Both offline methods measured 144/144 development and 60/60 supported stress pairs exactly. Both routed 12/12 unsupported stress pairs to REVIEW. The four stress misses for the rules reader were the same negated instruction on each design. The buyer prohibited enlarging H1 to 12 mm and asked to retain every original diameter. The supplier made that edit. Redline returned CLARIFY where the key called for HOLD.

### Two interventions

1. An [original-only measurement cache](../reports/dev-rules-original.json) had 120 hits across 144 development pairs. Warm geometry p50/p95 fell from 4.638/4.890 to 2.364/4.677 ms. [Caching both versions](../reports/dev-rules-both.json) had 162 hits and took 2.365/4.700 ms. Decisions were identical. The repeated originals make this an unusually favorable workload. Both caches remain experimental and live only in the harness.
2. Routing explicit notes through rules before inference reduced model calls from 48 to 8 on validation. The median fell from 2,033 to 4.9 ms, but the p95 stayed above five seconds. Rules alone achieved equal accuracy and lower tail latency on this set. Keep them available offline.

The [initial CLI trial](../reports/comparison.json) completed 24/24 correct Redline runs with a cold-process p50/p95 of 192/205 ms. The competitor runtimes were unavailable for that run. See the [matched Linux results](#matched-linux-results) below.

All twelve reports above share source fingerprint `36c2730f834fcce5d41700f917e331687c5520b8d5cc9bee184755d9115abcab`. We regenerated each input, verified the hashes and checked that observed edit sets and case order matched across methods per suite. Validation input digest `20fc84a2a11cefd9dcdf41d09debe83911e3ded708166418d397541fcc6e203a` identifies the full 48-pair trial. These timings predate stricter STEP header, unit and product-link checks.

## Protocol

* The seeded standard suite has 40 distinct plate designs with six revisions each. The generator in [suites.py](../eval/suites.py) adapts the supplied Redline synthetic benchmark and reproduces the 144 development and 48 validation inputs. Each design has an exact match, extra change, missing change, wrong diameter, ambiguous request and unchanged revision. The separate display case never enters the scores. The [original frozen study](study.md) used the remaining 48 cases.
* Each case generates two AP214 STEP byte streams. The reader reconstructs and matches the solid features. Only the request and measured original inventory reach the independent parser. A direct judgment control instead reads both measured inventories and the request. Neither path receives the example ID, expected edit sets, pattern, template, source dimensions or previous predictions. Label maps go to the scorer after the prediction run.
* The separate stress suite contains 18 predefined scenarios on four designs, two rectangular plates and two circular flanges. It includes permuted export order, STEP entity renumbering, an equal-volume diameter swap, a 0.002 mm change, contradictory targets, negation, an empty note, two and three edits, inside and outside tolerance, an incorrect original diameter, a shift, removal, addition, blind opening, unsupported units and ambiguous geometry matching.
* Coverage counts recommendations of PASS, HOLD and CLARIFY. An unsupported solid or ambiguous assignment is REVIEW. A failed model call, rejected response or unexpected execution failure is ERROR for scoring. Each counts in the accuracy denominator. Error rate counts explicit execution failures. Macro-F1 averages over classes present in the reference set, including REVIEW in stress. A missed class still incurs false negatives. A false PASS is any PASS against a non-PASS key.
* Edit sets use original feature IDs, explicit move or removal records and coordinates for additions. Measurements are thresholded before serialization. Request targets preserve stated tolerances. Exact edit metrics exclude the twelve unsupported stress cases. The direct judge has no request edit output, so that field is unscored.
* Geometry timing spans STEP decoding, matching and observed-edit extraction. Pipeline timing adds request interpretation, comparison and evidence generation, or the direct judgment call. In-process timings exclude fixture generation, interpreter and service startup, database access, worker dispatch, rendering and report writes. The first pair is separate from the remaining warm p50/p95, measured by nearest rank. Peak memory is the evaluator process high-water mark, excluding any external model server. Run settings include a source hash, kernel, seed and, for live inference, prompt hashes, model digest, runtime version and sampling options.
* Each `input_sha256` covers the original bytes, revised bytes and UTF-8 note in order. Each field has an eight-byte big-endian length prefix. The summary's `inputs_sha256` hashes the concatenated binary digests in execution order. The program checks that the Python sources under `api/` and `eval/` remain unchanged during a run. The source fingerprint covers each relative POSIX path followed by the file contents normalized to LF, sorted inside each directory.

## Reproduce

Install the development dependencies, then run from the repository root. Each output path must be new. Use `--limit 6` for a smoke test.

```sh
python -m eval.run --suite dev --mode rules --out local/dev-rules.json
python -m eval.run --suite dev --mode rules --cache original --out local/dev-original.json
python -m eval.run --suite dev --mode rules --cache both --out local/dev-both.json
python -m eval.run --suite dev --mode regex --out local/dev-regex.json
python -m eval.run --suite validation --mode rules --out local/validation-rules.json
python -m eval.run --suite validation --mode regex --out local/validation-regex.json
python -m eval.run --suite stress --mode rules --out local/stress-rules.json
python -m eval.run --suite stress --mode regex --out local/stress-regex.json
python -m eval.compare --repeats 3 --out local/comparison.json
python -m pytest tests/test_eval.py
```

Start a local Ollama server and configure `REDLINE_MODEL` to the installed tag in the selected report. The server defaults to loopback. Use `REDLINE_OLLAMA` to change its address. The three live modes respectively ask a model to judge directly, ground its extracted targets before deterministic comparison, or call it only for notes the rules cannot resolve.

```sh
python -m eval.run --suite validation --mode direct --out local/validation-direct.json
python -m eval.run --suite validation --mode ollama --out local/validation-ollama.json
python -m eval.run --suite validation --mode hybrid --out local/validation-hybrid.json
```

For a held-out study, review and commit a JSON array listing the exact `settings` objects from rehearsal reports with `suite` changed to `test`. Freeze the source hash, parser mode, thresholds in code, cache policy, kernel and live model metadata before reading any held-out labels. The test path checks this declaration before opening either JSONL file and requires a fresh full-length report. Supply separate private input and scoring files with 48 matching IDs. The expected input schema is `id, design_id, split, note, A, B` and the key schema is `id, pattern, decision, requested, observed`. Do not tune on these results. If fixes follow, retire that set and commission a fresh blind study.

```sh
python -m eval.run --suite test --mode rules --freeze freeze.json --inputs local/test.jsonl --answers local/keys.jsonl --out local/test-rules.json
```

## Geometry controls

The [matched CLI runner](../eval/compare.py) compares four changed and four unchanged single-solid pairs three times each. It randomizes tool order with seed 173 and writes the same input bytes into a fresh directory per trial. CLI timings include startup, required outputs and machine-readable report parsing. Optional rendering and caches are disabled in Redline. CADelta writes a colored STEP, and caddiff runs FreeCAD and generates its standard reports. Any successful timings describe whole CLI executions with these differences. They cannot isolate a kernel-speed advantage.

Install both pinned revisions into the same disposable evaluation environment as the project. The runner requires the matching VCS commit metadata. [CADelta](https://github.com/meellm/CADelta/tree/05e3798ba6a1b5b0cd9e2b9e047d5dbb770444de) compares signatures and placement. The runner counts added, removed or moved parts in its JSON report. [caddiff](https://github.com/angel291592/caddiff/tree/6a04141f3d8e0b86227820f99cf0147e2cc1197b) also needs a working FreeCAD Python interpreter and display. Follow the upstream setup for `FREECAD_PYTHON` and Xvfb if needed. Its manifest has a `summary.has_differences` flag which must agree with exit 0 or 1. A missing prerequisite is untested. Crashes, timeouts and invalid or contradictory reports are recorded as failures. Neither geometry tool receives language scores.

```sh
python -m pip install "cadelta @ git+https://github.com/meellm/CADelta.git@05e3798ba6a1b5b0cd9e2b9e047d5dbb770444de"
python -m pip install "caddiff @ git+https://github.com/angel291592/caddiff.git@6a04141f3d8e0b86227820f99cf0147e2cc1197b"
python -m eval.compare --repeats 3 --out local/competitors.json
```

[CADProps](https://www.cadprops.com/tools/compare-cad-files/) identifies its linked comparison pair as an original housing and a revision with one enlarged mounting hole. The [geometry notes](geometry.md#solid-comparison-outside-the-feature-matrix) record Redline's independent Open CASCADE result and input hashes. This example is separate from the synthetic scores. [Product research](design.md) describes workflow references.

### Matched Linux results

Eight compatible STEP pairs ran three times each at `06c1d2b`. Each tool received identical bytes. All 72 processes completed with readable reports. The timed task ends after the runner reads the required output. The trial does not measure equivalent rendering, CAD kernels in isolation or language reconciliation. [Hosted job](https://github.com/AhanBhatt/Redline/actions/runs/49790709864) · [Raw trials](../reports/comparison-linux.json) · [Python packages](../reports/comparison-linux-python.txt) · [System packages](../reports/comparison-linux-system.txt)

| Tool | Correct /24 | Coverage | Failed /24 | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|
| Redline | 24 | 24/24 | 0 | 68.43 | 73.67 |
| CADelta | 24 | 24/24 | 0 | 926.71 | 1,057.56 |
| caddiff | 21 | 24/24 | 0 | 413.81 | 15,155.05 |

caddiff read the equal-volume exchange as unchanged in each trial. It correctly detected the small diameter change on this workload. CADelta matched Redline's decision accuracy. Redline's median command latency was lower. Required CAD output, visualization and startup contribute to the differences.

The [Windows diagnostic](../reports/comparison-windows.json) also matched 24/24 for both Redline and CADelta. caddiff was installed there without a working FreeCAD backend, so its failed Windows executions supply no accuracy or timing comparison.

The [release-source repeat](https://github.com/AhanBhatt/Redline/actions/runs/49792423600) used the same inputs and reproduced the same decisions. Its p50/p95 were 62.28/64.21 ms for Redline, 780.51/798.48 ms for CADelta and 293.27/14,837.17 ms for caddiff. Report these as a separate run because runner timings vary. [Repeat trial data](../reports/comparison-release-linux.json)

A `cProfile` run of the 144-case development suite on release sources spent 2.40 of 3.11 seconds in STEP measurement across 288 reads, including 1.55 seconds reconstructing shell faces. This is instrumented Python time. It excludes the separate CLI startup and says nothing about isolated competitor geometry kernels. To reproduce, use `python -m cProfile -o local/geometry.prof -m eval.run --suite dev --mode rules --out local/profile-run.json`.
