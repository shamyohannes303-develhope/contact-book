import argparse
import json
from pathlib import Path
import os
import sys
from typing import Any

import contact_graph
import history
import ops
import models


def use_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def paint(text: str, code: str) -> str:
    if not use_color():
        return text
    codes = {
        "cyan": "\033[96m",
        "green": "\033[92m",
        "yellow": "\033[93m",
        "red": "\033[91m",
        "dim": "\033[2m",
        "reset": "\033[0m",
    }
    return f"{codes.get(code, '')}{text}{codes['reset'] if code in codes else ''}"


def load_contacts(path: str = "contacts.json") -> dict[str, Any]:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, dict) else {}


def cmd_status(args: argparse.Namespace) -> int:
    contacts = load_contacts(args.file)
    print(paint(contact_graph.briefing(contacts), "cyan"))
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    contacts = load_contacts(args.file)
    results = contact_graph.smart_search(contacts, args.query)
    if not results:
        print(paint(f"No matches for '{args.query}'.", "yellow"))
        return 0
    for item in results:
        key = item[0] if isinstance(item, (list, tuple)) else item
        print(f"- {paint(str(key), 'green')}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    contacts = load_contacts(args.file)
    issues: list[str] = []
    _, schema_errors = models.validate_contacts_dict(contacts)
    issues.extend(schema_errors)
    required = ("phone", "email", "tag", "note")
    for name, entry in contacts.items():
        if not isinstance(entry, dict):
            continue
        missing = [k for k in required if not str(entry.get(k, "")).strip()]
        if missing:
            issues.append(f"{name}: missing {', '.join(missing)}")
    dupes = contact_graph.find_duplicates(contacts)
    for pair in dupes:
        issues.append(f"duplicate candidate: {pair}")
    if not issues:
        print(paint("OK: 0 issues found.", "green"))
        return 0
    for issue in issues:
        print(paint(f"! {issue}", "yellow"))
    return 1 if args.strict else 0


def cmd_menu(args: argparse.Namespace) -> int:
    import contact_book
    contact_book.main()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="notebook", description="Contact Book CLI bridge")
    parser.add_argument("--file", default="contacts.json", help="Path to contacts JSON")
    sub = parser.add_subparsers(dest="command")

    p_status = sub.add_parser("status", help="Show intelligence briefing")
    p_status.set_defaults(func=cmd_status)

    p_search = sub.add_parser("search", help="Smart search contacts")
    p_search.add_argument("query")
    p_search.set_defaults(func=cmd_search)

    p_val = sub.add_parser("validate", help="Scan JSON for missing info and duplicates")
    p_val.add_argument("--strict", action="store_true", help="Exit 1 if issues exist")
    p_val.set_defaults(func=cmd_validate)

    p_menu = sub.add_parser("menu", help="Launch interactive colored menu")
    p_menu.set_defaults(func=cmd_menu)

    p_merge = sub.add_parser("merge", help="Deduplicate and merge contacts with history checkpoint")
    p_merge.add_argument("--dry-run", action="store_true", help="Preview merge counts without writing")
    p_merge.set_defaults(func=cmd_merge)

    p_export = sub.add_parser("export", help="Export contacts to CSV or vCard")
    p_export.add_argument("--format", choices=["csv", "vcf"], default="csv", help="Export format (default: csv)")
    p_export.add_argument("--output", default=None, help="Output file path")
    p_export.set_defaults(func=cmd_export)

    p_undo = sub.add_parser("undo", help="Revert the last recorded contact change")
    p_undo.set_defaults(func=cmd_undo)

    p_redo = sub.add_parser("redo", help="Reapply the last undone contact change")
    p_redo.set_defaults(func=cmd_redo)

    p_audit = sub.add_parser("audit", help="Show recent contact history audit log")
    p_audit.set_defaults(func=cmd_audit)

    return parser




def save_contacts(path: Path | str, data: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def cmd_merge(args: argparse.Namespace) -> int:
    before = load_contacts(args.file)
    after, report = ops.merge_contacts(before)
    msg = (
        f"Merge preview: {report['before_count']} -> {report['after_count']} "
        f"({report['merged_duplicates']} duplicate(s) merged)"
        if getattr(args, "dry_run", False)
        else f"Merged {report['merged_duplicates']} duplicate(s) ({report['before_count']} -> {report['after_count']})."
    )
    if getattr(args, "dry_run", False):
        print(paint(msg, "yellow"))
        return 0
    if report["merged_duplicates"] == 0:
        print(paint("No duplicates found to merge.", "dim"))
        return 0
    save_contacts(args.file, after)
    history.record_checkpoint(args.file, "merge", before, after, msg)
    print(paint(msg, "green"))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    contacts = load_contacts(args.file)
    fmt = (getattr(args, "format", "csv") or "csv").lower()
    default_out = Path("exports") / ("contacts.vcf" if fmt == "vcf" else "contacts.csv")
    out_path = Path(args.output) if getattr(args, "output", None) else default_out
    if fmt == "vcf":
        written = ops.export_vcard(contacts, out_path)
    elif fmt == "csv":
        written = ops.export_csv(contacts, out_path)
    else:
        print(paint(f"Unsupported export format: {fmt}", "yellow"))
        return 1
    print(paint(f"Exported {len(contacts)} contact(s) to {written}", "green"))
    return 0


def cmd_undo(args: argparse.Namespace) -> int:
    ok, msg, restored = history.undo_last(args.file)
    if not ok or restored is None:
        print(paint(msg, "yellow"))
        return 1
    save_contacts(args.file, restored)
    print(paint(msg, "green"))
    return 0


def cmd_redo(args: argparse.Namespace) -> int:
    ok, msg, reapplied = history.redo_last(args.file)
    if not ok or reapplied is None:
        print(paint(msg, "yellow"))
        return 1
    save_contacts(args.file, reapplied)
    print(paint(msg, "green"))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    entries = history.get_audit(args.file, limit=20)
    if not entries:
        print(paint("No audit entries yet.", "yellow"))
        return 0
    for item in entries:
        ts = item.get("timestamp", "")
        act = item.get("action", "")
        detail = item.get("detail", "")
        line = f"[{ts}] {act}" + (f" — {detail}" if detail else "")
        print(paint(line, "cyan"))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        return cmd_menu(args)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
