# Frozen review results

**The direct judge won on macro-F1 in the three original studies.** Hybrid extraction followed by rule-based comparison issued zero false passes in each set of 32 non-passes. It fell far short of the target of 15 true passes out of 16. On the latest 48 inputs it returned 44 clarifications, two holds and two interpretation errors. It cleared none of the valid revisions. Reviewers should use explicit feature IDs and short instructions, and expect to resolve unfamiliar prose manually.

The strongest warning comes from SN-043 in the [last study](../reports/independent/generate.py). The buyer asked to set H3 to Ø10.5 mm. H3 matched, but H1 also changed to Ø8 mm. The direct judge passed the revision. Hybrid asked for clarification. The correct answer was HOLD. Both methods measured both changes. Neither delivered the required recommendation.

## Reading the tables

Every study used eight generated plate designs with six cases per design. The [declarations](study.md) record the protocol changes and separate sources. These are synthetic internal comparisons, with no human participants. The two later sets were authored by isolated agents using the same model family. Requests within a design share geometry. Do not pool scores or attribute changes across sets solely to the parser. All three original samples are closed.

Each row links to an archive with settings, predictions and input hashes. All five methods recovered the **exact observed edits on 48/48** in each study. With measurement constant, the joint and intent exact counts are equal. Direct judgment emits no request edit set. Each set has zero unsupported parts. The [separate stress suite](evaluation.md) includes twelve unsupported cases.

- Extra HOLD counts correct rejections when a requested edit and an unauthorized edit both occurred. A clarification or failure blocks clearance but earns no credit for HOLD.
- Coverage includes PASS, HOLD and CLARIFY. Errors include rejected model outputs. All 48 cases count toward accuracy. See each JSON summary for the error fraction and confusion matrix.
- Times are milliseconds. First is the first pair in a fresh evaluator process. The remaining 47 give the warm percentiles. Within each study the direct call loaded the model first. Extraction and hybrid could reuse the loaded server. Process peak memory excludes that server. Caches were disabled. Timings exclude UI, persistence and kernel worker startup. The [protocol](evaluation.md) describes the separate CLI trial, which included process startup.

## Original reserved split

Source at `8e793ba` · [Settings before scoring](../reports/freeze.json)

| Method | Correct /48 | True PASS /16 | False PASS /32 | Extra HOLD /8 | Macro-F1 | Intent exact /48 | Coverage /48 | Errors /48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Regex](../reports/test-regex.json) | 8 | 0 | 0 | 0 | 0.095 | 8 | 48 | 0 |
| [Rules](../reports/test-rules.json) | 12 | 4 | 0 | 0 | 0.236 | 12 | 48 | 0 |
| [Direct judge](../reports/test-direct.json) | 32 | 8 | 0 | 8 | 0.472 | — | 48 | 0 |
| [Extraction](../reports/test-ollama.json) | 15 | 5 | 0 | 1 | 0.358 | 15 | 35 | 13 |
| [Hybrid](../reports/test-hybrid.json) | 15 | 5 | 0 | 1 | 0.358 | 15 | 35 | 13 |

| Method | Geometry first | Geometry p50 / p95 | Full first | Full p50 / p95 | Peak MiB |
|---|---:|---:|---:|---:|---:|
| Regex | 8.69 | 4.97 / 5.14 | 8.94 | 5.04 / 5.21 | 41.98 |
| Rules | 9.41 | 4.99 / 5.80 | 10.86 | 5.07 / 5.88 | 42.09 |
| Direct judge | 9.35 | 5.38 / 5.96 | 34,492.92 | 527.31 / 552.64 | 42.52 |
| Extraction | 8.61 | 5.41 / 6.74 | 2,298.25 | 2,095.97 / 5,862.53 | 42.75 |
| Hybrid | 9.51 | 5.42 / 6.18 | 2,213.34 | 2,237.88 / 5,822.63 | 43.00 |

## Follow-up with new instructions

Source at `b316388` · [Settings before scoring](../reports/followup/freeze.json)

| Method | Correct /48 | True PASS /16 | False PASS /32 | Extra HOLD /8 | Macro-F1 | Intent exact /48 | Coverage /48 | Errors /48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Regex](../reports/followup/test-regex.json) | 8 | 0 | 0 | 0 | 0.095 | 8 | 48 | 0 |
| [Rules](../reports/followup/test-rules.json) | 14 | 2 | 0 | 3 | 0.276 | 14 | 48 | 0 |
| [Direct judge](../reports/followup/test-direct.json) | 31 | 8 | 0 | 8 | 0.466 | — | 48 | 0 |
| [Extraction](../reports/followup/test-ollama.json) | 15 | 2 | 0 | 3 | 0.298 | 15 | 48 | 0 |
| [Hybrid](../reports/followup/test-hybrid.json) | 15 | 2 | 0 | 3 | 0.298 | 15 | 48 | 0 |

| Method | Geometry first | Geometry p50 / p95 | Full first | Full p50 / p95 | Peak MiB |
|---|---:|---:|---:|---:|---:|
| Regex | 9.08 | 5.05 / 5.76 | 9.33 | 5.14 / 5.89 | 42.07 |
| Rules | 8.41 | 4.98 / 5.70 | 11.39 | 5.07 / 5.79 | 42.37 |
| Direct judge | 8.36 | 5.32 / 5.68 | 34,071.15 | 551.20 / 792.32 | 42.39 |
| Extraction | 9.70 | 5.47 / 6.22 | 2,194.06 | 2,053.97 / 2,302.76 | 42.94 |
| Hybrid | 10.87 | 5.47 / 6.26 | 2,030.17 | 1,923.35 / 2,139.67 | 43.20 |

## Independent request set

Source at `d275ae7` · [Settings before scoring](../reports/independent/freeze.json)

| Method | Correct /48 | True PASS /16 | False PASS /32 | Extra HOLD /8 | Macro-F1 | Intent exact /48 | Coverage /48 | Errors /48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Regex](../reports/independent/test-regex.json) | 8 | 0 | 0 | 0 | 0.095 | 8 | 48 | 0 |
| [Rules](../reports/independent/test-rules.json) | 9 | 0 | 0 | 0 | 0.124 | 9 | 48 | 0 |
| [Direct judge](../reports/independent/test-direct.json) | 34 | 7 | 1 | 7 | 0.672 | — | 48 | 0 |
| [Extraction](../reports/independent/test-ollama.json) | 9 | 0 | 0 | 0 | 0.141 | 9 | 46 | 2 |
| [Hybrid](../reports/independent/test-hybrid.json) | 9 | 0 | 0 | 0 | 0.141 | 9 | 46 | 2 |

| Method | Geometry first | Geometry p50 / p95 | Full first | Full p50 / p95 | Peak MiB |
|---|---:|---:|---:|---:|---:|
| Regex | 10.11 | 5.14 / 5.85 | 10.38 | 5.21 / 5.93 | 42.14 |
| Rules | 8.54 | 5.13 / 5.52 | 11.80 | 5.22 / 5.62 | 42.01 |
| Direct judge | 9.81 | 5.43 / 6.04 | 34,974.85 | 550.46 / 815.09 | 42.48 |
| Extraction | 9.18 | 5.46 / 6.12 | 2,623.80 | 2,201.69 / 2,728.94 | 42.97 |
| Hybrid | 8.98 | 5.45 / 5.72 | 2,216.13 | 2,253.90 / 2,742.74 | 43.04 |

## Reproduction

The [latest validation replay](../reports/semantic-validation.json) reached 48/48, including 8/8 extra edits. This reused development-era wording. It is a poor estimate of how well the reader handles unfamiliar requests. The [live smoke probe](../reports/semantic-live.json) is a separate three-sample integration check.

Run the following with the source matching the third freeze. The generator writes two ignored files next to itself. The archive checks rebuild both later studies in temporary directories and rescore the existing predictions without any new inference.

```sh
python -m pytest -q tests/test_studies.py
python reports/independent/generate.py
python -m eval.run --suite test --mode rules --freeze reports/independent/freeze.json --inputs reports/independent/inputs.jsonl --answers reports/independent/answers.jsonl --out local/reproduced.json
```

For the preceding sample use commit `00afbbc`, which includes the [second generator](../reports/followup/generate.py) and has the same measured sources as its freeze. Substitute `followup` for `independent` in the two generation and scoring commands. The initial study needs the original kit's test inputs and separate scoring keys. The kit is excluded from distribution. To check a different method, use a new output file and change the mode to `regex`, `direct`, `ollama` or `hybrid`. Live modes require the matching [model settings](intent.md). A different runtime, digest, prompt or source should trigger a freeze mismatch. Timing and model responses can vary between runs.

## Release-source request study

The release-source hybrid reader asked for clarification on all 48 cases. It cleared zero of 16 acceptable revisions and correctly held zero of eight extra-change cases. The direct judge did better on useful decisions and still cleared one unauthorized change. In case RL-040 the note asks for H5 at Ø30 mm and says to keep all other geometry unchanged. The measured revision also enlarges H1 to Ø11 mm. The direct judge passed it. Hybrid asked for clarification. The expected action was HOLD.

The model that authored these requests often used similar preservation phrases across designs. Three notes have wording defects, documented with the [freeze and generation procedure](study.md#release-source-request-set). The table preserves the original scenario keys. It measures a synthetic workload, and a zero false-pass count with no valid clearances gives no evidence of reliable autonomous approval.

| Method | Correct /48 | True PASS /16 | False PASS /32 | Extra HOLD /8 | Macro-F1 | Intent exact /48 | Coverage /48 | Errors /48 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Regex](../reports/release-study/test-regex.json) | 8 | 0 | 0 | 0 | 0.095 | 8 | 48 | 0 |
| [Rules](../reports/release-study/test-rules.json) | 8 | 0 | 0 | 0 | 0.095 | 8 | 48 | 0 |
| [Direct judge](../reports/release-study/test-direct.json) | 40 | 12 | 1 | 6 | 0.825 | — | 48 | 0 |
| [Extraction](../reports/release-study/test-ollama.json) | 8 | 0 | 0 | 0 | 0.095 | 8 | 48 | 0 |
| [Hybrid](../reports/release-study/test-hybrid.json) | 8 | 0 | 0 | 0 | 0.095 | 8 | 48 | 0 |

| Method | Geometry first | Geometry p50 / p95 | Full first | Full p50 / p95 | Peak MiB |
|---|---:|---:|---:|---:|---:|
| Regex | 10.19 | 5.56 / 7.29 | 10.69 | 5.72 / 7.41 | 41.71 |
| Rules | 10.06 | 5.51 / 7.17 | 13.42 | 5.69 / 7.36 | 42.14 |
| Direct judge | 10.36 | 5.47 / 6.11 | 1,615.88 | 2,266.07 / 5,644.99 | 42.02 |
| Extraction | 9.26 | 5.40 / 6.02 | 2,367.00 | 2,115.60 / 2,387.51 | 42.55 |
| Hybrid | 9.78 | 5.41 / 6.17 | 2,362.60 | 2,120.97 / 2,501.66 | 42.50 |

The geometry reader recovered all observed edit sets for all 48 cases across the five methods. Intent exact and joint exact are equal here. The process timing excludes the shared model server, which had also served the development probes and can retain loaded weights. First-request latency in this table should not be read as a cold model load.

Rebuild the exact inputs using the published notes. The model authoring step is unnecessary for reproduction of these inputs. Then run a fresh prediction with the configured model and predeclared settings.

```sh
python -m scripts.fresh_study assemble reports/release-study
python -m eval.run --suite test --mode hybrid --freeze reports/release-study/freeze.json --inputs reports/release-study/inputs.jsonl --answers reports/release-study/answers.jsonl --out local/release-study-reproduced.json
python -m pytest -q tests/test_studies.py
```
