# Quiz School: five floors on the shared World engine

An extension of the existing `world/1` map, not a new engine. A floor may carry a **tile grid**
and **props**; the world may offer **avatars**. The engine stays in `scripts/world.py` on PySaiyanWeBoo's web UI (no server or new runtime dependency).
Quiz School's data lives once in its Markdown＋TOON manuscript `docs/world-school.md` (one `##` and one `floor:` block per room);
the opt-in learning behavior lives in `scripts/world_education.py`.
The display name is **🏫 Quiz School** in every interface language; room names retain their translations.
The `school` route, map ID and stored progress IDs stay unchanged.
Only the browser's existing World cache stores learning progress. Maps without an education profile do not load its behavior.

```python
import world                                       # scripts/world.py
spec = world.example_data("school")        # classroom, schoolyard, laboratory, library and computer lab
open("school.html", "w").write(world.world_document(spec))
```

## Data (all optional, additive)

| Field | Where | Meaning |
| --- | --- | --- |
| `tile` | floor | Tile size in map units: 16..128, a multiple of 8, dividing `width` and `height` |
| `props` | floor | Up to 512 `{kind, x, y, w, h}` rectangles, all on tiles and inside the floor |
| `kind` | prop | The prop catalogue in Lands below specifies whether a kind is **solid**, opens tiles or may be walked over |
| `avatars` | world | Up to 24 different labels offered first (emoji, short text such as `先生` or `A`, or both; 1..16 characters); the choice replaces every floor's player label |
| `classroom` | floor | `{rows, groups, per_group, tile}` (all optional) in place of `width`/`height`/`tile`/`props`: the floor is `classroom_floor(...)`. `id`, `label` and `spots`/`actors`/`player` may sit beside it and replace the generated ones |

A floor's `player` must start on a free tile. `classroom_floor(rows, groups, per_group=2, tile=32)` writes a whole classroom
floor (rows of desks, one chair under each, aisles, blackboard, teacher's desk, back shelves with a door gap) with every size a
multiple of the tile. A floor without `tile` keeps the old free walking.

## The manuscripts (`docs/world-<id>.md`)

Under the `#` title one `world:` block, then one block per `##`: `floor:` for a floor, `rpg:` / `rescue:` / `detective:` / `education:` for a part of a game.
`world_manuscript` turns them into the same `world/1` spec, and lets a table stay short:

| In a manuscript | Is read as |
| --- | --- |
| an empty cell `""` | the field left out (a group such as `item{emoji,label}` with only empty cells: the whole group) |
| `links[2]{from,to}:` and `line[3]{lat,lon}:` | their pairs |
| `points:` with one table per category, `nodes:` with one per kind | one list, the table's name as each row's `category` / `kind`; columns only where that group needs them |
| `quizzes: <topic>` | the lessons of that topic in `docs/world-lessons.md` |

Two things a spec leaves out itself: an `item` with no `label` is its spot's label (and body), and an NPC's `help` takes `title`, `fame` and `cost` from the `deeds` row its `deed_id` names.

## Educational profile and shared behavior

The school uses the same camera, grid paths, floor selector, hash routes, player and bag as the other worlds.
`education: {"floors": ["classroom", "yard", "lab", "library", "computer-lab"]}` enables learning on those floors only.
Another world supplies its own floor IDs and content. Optional `title` changes the study-log heading; `ranks` contains six
labels for zero XP, some XP, and 25%, 50%, 75%, 100% of the profile's available item and quiz XP. There is no world-ID branch
in the dialogue, gate or rank rules.

| Field | Owner | Contract |
| --- | --- | --- |
| `talk` | Spot or actor | `lines` (1–8), optional `speaker`; `if_item` and `has_lines` together select an inventory-aware reply; `after_quiz` requires a quiz on that spot; `contact: false` disables automatic dialogue. |
| `quiz` | Spot | `question`, `choices` (2–4), zero-based `answer`, `explain`; optional `hint` and `xp` (default 25). PySaiyanWeBoo's study parts provide input, hints, grading, retry and no-JS reading. |
| `item.kind` | Existing spot item | `take`, `drop`, or `chest`. A nearby drop enters the same bag; a chest waits for its conditions. |
| `item.need` | Existing spot item | The ID of another spot with an item, including one on another floor. The item must currently be in the bag. |
| `item.xp` | Existing spot item | Experience for its first acquisition. Removing and taking it again does not grant more XP. |
| `link` | Spot | `{label, href}` checked by the existing World URL validator; related tools use their current `/tools/#…` views. |

Both the ordinary bag button and contact pickup go through the same key/quiz gate. PSWB emits the bubbling `ui-study-graded` event upon an explicit **採点** click; the result describes only that attempt (`correct`, `wrong`, `unanswered`, indexed `answers`). World recognizes first correct grades, persists `education.done`, credits quiz XP once and opens a quiz chest
when the required key is present. If the answer is known before finding the key, the chest stays locked until the key is acquired.
Talk is a nonmodal region: Space/Enter advances, Escape closes, and walking away or changing floors dismisses it.
Moving actors use the same actor positions and floor coordinates as the map. Without JavaScript, ordinary details expose the
speaker, conversation, question, native radio choices, answer and explanation; they do not claim to record completion. Even mastered quizzes remain answerable for review without extra rewards.

The 🏆 study log keeps a cross-floor checklist and arrows, rank, XP, drops, chests and quizzes. It disappears outside the
profile's floors. In the unified screen, education binds to `shell.player` and contributes experience to that same protagonist.
The blackboard bank (`docs/world-lessons.md`, read as `SCHOOL_LESSONS`) still uses `schoolSolved` and the existing lesson IDs. Its 29 displayed rows
contain 27 distinct prompts: a repeated question under another topic earns experience once, and progress can reach 27/27.
Education owns the progress display and first-answer credit; the shell shares the player and lesson IDs with saved games.
The additional chest quizzes have their own completion IDs, so they do not change the RPG
revival-spell catalogue.

`ui-world:<map-id>` continues to own the bag and preferences. Its `education` value is `{version: 1, claimed: [], done: [],
lessons: []}`: first-acquired spot fragments, solved quiz fragments and solved blackboard prompts. Only current catalogue IDs
are restored. Blackboard answers restored by an existing RPG save are copied into the local lesson ledger as already
rewarded, so answering them again or reloading cannot grant that experience twice. Old education caches with `bag`/`done`
are read too. Completion and earned XP remain after removing an item;
item-dependent dialogue and locks use the bag's current contents. The cache is local to this browser and is not a server record.

The map's small `el.world` controller owns `floor()`, `where()`, `open(fragment)`, `close()`, `bag.has(id)`, `bag.take(id, on)`,
`load()` and `save(patch)`. A cancellable `world-before-take` gates additions, `world-bag-change` reports mutations, and
`world-move` supplies positions to the opt-in behavior. Education has no second movement timer or inventory. The current
RPG, rescue and detective modules keep their own rules and active floors.

Validation covers bounded/distinct choices (PSWB `study_validate`), references, opt-in floors, content escaping and reachability of every school item.
The required Chromium suite covers contact movement, conditional replies, both chest gates, graded retries, no repeat XP, reload,
moving actors, no-JS reading and experience shared with the existing RPG protagonist.

## From another repository (one line)

A consuming repository keeps only JSON or 📜 TOON (the same spec: `page` reads either through Ironmate's `parse_json_or_toon`); Python makes the page (a Node script can run the same command).
`page -` reads the spec from stdin (at most 2 MB), so no temporary file is needed:

```
echo '{"schema":"world/1","avatars":["🙂","🐱","🦊"],"floors":[{"id":"room","label":"教室","classroom":{"rows":5,"groups":3}}]}' \
  | python scripts/world.py page - > school.html
python scripts/world.py example school | python scripts/world.py page - > school.html          # the bundled example, as is
python -c "import sys;sys.path.insert(0,'scripts');import world as u;sys.stdout.write(u.world_document({'schema':u.WORLD_SCHEMA,'avatars':['🙂'],'floors':[{'classroom':{}}]}))"   # in-process
```

A bad spec exits with status 2 and an `error:` line on stderr (no traceback, nothing on stdout). Add `--theme NAME` for another theme.
Python and the CLI return identical bytes; `tests/test_world.py` checks that.

## Who does what

* **Python** (`world_blocked`, `world_path`, `world_route_points`, `world_route`, `world_route_sample`) is the oracle: the
  walking grid, the shortest 4-neighbour path (breadth first, fixed neighbour order), and the chain of constant-speed segments.
* **The page** receives the grid as `data-blocked` (rows of `0`/`1`) and plays the same plan: `gridPath`, `gridRoute`,
  `motionRoute`, `routeSample`. Node tests compare them with Python on random cases.
* A goal that is solid, outside or cut off ends at the nearest reachable tile, so tapping a desk walks beside it.
  A tap on a reachable tile ends exactly where you tapped; keys move tile centre to tile centre.
* A route never leaves free tiles: between tile centres it stays inside two touching free tiles.

## Where things go (header, side, footer)

Every world's map keeps the page short: nothing is stacked under the map, so a phone and a PC need no
vertical scrolling and nothing changes page. The screen is icons; the words are each button's `aria-label` and tooltip, in 11 languages (below).

* **Header** (the whole world), in this order: 🛖, the emoji tools you add, ⭐, 🎒, 🏆, 🕹️. The info board stands before them; on the 🧰 page it scrolls in the site's header.
  * **🛖** home: asks first, then the first floor, everything in view, sheet and menus closed.
  * **⭐** favourites: a ☆ in the 📍 list stars a place; the ⭐ panel lists them (on any floor) and takes you there. They are a light cache: kept in this browser
    (`localStorage` key `ui-world:<id>`, with preferences, the bag and opt-in learning progress) and restored on the next visit. No per-floor favourites, no export.
  * **🎒** bag (shown when any spot defines `item: {emoji, label?, body?}`, or a floor has a rescue or detective game): the spot's sheet offers a button to add/remove the item, and the 🎒 panel lists collected items (kept in `localStorage` beside `fav`) with arrows back to each spot.
  * **🏆** study log, on the floors of the world's `education`.
  * **🕹️** settings: ⏸️ pause the motion, 🙂✏️ change the emoji, 🌐 pick the language (a `<select>` of native names), 🔍 a dial for the zoom (turn it, or the wheel on the map turns it), 🫥 how see-through the controls over the map are (`data-overlay`; `--ui-overlay-alpha` .2–1, kept with the language), 🏷️ the name layer (names / dots / off).
* **Side** (this screen): 48px buttons that open a panel over the map (one menu open at a time; Escape, a tap on the map or choosing an item closes it).
  * **📍** (🗒️ in a page of its own): the places of this floor (and the category chips, if any). Each row has an arrow from you to the place (⬆️ ↗️ ➡️ ↘️ ⬇️ ↙️ ⬅️ ↖️, 📍 within one tile,
    🛗 when it is on another floor) that follows you as you walk; tap a row to go there and read its sheet. Works without JavaScript too (the rows are links).
  * **⁝**: 🚶 walk to X / Y, 🎯 find myself, 🖼️📷 on a real floor. Shown by the script.
* **Footer**: 🛗 the pulldown that moves between floors, each as it is, no door-to-door wiring needed (on the 🧰 page: between all the areas). Without JavaScript the plain floor labels stand in for it.

Inside the site's own screen (`embedded`) the site's header has 🏠 ⭐ ⚙️ 🌐, so the world's ⭐ and 🌐 are hidden. `docs/icons.md` lists every icon and what it means.

### Your own icons: `tools` (an emoji is the key, the feature is the value)

````toon
tools:
  🗺️:
    label: 見どころ
    label_en: Highlights
    spots[2]: classroom-board,flowers
  🏫:
    label: Quiz School
    body: 教室と校庭があります。
  🛝:
    label: 校庭
    floor: yard
    slot: side
````

Each entry adds one icon with exactly one feature: `spots` (a panel listing those places, with arrows), `body` (a panel with a note), `floor` (a shortcut
to that floor), `href` (the icon is a link: a `./` `../` `/` path, a `#` fragment or an `https://` address) or `links` (a panel of up to 16 `{"label", "href"}` rows).
The chrome of a tool page (PySaiyanWeBoo's `chrome_html`, the same icons without a world: no floors) takes `href`, `links` and `body`. `slot` is `head` (default) or `side`; `label` (ja) / `label_en` (en) / `labels` (`{"fr": "Carte", "de": "Karte"}`, any of the other nine codes) are the tooltip words. Up to 8; the page's own icons (all of `docs/icons.md`) are taken.
Adding an icon is adding a key: nothing else in the page changes, and the key is the emoji itself.

### Layers (🏷️)

A map is drawn in layers, back to front, like the z-order of a slide: the ground (props, `--ui-layer-ground`), the names (spot pills, `--ui-layer-name`),
the marks (dots and signs, `--ui-layer-mark`), the player and actors (`--ui-layer-player`), the sheet (`--ui-layer-sheet`). The world's `names` picks where
plain spots sit, and 🏷️ in 🕹️ switches it without a reload (kept with the language):

| `names` | plain spots |
|---|---|
| `names` (default) | every spot shows its name pill; crowded places overlap until you zoom |
| `dots` (every area but the school) | a dot in the mark layer; the spot the player stands by, the one under the pointer and the focused one show their names |
| `off` | dots only (the pointer and the focus still show a name) |

A spot's `mark` (one emoji) is drawn instead of the dot and leads the name when the name shows; `place_floor(marks={category: emoji})` (or `"marks"` in a
`place`) gives every point of a category its mark, and the world's `mark_scale: [x, y]` (0.5–4, default `[1, 1]`) sets the width and height factor of every mark,
dots included. The cities use 🎫 exits (ticket gates; 🛗 is the footer's), 🚉 stations and 🚆 termini at `[1.5, 1.5]`.
A spot with `always_named` stays in the name layer in every mode: its name shows faint behind the marks, the way a village's name lies on a land, and
🏷️ never turns it into a dot. `true` centres the name on the spot; `"left"` / `"right"` hang it on that side with the mark on the spot.
`place_floor(always_named=[category, ...])` (or `"always_named"` in a `place`) does it for every point of a category and hangs each name away from the
middle of the group, so the two sides of a station do not cover each other: Tokyo Station's six exits are always named (丸の内 to the left, 八重洲 to the right).
Signs (`sign`) always sit in the mark layer and keep their own dot → text → face cycle. While a sheet is open, the camera aims a little below the player or the spot,
so the thing you walked to stays in the view above the sheet.

### Dial (🔍)

`dial_html(name, minimum=, maximum=, step=, value=, label=, attrs=)` is a rotary dial over an ordinary `<input type="range">`: `DIAL_CSS` draws the knob and its
pointer (`--ui-dial-angle`, −135° to 135°), `bindDial(root)` from `dial.js` turns it by a drag around its centre or the wheel, and the input keeps the value, the keys,
the form and the aria-label, so a listener on `input`/`change` sees a dial and a slider the same way. The map's 🔍 is its first use; `dialAngle` and `dialValue` are the
pure maps between a value and an angle (PySaiyanWeBoo's `tests/test_pages.py` checks them in Node).

### Languages (🌐)

The chrome speaks 11 languages: ja, en, fr, es, pt, ar, zh, ru, id, de, sw (PySaiyanWeBoo's `CHROME_LANGS`). The words a
tool page's chrome shares (🏠 ⭐ ⚙️ 🌐, 🫧 🚪 📦, "in N min") are PySaiyanWeBoo's catalogue; `docs/world-text.md` holds only the world's own (`WORLD_TEXT`), one TOON row per word in
that order, and the script is PySaiyanWeBoo's `shell_js(WORLD_TEXT)` (a test checks every word in every language, and that none is written twice). Markup carries Japanese plus `data-t="<word>"`; 🌐 swaps `aria-label` and `title`, sets `lang`
on the world and remembers the choice. A name on the map that is written exactly as a word's Japanese (a land, 散歩猫) turns with it. A tool of your own names itself with `label`, `label_en` and `labels`; a missing language falls back to English, then Japanese.
The content (spot labels, bodies, the board) is yours and is not translated. Arabic changes the words only: the map is not mirrored.

## Lands: other spaces from the same grid

A land is a floor made of terrain instead of furniture, so a world can be a Dragon Quest-style map of several lands (`docs/world-overworld.md`,
six lands, a few lines of TOON each) and the footer's 🛗 pulldown moves between them. Nothing links one land to another.

````toon
schema: world/1
id: trip
floors[2]:
  - id: north
    label: 北
    land:
      theme: castle
  - id: sea
    land:
      theme: coast
      cols: 24
      rows: 16
      seed: 5
      tile: 32
````

* `theme`: `meadow 🌱`, `forest 🌲`, `mountain ⛰️`, `desert 🏜️`, `coast 🌊`, `castle 🏰` (`LAND_THEMES`: each swaps the ground, the edge, the scattered
  object, the pond, how many houses). The same arguments always give the same land; `seed` makes another. `cols` 12..48, `rows` 12..32, `tile` a multiple of 8.
* Each land has a road from the player's start to a village crossroads, and two spots (the town; a landmark on the nearest bank of the water, else the
  farthest tile) on tiles that can be walked to. `spots`, `actors` and `player` beside `land` replace the generated ones, like `classroom`.
* From Python: `world.land_floor(theme, cols, rows, seed=, tile=, id=, label=)`; from another repository: `... | python scripts/world.py page - > lands.html`.

The representation changes by swapping objects, not code: the prop kinds of any floor can be mixed.

The one catalogue below is the authored definition of `WORLD_PROPS` (blocks walking), `WORLD_GROUND` (opens tiles under the prop)
and `WORLD_LOOK` (colour, glyph, once). The classroom's theme-coloured shapes have no extra look (`once` is empty);
a true `once` draws the glyph across the whole prop rather than one per tile. Python reads the table with the existing TOON reader,
and writes CSS only for the kinds a world uses. Add a kind by writing one row here.

```toon
props[23]{kind,blocks,opens,colour,glyph,once}:
  desk,true,false,"","",""
  board,true,false,"","",""
  wall,true,false,"","",""
  shelf,true,false,"","",""
  chair,false,false,"","",""
  rug,false,false,"","",""
  fire,false,false,"",🔥,false
  shadow,false,false,"",👤,false
  grass,false,true,"#8fd694","",false
  sand,false,true,"#efd9a0","",false
  road,false,true,"#d2b48c","",false
  bridge,false,true,"#a9784a","",false
  water,true,false,"#5aaae0",🌊,false
  tree,true,false,"",🌲,false
  cactus,true,false,"",🌵,false
  mountain,true,false,"#b8a58f",⛰️,false
  house,true,false,"",🏠,false
  castle,true,false,"",🏰,true
  plant,true,false,"",🪴,false
  lab,true,false,"#bdd9df",🧪,false
  book,true,false,"#dac8a2",📚,false
  pc,true,false,"#c8d7eb",💻,false
  mat,false,false,"#aec2dc","",false
```

## Places: real space in miniature

A `place` floor lays **real positions** (latitude and longitude) on the same grid, so a world can go on from a village to a real city in its other
form (`docs/world-cities.md`): **Parallel Tokyo**, Tokyo Station with its six exits and the stations around it; **Seyakate Osaka**, the termini, the stations between them and the Yodo River, with a 👤 in each block; **Reverse London**, the main termini and the
stations beside them, the Thames and a wooden `nogard` sign (dragon, backwards) that turns into 🐉 when pressed; **Fake Paris**, the main stations,
the metro beside them and the Seine, with a 🔥 in each block. The cities are their transport only (no sights, no institutions), so every name fits on the map. Nothing is drawn to look like the place: ground, roads, water and bridges are the same kinds as a land.

````toon
schema: world/1
id: trip
floors[1]:
  - id: tokyo
    label: TOKYO
    place:
      meters: 32
      points[2]:
        - id: marunouchi-c
          label: 丸の内中央口
          lat: 35.68134
          lon: 139.7665
          category: exit
          body: …
        - id: yurakucho
          label: 有楽町
          maps: "https://www.google.com/maps/@35.6751,139.763,17z"
          category: station
      links[1]:
        - [2]: marunouchi-c,yurakucho
````

* `points`: 1..64, each with `id`, `label`, `category` and `body` (as a spot has) and **either** `lat` and `lon` **or** `maps`, a Google or Apple Maps URL read
  by the page's own coordinate tool (`try_parse_maps_url`). `flip` (a short text or emoji) is a second face: pressing the pill swaps it with the label, and again
  swaps back (a spot of any floor can have one; without script it stays a plain label).
* `sign`: `"led"` (amber on black, monospace: an electronic board) or `"wood"` (a wooden board). It is **a bold dot (●) until it is touched**, then the board shows its
  text; touched again it shows its `flip` face if it has one (nogard → 🐉), and then the dot again. On a spot of any floor it is only
  the look; on a place point it also puts the spot on the **nearest tile corner** (the four corners of a square are points of the grid too), so a sign takes no
  tile, sits between the stations, two signs never share a corner, and it must touch a tile that can be walked on (the player walks to the tile beside it).
  Signs make small notices: a direction board between the exits, a wooden sign with a `flip` (nogard ⇄ 🐉). A place needs at least one point that is not a sign
  (the player starts on it). A point is a spot on the tile its position falls on; `meters` (8..2000 m, default 64 m) is the ground
  one tile covers, and the north is up. The player starts at `start` (a point id, default the first point).
* The map is the points' box plus two tiles all round, or `area: {"center": [lat, lon], "radius": metres}`: the box `tolerance_area` gives (a point outside it
  is an error). The scale and the radius are the ones of the coordinates tool (`EARTH_RADIUS_M`, `parse_coordinate`); the projection is flat, good for a few kilometres.
* `links`: pairs of point ids joined by an L-shaped road. `rivers`: `{"line": [[lat, lon], ...], "width": tiles}` bands of water; **a road that crosses one is a
  bridge**, and a point that water cuts off from the start is an error naming it (add a link), so every spot can be walked to.
* `scatter`: `{"kind": "fire", "every": 8, "seed": 5}` cuts the map into blocks of `every` tiles and puts one `fire` (a decoration you walk over: `WORLD_PROPS`
  false, `WORLD_LOOK` 🔥) on a free tile of each, never on a road, the river or a spot; the same arguments give the same fires.
* Two points on one tile: the earlier keeps it and the other goes to the nearest free tile (never into water). Roads and water are merged into rectangles, so a
  place stays far below the 512-prop limit.
* The coordinates in `docs/world-cities.md` are approximate (about 100 m, read off public maps): a miniature shows where things stand relative to each other, not exact positions.
  There are no facility names in TOKYO, only stations and exits, and no religious buildings in any of the cities (`tests/test_world.py` keeps it so).
* Evidence: `tests/world_browser.py` (`AreaTests`) opens each city from its #route on the staged 🧰 page and checks that it draws (name, floor, player, HUD,
  no overflow, no error). The reviewed screenshots of the earlier per-spot sweep are kept in PySaiyanWeBoo's [`docs/evidence/`](https://github.com/myon-bioinformatics/PySaiyanWeBoo/tree/3af5ef36a9b44de1481b520e15c2b063c7848c47/docs/evidence).
* From Python: `world.place_floor(points, meters=, tile=, links=, rivers=, area=, start=, id=, label=)`; from another repository: `page -` with `place` as above.
  The cities open in the **dots** name layer (below), so the crowded centre is dots, not a pile of names; `"names": "names"` on the world shows every name.

### Parallel Tokyo's educational cases

The Tokyo points, their talk, items and quizzes, the actors and the `education` profile are written
once in the Markdown＋TOON manuscript `docs/world-cities.md` (the `## 🗼 Parallel Tokyo` and
`## 🚨 治安レポート` sections); the projection stays in `world.py`. It uses the school's shared
`education` contract (`world_education.py`) with `floors: ["tokyo"]`, the heading
`治安レポート` and six rank labels. London, Paris and Osaka keep their own games (`rpg:`, `rescue:`, `detective:`) in the same manuscript.
A new educational city can supply another profile and content without copying the map,
conversation controller, quiz handler or storage code.

The Tokyo data preserves 21 points, three moving actors (patrol car, dog and train),
eight automatic drops, one manually collected notebook, and five keyed quiz chests.
Both the key and a correct answer are required to open a chest. The four-choice Kanda
question and the other three-choice questions share the same validator; incorrect
answers retain the hint, and a correct answer retains its explanation. Item and quiz
IDs remain stable so stored progress can be restored. The 730 available experience
points are awarded on first completion; removing and collecting an item again adds no
experience. The progress list links back to the actual map spots. A standalone page
links to the public Chat and GIF Studio tools; the site generator resolves those links to
its own `#chat` and `#motion` routes when embedding the world, including local previews.

`tests/test_world_tokyo.py` covers the geography, all five key chains, content inventory,
progress IDs and route contracts. In Chromium, `tests/world_browser.py` only checks that
Tokyo opens and draws.

The fictional cases use public educational descriptions checked on 2026-11-29:

| Case | Primary reference and wording to preserve |
| --- | --- |
| Kanda: lending rates | [Financial Services Agency lending FAQ](https://www.fsa.go.jp/policy/kashikin/qa.html) distinguishes the civil 15–20% limits from the 20% criminal threshold for lending as a business. [FSA factoring guidance](https://www.fsa.go.jp/user/factoring.html) explains when the entire lending contract is void above 109.5%. |
| Otemachi: cartel reporting | [Japan Fair Trade Commission leniency program](https://www.jftc.go.jp/dk/seido/genmen/index.html): the first application before the investigation starts can receive surcharge immunity when the requirements are met. |
| Nijubashimae: political funds | [Political Funds Control Act](https://laws.e-gov.go.jp/law/323AC1000000194), Articles 2 and 25: public reporting and the current term `拘禁刑`; do not restore the obsolete `禁錮` wording. |
| Ginza: criminal recruitment | [National Police Agency guidance](https://www.npa.go.jp/bureau/safetylife/yamibaito/hanzaishaboshu.html): a role described as an easy part-time job can involve criminal liability; the explanation does not promise one sentence for every case. |
| Nihombashi: money laundering | [JAFIC reporting guidance](https://www.npa.go.jp/sosikihanzai/jafic/todoke/todotop.htm): transaction verification and suspicious transaction reporting. |

Opening Nihombashi's chest completes that case. Its reward and the captain's dialogue
point to the progress report for the other cases; they do not claim that all five are
complete just because the final chest was collected.

## Real × virtual (🖼️📷)

`"real": true` on a floor (also beside a `land` or `classroom`) lets the visitor put **a photo they choose or their camera** behind that floor's props, spots and
player. It is shown in the page and nothing else: a photo is an object URL on an `<img>`, the camera a stream on a `<video>`; neither is drawn, read back,
recorded, stored (not even in the ⭐/🌐 cache) or sent, and the guard test in `tests/test_world.py` pins that. The camera is released by 🧹, by
leaving the floor, or by closing the page; a refused or missing camera says ⚠️ and the floor stays plain.

* On a real floor the ⁝ menu has one button, 🖼️📷. It opens the shared dialog (below) with 📷 camera, 🖼️ photo, 🧹 clear (only once something is shown) and ✖️.
* Props are drawn over the picture, so a props-free floor (`EXAMPLES["overworld"]` ends with one) shows the picture whole, and a floor with a few solid props
  (a house, a tree) puts them on top of the room. The walk grid is the same grid either way.
* Words: `backdrop`, `camera`, `photo`, `clear`, `unavailable` in the same 11 languages as the rest of the chrome.

### `ask()`: the one dialog for choosing or confirming

`el.ask(glyph, choices, t?)` (`el` is the world element `bindWorlds()` returns) shows icons and resolves with the chosen value, or `null` for ✖️, Esc or a tap outside:

```js
const answer = await world.ask('🖼️📷', [{glyph: '📷', t: 'camera', value: 'camera'}, {glyph: '🖼️', t: 'photo', value: 'photo'}], 'backdrop');
```

A choice is `{glyph, t, value}`; `t` names a catalogue word (so the label is the aria-label and tooltip in the visitor's language) and the optional third
argument labels the dialog. The look is the emoji picker's (one CSS rule set), keys do not walk the player while it is open, and opening another replaces it. 🛖 uses it too: it asks
first (🛖 goes, ✖️ stays), because home resets the floor, the filter and the sheet: `ask('🛖❓', [{glyph: '🛖', t: 'home', value: true}], 'home')`.

A second direction is not built: depth instead of one flat plane, layers at different depths (parallax) so the space reads as more than two axes. It would be additive on the same props and spots.

## Direction arrows (two positions, one arrow)

`world_point(rect, at)` takes the centre (`center`), the middle of an edge (`left` `right` `top` `bottom`) or a corner (`top-left` ...) of an object;
a spot or a person is a rect with no size. `world_direction(a, b, eps=8)` returns the arrow from `a` towards `b` (screen y grows downward, so a target above and to
the right is ↗️), or 📍 when both axes are within `eps` map units. It uses an integer slope (5/12, about 22.6°) instead of trigonometry, so Python and the page's `direction`
agree on every input (a Node test compares them on random points). The recorder's
`cam.zoom("↘️")` uses PySaiyanWeBoo's zoom anchors.

## Moving (phone and PC)

* **Tap / click** a blank place or a spot: walk there around the furniture. In a world with `move: confirm` (the village) a spot's sheet opens first and its button walks.
* **Arrow keys or WASD**: one tile at a time; hold to keep walking (the map must have focus; typing in a field never moves you).
  On a floor without a grid the keys are left to the page.
* **🎯 自分の場所** (⁝ menu): zoom to yourself and keep the camera on you. Dragging the map stops the following.
* **X / Y form** (🚶, ⁝ menu) and the stop button (⏸️, 🕹️ menu) from the base world remain.

## The emoji comes first

With `avatars`, the world opens with a picker (a plain `div` in the map, shown by the script, not a modal): choose one of the
listed characters or type your own: an emoji, a short text such as an initial or a name, or both (`🐱たろう`), 1..16 characters.
In `avatars` and the `player` the same rule holds: control and line-separator characters, bidirectional overrides and spaces at either end are
refused; the label is set as text, never as markup. (`actors` and catalog pages keep the stricter emoji-only rule.) The player stays hidden until then. **🙂✏️** (🕹️ menu) reopens it. The chosen emoji is kept in this browser with the
world's other choices (⭐ 🌐 🏷️), so a reload does not ask again; the board messages are never stored. Without JavaScript the picker and the player controls stay hidden and the static map and spots still work.

## Games on a map (`rpg`, `rescue`, `detective`)

A world may carry games over the same map and the `🎒` bag. Who stands where, what they say and what everything costs is written once in the manuscripts;
[World guide](https://myon-bioinformatics.github.io/docs/world-guide.md) and [Osaka guide](https://myon-bioinformatics.github.io/docs/osaka-guide.md) list it all; both Markdown and TOON are generated at publication from these source manuscripts.

### `rpg` (the village, Reverse London, 世界の尾張)

An optional `rpg.floors` lists the distinct existing floors where the activity is available, as Reverse London does with `floors[1]: london`. Its HUD, map sizing, keyboard handling, and contact encounters follow those floors together; changing floors closes the current dialog without discarding progress. Omitting `floors` keeps the activity available throughout the world.

* **People (`npcs`)**: standing beside a spot (with `on_contact`) or tapping it opens their dialogue, with optional healing (`heal`), a shop (`shop`), a second question (`topic`), a favour (`help`) and 3-choice quizzes (`quiz: true` asks those of `quizzes`; no one does now, the 🏫 blackboard has them all).
* **Drops and chests (`loot`)**: `🌿` `💧` `📜` on the ground and `🎁` → `📭` (optionally gated by `requires_enemy`) go into `🎒` and give gear (`atk` `def` `hp` `mp`) or something to use up.
* **Turn-based battle (`enemies`, `skills`)**: five commands (`⚔️` `✨` `🎒` `🛡️` `💨`), a heavy strike announced every third turn, orb animations. A skill hits a `weakness` when its `desc` contains that word. A skill with `min_wisdom` is learned once かしこさ reaches it.
* **Journal (`📜`)**: `quests`, `badges`, equipment, status and the bestiary.
* **Dragons (`dragons`, Reverse London)**: petting and `favorite_item` raise the bond; at `bond_max` (30) a dragon gives its relic, and `cross_effect` applies in its own world.
* **Treasures of other worlds (`synergy`)**: an item in the bag from another world adds these stats and this skill here.
* **Fame (`fame`, `deeds`, 世界の尾張)**: a favour done or a shop's `on_purchase` deed raises 知名度; the 📣 tab shows the rank.

### `rescue` (Fake Paris) and `detective` (Seyakate Osaka)

One shared field game on one floor: `scatter` puts the targets on the map (25 fires, 35 shadows; `🌋` / `🎭` the boss at `boss_cell`), `nodes` puts the people, places to rest, drops and chests on tiles (`tx`, `ty`).

* **Targets**: three tiers. Walking onto or beside a tier 1 target clears it on the way for 6 `💧` / `⚡` (with a toast, no dialog); tapping one, or a higher tier, opens the full view with three moves (`jets` / `tactics`), `🎒` and `💨`.
* **Rest and shop**: hydrants 🚰 and tea stands 🍵 refill; medals `🪙` buy what `shop` lists. A chest may stay sealed until enough targets are cleared (`requires_fires`, `requires_clues`).
* **Greening**: each cleared target plants a deterministic bloom (`counter_garden`) on an 8×8 grid in the journal (`📋`).
* **Compass (`🧭`)**: the direction and distance of the nearest target left; pressing it walks there.
* **Testimony** (`detective.quizzes`): the archivist asks which statement of the `witness` does not fit.

## Not included

Other people's avatars. Showing several visitors at once needs a server or peer connection, which this static layer
deliberately does not have. The shared GitHub board (`docs/world-shared-board.md`) remains the only shared channel.

## Verification

```
uv run --locked --only-group test python -m pytest -q tests/test_world.py tests/test_world_tokyo.py tests/test_world_education.py   # oracle, validation, manuscripts, HTML, Node 26 parity
PSWB_CHROME=/path/to/chrome python tests/world_browser.py -v                                          # real browser: each of the seven areas opens and draws
```
