# Redline engineering handoff

Redline reviews supplier STEP revisions on a single workstation. The [60-second walkthrough](docs/media/walkthrough.webm) shows the hidden H2 enlargement, correction, C sign-off, unclear request and audit trail. The [public repository](https://github.com/AhanBhatt/Redline) carries the source and [hosted checks](https://github.com/AhanBhatt/Redline/actions).

## Run and verify

From the repository root with Python 3.13 and a WebGL 2 browser, activate a clean virtual environment and install the dependencies.

```sh
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m api
```

Open [the review desk](http://127.0.0.1:8000). On Windows, `.\Start-Redline.ps1` starts the same service. Run the following in a second terminal with the same environment. Use a new output path for each benchmark.

```sh
python -m pytest -q
ruff check api eval tests scripts
ruff format --check api eval tests scripts
npx --yes --package typescript@5.9.3 tsc -p web
python -m scripts.build
python -m scripts.browser --out local/screens
python -m eval.run --suite stress --mode rules --out local/stress-check.json
```

For actual model execution follow the [local configuration](docs/intent.md) and run `python -m eval.live --out local/new-live.json`. The [integration contract](docs/import.md) covers API requests, CLI review, watched-folder manifests and the purchasing simulator.

## Design and verified workflow

- A bounded queue runs the CAD worker in a separate process with a timeout. The analytic STEP reader validates units, topology, through walls and profile residuals before assigning hole correspondence. The optional Open CASCADE path verifies reconstructions and produces directed volume evidence even when some parts require manual review. [Geometry contract and native verification](docs/geometry.md)
- The request reader sees the note and the original feature inventory. Typed edits and verbatim source text enter deterministic reconciliation. Live probes checked B HOLD, C PASS, an unspecified target and a three-operation request. Rules remain the default offline reader. [AI reproduction and limitations](docs/intent.md)
- FastAPI serves a WebGL 2 review desk with keyboard navigation, camera framing, partial sections and an A/B wipe. The browser journey checks a new STEP upload, correction, C sign-off, clarification, export, manual entry and history. Captures were inspected at 1440 × 900 and 390 × 844. [Walkthrough](docs/media/walkthrough.webm)
- SHA-256 blobs and SQLite preserve case history. The migration for identical reissues retains existing reviews and hashes. A new revision, analysis or prior human decision can make an approval stale. The outbox and local simulator retain idempotency keys. Only the simulator receives events. [API and watcher contract](docs/import.md)

## Known limits and next work

Use one service per data directory. The journal is plaintext and records self-reported reviewer names. Restart marks pending jobs interrupted. Cancelling live inference can leave the worker occupied until the call returns. Feature approval is limited to the supported aligned plate and flange profiles. Generic solid comparison reports material volume and requires manual review. Assemblies, PMI, GD&T and arbitrary feature identity need separate verification.

Prioritize generalization to independently written requests and additional real export topologies. Three earlier frozen studies exposed excessive clarification and a direct model's incorrect clearance. Each benchmark makes its scope explicit. [AI results](docs/results.md) · [CAD CLI results](docs/evaluation.md#matched-linux-results)
