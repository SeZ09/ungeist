# 200B in BeamNG: the owner's fix list of 1 January 2027

Test of version 13. These apply to every car on the body. Done in version 14, which waits for its test drive: everything here was checked in renders and a crash simulation, not in the game. Decided at the same time: 200B Travel stays, and the normal 200B's handling is good as it is.

1. Steering wheels do not look good; the racing version is better, still not enough. **New one-piece wheel with three spokes, thinner rim, one seam; the sport wheel follows the same shape.**
2. The writing on the gear knob is not "real". **Printed in a real typeface.**
3. Pedals and steering wheel are not in line. **Pedals moved in front of the wheel.**
4. The consumption gauge always reads 20+. **Now an average over the last 250 m, scale 0 to 40.**
5. The logo on the steering wheel clips in and out. **The eagle is part of the wheel's mesh.**
6. The door mirrors wobble. **Own firm mounting.**
7. Cut: the airbag going off, the opening glovebox. **Both cut.**
8. The dashboard highlight is broken. **Only the single working switch lights up.**
9. Heater temperature, fan, air distribution: move alike and do nothing. Cut, or something else. **Cut: the knobs stay as fixed details.**
10. The rear fog lamp button does nothing. **Works with the ignition on, whatever the lamps do.**
11. Air conditioning, rear window heater, seat heating: do nothing. Cut, or something else. **Cut: the switches stay as fixed details.**
12. Sun visors do not have to move. **Fixed.**
13. The bonnet struts break after opening. **Struts rebuilt.**
14. Cut: the metal lines going across. **Read as the dark bars across the boot opening (photos 18 and 19): cut. The chrome strip along the sides is still there, to be confirmed.**
15. The new grille breaks on its own. **Stiff mounting; holds in a 30 km/h hit.**
16. Texture qualities too high for what they bring; cost performance. **Textures 155 MB to 38 MB, grain at less than half strength, seats with a third fewer triangles; mod 163 MB to 79 MB.**
17. Windows look almost black from outside. **Clear, slightly green glass.**
18. Door, bonnet, boot: only the latch should light up under the mouse. **Door handles, inside releases, bonnet catch, boot lock.**
19. Door hinges act as if glued to the body. **Doors rebuilt with hinges and a door check.**
20. Crumpling is worse. **Rebuilt; front, corner, pole and rear hits look clean in the simulator.**
21. Window seals look cheap, above all at the rear window. **New rounded rubber with a slim chrome strip, the export's angular seal removed; heater wires moved to the edge.**
22. No chrome lines in the plastic bumpers. **Gone, also on the 1986 mouldings.**
23. Headlights and what surrounds them have faults. **New lamp units and edges, even bonnet gap.**
24. Indicators glow in the dark when nothing is on. **Amber glass without the mirror effect, lamps really off below 2 per cent. Cause is an assumption.**
25. The rear door lock pin is outside the car. **Moved into the door top.**
26. Rear of the console and the seat backs look bland. **Padded lid, two vents and an ashtray.**
27. The gear knob floats. **Knob, lever and gaiter on one axis.**
28. The handbrake is not connected to anything. **Leather boot moves with the lever.**
29. The belt lamp should stay lit while driving unbelted. **Stays lit.**
30. Some plastics do not match in colour, some clip. **Ashtray black like its surroundings, console in one colour.**
31. No buttons on the new steering wheel. **None.**
32. Interior lights should work. **Brighter, on with the doors for 8 seconds, front lamp can be clicked.**
33. The lamps' embossed glasses do not look good. **Clear glass.**
34. With the bonnet torn off the struts stay up. **The struts go with the bonnet.**
35. No turbo in the engine bay of the turbo cars. **Added.**
36. The text under the bonnet clips in. **Plate lies on the sheet in one piece.**
37. The suspension looks like jelly. **Each arm, hub, spring and bar is a solid part of its own.**
38. A line on the bonnet spills over. **Gap narrowed and evened, strip removed.**

# Second list, 2 January 2027 (test of version 16)

Done in version 17, which waits for the owner's test: everything was checked in renders, a crash simulation and a run of the script code, not in the game. Causes marked "likely" were never proven, so those fixes may miss. Bold: what was done.

**Why these were missed:** the viewer in `tools/beamng/check/` drew both sides of every surface, the game only draws the front. Holes and hollow parts looked solid. With back sides hidden it shows the black band across the boot exactly as in the game. The viewer now hides back sides too.

1. Boot: where the chrome line was there is an empty band. Cause: the sheet metal under the line was never there. **Sheet metal closed.**
2. Chrome line along the doors and wings: remove, and close the metal under it. **Gone, metal closed.**
3. Consumption gauge (l/100 km, under the revs; confirmed) does not work. Likely: its needle lies almost flush with the dial and sinks into it. **Needle stands clear of the dial.**
4. Radio and heater lettering clips. Likely: it stands too little proud of the panel. **Raised off the panel.**
5. Steering wheel floats: gap between its hub and the column. **Hub joins the column.**
6. Two keys: one turns beside the lock, one sits too deep in the barrel. Keep one good key, in line. **One key, in line with the barrel.**
7. Gear lever: knob, lever and gaiter out of line; the gaiter moves as a whole and uncovers the console. Its foot has to stay, only the top may move. **One axis; the gaiter's foot stays on the console.**
8. Windows move, but not seen from inside. Cause open. **The glass is drawn from inside too.**
9. Window switches: the front pair works the rear windows and the other way round. Cause: rows swapped. **Rows swapped back.**
10. Doors do not open from inside. Cause: the click point is about 60 cm behind the lever. **Click point on the lever.**
11. Belt buckle: click point higher. **Moved up.**
12. Bonnet breaks every time it is opened: it reaches the top, breaks, falls shut and never opens again. Likely: the actuators that lift it are all that holds it, and they let go at the end of the swing. **The actuators give a little on the way and grip again at the end, and a slow frame no longer makes them jump. In the simulator it opens and shuts without a bent beam, also at 30 frames a second.**
13. Torn doors stay connected at the middle. Likely: each hinge lets go on its own, so one can hold. **The two hinges let go together, and a door off its hinges lets go of its latch too.**
14. Gap between grille and bonnet; the bonnet's edge is jagged. **Edge redrawn, gap closed.**
15. Bonnet ornament: its square foot floats above the metal. **Foot sits on the metal.**
16. Front doors wobble while opening and closing. **Same change as the bonnet: softer actuators with friction while moving.**
17. No door sounds, the boot's works. Likely: the name of the door sound does not exist in the game. **Own sounds for opening and closing; the game has no fitting one.**
18. Rear and front bumper: random cuts at the sides. **Sides redrawn in one piece.**
19. New headlamps are mediocre, the grille too. Sketches first. **Sheet A is built: seven faces to choose from, A4 (Arrow) is the standard for now.**
20. No front number plate. It is in the mod and shows in the viewer; cause open. **Own part with its own slot.**
21. Seen in the same photos: shards in the front wheel arch, a burgundy piece behind the rear door handle, dark wedges on the windscreen pillar, a jagged piece beside the light switch. **All gone; the white sliver beside the pedals was the frame rail and is covered by the carpet.**

From the list of open ideas the owner picked: mud that splashes up on the rally car; ribs under the bonnet; S30B wheels; door sounds and a louder cabin with something open; the second engine sound; glowing brake discs and the newer bulbs; headlamp wipers as an option; more sketches of fronts, rears and dashboards. **All built:** the Rallye starts dusty and gathers mud on loose ground, water washes it off; a pressed frame around the bonnet's insulation; headlamp wipers on the 270B, running with the big wiper when the lamps are on; wind and engine louder with a window, door or the boot open; the second engine sound has less hiss; brake discs glow.

Tyres: the 200B's grip is good and stays. The others use its tyre with 2 to 9 per cent more grip, far too little; the owner fitted the game's sport and rally tyres to the S30B and the Rallye. **Six kinds of tyre are now a part of their own, front and rear.**

Wolfrath Sturm: the boost gauge is bad. **Three replacements: between the dials, on the windscreen pillar, or a panel with three gauges.**

## Added the same day

22. Lettering on the boot ("200B" and the others): new typeface. Sketches first. **Six typefaces built; "Slanted" and the others are parts.**
23. 200B Automatic: "Auto" beside the name on the boot; a better looking selector. **"Auto" on the boot; three selectors.**
24. S30B: the blue of the 200B Travel's cabin instead of black. **Travel's blue in the sport fabric.**
25. Modellpflege of 1986: differs too little, the owner only noticed the digital clock. New ideas needed; head and tail lamps wrap around the body. **Sheet B is built: B1 on the normal cars, B2 on the 273B Werk and the S30B, B3 as a part.**
26. Bright dots that float ahead of the headlamps. Cause: the patch moved the light sources ahead of the glass so that the lamp does not throw its own shadow; the game draws its glare there, in the air. **Light sources moved back, from 9 cm to 1.7 cm ahead of the lamp glass, and a smaller glare.**
27. Spoilers of the Sperber, Sturm and S30B: longer, over the wings too, not only on the lid. **All three run over the wings.**
28. Exhausts of the Rauhfeld and the like: new from scratch, they look blocky. With back sides hidden the Rauhfeld's tips also show gaps. **Five new tail pipes with rolled edges.**
29. New instrument clusters for the Ornias and for Test 2. **Digital cluster for the Ornias 200L, amber on black for the 200STX, cream dials in walnut for Test 2.**
30. Pedals, gear knobs and other small cabin parts differ from model to model. **Seven levers, three selectors, four sets of pedals, a steering wheel for each sister car.**
31. Rallye: shift light; cabin in the manner of a real competition car (the owner's example: Ibishu BX with cage, bare doors, switch panel, tall shifter). **Five-lamp shift light; co-driver's board with a running trip counter and stopwatch, switches, reading lamp, foot plate, bare pedals, tall lever.**
32. Menu picture: the car faces left, all others in the game face right. Background white instead of the game's dark grey. **Faces right, on dark grey.**
33. The Sturm's turbocharger fits every engine but builds no boost there. Cause, read from the engine's code: the wastegate follows the pressure column of each engine's table, and that is zero boost for all engines except the Sturm's; the same column also caps the torque. **The kit brings its own pressure.**
34. More ways of charging: several turbochargers and a Kompressor, for every engine. **Small, Wolfrath and big turbocharger, and a Kompressor, each with a boost slider.**
35. Rev limit as a slider on the tuning screen, with a sensible upper end for each engine. **Slider.**
36. Front camber as a slider. Cause: the Automation export has one only for the rear double wishbones; the front struts come without. Add it at the top of the strut, as with adjustable strut mounts. **Slider.**
37. Cassette: better music, three to four times louder. **Three new songs each for the Ungeist, the Ornias and Test 2, louder.**

Decided: the S30B keeps its sport fabric, in the Travel's blue.

**References from the owner (screenshots, BeamNG's own cars):** Ibishu BX competition cabin and BX touring car of 1993; Ibishu Covet MR Turbo Evo, a homologation special, and the Covet's red cabin; ETK I-Series with body kit and its plain cabin (ours is to be more luxurious); Civetta Bolide, a more refined sports car cabin; Bruckell LeGran Sport S V6 of 1984.

### Sketches for version 17, 2 January 2027

Eight sheets in `media/drafts/sketches-v17/`, drawn onto renders of version 16. The owner wanted all of them built and tries them in the game; what does not please goes again.

| Sheet | Contents |
|---|---|
| A | Seven new faces for the 1982 car |
| B | Three directions for the 1986 facelift, front and rear |
| C | Obyzouth Ornias: comfort version and sport version |
| D | Three directions for Test 2, front and rear |
| E | Clusters for the Ornias and Test 2, boost gauge for the Sturm |
| F | Six letterings for the boot badges, with "Auto" beside the name |
| G | Longer spoilers for the S30B, Sperber and Sturm, new exhausts |
| H | Gear levers, pedals and the rally shift light |

"200L" and "200STX" on sheet C are working names.

## Seen in the owner's photos of version 17 (2027-01-02)

- Rallye and Evo I: the bonnet louvres cover the first two letters of UNGEIST; the name needs to sit between them or in front of them.
- Rallye and Evo I: the N of UNGEIST on the rear doors is hard to make out from a distance.
