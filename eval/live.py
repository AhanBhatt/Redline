"""Exercise the three synthetic reviews with live, uncached local extraction."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from api import decide, predict
from api.importers import example, ingest
from api.service import Service, config
from api.store import sha


def probe():
    settings = predict.metadata()
    expected = {"B": "HOLD", "C": "PASS", "unclear": "CLARIFY"}
    code = {
        name: sha(Path(module.__file__).read_bytes().replace(b"\r\n", b"\n"))
        for name, module in (("reader", predict), ("reconciliation", decide))
    }
    rows = []
    with TemporaryDirectory() as root:
        service = Service(root)
        for fixture in expected:
            case = ingest(service.store, *example(fixture))
            rid = service.store.schedule(case["id"], config("ollama"))
            service.execute(rid)
            run = service.store.run(rid)
            result = run["result"]
            intent = result.get("intent", {})
            rows.append(
                dict(
                    fixture=fixture,
                    source_sha256=case["source_hash"],
                    request=case["note"],
                    decision=result["decision"],
                    reason=result["reason"],
                    edits=intent.get("edits"),
                    provider=intent.get("provider"),
                    findings=result["findings"],
                    elapsed_ms=run["elapsed_ms"],
                    interpretation_ms=result.get("interpret_ms"),
                )
            )
    success = all(
        row["decision"] == expected[row["fixture"]] and row["provider"] == "ollama" for row in rows
    )
    return dict(
        settings=settings, source_sha256=code, synthetic=True, reviews=rows, success=success
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Save a new JSON report")
    args = parser.parse_args()
    if args.out and args.out.exists():
        parser.error("Choose a fresh report path")
    try:
        report = probe()
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    text = json.dumps(report, indent=2, allow_nan=False)
    print(text)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(text + "\n")
    if not report["success"]:
        raise SystemExit("Live results differed from the expected recommendations")


if __name__ == "__main__":
    main()
