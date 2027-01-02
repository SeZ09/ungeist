# Conversation notes not yet in the docs

Things discussed in the original planning conversation that are not (or only partly) written into `docs/`. Statuses: **Agreed**, **Proposed** (suggested, not confirmed), **Idea** (raised, not discussed).

## Moved to docs

- 2026-12-01: Kompressor-first story (`docs/brand.md`, `docs/timeline.md`), founders' ages (`docs/brand.md`, `docs/models.md`), successor launch order (`docs/future.md`), pre-1982 engine names and family letters (`docs/naming.md`), interior trim (`docs/technology.md`, `docs/naming.md`, `builds/200B.md`). Edition 40 math was already in `docs/models.md`.
- 2026-12-01: decided and recorded: catalytic converters from 1986, on-board computer and memory seats (1986), xenon and double glazing on the F (1991), navigation and side airbags on the Schwert and late K, the wood trim ladder (`docs/technology.md`); Werk and Black Edition rules and model list (`docs/models.md`, `docs/model-timeline.md`, `docs/naming.md`).
- 2026-12-02: 200B interior review: base seat fabric, no wood on base A and B, driver airbag standard on every B from 1982, optional on the A until its 1990 standardisation (`docs/technology.md`, `builds/200B.md`).
- 2026-12-02: a G 3.0 300B at the 1982 launch was considered and cut: too many knock-on changes (24V badge, Sperber B2, renamed 1988 cars). The 270B stays the top of the 1982 B range.

## Design review notes

- **Front grille:** the Automation car keeps the owner's square-mesh grille. In the BeamNG version (twelfth) the pointed grille with horizontal blades and round reflectors is the standard front, after the owner allowed changes to the main car; the square-mesh front is a part. The owner has not seen it in game yet.
- *Earlier review:* **Front grille is the weakest part of the design.** The dark mesh grille reads generic, and the chrome egg-crate grille on some drafts reads American (Cadillac/Lincoln). Leading idea: a **pointed "arrowhead" lower edge** (tied to Pfeil = arrow, Scharf = sharp, blade successors) plus **one chrome surround** around grille and headlights (like E32/E34). The green V12 B concept already had a pointed centre, and the owner liked the idea. Thinner vertical bars read more German.
- **Chrome window surrounds** on luxury trims (Mercedes-style), black on Werk and S.
- **Rear wheel offset:** fixed; the wheels sit nearly flush with the arches.
- **Rear end:** done. Ribbed rear bumper, chrome-edged plate recess between the lights, red-dominant tail lights with small amber indicators (outer top) and reverse lights (outer bottom), chrome badges.
- **Big black plastic bumpers are correct** for the W124/W201 reference (owner's correction).
- **Hood ornament** is visible in BeamNG; low-quality screenshots made it look thin. Now bigger and chrome. The owner keeps the tall stalk.

## Interiors

- The 205A Turbo draft's three-spoke wheel has a small airbag (owner's note), which satisfies the airbag rule.

## Old drafts (in `media/drafts/`)

These were built before the lore existed; badges and figures are wrong by design.

- **450B draft:** becomes the 1991 450B (U 4.5 V8). Badge still reads "450C".
- **Bronze "S450B" draft:** becomes the **Sperber B6 4.5** sedan (heavily reworked internals and block, still 4.5 L).
- **205A Turbo and Black Edition drafts:** redline far too high (red zone around 9,700 rpm; target 6,000–6,500), UK plate on the Black Edition.
- **Green "S580B V12 GT250" concept:** the name is retired; the idea became the **S60B GT** (Rennsport, SY60V12, Hetvesian GT250 series). Keep its pointed grille idea.
- **200B Black Edition:** current, needs badge, bigger visible exhaust, smoked tail lights, glossier Nachtschwarz.

## Automation and BeamNG lessons

- **Ride height** in Automation is measured from the car's lowest point and depends on the body: judge it by eye (the 200B ended at 261.5 mm).
- **Braking distance is grip-limited:** once the brakes exceed tyre grip (check the Braking vs Grip graph), bigger brakes, more pistons, vents or ABS do not shorten it. Only tyre size and compound, weight and weight balance do. Lowering the 200B's weight to 1,260 kg and raising tyre quality took it from 48.7 m to 46.5 m. Real class rivals (W124, W201, E34) stopped in the low to mid 40s; the E36 in the high 30s.
- **Quality sliders** add noticeable cost and engineering time; the 200B went from about $3,690 to $5,360 (still a healthy margin at a $12,900 price).
- **Cloning engine families:** clone the G-I6 and remove two cylinders for the G-I4, then widen the G-I4 family to 89 × 92 mm so the 2.0 and 2.3 fours fit. Sperber's 2.8 six and the Typ 1's 1.5 four need their own families.
- **Unused octane warning:** raise compression or pick lower-octane fuel.
- **Number plates:** set the German-style plate in BeamNG; a UK plate keeps appearing on some exports.
- **Two exports of the same car clash:** every export of the 200B uses the same folder and material names, so an old one in the mods folder mixes with the patched car. The patch gives its car its own names since the tenth version.
- **Mod names** are prefixed "SeZ09" so they sort together in BeamNG.

## Ideas not yet discussed

- **BeamNG cars that became lore** (owner's decision, 2026-12-31): Taxi, Polizei, Fahrschule and the rally car (`docs/models.md`, `docs/motorsport.md`).
- **Tuner cars on the B made for BeamNG** (version 12): Sperber B2 2.8, Wolfrath Sturm, Rauhfeld 3.4. Their entries in `docs/tuners.md`, the years of the Sturm (1983) and the Rauhfeld (1984), and the rally results are proposals written into the docs; the owner can change them.
- **Version 15 of the BeamNG car (owner's answers, 2027-01-01):** about 200,000 triangles instead of 800,000, cut wherever an untrained eye does not see it; panels with fewer links between the physics points but still bending and tearing off; all three working mirrors stay; the shelved cars' parts leave the mod and stay in the project; polish of dashboard and controls, front and rear, paint and chrome. The dashboard keeps its shape as a mix: solid like a Mercedes, turned slightly to the driver like a BMW. The pointed grille and four round lamps are refined; a different lamp and grille design comes as a "test" preset and could become a later version of the car if it works.
- **What version 15 reached:** 282,000 triangles, not 200,000: the rest shows in shapes one looks at closely. Draw calls fell only to 553; most belong to lamps that switch one by one and to small moving parts. Joining more colours into one texture would help, but needs to be known first how the game reads plain colours. BeamNG documents no sound for doors that latch softly or hard, and none for a cabin with an open door, so both are left out.
- **Two test cars (owner, 2027-01-02):** the front study of version 15 was not good enough. The owner chose from sketches: Test 1 with the black visor, the full-width red band and a dashboard in the manner of the Nissan Silvia S13; Test 2 with the chrome shield, lamps slanted towards it, the pointed plate recess and one long instrument panel, "more of a merc style". "No story, just a test": neither belongs to the lore, and the normal cars stay as they are.
- **Version 17 (owner, 2027-01-02):** build every sketch, the owner tries them in the game and says what stays. Standards until then: face A4 on the cars of 1982, B1 on those of 1986, B2 on the 273B Werk and the S30B, D2 on Test 2. None of it is lore yet.
- **Test 1 and Obyzouth (idea, owner, 2027-01-02):** the car with the S13-like dashboard becomes the 200B sold in Japan as an **Obyzouth**, another brand of the owner's (cars so far: Lilith 170CS, 180D, 200STX R, Aeryth Concept; Aeryth N11 2.2 Life). Decided: **Obyzouth Ornias**, 1982, mirrors on the front wings, left-hand drive. Proposed: the 180D's slim chrome grille across the black visor, amber side marker with the model name below it, white plate with green characters, the S13-like dashboard in a lighter grey. The logo is still to come from the owner. Softer front than the 200B, no bonnet ornament. **Two versions (owner):** a cooler, comfort-minded one in the manner of the Toyota Soarer with a digital cluster, and a sporty one in the manner of the Nissan Silvia S13. **Ibishu** is Obyzouth's rival, as **ETK** is Ungeist's.
- **Test 2 as a car of its own (idea, owner, 2027-01-02):** it has found its own identity and reminds the owner of Lancia, in a good way. Possible story: like SsangYong with Mercedes, mixed with GM selling Daewoos (the Lacetti above all) in China as the more expensive Buick. The owner takes the Korean maker and the Chinese luxury version as the story for now, but it could be better; no name yet.
- **ETK against Ungeist (owner, 2027-01-02):** the owner photographed two advertisements in which ETK, BeamNG's own German brand, makes fun of a broken-down 200B Rallye. They are two separate campaigns, laid out as magazine pages of about 1986: [There are two ways to end a stage.](../media/press/ETK-1986-ad-two-ways.jpg) with the rally I-Series, and [Un-geist: German for without spirit. Or oil.](../media/press/ETK-1986-ad-without-spirit.jpg) with the road car. The BeamNG wiki dates the I-Series to 1985-1993. The owner approved the first page and the text of the second; the second page was redone to match the first: a black page, the owner's own photo with new light and colour (plus the glare on the bonnet removed, the letters U and N redrawn and the ornament turned to chrome), strong colours and yellow headlamps on the ETK. Later: more film grain and print dots, and the ETK badge redrawn in silver on the grille, a quarter larger than in the photo, after the logo sheet the owner sent; both pages are now signed with that round logo. Last round: the second photo sharpened and darker around the Ungeist, the grille around the badge lighter, no glint; the rally text shortened (the I-Series is the same car any ETK dealer sells). Then both pages were brought level: same grain and sharpness, the real badge on the rally grille too, a new middle paragraph for the rally page, and small print on the second ("No oil was spilled for this photograph. There was none left."). Both pages approved by the owner on 2027-01-02, with the text of the second set in Source Serif. Lesson: do not cut out, enlarge or repaint cars in the owner's photos. Ungeist's own page is the next point. Whether the feud enters `docs/` is open; comparing advertisements were hardly possible in West Germany then, so American or British magazines fit better.
- **Ungeist against ETK (owner's photos and headline, 2027-01-02):** "They told us some shoes are hard to fill. We find it hard to believe." The S30B in its own tyre smoke on ETK Aura wheels, as two pages: [level](../media/press/Ungeist-1986-ad-shoes.jpg) and [tilted, with a shorter text](../media/press/Ungeist-1986-ad-shoes-2.jpg). It is an attack of its own and does not mention ETK's advertisements; the owner has another idea for the answer to the rally page. Text, small print and signature (the eagle with "Scharf gedacht.") are proposals; set in Jost to differ from the ETK pages. Changed in the photos: light and colour, the ETK badge in the wheel's cap redrawn, stray lights and the photo mode's frame removed.
- **Ibishu against Obyzouth (owner's photo and idea, 2027-01-02):** [Obyzouth starts with an O. So did our evening.](../media/press/Ibishu-1990-ad-starts-with-an-O.jpg) A 200BX drifts the O of Obyzouth and Ornias around the new Pessima 2.0 GTz, which wears the "boring" beige the Ornias came in as standard. About 1990: the BeamNG wiki dates the first Pessima to 1988-1991 and the 200BX to 1990-1994. That beige is the standard colour of the Ornias comes from the owner; headline, text and closing line ("It was never the colour.") are proposals. Changed in the photo: light and colour, the blue haze taken off the Pessima, the tyre marks of the circle drawn in stronger, smoke drawn along its far side so that the O closes. Signed with Ibishu's logo from the owner. The owner may take a new photo with the cars moved; this page is the stand-in until then.
- **Check panel (idea only, owner, 2027-01-01):** a small panel above the inner mirror that reports failed lamps and low fluids, after the BMW E28 of 1981, which watched seven things. Not for now.
- **Smaller ideas from real cars, not discussed:** service lights that count down (E28), rear headrests that fold at a switch (W124 option).
- **Shelved presets** (owner's decision, 2027-01-01): Test Front, Handling Test, Sunroof, Fourteen Years Later, Winter, Fahrschule, 200B Taxi, 200B Sport, 200B Polizei, 203B Taxi, 233B Polizei, 230TB, 270TB and 273TB are out of the BeamNG car selector. The tests are no longer needed, the others are not polished enough, and the tourings have big mistakes. Their parts stay in the mod and the lore stays. The main cars come first.
- **Airbag:** it stays standard on every B in the lore; only its going off was cut from the BeamNG car (owner, 2027-01-01).
- **Cars that are only trials:** winter, sunroof, sport, travel, handling test, the flat pointed front and the aged car. The 230B, 270B, 230TB and 270TB in BeamNG are stand-ins until the Automation builds; the touring's shape is a proposal.
- **Handling test:** if the owner likes "200B Handling Test" better than the standard car, its anti-roll bars, dampers and steering ratio are the values to rebuild in Automation.
- **Press photos, brochure, rally poster and magazine test** (`media/press/`): rendered from the BeamNG version. The wording and the magazine *Kurve* are proposals.

- **Rennsport visual identity (proposed, version 13):** three slanted stripes in blue, grey and black before the model code, on the grille, the boot lid, the steering wheel and the engine cover (light instead of black on dark ground); two-piece wheels with a dark centre; black interior with blue houndstooth. Tried on the S30B in BeamNG, see `builds/1986-B.md`. The owner has not confirmed it.
- **S30B power:** 280 hp from 3.0 litres with a catalytic converter in 1986 is ambitious (93 hp per litre); 260 hp would be the safe figure. Left at 280 as agreed.
- **1986 Modellpflege look (proposed):** body-colour lower bumpers, broad side mouldings, ellipsoid lamps, ribbed tail lamps, closed wheel covers, on-board computer.
- **Number plates in BeamNG:** UN for works cars, UR for Rennsport; the tuners' and the taxi's letters are made up.
- Rauhfeld and Wolfrath cars in detail (Rauhfeld engine codes like `RF65-520`; Wolfrath word names like Nachtwolf, Sturm).
- Market lore beyond build counts (prices, sales).
- Race and time-trial versions of every homologation car.
- Diesel families D and E.
- Successor models in detail, and the Hellebarde off-roader.
