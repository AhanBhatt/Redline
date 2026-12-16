# Redline engineering handoff

**Local build, unreleased.** The [walkthrough](docs/media/walkthrough.webm) covers the hidden mounting-hole change, correction, human sign-off, unclear note and audit trail. The public repository, hosted checks and v1.0.0 release remain unverified. No release tag has been created.

## Run and verify

From the root with Python 3.13, an activated virtual environment and a WebGL 2 browser, run the following. The Windows launcher is `.\Start-Redline.ps1`.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m api
```

Open [the review desk](http://127.0.0.1:8000). In another terminal with the same environment, run the checks below. The browser test creates a private journal and starts its own server. Choose a fresh output path for each benchmark.

```sh
python -m pytest -q
ruff format --check api eval tests scripts
ruff check api eval tests scripts
npx --yes --package typescript@5.9.3 tsc -p web
python -m scripts.build
python -m scripts.browser --out local/screens
python -m eval.run --suite stress --mode rules --out local/stress-check.json
```

For a live probe follow the [local model setup](docs/intent.md) and run `python -m eval.live --out local/new-live.json`. For CLI review, API requests, manifest hashes and retry behavior see the [integration contract](docs/import.md).

## Decisions and verification

- A bounded queue dispatches measurement to a time-limited subprocess. The analytic STEP reader checks topology, units, cap profiles, through walls, residual volume and unique assignment. The [geometry contract](docs/geometry.md) defines the narrow support boundary. The local AP214 writer, three external washer probes and rejection tests exercise this path. Independent Open CASCADE round trips still need verification.
- The original inventory and note are the only request inputs. Typed targets and literal quotes enter a deterministic comparison. Offline rules are the default. [Live extraction](reports/semantic-live.json) produced HOLD on B, PASS on C and CLARIFY on the unclear sample. An [earlier CPU probe](reports/live-cpu.json) reproduced those outcomes. The [benchmark report](docs/results.md) documents substantial losses on new prose. Never auto-approve.
- FastAPI serves native browser modules with TypeScript checking. WebGL 2 renders recovered analytic surfaces directly. Browser tests cover a changed upload, selection, section, comparison, correction, C export and approval, clarification, manual entry and history. Reviewed captures include 1440 × 900 and 390 × 844.
- SHA-256 blobs and SQLite preserve run evidence. Tests cover damaged input, incomplete and repeated imports, concurrency, restart, stale reviews, mock delivery and exports. Only a local simulator gets a receipt. Closing the browser never contacts a supplier.

## Operational limits

Use one service per data directory. Restart marks pending runs interrupted. Cancelling inference can leave the sole worker occupied until the call returns. A repeated project, file pair and trimmed note resolve to the existing case even under a different revision label. Review this behavior before handling administrative reissues. The journal is plaintext, the actor is self-reported and there is no server authentication.

## Next milestone

1. Verify a clean online installation and [hosted CI](.github/workflows/ci.yml). Local checks used pinned dependencies from a local package cache. GitHub repository creation was unavailable, the repository lookup returned 404 and command-line access could not resolve the host. Inspect any existing history and permissions before publishing.
2. Run the supplied CadQuery export and the [optional CAD workflows](docs/optional-ci.md) with their dependencies. Check both directed solid cuts and measure CADelta and caddiff on the same pairs. Establish permission before distributing any external CAD samples.
3. Improve the rate of useful decisions on unfamiliar language with newly authored, independently scored data. Preserve the three closed studies. Add explicit handling of unchanged reissues and validate more real export topologies before extending the support matrix.
4. Verify the rendered public README, media, branch tip and status checks. Only then tag and publish v1.0.0, attach the tested build and evidence, and verify the release assets.
