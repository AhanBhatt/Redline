"""Cross-platform server, fixture generator and headless review."""

import argparse
import json
import os
from pathlib import Path


def main():
    p = argparse.ArgumentParser(prog="python -m api")
    cmds = p.add_subparsers(dest="task")
    server = cmds.add_parser("serve")
    server.add_argument("--port", type=int, default=8000)
    demo = cmds.add_parser("example")
    demo.add_argument("name", choices=["B", "C", "unclear", "flange"])
    demo.add_argument("folder", type=Path)
    cli = cmds.add_parser("review")
    cli.add_argument("folder", type=Path)
    cli.add_argument(
        "--mode",
        choices=["rules", "regex", "ollama", "hybrid"],
        default=os.getenv("REDLINE_MODE", "rules"),
    )
    args = p.parse_args()
    if args.task == "example":
        from .importers import bundle, example

        if args.folder.exists() and any(args.folder.iterdir()):
            p.error("Use a new or empty output folder.")
        bundle(args.folder, *example(args.name))
    elif args.task == "review":
        from .importers import read_bundle
        from .service import Service, config
        from .store import Conflict

        service = Service(os.getenv("REDLINE_HOME", "local"))
        try:
            case = read_bundle(service.store, args.folder)
            rid = service.store.schedule(case["id"], config(args.mode))
            service.execute(rid)
            report = service.store.run(rid)
        except (ValueError, OSError, Conflict, OverflowError) as e:
            p.error(str(e))
        print(json.dumps(report, indent=2))
        return 0 if report["state"] == "done" else 1
    else:
        import uvicorn

        uvicorn.run("api.main:app", host="127.0.0.1", port=getattr(args, "port", 8000))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
