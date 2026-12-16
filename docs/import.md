# Local integration

Run a single service process on loopback. The application serves its own static assets and API from one origin. It assumes a trusted, single-user workstation. The reviewer name is self-reported. There is no authentication, encryption at rest, multi-tenant isolation or tamper-proof audit log. Use generated examples for demos and local evaluation.

## Browser and API

Open **New review**, choose a project and a unique revision label, drop one file on each upload area and supply the request. Select a reader, then compare. The sample workspace uses a reserved project prefix so opening a demo cannot retire a real project. Repeating a submission with the same project, revision, file bytes and trimmed note returns the existing case. A new revision label creates a new case even if the files and note are identical. Within a project, each new revision supersedes the previous case in arrival order. A project should identify one original part and baseline. Both B and C must be compared to that original.

Open [interactive API documentation](http://127.0.0.1:8000/docs) while the service is running. The import endpoint accepts JSON or multipart fields. This command runs the demonstration without a model.

```sh
curl -H "Content-Type: application/json" -d '{"fixture":"B"}' http://127.0.0.1:8000/api/cases
curl -H "Content-Type: application/json" -d '{"mode":"rules"}' http://127.0.0.1:8000/api/cases/CASE_ID/runs
curl http://127.0.0.1:8000/api/runs/RUN_ID
```

Substitute IDs from the preceding responses. Use a POSIX shell for these examples. Valid sample keys are `B`, `C`, `unclear` and `flange`. For real input use multipart fields `original`, `revised`, `note`, `project` and `revision`. Each file must be a complete Part 21 .stp or .step of at most 8 MiB. The note is limited to 4,000 characters. Only millimetre solids in the [supported profile](geometry.md) proceed to comparison.

| Endpoint | Behavior |
|---|---|
| GET /api/cases | Latest run per revision and watched-folder errors |
| POST /api/cases | Import files or generate a sample. A conflicting revision returns 409. Invalid fields or incomplete files return 422. |
| POST /api/cases/{id}/runs | Send `{"mode":"hybrid","retry":true}` for a fresh run. Use `manual` and literal `evidence` for a human paraphrase. A manual match requires review. |
| GET /api/cases/{id}/runs | List saved attempts, newest first |
| GET /api/runs/{id} | Poll every 500 ms while queued or running. A failed or interrupted run cannot authorize approval. |
| POST /api/runs/{id}/cancel | Mark a pending run cancelled. Active inference may finish before the worker is free. Late results cannot overwrite cancellation. |
| POST /api/runs/{id}/reviews | Submit revision, actor, action, reason, optional draft and the last review ID as previous. Omit previous on the first review. |
| GET /api/runs/{id}/report.json or report.pdf | Download the run with current review history or printable findings. JSON retains full precision. |
| GET /api/inbox | View simulated receipts |
| POST /api/mock/purchasing | Submit a test payload with Idempotency-Key. Repeating a key and payload returns the original receipt. Reusing it with different content returns 409. |
| POST /api/outbox/{key}/retry | Manually retry a failed simulated delivery using its existing key |

Available actions are `correct`, `clarify`, `reject` and `approve`. Only a completed PASS is eligible for approval. Imported successors, new analysis attempts or a changed prior review invalidate old decisions with HTTP 409. Redline stores a review and its outbound event atomically. The simulated recipient retries after 1, 4 and 16 seconds. Set `REDLINE_MOCK_FAILURES=4` before starting to exercise permanent failure, then reopen the receipt and retry. No supplier connection exists.

## Watched bundles and CLI

Run `python -m api example B local/example` to generate a complete example. To submit through the watcher, copy its four files into a new child directory of `local/watch`, writing `ready.json` last by atomic rename. Supply SHA-256 over each file's exact bytes. Use UTF-8 for the request. Replace the hash placeholders below.

```json
{
  "project": "Mount-042",
  "revision": "B",
  "sha256": {
    "original.step": "<64 lowercase hex digits>",
    "revised.step": "<64 lowercase hex digits>",
    "request.txt": "<64 lowercase hex digits>"
  }
}
```

The watcher scans every second. A hash mismatch or missing file leaves the marker in place and displays the offending file in History. Restore the missing bytes and correct the manifest. A successful import renames the marker to `imported.json`. Replaying the same manifest and files returns the same case. The CLI uses the same validation with `python -m api review local/example --mode rules`. It writes JSON to stdout and returns 1 for a failed analysis. Inspect the recommendation even on exit 0. Use a separate data directory when benchmarking concurrently with a running service.

## Runtime controls

| Environment variable | Default | Purpose |
|---|---|---|
| REDLINE_HOME | local | Journal, blobs and watcher root |
| REDLINE_KERNEL | analytic | Set occt to additionally require CadQuery verification |
| REDLINE_CAD_TIMEOUT | 30 | Seconds before terminating the geometry subprocess |
| REDLINE_MODE | rules | Default UI, CLI and watcher reader |
| REDLINE_MODEL | unset | Local tag for Ollama or hybrid mode |
| REDLINE_OLLAMA | http://127.0.0.1:11434 | Loopback server |
| REDLINE_TIMEOUT | 120 | Inference timeout in seconds |
| REDLINE_CPU | 0 | Set to 1 to request CPU inference |
| REDLINE_MOCK_FAILURES | 0 | Simulated failures per delivery |

One worker handles the queue, with at most five waiting runs. A full queue returns 429. The service marks in-flight work interrupted on restart. Completed offline runs can be reused if the source and configuration match. Live inference is explicitly rerun because a local model tag can change. History always replays the recorded run. SQLite and content-addressed blobs are plaintext and have no retention policy. Back them up together while the application is stopped.
