# Naming system

[Back to README](../README.md)

## Model codes

```
[S] [displacement] [facelift digit] [X] [body] [chassis]   + word badge
```

| Part | Values |
|---|---|
| **S** | The full in-house performance model |
| **Displacement** | Litres × 10, two digits (2.3 L → `23`) |
| **Update digit** | `0` = the first version of a code. `3` = the 1986 *Modellpflege* (light rework) version of a code that existed before it. `5` = the 1990 facelift version of a code that existed before the facelift. New codes always start at `0`. |
| **X** | All-wheel drive. Every other Scharf is rear-wheel drive. |
| **Body** | none = sedan · `C` coupé · `V` four-seat coupé (*Viersitzer*, K only) · `T` touring (a shooting brake on the K) · `R` open top (4-seat cabrio on the A, 2-seat roadster on the K) · `L` long wheelbase |
| **Chassis** | `A` compact executive · `B` executive · `F` flagship · `K` GT |

### Examples

| Code | Meaning |
|---|---|
| `200B` | 2.0 L executive sedan |
| `203B` | The 200B after the 1986 Modellpflege |
| `205B` | The same car after the 1990 facelift |
| `230XTB` | 2.3 L, all-wheel drive, executive touring |
| `S230A` | 2.3 L performance compact sedan |
| `310CA` | 3.1 L compact coupé, new after 1990, so it ends in 0 |
| `600LF` | 6.0 L long-wheelbase flagship |
| `S600F` | 6.0 L performance flagship |
| `560RK` | 5.6 L GT roadster |
| `S550CK` | 5.5 L performance GT coupé |

### Two-digit S models: Ungeist Rennsport

Alongside the line-built S models (S + three digits, such as `S350B`), **Ungeist Rennsport GmbH** builds its own cars by hand:

```
S [displacement, 2 digits] [body] [chassis]   e.g. S30B, S32CA, S60CK
```

| | Three-digit S (`S350B`) | Two-digit S (`S30B`) |
|---|---|---|
| Built by | The normal production line | Ungeist Rennsport, by hand |
| Engine | A strongly tuned regular engine (H, U, Y…) | Its own S engine (SH, SU, SY, SZ) |
| VIN | `WUG` | `WUR` |
| Updates | Update digit (0, 3, 5) | Word badges (Evo, II) |

### VIN prefixes

The 17-character VIN became standard in 1981, so the 1982 Scharf is the first Ungeist with a modern VIN.

| Maker | Prefix |
|---|---|
| Ungeist | `WUG` |
| Ungeist Rennsport (two-digit S models) | `WUR` |
| Sperber | `WSP` |

### Word badges

Written out on the car, never coded as letters:

- **Turbo**, **Kompressor**
- **24V**: the 1988–1990 303B and 303TB with the H 3.0 24-valve, set apart from the G 3.0 12-valve
- **Black Edition**: extra power from tuning around the engine (valve timing, intake, exhaust) and slightly higher revs
- **Werk**: the step between the normal car and the S model
- **Evo**, **Evo II**: homologation evolutions

### Performance ladder

Base → **Black Edition** → **Werk** → **S, three digits** (line-built) → **S, two digits** (Rennsport)

Black Edition is offered on almost every model from 1982. Werk sits on the largest six-cylinder A and B from 1986 and the largest V8 K from 1988. Details and the full list are in [Every model](models.md#werk-and-black-edition).

### Trim identity

| Trim | Look |
|---|---|
| F, LF, Sperber | Chrome |
| Black Edition | Its own Black Edition badge, black trim and grille, black wheels with a polished lip (shared across the range), smoked tail lights, a visibly larger exhaust, glossy Nachtschwarz paint, optional patterned sport fabric |
| Werk | Black trim, sharper front end, better exhaust, lowered, sport seats, optional patterned sport fabric |
| S | Black trim, the most aggressive front end, rear diffuser, side intakes, the best exhaust |

## Engine codes

```
[family][displacement][layout][cylinders]-[hp ÷ 10][aspiration][redline ÷ 100]-[revision]
```

| Part | Values |
|---|---|
| **Family** | One letter per engine family. Four-, five- and six-cylinder versions of one design share it. |
| **Displacement** | Litres × 10 |
| **Layout** | `R` inline (*Reihe*), `V` V engine |
| **Cylinders** | 4, 5, 6, 8, 10, 12 |
| **Power** | Horsepower ÷ 10, rounded. Three digits when needed. |
| **Aspiration** | `N` naturally aspirated · `T` turbo · `K` Kompressor (supercharged) |
| **Redline** | Redline rpm ÷ 100. Three digits above 10,000 rpm. |
| **Revision** | `A`, `B`, `C`: Ungeist updates · `S1`, `S2`: Sperber · `W1`, `W2`: Wolfrath · `HB`: hand-built by Haller and Brandt (Typ 1 only) |

### Examples

| Code | Meaning |
|---|---|
| `G20R6-12N67-A` | G family, 2.0 L inline-6, ~120 hp, naturally aspirated, 6,700 rpm, first revision |
| `H25R4-24N80-B` | H family, 2.5 L inline-4, ~240 hp, 8,000 rpm, second revision |
| `Y35V12-70N140-A` | The F1 V12: 3.5 L, ~700 hp, 14,000 rpm |
| `Y60V12-48N65-S1` | A Y-family 6.0 L V12 reworked by Sperber |

**S engines** (Rennsport only) are named `S` + the family they came from: `SH35R6` is the S engine developed from the H six, like BMW's S14 from the M10.

Family letters skip every letter that already means something elsewhere in the codes (R, V, N, T, K, A, B, F, C, L, S, X, W), plus I and O (they look like 1 and 0) and M. D and E are reserved for diesels, and Q is the only letter still free.

The lettered families start with the Scharf in 1982, which is why the first one is G. Older engines are called *Typ* plus displacement (see [Heritage cars](heritage-cars.md)).

## Outside codes

| Maker | Cars | Engines |
|---|---|---|
| **Sperber** | `B` (petrol) or `D` (diesel) + number in Sperber's own project order + displacement: *Sperber B3 3.5* | Ungeist code with `S1`, `S2`… as the revision |
| **Rauhfeld** | Displacement, later horsepower: *Rauhfeld 6.5* | Its own: `RF65-520` = 6.5 L, 520 hp |
| **Wolfrath** | A word name per car: *Wolfrath Nachtwolf* | Ungeist code with `W1`, `W2`… as the revision |
| **Ferrandi** | — | *Tipo* + displacement + cylinders: `Tipo 358`, `Tipo 6212` |
