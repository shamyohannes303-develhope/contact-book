from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def history_path_for(contacts_path: Path | str) -> Path:
    path = Path(contacts_path)
    return path.with_suffix(".history.json")


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _empty_state() -> dict[str, Any]:
    return {"undo_stack": [], "redo_stack": [], "audit": []}


def load_history(contacts_path: Path) -> dict[str, Any]:
    hp = history_path_for(contacts_path)
    if not hp.exists():
        return _empty_state()
    try:
        data = json.loads(hp.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _empty_state()
    if not isinstance(data, dict):
        return _empty_state()
    return {
        "undo_stack": list(data.get("undo_stack") or []),
        "redo_stack": list(data.get("redo_stack") or []),
        "audit": list(data.get("audit") or []),
    }


def save_history(contacts_path: Path, state: dict[str, Any]) -> None:
    hp = history_path_for(contacts_path)
    hp.parent.mkdir(parents=True, exist_ok=True)
    hp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def record_checkpoint(
    contacts_path: Path,
    action: str,
    before_contacts: dict[str, Any],
    after_contacts: dict[str, Any],
    detail: str = "",
) -> dict[str, Any]:
    state = load_history(contacts_path)
    entry = {
        "timestamp": _utc_now(),
        "action": action,
        "detail": detail,
        "before": copy.deepcopy(before_contacts),
        "after": copy.deepcopy(after_contacts),
    }
    state["undo_stack"].append(entry)
    state["redo_stack"].clear()
    state["audit"].append(
        {
            "timestamp": entry["timestamp"],
            "action": action,
            "detail": detail,
        }
    )
    save_history(contacts_path, state)
    return entry


def undo_last(contacts_path: Path) -> tuple[bool, str, dict[str, Any] | None]:
    state = load_history(contacts_path)
    if not state["undo_stack"]:
        return False, "Nothing to undo.", None
    entry = state["undo_stack"].pop()
    state["redo_stack"].append(entry)
    state["audit"].append(
        {
            "timestamp": _utc_now(),
            "action": "undo",
            "detail": f"reverted {entry.get('action', 'change')}",
        }
    )
    save_history(contacts_path, state)
    restored = copy.deepcopy(entry.get("before", {}))
    return True, f"Undid '{entry.get('action', 'change')}'.", restored


def redo_last(contacts_path: Path) -> tuple[bool, str, dict[str, Any] | None]:
    state = load_history(contacts_path)
    if not state["redo_stack"]:
        return False, "Nothing to redo.", None
    entry = state["redo_stack"].pop()
    state["undo_stack"].append(entry)
    state["audit"].append(
        {
            "timestamp": _utc_now(),
            "action": "redo",
            "detail": f"reapplied {entry.get('action', 'change')}",
        }
    )
    save_history(contacts_path, state)
    reapplied = copy.deepcopy(entry.get("after", {}))
    return True, f"Redid '{entry.get('action', 'change')}'.", reapplied


def get_audit(contacts_path: Path, limit: int = 20) -> list[dict[str, Any]]:
    state = load_history(contacts_path)
    audit = state.get("audit", [])
    return audit[-limit:] if limit > 0 else audit
