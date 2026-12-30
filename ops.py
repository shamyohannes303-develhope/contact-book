from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Any


def _norm_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def _norm_phone(phone: str) -> str:
    return re.sub(r"\D+", "", phone or "")


def _as_records(contacts: dict[str, Any] | list[dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    if isinstance(contacts, dict):
        return [(k, dict(v) if isinstance(v, dict) else {"value": v}) for k, v in contacts.items()]
    if isinstance(contacts, list):
        out: list[tuple[str, dict[str, Any]]] = []
        for idx, item in enumerate(contacts):
            if isinstance(item, dict):
                name = str(item.get("name") or f"contact_{idx}")
                out.append((name, dict(item)))
        return out
    raise TypeError("contacts must be a dict or list of dicts")


def _merge_payload(base: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for k, v in incoming.items():
        if v in (None, "", [], {}):
            continue
        if k not in merged or merged[k] in (None, "", [], {}):
            merged[k] = v
        elif isinstance(merged[k], list) and isinstance(v, list):
            for item in v:
                if item not in merged[k]:
                    merged[k].append(item)
        elif k in ("note", "notes") and str(v) not in str(merged[k]):
            merged[k] = f"{merged[k]} | {v}"
    return merged


def merge_contacts(contacts: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    records = _as_records(contacts)
    buckets: list[dict[str, Any]] = []
    key_to_idx: dict[str, int] = {}

    merged_count = 0
    for name, payload in records:
        n_key = _norm_name(name)
        p_key = _norm_phone(str(payload.get("phone", "")))
        e_key = str(payload.get("email", "")).strip().lower()

        match_idx = None
        for token in (
            f"n:{n_key}" if n_key else "",
            f"p:{p_key}" if len(p_key) >= 6 else "",
            f"e:{e_key}" if e_key else "",
        ):
            if token and token in key_to_idx:
                match_idx = key_to_idx[token]
                break

        if match_idx is None:
            idx = len(buckets)
            buckets.append({"name": name, "payload": payload})
            for token in (
                f"n:{n_key}" if n_key else "",
                f"p:{p_key}" if len(p_key) >= 6 else "",
                f"e:{e_key}" if e_key else "",
            ):
                if token:
                    key_to_idx.setdefault(token, idx)
        else:
            merged_count += 1
            existing = buckets[match_idx]
            existing["payload"] = _merge_payload(existing["payload"], payload)
            for token in (
                f"n:{n_key}" if n_key else "",
                f"p:{p_key}" if len(p_key) >= 6 else "",
                f"e:{e_key}" if e_key else "",
            ):
                if token:
                    key_to_idx.setdefault(token, match_idx)

    result = {b["name"]: b["payload"] for b in buckets}
    report = {
        "before_count": len(records),
        "after_count": len(result),
        "merged_duplicates": merged_count,
    }
    return result, report


def export_csv(contacts: dict[str, Any], out_path: Path | str) -> Path:
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    records = _as_records(contacts)

    fieldnames = ["name", "phone", "email", "tag", "birthday", "note"]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for name, payload in records:
            note_val = payload.get("note", payload.get("notes", ""))
            writer.writerow({
                "name": name,
                "phone": payload.get("phone", ""),
                "email": payload.get("email", ""),
                "tag": payload.get("tag", ""),
                "birthday": payload.get("birthday", ""),
                "note": note_val,
            })
    return path


def _vcard_escape(val: str) -> str:
    return val.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def export_vcard(contacts: dict[str, Any], out_path: Path | str) -> Path:
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    records = _as_records(contacts)

    cards: list[str] = []
    for name, payload in records:
        lines = [
            "BEGIN:VCARD",
            "VERSION:3.0",
            f"FN:{_vcard_escape(name)}",
        ]
        phone = str(payload.get("phone", "")).strip()
        email = str(payload.get("email", "")).strip()
        tag = str(payload.get("tag", "")).strip()
        birthday = str(payload.get("birthday", "")).strip()
        note = str(payload.get("note", payload.get("notes", ""))).strip()

        if phone:
            lines.append(f"TEL;TYPE=CELL:{_vcard_escape(phone)}")
        if email:
            lines.append(f"EMAIL:{_vcard_escape(email)}")
        if tag:
            lines.append(f"CATEGORIES:{_vcard_escape(tag)}")
        if birthday:
            lines.append(f"BDAY:{_vcard_escape(birthday)}")
        if note:
            lines.append(f"NOTE:{_vcard_escape(note)}")
        lines.append("END:VCARD")
        cards.append("\r\n".join(lines))

    path.write_text("\r\n".join(cards) + ("\r\n" if cards else ""), encoding="utf-8")
    return path
