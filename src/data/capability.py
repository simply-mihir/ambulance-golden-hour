"""Can this facility treat this emergency?

A facility is described by atomic capabilities (24-hour emergency department, surgery, cath lab, ...).
An emergency type is a list of requirement groups; every group must be met by at least one capability.
Each capability carries the strength of its evidence, so a result can always say *why* a hospital counts:

    confirmed  a curated capability file says so (the only fully reliable source)
    tagged     an OpenStreetMap healthcare:speciality tag says so
    name       the facility name says so ("Institute of Cardiology", "Accident and Trauma Hospital")
    probable   it is a large multi-speciality or teaching hospital, which usually offers it

OpenStreetMap carries a speciality for only about 15% of Bengaluru's hospitals, so most evidence here is
`name` or `probable`. That is a stated limitation, not a hidden one: the policy slider in the dashboards
shows how the answer changes as weaker evidence is dropped, and a curated file upgrades any hospital to
`confirmed`. Nothing here reads live status (open, full, diverted).
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

CAPABILITIES = (
    "ed", "surgery", "orthopaedics", "icu", "blood_bank", "cardiology", "cath_lab",
    "neurology", "ct", "obstetrics", "nicu", "paediatrics", "burns",
)
CAPABILITY_LABELS = {
    "ed": "24-hour emergency department", "surgery": "General surgery", "orthopaedics": "Orthopaedics",
    "icu": "Intensive care", "blood_bank": "Blood bank", "cardiology": "Cardiology", "cath_lab": "Cath lab (PCI)",
    "neurology": "Neurology", "ct": "CT scanner", "obstetrics": "Obstetrics", "nicu": "Neonatal ICU",
    "paediatrics": "Paediatrics", "burns": "Burns unit",
}

EVIDENCE = ("probable", "name", "tagged", "confirmed")      # weakest to strongest
RANK = {e: i + 1 for i, e in enumerate(EVIDENCE)}

# Every group must be met by at least one of its capabilities.
EMERGENCIES: dict[str, dict] = {
    "general": {"label": "Any acute emergency", "groups": [["ed"]],
                "why": "A 24-hour emergency department that accepts all comers."},
    "trauma": {"label": "Major trauma", "groups": [["ed"], ["surgery", "orthopaedics"]],
               "why": "Road-traffic and serious injury need an emergency department plus a surgical or orthopaedic team."},
    "cardiac": {"label": "Heart attack", "groups": [["cath_lab", "cardiology"]],
                "why": "Heart attacks need cardiology and ideally a cath lab for primary angioplasty."},
    "stroke": {"label": "Stroke", "groups": [["neurology"]],
               "why": "Stroke needs a neurology service with CT imaging for clot-busting treatment."},
    "obstetric": {"label": "Childbirth emergency", "groups": [["obstetrics"]],
                  "why": "Obstructed labour or haemorrhage needs an obstetric team."},
    "paediatric": {"label": "Child emergency", "groups": [["paediatrics"]],
                   "why": "Children need paediatric emergency care."},
    "neonatal": {"label": "Newborn emergency", "groups": [["nicu"]],
                 "why": "Premature or critically ill newborns need a neonatal intensive care unit, not just a paediatric ward."},
    "burns": {"label": "Serious burns", "groups": [["burns"]],
              "why": "Major burns need a burns unit; few hospitals have one, and none is assumed without a source."},
}

# Facilities that cannot receive an emergency patient. They are left out of the ambulance network.
NON_EMERGENCY = {"diagnostic", "dental", "eye", "cosmetic", "oncology", "fertility", "clinic", "primary_care"}

_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("diagnostic", re.compile(r"\b(lab|labs|laborator\w*|pathlabs?|diagnos\w*|imaging|scan centre|scan center)\b", re.I)),
    ("dental", re.compile(r"\b(dental|dentist\w*|tooth|teeth)\b", re.I)),
    ("eye", re.compile(r"\b(eye|ophthalm\w*|netra\w*|nethra\w*|vision|optical)\b", re.I)),
    ("cosmetic", re.compile(r"\b(hair|skin|derma\w*|cosmet\w*|aesthetic|laser|slimming)\b", re.I)),
    ("oncology", re.compile(r"\b(oncolog\w*|cancer)\b", re.I)),
    ("primary_care", re.compile(r"\b(primary health|phc|health cent(re|er)|dispensary)\b", re.I)),
]
_HOSPITAL_WORD = re.compile(r"\b(hospitals?|nursing home|medical college|institute|sanatorium|medical cent(re|er)|emergency|trauma)\b", re.I)
_CLINIC = re.compile(r"\bclinics?\b", re.I)
_FERTILITY = re.compile(r"\b(fertility|ivf|infertility)\b", re.I)
_CARDIAC = re.compile(r"\b(cardiac|cardiolog\w*|heart|jayadeva)\b", re.I)
_MATERNAL = re.compile(r"\b(maternity|women'?s?|obstetric\w*|gynae\w*|gynec\w*|birth|motherhood|cloud ?nine|kinder|vanivilas|dasappa)\b", re.I)
_CHILD = re.compile(r"\b(children'?s?|child|paediatric\w*|pediatric\w*)\b", re.I)
_TRAUMA = re.compile(r"\b(trauma|accident)\b", re.I)
_LARGE = re.compile(
    r"(medical college|institute of medical|multi ?speciality|super ?speciality|manipal|fortis|apollo|narayana|aster|"
    r"columbia asia|sakra|ramaiah|st\.? ?john|vydehi|baptist|bowring|victoria hospital|employees'? state|esic|"
    r"sagar hospitals|hosmat|sparsh|hinduja|kirloskar|mahaveer|bgs|gleneagles|jain hospital)", re.I)

_TOKENS = {
    "cardiology": ("cardiology",), "cardiothoracic_surgery": ("cardiology", "surgery"), "cardiac_surgery": ("cardiology", "surgery"),
    "neurology": ("neurology",), "neurosurgery": ("neurology", "surgery"),
    "orthopaedics": ("orthopaedics",), "orthopedics": ("orthopaedics",), "trauma": ("ed", "surgery", "orthopaedics"),
    "surgery": ("surgery",), "general_surgery": ("surgery",), "vascular_surgery": ("surgery",),
    "emergency": ("ed",), "intensive": ("icu",), "gynaecology": ("obstetrics",), "obstetrics": ("obstetrics",),
    "neonatology": ("nicu",), "paediatrics": ("paediatrics",), "pediatrics": ("paediatrics",), "burns": ("burns",),
}
_TOKEN_CLASS = {"dentist": "dental", "dentistry": "dental", "orthodontics": "dental", "endodontics": "dental",
                "ophthalmology": "eye", "oncology": "oncology", "dermatology": "cosmetic", "fertility": "fertility"}


@dataclass
class Profile:
    hospital_id: str
    name: str
    facility_class: str
    capabilities: dict[str, str] = field(default_factory=dict)      # capability -> evidence level
    reasons: list[str] = field(default_factory=list)

    def is_verified(self) -> bool:
        """True when at least one capability was confirmed from a source (the curated file)."""
        return any(ev == "confirmed" for ev in self.capabilities.values())

    def notice(self) -> str | None:
        """Plain-language warning shown beside a hospital whose services or hours are not confirmed."""
        if not self.is_verified():
            return "Not verified: services and emergency opening hours are unconfirmed. Call the hospital before travelling."
        if self.capabilities.get("ed") != "confirmed":
            return "Emergency opening hours are not confirmed. Call the hospital before travelling."
        return None

    def has(self, cap: str, min_rank: int) -> bool:
        return RANK.get(self.capabilities.get(cap, ""), 0) >= min_rank

    def can_treat(self, emergency: str, min_evidence: str = "probable") -> bool:
        floor = RANK[min_evidence]
        return all(any(self.has(c, floor) for c in group) for group in EMERGENCIES[emergency]["groups"])

    def missing(self, emergency: str, min_evidence: str = "probable") -> list[str]:
        floor = RANK[min_evidence]
        return [" or ".join(CAPABILITY_LABELS[c] for c in group)
                for group in EMERGENCIES[emergency]["groups"] if not any(self.has(c, floor) for c in group)]


def _put(caps: dict[str, str], cap: str, level: str) -> None:
    if RANK[level] > RANK.get(caps.get(cap, ""), 0):
        caps[cap] = level


def classify(hospital_id: str, name: str, tags: dict[str, str] | None = None,
             curated: dict[str, set[str]] | None = None) -> Profile:
    """Facility class and capabilities with evidence, from tags, name and an optional curated file."""
    tags = tags or {}
    caps: dict[str, str] = {}
    reasons: list[str] = []
    spec = [t.strip().lower() for t in re.split(r"[;,]", tags.get("healthcare:speciality", "")) if t.strip()]

    # 1. Class: explicit non-emergency kinds first, from tags and then the name.
    cls = ""
    if spec and all(_TOKEN_CLASS.get(t) for t in spec):
        cls = _TOKEN_CLASS[spec[0]]
        reasons.append(f"OSM speciality is only {', '.join(spec)}")
    if not cls:
        for kind, pat in _RULES:
            if pat.search(name):
                cls = kind
                reasons.append(f"name contains a {kind.replace('_', ' ')} term")
                break
    if not cls and _FERTILITY.search(name) and not _MATERNAL.search(name):
        cls = "fertility"
        reasons.append("name says fertility centre")
    if not cls and _CLINIC.search(name) and not _HOSPITAL_WORD.search(name):
        cls = "clinic"
        reasons.append("a clinic, not a hospital")

    specialist = ""
    if not cls:
        if _TRAUMA.search(name):
            cls = "trauma"
        elif _CARDIAC.search(name) and not _LARGE.search(name):
            cls = specialist = "cardiac"
        elif _MATERNAL.search(name) and not _LARGE.search(name):
            cls = specialist = "maternity"
        elif _CHILD.search(name) and not _LARGE.search(name):
            cls = specialist = "children"
        elif _LARGE.search(name):
            cls = "large"
        elif _HOSPITAL_WORD.search(name):
            cls = "hospital"
        else:
            cls = "unverified"
            reasons.append("name does not say what kind of facility it is")

    # 2. Capabilities by class (name evidence), then OSM tags, then the curated file.
    if cls == "trauma":
        for c in ("ed", "surgery", "orthopaedics"):
            _put(caps, c, "name")
        _put(caps, "icu", "probable")
        reasons.append("name says trauma or accident hospital")
    elif cls == "cardiac":
        _put(caps, "cardiology", "name")
        _put(caps, "cath_lab", "name")
        reasons.append("name says cardiology institute; receives cardiac emergencies only")
    elif cls == "maternity":
        _put(caps, "obstetrics", "name")
        _put(caps, "nicu", "probable")
        if _CHILD.search(name):
            _put(caps, "paediatrics", "name")
        reasons.append("name says maternity or women's hospital; receives obstetric emergencies only")
    elif cls == "children":
        _put(caps, "paediatrics", "name")
        _put(caps, "nicu", "probable")
        reasons.append("name says children's hospital; receives child emergencies only")
    elif cls == "large":
        _put(caps, "ed", "name")
        for c in ("surgery", "orthopaedics", "icu", "blood_bank", "cardiology", "neurology", "ct", "obstetrics", "paediatrics", "nicu"):
            _put(caps, c, "probable")
        reasons.append("large or teaching hospital: wide service range assumed, not verified")
    elif cls == "hospital":
        _put(caps, "ed", "name")
        reasons.append("general hospital by name; specialities not known, so only general emergencies are assumed")
    elif cls == "unverified":
        _put(caps, "ed", "probable")

    if _MATERNAL.search(name) and cls in {"large", "hospital", "trauma"}:
        _put(caps, "obstetrics", "name")
    if _CHILD.search(name) and cls in {"large", "hospital"}:
        _put(caps, "paediatrics", "name")

    for t in spec:
        if t in ("multi speciality", "multispeciality", "general") and cls not in {"cardiac", "maternity", "children"}:
            _put(caps, "ed", "tagged")
            for c in ("surgery", "orthopaedics", "icu", "cardiology", "neurology", "obstetrics", "paediatrics"):
                _put(caps, c, "probable")
        for c in _TOKENS.get(t, ()):
            _put(caps, c, "tagged")
        if t in _TOKENS:
            reasons.append(f"OSM speciality tag: {t}")
    if tags.get("emergency") == "yes" and cls not in NON_EMERGENCY and cls not in {"cardiac", "maternity", "children"}:
        _put(caps, "ed", "tagged")

    if curated and hospital_id in curated:
        for token in curated[hospital_id]:
            neg = token.startswith("-")
            cap = token.lstrip("-")
            if cap in CAPABILITIES:
                if neg:
                    caps.pop(cap, None)
                else:
                    _put(caps, cap, "confirmed")
        reasons.append("curated capability file applied")
        if cls in NON_EMERGENCY and "ed" in caps:
            cls = "hospital"

    if cls in NON_EMERGENCY and not (curated and hospital_id in curated):
        caps = {}
    return Profile(hospital_id, name, cls, caps, reasons)


def read_curated(path: Path | None) -> dict[str, set[str]]:
    """hospital_id,capabilities  with capabilities like "ed;cath_lab;-neurology" (a leading - removes one)."""
    if not path or not path.exists():
        return {}
    out: dict[str, set[str]] = {}
    with path.open(newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            hid = (r.get("hospital_id") or "").strip()
            if hid:
                out[hid] = {t.strip().lower() for t in (r.get("capabilities") or "").split(";") if t.strip()}
    return out


def read_osm_tags(path: Path | None) -> dict[str, dict[str, str]]:
    if not path or not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        return {r["hospital_id"]: r for r in csv.DictReader(f)}


def read_curated_names(path: Path | None) -> dict[str, str]:
    """Hospital names recorded beside each curated row (used to catch ids that were reassigned)."""
    if not path or not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        return {(r.get("hospital_id") or "").strip(): (r.get("name") or "").strip().lower() for r in csv.DictReader(f)}


def build_profiles(hospitals: list, tags_path: Path | None, curated_path: Path | None) -> dict[str, Profile]:
    tags, curated = read_osm_tags(tags_path), read_curated(curated_path)
    names = read_curated_names(curated_path)
    # A curated row applies only while the id still names the same hospital (a name column is optional).
    curated = {hid: toks for hid, toks in curated.items()
               if not names.get(hid) or any(h.id == hid and h.name.strip().lower() == names[hid] for h in hospitals)}
    def tags_for(h) -> dict[str, str] | None:
        row = tags.get(h.id)
        # A tag row belongs to a hospital only if the names agree (ids can be reassigned when the list is rebuilt).
        return row if row and row.get("name", "").strip().lower() == h.name.strip().lower() else None

    return {h.id: classify(h.id, h.name, tags_for(h), curated) for h in hospitals}
