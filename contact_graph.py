import difflib
import json
import re
from collections import defaultdict


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def build_graph(contacts: dict) -> dict:
    by_tag = defaultdict(list)
    by_token = defaultdict(list)
    health = []

    for key, info in sorted(contacts.items()):
        name = str(info.get("name") or key).strip()
        tag = str(info.get("tag") or "").strip().lower()
        note = str(info.get("note") or "").strip()
        email = str(info.get("email") or "").strip()
        phone = str(info.get("phone") or "").strip()

        if tag:
            by_tag[tag].append(key)
        for tok in _tokens(f"{name} {tag} {note}"):
            if len(tok) >= 3:
                by_token[tok].append(key)

        missing = [f for f, v in (("phone", phone), ("email", email), ("tag", tag), ("note", note)) if not v]
        health.append({"key": key, "name": name, "missing": missing})

    return {"by_tag": dict(by_tag), "by_token": dict(by_token), "health": health}


def smart_search(contacts: dict, query: str, limit: int = 5) -> list[tuple[str, float, str]]:
    q = (query or "").strip().lower()
    if not q:
        return []
    q_tokens = _tokens(q)
    scored = []

    for key, info in contacts.items():
        name = str(info.get("name") or key)
        blob = " ".join(str(info.get(f) or "") for f in ("name", "phone", "email", "tag", "note")).lower()
        ratio = difflib.SequenceMatcher(None, q, name.lower()).ratio()
        overlap = len(q_tokens & _tokens(blob))
        substring = 0.35 if q in blob else 0.0
        score = ratio + (0.25 * overlap) + substring
        if score >= 0.45:
            reason = "exact/substring" if substring else (f"{overlap} keyword match" if overlap else "fuzzy name")
            scored.append((key, round(score, 2), reason))

    scored.sort(key=lambda x: x[1], reverse=True)
    return scored[:limit]


def find_duplicates(contacts: dict, threshold: float = 0.78) -> list[tuple[str, str, float]]:
    keys = sorted(contacts.keys())
    dupes = []
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            na = str(contacts[a].get("name") or a).lower()
            nb = str(contacts[b].get("name") or b).lower()
            ea = str(contacts[a].get("email") or "").strip().lower()
            eb = str(contacts[b].get("email") or "").strip().lower()
            pa = re.sub(r"\D+", "", str(contacts[a].get("phone") or ""))
            pb = re.sub(r"\D+", "", str(contacts[b].get("phone") or ""))

            score = difflib.SequenceMatcher(None, na, nb).ratio()
            if (ea and ea == eb) or (pa and len(pa) >= 7 and pa == pb):
                score = max(score, 0.99)
            if score >= threshold:
                dupes.append((a, b, round(score, 2)))
    return dupes


def briefing(contacts: dict) -> str:
    g = build_graph(contacts)
    dupes = find_duplicates(contacts)
    incomplete = [h["name"] for h in g["health"] if h["missing"]]
    lines = [
        f"Contacts: {len(contacts)} | Tags: {len(g['by_tag'])} | Possible duplicates: {len(dupes)}",
    ]
    if dupes:
        lines.append("Duplicates: " + ", ".join(f"{a} <-> {b} ({s})" for a, b, s in dupes[:5]))
    if incomplete:
        lines.append("Missing info: " + ", ".join(incomplete[:6]))
    return "\n".join(lines)


if __name__ == "__main__":
    with open("contacts.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    print(briefing(data))
