import json
import subprocess
import sys

import contact_graph


def test_briefing_and_duplicates():
    contacts = {
        "alice": {"phone": "111", "email": "a@example.com", "tag": "work", "note": "lead"},
        "alicia": {"phone": "111", "email": "a@example.com", "tag": "work", "note": "lead"},
    }
    text = contact_graph.briefing(contacts)
    assert "Contacts: 2" in text
    dupes = contact_graph.find_duplicates(contacts)
    assert len(dupes) >= 1


def test_smart_search_typo_and_empty():
    contacts = {
        "valerio": {"phone": "222", "email": "v@example.com", "tag": "mentor", "note": "python"},
    }
    assert contact_graph.smart_search(contacts, "valer")
    assert contact_graph.smart_search(contacts, "nonexistent_xyz_999") == []


def test_cli_validate_and_status_with_fixture(tmp_path):
    fixture = tmp_path / "contacts.json"
    fixture.write_text(
        json.dumps({"bob": {"phone": "", "email": "bob@example.com", "tag": "", "note": ""}}),
        encoding="utf-8",
    )
    res = subprocess.run(
        [sys.executable, "cli_bridge.py", "--file", str(fixture), "validate", "--strict"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 1
    assert "missing phone" in res.stdout
