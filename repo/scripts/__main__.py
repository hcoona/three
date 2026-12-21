import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main() -> int:
    from . import (
        acceptance,
        adr_index,
        bootstrap,
        ci,
        commit_title,
        policy,
        protect_inputs,
        trace_input,
    )

    parser = argparse.ArgumentParser(description="Check repository conventions.")
    checks = parser.add_subparsers(dest="command", required=True)
    checks.add_parser("adr-index", help="Check ADR indexes and accepted constraints.")
    routes = checks.add_parser(
        "check-acceptance",
        help="Check each owner's requirements and acceptance routes.",
    )
    output = routes.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Show declared routes.")
    output.add_argument("--observe-files", action="store_true", help=argparse.SUPPRESS)
    checks.add_parser("script-policy", help="Check repository script formats.")
    checks.add_parser("protect-inputs", help="Inspect a pre-tool event from stdin.")
    title = checks.add_parser("commit-title", help="Check APA title case.")
    title.add_argument("message_file", type=Path, help="Git commit message file")
    dotnet = checks.add_parser(
        "test-dotnet", help="Build and verify all native .NET suites."
    )
    dotnet.add_argument(
        "--report", type=Path, help="New JSON evidence file outside the checkout"
    )
    checks.add_parser("test-python", help="Check shared and owner-local pytest suites.")
    node = checks.add_parser("test-node", help="Check the committed pnpm workspace.")
    node.add_argument(
        "--report", type=Path, help="New JSON evidence file outside the checkout"
    )
    review = checks.add_parser(
        "review-scope", help="List changes needing scrutiny, including deletions."
    )
    review.add_argument(
        "--base", required=True, help="Prior commit to compare with the working tree"
    )
    run = checks.add_parser("ci", help="Verify a clean pull request merge checkout.")
    run.add_argument(
        "--report", type=Path, help="New JSON evidence file outside the checkout"
    )
    run.add_argument("--base", required=True, help="Full target commit ID")
    run.add_argument("--head", required=True, help="Full source commit ID")
    run.add_argument("--candidate", required=True, help="Full merge commit ID")
    run.add_argument(
        "--attempt", required=True, help="Unique run and attempt reference"
    )

    root = Path(__file__).resolve().parents[2]
    if sys.argv[1:2] == ["--"]:
        try:
            return bootstrap.launch(root, sys.argv[2:])
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print(f"eng bootstrap: {error}", file=sys.stderr)
            return 1

    args = parser.parse_args()
    try:
        match args.command:
            case "adr-index":
                adr_index.check(root)
            case "check-acceptance":
                if args.observe_files:
                    trace_input.observe(root)
                    return 0
                inventory = acceptance.check(root)
                if args.json:
                    print(json.dumps(inventory, indent=2))
            case "script-policy":
                policy.check_commands(set(checks.choices))
                policy.check(root)
            case "protect-inputs":
                decision = protect_inputs.check(root, json.load(sys.stdin.buffer))
                if decision:
                    print(json.dumps(decision))
            case "commit-title":
                commit_title.check(args.message_file.read_text(encoding="utf-8"))
            case "test-python":
                verdict = ci.Verdict()
                with TemporaryDirectory() as work:
                    ci.check_python(root, Path(work), verdict)
                return verdict.finish()
            case "test-node":
                return ci.check_node(root, args.report)
            case "test-dotnet":
                return ci.check_dotnet(root, args.report)
            case "review-scope":
                print(json.dumps(ci.review_scope(root, args.base), indent=2))
            case "ci":
                return ci.check(
                    root,
                    args.base,
                    args.head,
                    args.candidate,
                    args.attempt,
                    args.report,
                )
            case _:
                parser.error("Unknown repository command")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"{args.command}: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    # The task isolates the entry module too. Keep direct delimiter calls
    # from importing a stale recipe before it reads the source for its key.
    if sys.argv[1:2] == ["--"]:
        sys.dont_write_bytecode = True
        sys.pycache_prefix = __file__
    sys.exit(main())
