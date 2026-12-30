from pathlib import Path
import ops


def test_merge_deduplicates_and_preserves_fields():
    raw = {
        "Valerio": {"phone": "3245678909", "tag": "tutor", "birthday": "01-02-1998"},
        "valerio ": {"phone": "3245678909", "email": "valerio@example.com", "note": "extra"},
    }
    merged, report = ops.merge_contacts(raw)
    assert report["merged_duplicates"] == 1
    assert report["after_count"] == 1
    assert merged["Valerio"]["email"] == "valerio@example.com"
    assert merged["Valerio"]["tag"] == "tutor"
    assert merged["Valerio"]["birthday"] == "01-02-1998"
    assert merged["Valerio"]["note"] == "extra"


def test_export_csv_and_vcard(tmp_path: Path):
    data = {
        "Nirmal": {
            "phone": "351453598",
            "email": "nirmal@gmail.com",
            "tag": "partner",
            "birthday": "04-03-2000",
            "note": "classmate",
        }
    }
    csv_path = ops.export_csv(data, tmp_path / "out.csv")
    vcf_path = ops.export_vcard(data, tmp_path / "out.vcf")

    csv_text = csv_path.read_text(encoding="utf-8")
    assert "nirmal@gmail.com" in csv_text and "04-03-2000" in csv_text

    vcf_text = vcf_path.read_text(encoding="utf-8")
    assert "BEGIN:VCARD" in vcf_text and "BDAY:04-03-2000" in vcf_text
