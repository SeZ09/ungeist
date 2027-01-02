# CLAUDE.md: working on the Ungeist Scharf project

This file hands the project over to a new Claude Code session. Read it first, then the docs it points to.

## What this is

A fictional car brand, **Ungeist**, and its 1982–1998 model line, the **Scharf**, designed in the car-design game **Automation** and driven in **BeamNG.drive**. The owner (GitHub: SeZ09) builds the cars in Automation; this repository holds the lore, naming systems, lineup, engines, technology plan and build logs. The work so far was planned together with Claude in a long brainstorming conversation; everything agreed is written into `docs/`.

## Source of truth

The `docs/` folder is authoritative. When something here and in `docs/` disagree, `docs/` wins.

| File | Contents |
|---|---|
| `README.md` | Showcase front page |
| `docs/brand.md` | Founders, name origin, history 1949–1998, Ungeist Rennsport, colours, taglines |
| `docs/heritage-cars.md` | Every pre-1982 Ungeist and its engines |
| `docs/naming.md` | Model codes, S tiers, engine codes, VINs, tuner codes, trims |
| `docs/chassis.md` | The four chassis (A, B, F, K), inspiration, body rules |
| `docs/engines.md` | Engine families, S engines, bore × stroke, engine codes |
| `docs/models.md` | Every Scharf variant by chassis |
| `docs/model-timeline.md` | Every model by year, with engine family and type |
| `docs/lineup.md` | Lineup summary and build counts |
| `docs/technology.md` | Drivetrain, transmissions, driver aids, suspension, materials, interior (Automation option names) |
| `docs/motorsport.md` | Racing programmes and stories |
| `docs/tuners.md` | Sperber, Rauhfeld, Wolfrath |
| `docs/timeline.md` | Year-by-year history |
| `docs/future.md` | Successors (blade names), Messer, Hellebarde |
| `builds/200B.md` | Build log of the first car |
| `builds/200B-fixes.md` | The owner's fix list for the BeamNG version and what was done |
| `builds/270B.md` | Build log of the 270B, the second car |
| `builds/270TB.md` | Trial of the B touring in the BeamNG version |
| `builds/1986-B.md` | Trial of the 1986 Modellpflege, the 273B Werk and the S30B in the BeamNG version |
| `ROADMAP.md` | Done, in progress, next, open |
| `notes/conversation-notes.md` | Things from the planning conversation not yet in `docs/`: agreed lore, proposed technology, design review notes, Automation lessons. **Read this too.** |
| `media/press/` | Press photos, brochure, poster and magazine test, rendered from the BeamNG version |
| `media/drafts/` | Screenshots of older draft builds and Automation screens, for reference only |

## Core rules to keep consistent

- **Model code:** `[S][displacement][update digit][X][body][chassis]`. Update digit: `0` first version, `3` 1986 Modellpflege, `5` 1990 facelift; new codes always start at 0. Body: none sedan, C coupé, V four-seat coupé (K only), T touring (shooting brake on K), R open top, L long wheelbase. Chassis: A (D segment), B (E), F (F), K (GT).
- **Two S tiers:** `S350B` style (S + three digits) is line-built with a tuned regular engine, VIN `WUG`. `S30B` style (S + two digits) is hand-built by **Ungeist Rennsport GmbH** (founded 1971) with its own S engine (SH, SU, SY…), VIN `WUR`. Sperber VIN `WSP`.
- **Ladder:** Base → Black Edition → Werk → S (three digits) → S (two digits). Black Edition: +15% and +300 rpm on naturally aspirated engines, +5% on V12, Kompressor and Turbo, so it never passes an S model. Werk: about +10% over Black Edition plus the chassis package, only on the largest six of the A and B (sedan, coupé) and the largest V8 K (CK, RK). Full rules in `docs/models.md`.
- **Emissions:** leaded fuel until 1985; catalytic converter and unleaded on every car from 1986 (carried-over G engines become revision B).
- **Engine code:** `[family][displacement][R/V][cylinders]-[hp÷10][N/T/K][redline÷100]-[revision]`, e.g. `G20R6-12N67-A`. Revision: A/B/C Ungeist, S1/S2 Sperber, W1/W2 Wolfrath, HB the Typ 1 only. Power and redline may run to three digits.
- **Families:** G, H, J, P, U, Y, Z (+ S-prefixed Rennsport versions). D and E reserved for future diesels. Q is the only free letter. **No V6s.**
- **A engine rule:** fours up to 2.3 L, sixes from 2.5 L (exceptions: S230A Evo line, I5 turbo).
- **Forced induction story:** turbos are taboo after the failed 1973 Pfeil 2 Turbo; Kompressor engines first (from 1988), turbos return in 1994. The 1988 S230CA Turbo is the one racing-born exception.
- **Philosophy:** "Safe like a Mercedes, fun like a BMW."
- **Realism:** check proposals against real 1980s–90s cars and engineering (e.g. mean piston speed for high redlines). The owner values historical accuracy and pushes back with real examples; take corrections seriously.

## How the owner likes to work

- No emojis.
- Be thorough and explain reasoning, but in the showcase docs do **not** over-explain background terms; the owner explains those to people himself.
- Never use a term or code before it has been explained in a conversation.
- Ask focused questions to settle decisions (multiple-choice Q&A rounds worked well), give a recommendation, then record decisions in `docs/`.
- Be honest in design reviews: name weaknesses plainly (e.g. the generic front grille), with concrete fixes.
- Older Automation builds shown as screenshots may predate the lore; their badges and figures can be wrong. Judge them as drafts. The 200B shots in `media/` are older than the current build; judge the car from the owner's latest screenshots.
- Engine power figures stay as **targets** until built in Automation.
- Interiors are mixed and matched between models in Automation.
- Keep `docs/` updated after every decision, and keep the model list and model timeline in sync.

## Current state

- **First build, 1982 200B:** engine G20R6-12N67-A done (124.4 hp, leaded 92 RON, 10.3:1), suspension, tyres (195/65 R15 95V), brakes (46.5 m, no ABS on base B), weight 1,260 kg, cost $5,362 / price $12,900. Drives very well in BeamNG.
- **200B to-dos:** test drive of the patched BeamNG version (`tools/beamng/patch_200b.py`: lights, automatic, moving parts, warning lamps, optional parts, opening doors, bonnet and boot, windows, headliner, new dashboard, instrument cluster, steering wheel and door trim, working mirrors, new textures, engine bay, sounds, interior colours, accessories, a trial front end as an optional part, panels that break off and crumple zones, a polished cabin and boot, and the Black Edition as its own car; since version 11 also new seats, an airbag that goes off, belts, lamps that fail one by one, dirt and rust, a closed underside, and further cars from taxi to rally). Version 12 adds a new standard front (pointed grille, round reflectors; the square-mesh front is a part), new mirrors, clean crumpling, a second engine sound as a part, a sport steering wheel, and new cars: 230B and 270B trials, a touring body (230TB, 270TB), Sperber B2 2.8, Wolfrath Sturm, Rauhfeld 3.4. Version 13 adds the 1986 range as a trial (203B, 273B, 273TB, 203B Taxi, 233B Polizei, 273B Werk, S30B; `facelift.py`, `rennsport.py`), an on-board computer, number plates for each car and checking tools (`tools/beamng/check/`); it also fixes dirt and rust, which were invisible in version 12. Version 13 runs in the game (owner's screenshots of the S30B and the 200B Rallye, 2027-01-01); the other 1986 cars, crashes and the touring tailgate are not reported on yet. Version 13.1 redraws the dirt, which looked like bronze paint on the bumpers. Version 13.2 shelves 14 presets (tests, taxi, police, driving school, winter, sunroof, sport, aged and all tourings; `SHELVED` in `patch_200b.py`), 14 remain (17 with the Ornias pair and Test 2); fix the main cars before the shelved ones. Version 14 works through the owner's 38 fixes for every car (`builds/200B-fixes.md`): new wheel, knob and handbrake, seals, clear glass, doors, crumpling, solid suspension parts, textures a quarter of the size; the airbag's deployment, the opening glovebox and the dead climate controls are cut. It was never reported on before version 15 followed. Version 15 is about performance and polish: 282,000 triangles instead of 798,000, 7,200 beams instead of 10,000, shelved cars' parts out of the mod (`lean.py`, `shelf.py`, `sparse.py`), sound levels for BeamNG 0.40 and later, a centre stack turned to the driver that runs into the console, round lamps with ribbed glass and chrome rings, prisms in the tail lights, and the preset "200B Front Study" (upright blades, wide lamps) as a test of another face. Version 16 follows the owner's test of it: no chrome line across the boot lid, one plastic for the whole dashboard, no spokes past the steering wheel rim, and two test presets instead of the front study (`study.py`, since replaced by `faces.py` and `brands.py`), "200B Test 1" (black visor, full-width tail band, flowing S13-like dashboard) and "200B Test 2" (chrome shield, pointed plate recess, one long instrument panel, four-spoke wheel; `dashes.py`). The test cars have no lore and must not change the normal cars. Version 17 follows the owner's second list in `builds/200B-fixes.md` and builds all sketches from `media/drafts/sketches-v17/` as parts: seven faces (A4 is the standard for now), three facelift looks, the Obyzouth Ornias 200L and 200STX (the latter was Test 1; working names), Test 2 with its own face, letterings, spoilers, tail pipes, instruments, levers, pedals, tyres, charging kits, sliders for rev limit, front camber and boost, mud on the Rallye, headlamp wipers on the 270B. It awaits the owner's test, who then says which parts stay; remove the others afterwards. Since version 10 the car has its own internal name (`ungeist_200b`), so it no longer clashes with an Automation export. Automation has no period-correct plate; the BeamNG version has a black-on-white one (KB UN 200). Interior settled: orange-brown velour with black-and-white houndstooth inserts, burgundy wheel and console, no wood, driver airbag (standard on every B).
- **200B Black Edition:** about 143 hp (`G20R6-14N70-A`, 7,000 rpm), viscous LSD, manual only; badge, twin exhaust, smoked tail lights and Nachtschwarz exist in the BeamNG version with an estimated engine; still to be built in Automation.
- **Next build, 1982 270B:** G27R6-16N62-A (84 × 81.2 mm, ~165 hp, leaded 98 RON), standard ABS, house alloy wheels on 205/60 R15, gas mono-tube dampers, wood trim. See `builds/270B.md`. A trial 270B exists in the BeamNG version of the 200B; the real build replaces it. A trial 230B, 230TB and 270TB (1985) are there too: the touring body is made by `tools/beamng/touring.py`, see `builds/270TB.md`.
- Several older drafts exist (450B, Sperber B6 4.5 sedan, 205A Turbo, 205A Turbo Black Edition, a V12 B concept) and will be rebuilt to match the lore.

## Open questions

- Rennsport identity (colours, badges): a proposal exists on the S30B, see `notes/conversation-notes.md`.
- F and K special editions beyond Edition 40.
- Scharf models launched after their successor: the 450F Turbo and S70F (1995) come after the Schwert replaces the F in 1994; the 305B Turbo (1996) overlaps the Säbel (1995–1997).
- The successors' first models.
- Rauhfeld and Wolfrath cars in detail.

## Repository notes

- Images live in `media/` and are stored with **Git LFS** (`.gitattributes`). Run `git lfs install` before cloning or pushing.
- Commit messages: describe the lore or build change, e.g. "Add 450B and Sperber B6 4.5".
