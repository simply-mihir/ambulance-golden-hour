"""Facility classification and capability rules."""

from __future__ import annotations

from src.data.capability import EMERGENCIES, NON_EMERGENCY, classify


def test_non_hospitals_are_recognised_and_cannot_treat_anything() -> None:
    for name, kind in [("Dr Lal PathLabs", "diagnostic"), ("The Local Dentist", "dental"),
                       ("Vasan Eye Care Hospital", "eye"), ("Hair Loss Treatment in Bangalore", "cosmetic"),
                       ("Kidwai Memorial Institute of Oncology", "oncology"), ("Kannamangala Primary Health Center", "primary_care")]:
        p = classify("X", name)
        assert p.facility_class == kind and kind in NON_EMERGENCY
        assert not any(p.can_treat(e, "probable") for e in EMERGENCIES)


def test_specialists_treat_only_their_own_emergency() -> None:
    heart = classify("X", "Sri Jayadeva Institute Of Cardiology")
    assert heart.can_treat("cardiac", "name") and not heart.can_treat("general", "probable") and not heart.can_treat("stroke", "probable")
    mat = classify("X", "Dasappa Maternity Hospital")
    assert mat.can_treat("obstetric", "name") and not mat.can_treat("trauma", "probable")
    trauma = classify("X", "Sanjay Gandhi Accident and Trauma Hospital")
    assert trauma.can_treat("trauma", "name") and trauma.can_treat("general", "name") and not trauma.can_treat("cardiac", "probable")


def test_evidence_levels_gate_the_answer() -> None:
    big = classify("X", "Manipal Hospital")
    assert big.can_treat("cardiac", "probable") and not big.can_treat("cardiac", "name")      # assumed, not verified
    small = classify("X", "Sunny Medicals Hospital Clinic")
    assert small.can_treat("general", "name") and not small.can_treat("trauma", "probable")    # a name alone is not a trauma centre
    assert "Cardiology" in " ".join(small.missing("cardiac", "probable")) or small.missing("cardiac", "probable")


def test_osm_tags_and_curated_file_upgrade_or_remove_capability() -> None:
    tagged = classify("X", "Svastha Hospital", {"healthcare:speciality": "cardiology;neurology", "emergency": "yes"})
    assert tagged.can_treat("cardiac", "tagged") and tagged.can_treat("stroke", "tagged")
    confirmed = classify("X", "Some Hospital", None, {"X": {"cath_lab", "-ed"}})
    assert confirmed.can_treat("cardiac", "confirmed") and not confirmed.can_treat("general", "probable")
    dental_but_curated = classify("X", "Smile Dental Clinic", None, {"X": {"ed", "surgery"}})
    assert dental_but_curated.can_treat("general", "confirmed")                                 # curated data overrides the name


def test_specialist_hospital_not_widened_by_general_tag():
    from src.data.capability import classify
    p = classify("X", "Kinder Women's Hospital", {"healthcare:speciality": "gynaecology;general;surgery"})
    assert p.can_treat("obstetric", "probable")
    assert not p.can_treat("cardiac", "probable")
    assert not p.can_treat("trauma", "probable")


def test_shipped_curated_file_is_consistent():
    """Every curated row names a real hospital, uses valid tokens and carries a source and date."""
    import csv
    from src.config import ROOT
    from src.data.capability import CAPABILITIES

    snapshot = {r["id"]: r["name"] for r in csv.DictReader(open(ROOT / "data/snapshot/hospitals.csv", encoding="utf-8"))}
    extras = list(csv.DictReader(open(ROOT / "data/hospitals_extra.csv", encoding="utf-8")))
    snapshot.update({f"H{len(snapshot) + 1 + i:03d}": r["name"] for i, r in enumerate(extras)})   # ids continue the extract's
    rows = list(csv.DictReader(open(ROOT / "data/capability/curated.csv", encoding="utf-8")))
    assert rows
    for r in rows:
        assert snapshot[r["hospital_id"]] == r["name"], r["hospital_id"]
        assert r["source_urls"].startswith("http") and r["accessed"]
        assert all(t.lstrip("-") in CAPABILITIES for t in r["capabilities"].split(";"))


def test_curated_row_ignored_when_name_no_longer_matches(tmp_path):
    from types import SimpleNamespace
    from src.data.capability import build_profiles

    f = tmp_path / "c.csv"
    f.write_text("hospital_id,name,capabilities\nH1,Old Name Hospital,cath_lab\n", encoding="utf-8")
    h = SimpleNamespace(id="H1", name="Different Hospital")
    p = build_profiles([h], None, f)["H1"]
    assert "cath_lab" not in p.capabilities


def test_unverified_hospital_carries_a_notice():
    from src.data.capability import classify

    unverified = classify("X1", "Big General Hospital", None, None)
    assert not unverified.is_verified() and "Not verified" in unverified.notice()
    partial = classify("X2", "Heart Clinic Hospital", None, {"X2": {"cardiology"}})
    assert partial.is_verified() and "opening hours are not confirmed" in partial.notice()
    full = classify("X3", "Some Hospital", None, {"X3": {"ed", "cardiology"}})
    assert full.notice() is None


def test_newborn_and_burns_emergencies_need_their_own_unit():
    big = classify("X1", "Example Medical College Hospital")           # large hospital: NICU assumed, burns not
    assert big.can_treat("neonatal", "probable") and not big.can_treat("neonatal", "name")
    assert not big.can_treat("burns", "probable")                      # a burns unit is never assumed
    unit = classify("X1", "Example Medical College Hospital", curated={"X1": {"burns"}})
    assert unit.can_treat("burns", "confirmed") and not unit.can_treat("neonatal", "confirmed")
    clinic = classify("X2", "Example Hospital")                         # general hospital: neither is assumed
    assert not clinic.can_treat("neonatal", "probable") and not clinic.can_treat("burns", "probable")


def test_shipped_curated_burns_and_newborn_sources_are_recorded():
    import csv
    from src.data.capability import read_curated
    rows = list(csv.DictReader(open("data/capability/curated.csv", newline="", encoding="utf-8")))
    cur = read_curated(__import__("pathlib").Path("data/capability/curated.csv"))
    for hid, toks in cur.items():
        if "burns" in toks or "nicu" in toks:
            row = next(r for r in rows if r["hospital_id"] == hid)
            assert row["source_urls"].startswith("http") and row["accessed"], hid
