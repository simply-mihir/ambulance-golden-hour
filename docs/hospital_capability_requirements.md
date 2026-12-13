# Can this hospital treat this emergency? Requirements and how the project meets them

The nearest hospital is not always the right one. A heart attack at a dental clinic's doorstep is not helped by
the dental clinic. This note lists what has to be true for the project to answer the question, what is built, and
what still needs data. It is written so a reviewer can check each line.

## 1. The question the project answers

> For an emergency of type *E* at location *L*: which hospitals can treat it, how long does the nearest one take
> to reach, and how many people live within the target time of one?

It does **not** answer "is that hospital open, full or diverting right now". That needs live data (section 6).

## 2. Requirements

| # | Requirement | Why | Status |
|---|---|---|---|
| R1 | A fixed list of emergency types with a clinical definition | Without it "can treat" has no meaning | **Built**: general, major trauma, heart attack, stroke, childbirth, child emergency (`src/data/capability.py`) |
| R2 | For each type, the services a hospital must have (all-of groups of any-of capabilities) | Turns a type into a test | **Built**. Trauma = emergency department and (surgery or orthopaedics); heart attack = cath lab or cardiology; stroke = neurology; childbirth = obstetrics; child = paediatrics; general = 24-hour emergency department. Needs clinical sign-off before operational use |
| R3 | Decide whether a listed place can receive an emergency patient at all | The OSM list contains labs, dental, eye, hair and primary-care clinics tagged as emergency facilities | **Built**: 14 of 96 listed facilities are recognised and left out of the network (list shown in the dashboards) |
| R4 | Per-hospital capability data (13 capabilities: 24-hour ED, surgery, orthopaedics, ICU, blood bank, cardiology, cath lab, neurology, CT, obstetrics, NICU, paediatrics, burns) | The raw input | **Partly available**. OSM gives a speciality for 15 of 96 hospitals and beds for 1. 17 hospitals (the heart-attack candidates) were checked against their own websites on 2026-12-13 and are in the curated file with sources; 9 of those 26 had no official evidence; the other emergency types are not yet researched |
| R5 | Say how sure each capability is | A wrong "can treat" is worse than "unknown" | **Built**: four evidence levels, `confirmed` (curated file), `tagged` (OSM), `name`, `probable` (large hospital, unverified). Every row shows its evidence and reasons |
| R6 | Let the user choose how much weak evidence to accept, and show the effect | The honest range matters more than one number | **Built**: Evidence control; each emergency shows its coverage at all four levels |
| R7 | Time to the nearest *capable* hospital for each person, and the share of people inside the target | Capability-aware coverage | **Built**: a reverse multi-source search from the capable set only, per type and level; core-area figure alongside |
| R8 | A patient check: nearest hospital of any kind versus nearest that can treat, extra minutes, what is missing | The "should the ambulance go elsewhere" answer | **Built**: map click or coordinates; API `POST /api/v1/capability/check` |
| R9 | A curated file overrides inference, per hospital, both ways (add or remove a capability) | Local knowledge beats keywords | **Built and populated**: `data/capability/curated.csv` (17 hospitals, each with source URLs, access date and a note). A row is ignored if its hospital name no longer matches the id |
| R10 | Keep the specialist hospitals useful for their own emergency only | A cardiac institute is not a general ED | **Built**: cardiac, maternity and children's hospitals qualify for their own type, not for general or trauma |
| R11 | Show which hospitals were left out and why | Transparency about a changed network | **Built** |
| R12 | Time from dispatch to hospital: base to patient, then patient to capable hospital | The full response | **Partly**: the first leg is the existing reach mode, the second is this feature. They are not yet summed per person |
| R13 | Place new stations or hospitals to close capability gaps | The planning use | **Not built**: stations are ambulance bases; capability-aware siting would be a separate objective |
| R14 | Live status (open, beds free, diverting) | Operational truth | **Out of scope**: needs live feeds |

## 3. What the data says today (10-minute target, peak traffic)

Evidence is graded per hospital. Of the 82 hospitals left in the network, how many qualify per emergency (the `confirmed` column counts hospitals whose services were checked against their own website, see section 5):

| Emergency | confirmed | tagged | name | probable |
|---|---:|---:|---:|---:|
| Any acute emergency | 16 | 76 | 76 | 76 |
| Major trauma | 2 | 5 | 6 | 25 |
| Heart attack | 17 | 17 | 17 | 26 |
| Stroke | 1 | 2 | 2 | 25 |
| Childbirth | 1 | 6 | 9 | 29 |
| Child emergency | 2 | 8 | 10 | 29 |

Share of people within 10 minutes of a hospital that can treat (whole 25 km area):

| Emergency | confirmed | tagged | name | probable |
|---|---:|---:|---:|---:|
| Any acute emergency | 51.1% | 81.8% | 81.8% | 81.8% |
| Major trauma | 17.7% | 28.7% | 33.1% | 75.9% |
| Heart attack | 52.4% | 52.4% | 52.4% | 76.2% |
| Stroke | 11.7% | 12.1% | 12.1% | 76.1% |
| Childbirth | 11.7% | 24.3% | 42.5% | 76.4% |
| Child emergency | 17.7% | 30.1% | 43.2% | 76.6% |

How to read it: **the answer still swings with how much unverified inference is accepted, but the floor is now
real.** For heart attacks, 17 hospitals are confirmed from their own pages and cover 52.4% of people within 10
minutes; assuming every large hospital qualifies gives 76.2%, so the true figure lies in between and depends on the
9 hospitals not yet verified. Before verification the floor was 5.6%. For the other emergency types only the
heart-attack candidates were researched, so their confirmed floors are still low. Assuming every large hospital offers everything gives a hopeful
figure; trusting only tags and names gives a pessimistic one; the truth is between, and only a verified capability
list can pin it down. The dashboards never show one number without this range.

## 4. How the answer is built

1. **Classify** each facility from its OSM tags and name (`classify`): non-emergency kinds first (lab, dental, eye,
   cosmetic, oncology, fertility, clinic, primary care), then specialist (cardiac, maternity, children), trauma,
   large or teaching hospital, general hospital, or unverified.
2. **Assign capabilities with evidence**: by class (name or probable), then OSM `healthcare:speciality` tokens
   (tagged), then the curated file (confirmed, which can also remove).
3. **Test the requirement groups** for each emergency type at the chosen minimum evidence.
4. **Search**: a reverse multi-source Dijkstra from the capable hospitals gives every road node's time to its
   nearest capable hospital; coverage is the population inside the (scenario-scaled) target.
5. **Check a point**: a bounded forward search from the patient ranks every hospital by time and compares the
   nearest of any kind with the nearest capable one.

Tests (`tests/test_capability.py`, `tests/test_acceptance.py`) check that non-hospitals treat nothing, specialists
treat only their own emergency, weaker evidence never lowers coverage, and that a curated file overrides names.

## 5. Verification done, and what is still unverified

**Method (2026-12-13).** For each of the 26 hospitals that qualify for heart attacks at the `probable` level, public web
sources were searched and the hospital's own pages were read. A capability was recorded as `confirmed` only when the
hospital's own website (or, for the ESIC unit, the website of the institute that runs the cardiac unit) states it for
that site. Directory listings (Practo, Credihealth, Housing.com and similar) were used to find leads, never as proof.
The result is `data/capability/curated.csv`, one row per hospital with source URLs, the access date and a note.

| Result | Hospitals |
|---|---|
| Emergency, cardiology and cath lab stated | Sri Jayadeva Institute, Sakra World, Vydehi, M S Ramaiah, St John's, Manipal (Old Airport Road, Whitefield, Malleshwaram, Hebbal, Sarjapur Road), Fortis Bannerghatta Road |
| Cardiology and cath lab stated, emergency not | ESIC Model Hospital Rajajinagar (cardiac unit run by Jayadeva; insured persons first) |
| Emergency and cardiology stated, no cath lab | Sagar Hospitals (Jayanagar), Svastha, P.D. Hinduja Sindhi, Hosmat (Margrath Road), Fortis Rajajinagar (cath lab removed: its page calls cardiac emergency care non-interventional) |
| Nothing official found | Astrio, Baptist, Bhagwan Mahaveer Jain, Dr. Ambedkar Medical College, Gurushree Hitech, M S Ramaiah Harsha, Popular, Radhakrishna, Ravi Kirloskar |

Two things the pages do not say: whether the cath lab is staffed for emergency angioplasty at every hour (only Vydehi,
Sakra and M S Ramaiah say so explicitly), and how many procedures are emergencies. Several Manipal branch pages share a
template, so those rows rest on a branch-specific page listing emergency PCI rather than on a statement about the cath
lab itself; the note column says which. Two guessed web addresses belonged to other organisations (a Varanasi
hospital) or had been taken over by a spam site, and were discarded.

`data/templates/heart_attack_verification_worksheet.csv` records the status of each of the 26 and the nine that remain
open. The same method (read the hospital's own site for each service) extends to the other emergency types.

**What would finish it.** A phone call to each of the nine unverified hospitals, and to the cath labs of the Manipal
branches for round-the-clock angioplasty. The format of the curated file:

```csv
hospital_id,name,capabilities,source_urls,accessed,note
H056,Sri Jayadeva Institute Of Cardiology,ed;cardiology;cath_lab;icu,https://...,2026-12-13,own pages list ...
```

Capabilities are `ed, surgery, orthopaedics, icu, blood_bank, cardiology, cath_lab, neurology, ct, obstetrics, nicu,
paediatrics, burns`; a leading `-` removes one. Only `hospital_id` and `capabilities` are read; the other columns are
for people.

## 6. Limits that remain

- **Unverified hospitals are flagged to the user.** Every hospital with no confirmed capability shows "Not verified: services and emergency opening hours are unconfirmed. Call the hospital before travelling." in all dashboards and in the API (`verified`, `notice` fields); a hospital confirmed except for its emergency hours shows a shorter warning. 66 of 82 hospitals carry a notice today.
- Capability is graded evidence, not a clinical certification. The `confirmed` level reflects what hospitals say about
  themselves on their own websites, which can be out of date or promotional; names are keywords, and a brand-based
  "large hospital" assumption can be wrong either way.
- The heart-attack definition accepts cardiology or a cath lab, so a hospital with only a cardiology department counts
  at `confirmed`. Five of the 17 confirmed hospitals have no cath lab stated; counting only cath-lab hospitals would
  lower the confirmed figure.
- No live status: a capable hospital may be full, closed to a service, or have no specialist on duty at 3 a.m.
- The time is road travel to the hospital's mapped point, under the chosen traffic scenario.
- Clinical definitions (R2) are simplified and should be reviewed by a clinician before any operational use.
