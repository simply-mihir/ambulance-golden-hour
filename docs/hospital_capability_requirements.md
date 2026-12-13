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
| R4 | Per-hospital capability data (13 capabilities: 24-hour ED, surgery, orthopaedics, ICU, blood bank, cardiology, cath lab, neurology, CT, obstetrics, NICU, paediatrics, burns) | The raw input | **Partly available**. OSM gives a speciality for 15 of 96 hospitals and beds for 1. The rest comes from names or an assumption. A curated file closes the gap (section 5) |
| R5 | Say how sure each capability is | A wrong "can treat" is worse than "unknown" | **Built**: four evidence levels, `confirmed` (curated file), `tagged` (OSM), `name`, `probable` (large hospital, unverified). Every row shows its evidence and reasons |
| R6 | Let the user choose how much weak evidence to accept, and show the effect | The honest range matters more than one number | **Built**: Evidence control; each emergency shows its coverage at all four levels |
| R7 | Time to the nearest *capable* hospital for each person, and the share of people inside the target | Capability-aware coverage | **Built**: a reverse multi-source search from the capable set only, per type and level; core-area figure alongside |
| R8 | A patient check: nearest hospital of any kind versus nearest that can treat, extra minutes, what is missing | The "should the ambulance go elsewhere" answer | **Built**: map click or coordinates; API `POST /api/v1/capability/check` |
| R9 | A curated file overrides inference, per hospital, both ways (add or remove a capability) | Local knowledge beats keywords | **Built**: `capability.curated_csv`, `hospital_id,capabilities` such as `ed;cath_lab;-neurology` |
| R10 | Keep the specialist hospitals useful for their own emergency only | A cardiac institute is not a general ED | **Built**: cardiac, maternity and children's hospitals qualify for their own type, not for general or trauma |
| R11 | Show which hospitals were left out and why | Transparency about a changed network | **Built** |
| R12 | Time from dispatch to hospital: base to patient, then patient to capable hospital | The full response | **Partly**: the first leg is the existing reach mode, the second is this feature. They are not yet summed per person |
| R13 | Place new stations or hospitals to close capability gaps | The planning use | **Not built**: stations are ambulance bases; capability-aware siting would be a separate objective |
| R14 | Live status (open, beds free, diverting) | Operational truth | **Out of scope**: needs live feeds |

## 3. What the data says today (10-minute target, peak traffic)

Evidence is graded per hospital. Of the 82 hospitals left in the network, how many qualify per emergency:

| Emergency | confirmed | tagged | name | probable |
|---|---:|---:|---:|---:|
| Any acute emergency | 0 | 75 | 75 | 75 |
| Major trauma | 0 | 3 | 4 | 25 |
| Heart attack | 0 | 3 | 3 | 26 |
| Stroke | 0 | 1 | 1 | 25 |
| Childbirth | 0 | 5 | 8 | 29 |
| Child emergency | 0 | 6 | 8 | 29 |

Share of people within 10 minutes of a hospital that can treat (whole 25 km area):

| Emergency | tagged | name | probable |
|---|---:|---:|---:|
| Any acute emergency | 81.8% | 81.8% | 81.8% |
| Major trauma | 11.4% | 18.7% | 75.9% |
| Heart attack | 5.6% | 5.6% | 76.2% |
| Stroke | 0.5% | 0.5% | 76.1% |
| Childbirth | 12.6% | 31.3% | 76.4% |
| Child emergency | 12.8% | 28.6% | 76.6% |

How to read it: **the answer swings from a few percent to about three-quarters depending on how much unverified
inference is accepted.** That is the finding. Assuming every large hospital offers everything gives a hopeful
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

## 5. What to supply to make it precise

A file at `capability.curated_csv`:

```csv
hospital_id,capabilities
H058,ed;surgery;orthopaedics;icu;blood_bank;cardiology;cath_lab;neurology;ct;obstetrics;paediatrics
H056,cardiology;cath_lab
H067,obstetrics;nicu;-paediatrics
```

The rows are illustrative (H058 is Bhagwan Mahaveer Jain Hospital, H056 Sri Jayadeva Institute of Cardiology, H067
Dasappa Maternity Hospital); they show the format and are not verified facts about those hospitals.

Capabilities are `ed, surgery, orthopaedics, icu, blood_bank, cardiology, cath_lab, neurology, ct, obstetrics, nicu,
paediatrics, burns`. A leading `-` removes one. Hospital ids are in `data/snapshot/hospitals.csv`. Candidate sources
to check for this list (not used by the project today): hospital websites and service pages, state health
department or insurance-scheme empanelment lists that name specialities, accreditation directories, and a phone
verification of the 10 to 20 hospitals that matter most for each emergency. Even confirming the 26 hospitals that
qualify at `probable` for heart attacks would replace the widest uncertainty in this table.

`data/templates/heart_attack_verification_worksheet.csv` lists those 26 with the current basis for each (3 rest on
name or OSM tag evidence, 23 on the large-hospital assumption) and empty columns for what to verify (cath lab or
cardiology, 24-hour ED, source and date, then the capability tokens to copy into the curated file). It is a to-do list,
not verified data: nothing in it counts as `confirmed` until it is entered in the curated file.

## 6. Limits that remain

- Capability is graded evidence, not a clinical certification. Names are keywords, and a brand-based "large
  hospital" assumption can be wrong either way.
- No live status: a capable hospital may be full, closed to a service, or have no specialist on duty at 3 a.m.
- The time is road travel to the hospital's mapped point, under the chosen traffic scenario.
- Clinical definitions (R2) are simplified and should be reviewed by a clinician before any operational use.
