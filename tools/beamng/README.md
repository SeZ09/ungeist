# From the Automation export to the BeamNG car

![200B](menu_base.png) ![Ornias](menu_ornias.png)

`patch_200b.py` takes the 200B as Automation exports it, unpacked, and writes a finished BeamNG mod with its own name (`ungeist_200b`), 17 cars and their parts. Fourteen more are shelved (`SHELVED`): they and the parts only they use stay in this project and out of the mod (`shelf.py`); take a car off the list and its parts out of `shelf.PARTS` to bring it back.

```bash
python3 patch_200b.py path/to/unpacked/export ungeist_scharf_200b_beamng.zip
```

Python 3 with numpy, scipy, Pillow and meshoptimizer. Two variables help while trying things: `TEXTURES=folder` keeps the drawn textures and the sounds between runs, `SQUEEZE=1` packs faster and larger.

## Where to change what

| Subject | Files |
|---|---|
| The list of cars, their parts, colours, prices and years | `patch_200b.py` |
| Engines, badges, wheels, body kits of the other cars | `editions.py`, `black.py` |
| The Modellpflege of 1986, the Werk car, the on-board computer | `facelift.py`, `scharfCabin.lua` |
| S30B | `rennsport.py` |
| Sheet metal: panels that open, folding, breaking off | `panels.py`, `hinges.py`, `skins.py`, `crumple.py`, `scharfPanels.lua` |
| Touring body | `touring.py` |
| Front end, mirrors, handles, strips, screens | `front.py`, `mirrors.py`, `exterior.py`, `strips.py`, `finish.py` |
| Fronts and tail lamps to choose from, headlamp wipers | `faces.py`, `cutouts.py` |
| Ornias and Test 2: bumpers, badges, wheels; dashboards | `brands.py`, `dashes.py` |
| Spoilers and tail pipes | `tail.py` |
| Boot lettering | `letters.py`, `letterforms.json` |
| Other instruments, boost gauges | `clusters.py` |
| Gear levers, selectors, pedals | `levers.py` |
| Cockpit | `dash.py`, `cluster.py`, `wheel.py`, `controls.py`, `selector.py`, `scharfCabin.lua` |
| Seats, doors, headliner, boot | `seats.py`, `trim.py`, `doors.py`, `trunk.py`, `cabin.py` |
| Suspension as solid parts | `suspension.py` |
| Size of the textures, strength of the grain | `slim.py` |
| Triangles: what is thinned, and by how much | `lean.py` |
| Parts that stay out of the mod | `shelf.py` |
| Beams: how many links the panels keep | `sparse.py` |
| Lamps and lighting | `lighting.py`, `lamps.py` |
| Belts, tapes | `safety.py`, `music.py`, `scharfSafety.lua` |
| Charging kits, tyres, sliders | `editions.py`, `extras.py` |
| Taxi, police, driving school, rally | `duty.py`, `rally.py`, `livery.py`, `scharfDuty.lua` |
| Accessories, sunroof, dirt | `accessories.py`, `sunroof.py`, `dirt.py` |
| Engine bay, frame under the bonnet, underside | `bay.py`, `ribs.py`, `underside.py` |
| Textures and surfaces, number plates | `textures.py`, `surfaces.py`, `plate.py` |
| Second exhaust sound, the S30B's sound | `sound.py` |

## Checking without the game

`check/` needs numpy, scipy, Pillow, moderngl and lupa.

```bash
python3 check/verify.py mod.zip
```

looks for missing parts, meshes, materials and textures, and for beams too stiff to be stable.

```bash
python3 check/computer.py mod.zip
```

runs the cabin's code and reads the on-board computer, gauges, shift light, wipers and mud.

```bash
python3 check/crash.py mod.zip result.pickle "|front|30" "|doors" "s30b|shake|50"
```

drives a car into a wall, a corner, a post, or opens and tears off its doors: configuration, test, km/h. `check/view.py` draws the result with `bent=result.pickle,0`.

```bash
python3 check/view.py mod.zip picture.png "s30b|4.3,-6.2,1.05|0,-0.15,0.92|27|studio=dark"
```

draws a car: configuration, camera, target, angle, options. With `--menu` and a folder instead of the picture it draws `menu_*.png`, the pictures in the car selector.

The outlines in `letterforms.json` come from Barlow Semi Condensed, Saira Semi Condensed, Archivo, Michroma, Libre Bodoni and Kanit, all under the SIL Open Font License 1.1; printed text uses Inter under the same licence.

The meshes contain work derived from the Camshaft Software export; the mod carries the licence CC BY-NC-SA 4.0.
