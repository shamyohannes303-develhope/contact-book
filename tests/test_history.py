from pathlib import Path
import history


def test_checkpoint_undo_redo_audit(tmp_path: Path):
    cf = tmp_path / "contacts.json"
    cf.write_text('{"alice": {"phone": "111"}}', encoding="utf-8")

    history.record_checkpoint(
        cf,
        "update",
        {"alice": {"phone": "111"}},
        {"alice": {"phone": "222"}},
        "changed alice phone",
    )

    ok, _, restored = history.undo_last(cf)
    assert ok is True
    assert restored == {"alice": {"phone": "111"}}

    ok, _, reapplied = history.redo_last(cf)
    assert ok is True
    assert reapplied == {"alice": {"phone": "222"}}

    audit = history.get_audit(cf)
    assert [e["action"] for e in audit] == ["update", "undo", "redo"]
