# Conversation notes not yet in the docs

Things discussed in the original planning conversation that are not (or only partly) written into `docs/`. Statuses: **Agreed**, **Proposed** (suggested, not confirmed), **Idea** (raised, not discussed).

## Lore

- **Kompressor first, turbo later. Agreed.** After the 1973 Pfeil 2 Turbo failure, turbos are taboo at Ungeist. In the 1980s Haller's engineers choose the supercharger instead (no lag, smooth, reliable). Kompressor cars from 1988 (233A Kompressor, 300B Kompressor, 505CK Kompressor); turbos return in 1994 (205A Turbo), and twin-turbo V8s arrive in 1995. The models are in the docs; the story itself should go into `docs/brand.md`.
- **Edition 40 math. Agreed.** 477 cars of each of the four Edition 40 models (1,908) plus 41 Ungeist Scharf Typ 1 (40 sold, 1 kept) = 1,949, the founding year.
- **Typ 1 builders. Agreed.** Haller and Brandt are roughly 70–75 years old in 1989 (born around 1915–1920).
- **Successor launch order. Agreed.** F (Schwert) first in 1994, then B (Säbel), A (Dolch), and the K roadster (Degen) last; the Messer in 1998.
- **Pre-1982 engine letters.** The lettered G–Z system started in 1982 with the Scharf. Older engines use *Typ* + displacement. Letters A–F are not used for old engines (D and E are reserved for diesels).

## Technology (Proposed, not yet in `docs/technology.md`)

- **1986 Modellpflege brings catalytic converters and unleaded fuel** (West Germany pushed catalytic converters with tax incentives from 1985). 1982 cars run leaded fuel.
- Late 1980s: on-board computer; electric memory seats on the F.
- 1991: xenon headlights as an F option (BMW was first in 1991); double glazing on the F (like the W140).
- 1994–95: navigation on the F; side airbags (Mercedes introduced them in 1995).

## Design review notes

- **Front grille is the weakest part of the design.** The dark mesh grille reads generic, and the chrome egg-crate grille on some drafts reads American (Cadillac/Lincoln). Leading idea: a **pointed "arrowhead" lower edge** (tied to Pfeil = arrow, Scharf = sharp, blade successors) plus **one chrome surround** around grille and headlights (like E32/E34). The green V12 B concept already had a pointed centre, and the owner liked the idea. Thinner vertical bars read more German.
- **Chrome window surrounds** on luxury trims (Mercedes-style), black on Werk and S.
- **Tail lights:** the amber section is large and saturated, slightly Opel-like; a larger red section or softer amber would look more upmarket (taste, not a flaw).
- **Rear wheel offset:** front 25 / rear 60 makes the rear wheels sit too deep in the arches.
- **Big black plastic bumpers are correct** for the W124/W201 reference (owner's correction).
- **Hood ornament** is visible in BeamNG; low-quality screenshots made it look thin.

## Interiors

- **Seat inserts:** replace the bright white fabric with tan or beige patterned cloth. Wild patterned fabric is an **option for Werk and Black Edition**. **Agreed.**
- **Wood:** the owner keeps the current wood amount on the base car (the W124 had wood as standard). Interiors will be mixed and matched between models. **Agreed.**
- **Trim ladder idea. Proposed:** little wood on base cars, more on the upper sixes, full wood and wood-rim wheel on the F, LF and Sperber.
- Fix: steering-wheel rim texture, door-panel inserts, a clearly marked redline. **Agreed.**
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
- **Mod names** are prefixed "SeZ09" so they sort together in BeamNG.

## Ideas not yet discussed

- Rennsport visual identity: colours (Adlerblau is the motorsport colour), badges, wheels.
- Which models get Werk and Black Edition, model by model.
- Rauhfeld and Wolfrath cars in detail (Rauhfeld engine codes like `RF65-520`; Wolfrath word names like Nachtwolf, Sturm).
- Market lore beyond build counts (prices, sales).
- Race and time-trial versions of every homologation car.
- Diesel families D and E.
- Successor models in detail, and the Hellebarde off-roader.
