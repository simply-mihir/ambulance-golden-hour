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
| R1 | A fixed list of emergency types with a clinical definition | Without it "can treat" has no meaning | **Built**: general, major trauma, heart attack, stroke, childbirth, child emergency, newborn emergency, serious burns (`src/data/capability.py`) |
| R2 | For each type, the services a hospital must have (all-of groups of any-of capabilities) | Turns a type into a test | **Built**. Trauma = emergency department and (surgery or orthopaedics); heart attack = cath lab or cardiology; stroke = neurology; childbirth = obstetrics; child = paediatrics; newborn = neonatal ICU; burns = burns unit; general = 24-hour emergency department. Needs clinical sign-off before operational use |
| R3 | Decide whether a listed place can receive an emergency patient at all | The OSM list contains labs, dental, eye, hair and primary-care clinics tagged as emergency facilities | **Built**: 14 of 96 listed facilities are recognised and left out of the network (list shown in the dashboards) |
| R4 | Per-hospital capability data (13 capabilities: 24-hour ED, surgery, orthopaedics, ICU, blood bank, cardiology, cath lab, neurology, CT, obstetrics, NICU, paediatrics, burns) | The raw input | **Partly available**. OSM gives a speciality for 15 of 96 hospitals and beds for 1. 33 hospitals were checked against their own websites (first round 2026-12-13) and are in the curated file with sources; the other 63 of the 96 have no usable official source and stay unverified (section 5) |
| R5 | Say how sure each capability is | A wrong "can treat" is worse than "unknown" | **Built**: four evidence levels, `confirmed` (curated file), `tagged` (OSM), `name`, `probable` (large hospital, unverified). Every row shows its evidence and reasons |
| R6 | Let the user choose how much weak evidence to accept, and show the effect | The honest range matters more than one number | **Built**: Evidence control; each emergency shows its coverage at all four levels |
| R7 | Time to the nearest *capable* hospital for each person, and the share of people inside the target | Capability-aware coverage | **Built**: a reverse multi-source search from the capable set only, per type and level; core-area figure alongside |
| R8 | A patient check: nearest hospital of any kind versus nearest that can treat, extra minutes, what is missing | The "should the ambulance go elsewhere" answer | **Built**: map click or coordinates; API `POST /api/v1/capability/check` |
| R9 | A curated file overrides inference, per hospital, both ways (add or remove a capability) | Local knowledge beats keywords | **Built and populated**: `data/capability/curated.csv` (33 hospitals, each with source URLs, access date and a note). A row is ignored if its hospital name no longer matches the id |
| R10 | Keep the specialist hospitals useful for their own emergency only | A cardiac institute is not a general ED | **Built**: cardiac, maternity and children's hospitals qualify for their own type, not for general or trauma |
| R11 | Show which hospitals were left out and why | Transparency about a changed network | **Built** |
| R12 | Time from dispatch to hospital: base to patient, then patient to capable hospital | The full response | **Partly**: the first leg is the existing reach mode, the second is this feature. They are not yet summed per person |
| R13 | Place new stations or hospitals to close capability gaps | The planning use | **Not built**: stations are ambulance bases; capability-aware siting would be a separate objective |
| R14 | Live status (open, beds free, diverting) | Operational truth | **Out of scope**: needs live feeds |

## 3. What the data says today (10-minute target, peak traffic)

Evidence is graded per hospital. Of the 96 hospitals in the network (82 from OpenStreetMap plus 14 added, see section 5), how many qualify per emergency (the `confirmed` column counts hospitals whose services were checked against their own website, see section 5):

| Emergency | confirmed | tagged | name | probable |
|---|---:|---:|---:|---:|
| Any acute emergency | 30 | 89 | 91 | 91 |
| Major trauma | 20 | 21 | 21 | 36 |
| Heart attack | 24 | 24 | 24 | 37 |
| Stroke | 19 | 19 | 19 | 35 |
| Childbirth emergency | 17 | 19 | 21 | 41 |
| Child emergency | 17 | 19 | 20 | 40 |
| Newborn emergency | 17 | 18 | 18 | 38 |
| Serious burns | 5 | 5 | 5 | 5 |

Share of people within 10 minutes of a hospital that can treat (whole 25 km area):

| Emergency | confirmed | tagged | name | probable |
|---|---:|---:|---:|---:|
| Any acute emergency | 70.4% | 83.0% | 83.1% | 83.1% |
| Major trauma | 58.7% | 65.8% | 65.8% | 78.2% |
| Heart attack | 63.4% | 63.4% | 63.4% | 78.2% |
| Stroke | 59.7% | 59.7% | 59.7% | 78.2% |
| Childbirth emergency | 51.6% | 58.7% | 61.2% | 78.6% |
| Child emergency | 44.9% | 55.0% | 58.5% | 78.6% |
| Newborn emergency | 53.2% | 53.3% | 53.3% | 78.4% |
| Serious burns | 38.1% | 38.1% | 38.1% | 38.1% |

How to read it: **the answer still swings with how much unverified inference is accepted, but every emergency type now
has a real floor.** Counting only hospitals whose own pages state the service, 59% of people live within 10 minutes of
a hospital for trauma, 63% for heart attacks, 60% for stroke, 52% for childbirth, 45% for child emergencies and
53% for newborn emergencies (38% for burns, where nothing is assumed); assuming every large hospital qualifies raises each
of the others to about 78%. The truth lies in between and depends on the
hospitals not yet verified. Before verification, names and tags alone gave only 5.6% for heart attacks and 12% for stroke (nothing was confirmed). Note that for childbirth and child emergencies the names-and-tags level (59 to 61%) is above the confirmed level (45 to 52%): names and tags admit specialist hospitals and facilities that the strict reading of a hospital's own pages does not.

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

**Round three and four (2026-12-14): newborn and serious burns.** Two types were added because each needs one
specific unit that a general hospital cannot be assumed to have. Burns is the weakest part of the data, so it got a
second round.

- *Burns.* Confirmed from the hospitals' own pages: St John's (24x7 emergency services for trauma and burns, 26 beds,
  ICU backup), Ramaiah (acute, electrical and chemical burns in the plastic surgery department), Vydehi (burns and burns
  reconstruction, plastic surgeons in its 24/7 emergency unit), **Victoria Hospital** (Government of Karnataka site:
  casualty round the clock, ICU, CT, blood bank, and official notices for its Plastic Surgery and Burns department and
  burns ward) and **Aster CMI** (24x7 emergency care for burns, and a Burn and Trauma ICU). No hospital is assumed to
  have a burns unit without a source, so the burns figure is the same at every evidence level. Not confirmed: Manipal
  branches (their pages describe burns patients in intensive care, not a unit) and Sanjay Gandhi Institute (its plastic
  surgery pages describe trauma wound cover, not burns).
- *Two hospitals added to the network.* Victoria Hospital and Aster CMI were missing from the OpenStreetMap extract
  (Victoria lies about 220 m from Vanivilas, and the extract keeps one facility per 350 m; Aster CMI has no
  `emergency=yes` tag). They are listed with sources in `data/hospitals_extra.csv` and appended after the extract as
  H097 and H098, so every existing id keeps its meaning. This moved the whole picture slightly (for example heart attack
  at the confirmed level went from 52.4% to 54.5%, before round five) and raised burns coverage from 18% to 38%. Other hospitals the extract
  lacks may exist; only these two were checked.
- *Round five: a systematic check for missing hospitals.* Major Bengaluru hospitals were looked up one by one and
  compared with the network; any that were absent (or dropped by the extract's 350 m rule) and whose own website states
  a 24-hour emergency department were added with their sourced capabilities: Narayana Health City (Bommasandra),
  Apollo Bannerghatta Road, Aster RV (JP Nagar), Aster Whitefield, Mallya, Gleneagles Richmond Road, Fortis Cunningham
  Road, Fortis Nagarbhavi, Kauvery Electronic City and Sparsh Yeshwanthpur. Two taluk hospitals just beyond the 25 km
  edge (Hoskote, Nelamangala) were added at the weakest evidence level only: the Health Department says taluk hospitals
  give emergency care, but no page confirms those sites' hours. Looked at and **not** added for lack of an official
  statement: Bowring and Lady Curzon, Indira Gandhi Institute of Child Health, Fortis Richmond Road (its page refused
  automated access), Command Hospital, and the maternity-only or day-care units. The effect: confirmed coverage for any
  emergency rose from 54% to 70%, and the 15 to 25 km ring from 18% to 23% covered. Other hospitals may still be
  missing; this was a check of the well-known ones, not a census.
- *Newborn.* 15 hospitals confirmed (Ramaiah, ESIC Rajajinagar, Sagar, Fortis Bannerghatta Road and Aster CMI added to
  ten already recorded). For Fortis Bannerghatta Road the hospital's location page lists Neonatology and the Fortis
  neonatology page filtered to that hospital shows its team and a Level 3 NICU (the NICU wording is group-wide). The
  Fortis Rajajinagar page shows no neonatology team, so no neonatal ICU is assumed there.

**Method (2026-12-13, two rounds).** Round one covered the 26 hospitals that qualify for heart attacks at the
`probable` level. Round two covered the other emergency types (trauma, stroke, childbirth, child) for the 32 hospitals
that qualify for any of them, including women's, children's and trauma specialists. A capability was recorded as
`confirmed` only when the hospital's own website (or, for the ESIC unit, the website of the institute that runs the
cardiac unit) states it for that site. Directory listings (Practo, Credihealth, Housing.com and similar) and search
summaries were used to find leads, never as proof. The result is `data/capability/curated.csv`: one row per hospital
with source URLs, the access date and a note that says what kind of evidence each service rests on.

| Result | Hospitals |
|---|---|
| Emergency, cardiology and cath lab stated (round one) | Sri Jayadeva Institute, Sakra World, Vydehi, M S Ramaiah, St John's, Manipal (Old Airport Road, Whitefield, Malleshwaram, Hebbal, Sarjapur Road), Fortis Bannerghatta Road |
| Round two: department pages for neurology, obstetrics, orthopaedics, surgery, paediatrics and NICU | The five Manipal branches (each branch's own pages), St John's, Vydehi (no obstetrics page), Fortis Bannerghatta Road and Rajajinagar (no paediatrics), Sagar, Svastha, P.D. Hinduja Sindhi, Hosmat, Sakra |
| Specialists confirmed in round two | Sanjay Gandhi Institute of Trauma and Orthopaedics (24/7 casualty, Level 1 trauma, CT; trauma only), Rainbow Children's Marathahalli (24/7 emergency team, NICU, obstetrics), Cloudnine Kanakapura Road and Bellandur (maternity, NICU, paediatrics; no emergency department stated) |
| Emergency and cardiology stated, no cath lab | Sagar Hospitals, Svastha, P.D. Hinduja Sindhi, Hosmat, Fortis Rajajinagar (cath lab removed: its page calls cardiac emergency care non-interventional) |
| Partial | ESIC Model Hospital Rajajinagar (cardiac unit run by Jayadeva; insured persons first; nothing else confirmed) |
| Nothing official found | Astrio, Baptist, Bhagwan Mahaveer Jain, Dr. Ambedkar Medical College, Gurushree Hitech, M S Ramaiah Harsha, Popular, Radhakrishna, Ravi Kirloskar, Vanivilas Women and Children, Dasappa Maternity, Kinder Women's |

What the pages do not say: whether services run at every hour (only Vydehi, Sakra, M S Ramaiah, Sanjay Gandhi, Rainbow and
St John's say anything about round-the-clock cover), and how many cases are emergencies. Manipal branch pages share a
template, so those rows rest on a branch-specific department page rather than on a statement about the emergency service.
For Sagar and Hosmat the pages cover the whole group, so which services run at the mapped branch is not stated. Kinder's
public site lists Kerala centres only, and the government hospitals have no usable official page, so those stayed
unverified. Two guessed web addresses belonged to other organisations or had been taken over by a spam site, and were
discarded. Fortis blocks automated fetching, so its pages were read in a browser.

**Reviews and forums were tried for the 12 unverified hospitals (2026-12-13) and added nothing usable.** Reddit could not be
opened from the research tooling and Google reviews are not reachable by it; web search returned only directory pages
(Bajaj Finserv Health, Practo, Hexahealth, myUpchar and ESI-style listings) and a complaints site. Those pages mostly
repeat the hospital's own marketing, differ from each other on phone numbers and hours, show "no reviews yet" for
Gurushree, Radhakrishna, Vanivilas and Dasappa, and say nothing about emergency, stroke or delivery capability. The one
service claim found, a cath lab at Bhagwan Mahaveer Jain (Hexahealth listing), is an aggregator echo of the hospital's
marketing and was not recorded. Patient reviews describe experience, not whether a service exists or runs at night, so
they would not move a hospital to `confirmed` even if found. These 12 stay unverified and flagged.

Every hospital without a confirmed source shows a "not verified, call before travelling" notice in the dashboards and API. Because the hospital list itself may be incomplete (section 5, round five), every page of both dashboards also carries a standing line: "Call the hospital before you travel."

**What would finish it.** A phone call to each of the 12 hospitals with nothing official, to the Manipal branches for
round-the-clock cover, and to the group hospitals (Sagar, Hosmat) for the mapped branch. The format of the curated file:

```csv
hospital_id,name,capabilities,source_urls,accessed,note
H056,Sri Jayadeva Institute Of Cardiology,ed;cardiology;cath_lab;icu,https://...,2026-12-13,own pages list ...
```

Capabilities are `ed, surgery, orthopaedics, icu, blood_bank, cardiology, cath_lab, neurology, ct, obstetrics, nicu,
paediatrics, burns`; a leading `-` removes one. Only `hospital_id` and `capabilities` are read; the other columns are
for people.

## 6. Limits that remain

- **Unverified hospitals are flagged to the user.** Every hospital with no confirmed capability shows "Not verified: services and emergency opening hours are unconfirmed. Call the hospital before travelling." in all dashboards and in the API (`verified`, `notice` fields); a hospital confirmed except for its emergency hours shows a shorter warning. 64 of 82 hospitals carry a notice today.
- Capability is graded evidence, not a clinical certification. The `confirmed` level reflects what hospitals say about
  themselves on their own websites, which can be out of date or promotional; names are keywords, and a brand-based
  "large hospital" assumption can be wrong either way.
- The heart-attack definition accepts cardiology or a cath lab, so a hospital with only a cardiology department counts
  at `confirmed`. Five of the 17 confirmed hospitals have no cath lab stated; counting only cath-lab hospitals would
  lower the confirmed figure. Likewise stroke needs only a neurology service and the model does not check for a CT
  scanner or round-the-clock thrombolysis, so "confirmed stroke" means a neurology department is listed.
- No live status: a capable hospital may be full, closed to a service, or have no specialist on duty at 3 a.m.
- The time is road travel to the hospital's mapped point, under the chosen traffic scenario.
- Clinical definitions (R2) are simplified and should be reviewed by a clinician before any operational use.
