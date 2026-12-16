# Reading a request

The reader receives two inputs from the job. It sees the buyer’s note and the original holes, each described by ID, center and diameter. The request boundary drops other fields, including any paths and user metadata. The revised measurements enter when the decision engine compares those instructions with matched pairs.

## Choose a reader

| Mode | What it does |
| --- | --- |
| `rules` | Offline default. Requires an explicit instruction for every edited feature. Handles moves, additions, removals and diameters. |
| `ollama` | Asks a local model to extract edits from the note. Diameter requests use verbatim quotes. Explicit position changes, additions and removals use numbered source clauses. All edits are checked against the note and original inventory. |
| `hybrid` | Uses rules for recognized instructions. Asks the local model about unresolved text. The reported provider tells you which path ran. |
| `regex` | Narrow reference grammar for comparisons. Recognizes a single diameter change on H1–H5 and a few no-change instructions. Applies the same measurement and conflict checks. |

The separate `direct` evaluation baseline asks a model to judge both hole inventories in one conversation. It has no production route and receives no gold answers.

## Write a request

Use millimetres. Coordinates are absolute, with positive X to the right and positive Y to the back. IDs belong to the original part. A name like “rear right hole” must point to exactly one opening in that quadrant. “Center bore” needs one opening at the origin.

| Example | Interpretation |
| --- | --- |
| Set H2 from 10 to 12 mm. | Verify that H2 starts at Ø10 before comparing the target. |
| Set H1 to 12 ±0.2 mm. | Accept 11.8 through 12.2 on that diameter only. |
| Move H1 to (-49, 28) mm and set H1 to 14 mm. | Change one center and its diameter in the same revision. |
| Remove H2. | Expect no matching hole. |
| Add a 6 mm hole at (0, 24) mm. | Match the new hole by center. |
| No changes. | Preserve every feature. |

Without a stated diameter tolerance the numerical comparison gate is 0.001 mm. A stated positive tolerance replaces that gate on its own dimension. Position and correspondence still use the numerical gate. Edits outside the supported part family can trigger review before the note is interpreted.

Short sentences and semicolons separate instructions. Ambiguous locations, contradictory instructions, unverified dimensions and uncertain language produce CLARIFY. Unsupported prose is common. The model can interpret some reordered diameter requests, but it still has to provide an exact quotation and verifiable feature and size. Schema, transport or evidence failures produce REVIEW. Retry explicitly with rules or document a manual interpretation and its source. No model failure becomes a PASS. Even a PASS requires a person to review the evidence.

## Run with a local model

Install [Ollama](https://ollama.com/download), choose an instruction model with [structured output](https://docs.ollama.com/capabilities/structured-outputs) support and download it once. For offline use, set `OLLAMA_NO_CLOUD=1` **on the Ollama server** before startup. See the [Ollama FAQ](https://docs.ollama.com/faq). Redline sends requests only to a loopback endpoint. There is no remote fallback.

In PowerShell with Ollama already running, set the following before starting Redline. The example uses the same model tag as the archived live run. A smaller local model is also an option.

```powershell
ollama pull llama3.1:8b
$env:REDLINE_MODEL = "llama3.1:8b"
$env:REDLINE_OLLAMA = "http://127.0.0.1:11434"
$env:REDLINE_MODE = "ollama"
python -m eval.live
```

For CPU inference, set `REDLINE_CPU=1` to request zero GPU layers and increase `REDLINE_TIMEOUT` from its 120-second default if needed. Check actual placement using `ollama ps`. The [CPU-only probe](../reports/live-cpu.json) repeated the same three reviews. An additional check of the server's `/api/ps` endpoint confirmed a single loaded model with zero GPU allocation. The rules path runs entirely on CPU.

The probe opens a temporary journal and processes three fresh synthetic STEP pairs. It prints model version, weight digest, settings, prompt fingerprints and measured outcomes. Use `--out local/probe.json` to retain a new report. The [latest live run](../reports/semantic-live.json) checked all three outcomes after adding support for a single model-proposed edit with a verifiable subject, quote, direction and dimensions. Unexplained clauses still block acceptance. The [earlier recorded probe](../reports/live.json) includes startup in the first call. It measures a small integration exercise. For broader comparisons see the [direct judgment](../reports/validation-direct.json) and [structured extraction](../reports/validation-ollama.json) validation reports.

## Add an adapter

The release [live probe](../reports/release-live.json) verified B, C and the unspecified diameter. The [compound operation probe](../reports/release-operations.json) recorded a move, a removal and an addition in one request. The numbered clause supplied by the model resolves to the original words. Redline verifies the operation, feature ID and dimensions before recording the full literal clause as evidence.

1. Implement a fresh request using the equivalent of `_chat(PROMPT, Extraction, data)` in [predict.py](../api/predict.py). Pass only the original whitelisted inventory and note. For explicit compound operations the reader uses `OperationExtraction`, which binds each typed edit to a numbered clause. The clause text comes from the same note.
2. Validate the response with `Extraction.model_validate_json`, then use `_ground` to check content and coverage. Fail with `ValueError` on transport or schema errors. Surface an uncertain reading as an ambiguous intent.
3. Register the provider in `parse`, the run schema, the CLI and the UI. Include the model revision in cache and evaluation settings. Keep `reconcile` independent of the model.
4. Adapt the [isolation and malformed response tests](../tests/test_intent.py). Run a live probe against generated data before using the provider with engineering inputs.
