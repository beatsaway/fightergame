# PRISM RIOT — Faithful OpenLF2 Reskin

This is the **faithful local-play version**. It runs the **real installed OpenLF2 engine and unmodified OpenLF2 rule scripts**, then loads the original-art `prism-reskin` mod. OpenLF2's attacks, frame timings, hitboxes, physics, guard, projectiles, items, RNG and AI are not reimplemented or tuned here.

> The earlier JavaScript PRISM RIOT game remains at `../prism-riot` as a spinoff prototype. It is not this build.

![Reskinned OpenLF2 local main menu](screenshots/launch.png)

## Footprint — why it was big, and the compact build

The original build stored **536 generated 24-bit BMPs = 266.7 MB**. BMP is normally uncompressed; that one presentation format accounted for almost the entire 270 MB folder. The gameplay code and rules were tiny by comparison.

The mod now uses the same procedural generator but stores its visual output as **8-bit paletted, RLE8-compressed BMPs**, which OpenLF2's own bitmap decoder reads directly. No engine rebuild or gameplay change is involved.

| Part | Before | Now |
| --- | ---: | ---: |
| 536 visual BMPs | 266.67 MB | **14.31 MB** |
| 8 WMA music tracks | 1.69 MB | 1.69 MB |
| 107 WAV sound effects | 1.18 MB | 1.18 MB |
| Whole `lf2-prism-reskin` folder | about 270 MB | **17.76 MB** |

That is a **15.2× smaller** folder (about **94.6% smaller**). All 651 generated assets are still present and the gameplay parity trace still passes. Images with at most 255 non-key colours keep their exact colours; richer generated images are palette-quantised to 255 colours plus the reserved pure-black transparency key. Dithering is disabled so black key pixels stay exact. The source recipe remains [generate_reskin.py](tools/generate_reskin.py), and [compact_assets.py](tools/compact_assets.py) performs the legal BMP palette/RLE encoding.

## Play

Double-click **[Play Faithful Reskin.bat](<Play Faithful Reskin.bat>)** in this folder (also the root of this repository).

This repository contains the lightweight mod, generator, tests and docs. It does not redistribute the stock OpenLF2 executable or the original LF2 installer. Keep this folder beside the usual `OpenLF2` and `OpenLF2-main` folders in the workspace; the launcher uses:

```text
..\OpenLF2\openlf2.exe
..\OpenLF2-main\LF2_v2.0a.exe
```

It launches:

```text
..\OpenLF2\openlf2.exe
  --installer ..\OpenLF2-main\LF2_v2.0a.exe
  --config-dir .\userdata
  --mod .\mods\prism-reskin
```

At the menu choose **START LOCAL DUEL**. It opens the LF2-style Versus character-select screen directly.

## Versus — in-place selection for up to four humans

The screen has eight fighter slots arranged four across and two down. Slots **P1–P4** correspond to the four local keyboard sets. Slots **P5–P8** show `CPU SLOT`; they are filled after the countdown and total-fighter popup.

![LF2-style in-place selection with countdown](screenshots/versus-setup.png)

Every human controls **their own slot with their own key set**. There is no shared mouse focus and no popup per fighter or team, so several people can change their selections at the same time.

1. On your slot, press **Attack** to join. The card shows your actual Attack key.
2. Your card enters **CHOOSE FIGHTER**. Press your **Left / Right** to cycle directly through **Random and all 23 real characters** — including hidden/NPC fighters such as Bandit, Hunter, Knight, Sorcerer, Justin, Bat, LouisEX, Firzen and Julian.
3. Press **Attack** to confirm your fighter and move to **CHOOSE TEAM**.
4. Press **Left / Right** to cycle **SOLO → RED → BLUE → GREEN → GOLD** directly on the card.
5. Press **Attack** again to show **READY**.
6. Press **Jump** to undo one step: READY → CHOOSE TEAM → CHOOSE FIGHTER → empty slot. You can also leave a slot empty and let it be filled by a CPU later.

While any joined human is still choosing, the screen waits. **When all joined humans are READY, a five-second countdown starts** (5 → 4 → 3 → 2 → 1). Another empty human slot may still press Attack to join during the countdown; the countdown resets to five seconds and waits until that human also confirms.

When the countdown ends, the **total-fighter popup** appears:

- **Left / Right** (any joined human's keys) changes the total, from `max(humans, 2)` up to **8**.
- It displays the arithmetic directly, e.g. `HUMANS: 2 + CPU AI: 3` when the total is 5.
- **Attack** starts the fight.
- **Jump** returns to character selection.
- The empty slots up to the chosen total are filled with original **CPU (`kind="computer"`)** fighters. With `n` ready humans and chosen total `y`, exactly **`y − n` CPU AI fighters** are added.
- CPU-added fighters use Random from LF2's regular-fighter random pool (distinct where possible) and are independent `SOLO` teams. The CPU controls them using OpenLF2's own AI, combos and difficulty rules.

![Total-fighter popup showing human and CPU counts](screenshots/total-fighters.png)

Random for a human slot also uses LF2's original regular-fighter pool and resolves without duplicates before the match. Selecting a concrete character gives access to every real record, including original hidden and NPC fighters. Template (record 0) is not selectable.

## Controls — four disjoint keyboard sets

Click **CONTROLS** on the main menu. The Controls page shows all four keyboard sets in a 2×2 grid, and each key box is editable. Recommended defaults are installed on first run:

| Player | Move (up / down / left / right) | Attack | Jump | Guard |
| --- | --- | --- | --- | --- |
| P1 | **W / S / A / D** | **J** | **K** | **L** |
| P2 | **Arrow keys** | **,** | **.** | **/** |
| P3 | **Num8 / Num2 / Num4 / Num6** | **Num5** | **Num0** | **Num+** |
| P4 | **T / G / F / H** | **R** | **Y** | **U** |

The four sets are non-overlapping so all four human players can control their own slots at once.

To remap: click a key box, then press the new keyboard key. Esc cancels a capture. **RECOMMENDED DEFAULTS** restores all four sets above; **SAVE & BACK** returns to the main menu. Changes use OpenLF2's original `controls.save` API in this mod's own `userdata/config.json`.

![Four editable local keyboard sets](screenshots/controls.png)

## In-match Move Guide — F10

Press **F10** during a local match to open the full-screen **MOVE GUIDE**.

- **F10** or **Esc** closes it. **LEFT/RIGHT** or **UP/DOWN** browse the 24 cards.
- Card **1 / 24** is **UNIVERSAL ATTACKS**: punch/combos, jump attack, running attack, dash attack, weapon attack, guard, and the general special-input pattern.
- Cards **2–24** cover every real fighter (all 23, including hidden/NPC records). Each lists original move names, MP/HP costs and commands; fighters with no specials say so explicitly.
- Commands use action names — **GUARD**, **ATTACK**, **JUMP**, **FWD**, **UP**, **DOWN** — so the guide stays valid after remapping. FWD means toward the side the fighter faces.
- The guide **suspends match updates while visible** and resumes at the same point when closed. It changes no combat state, MP or AI.
- A small `F10: MOVE GUIDE` reminder sits at the bottom-left of the match HUD.
- Original **F1–F9** behavior is untouched; F10 was unused.

The special-move names, costs and inputs follow the official [LF2 v2.0a readme](https://github.com/sunyiex/lf2/blob/master/readme.txt), normalized for on-screen reading. They were cross-checked against the original frame data's `hit_Fa`, `hit_Ua`, `hit_Da`, `hit_Fj`, `hit_Uj`, `hit_Dj` and `hit_ja` triggers.

![In-match Move Guide showing Davis's original special moves](screenshots/move-guide.png)

## What changed — and what did not

### Unchanged

- The installed stock `OpenLF2\openlf2.exe` and its rule/script/data files.
- `scripts/base/game/*` — frame VM, combat, animation, physics, AI, guard/armor, items, rounds.
- Original character records: every fighter, all moves, hitboxes, startup/active/recovery frames, damage, defense, guard force, jumps, speeds, projectiles and throws.
- Original input mapping, controls module and input trace/state format.
- Original versus match construction: the selection screen fills existing `character_select` slot structures (`kind = human/computer`, `fighter`, `team`) and calls the original `start_match` action. CPU slots really are `kind="computer"` entries in `match.create`.
- Original F1–F9 behavior. The Move Guide uses only the otherwise-unused F10.

### Changed — presentation, menus and local setup only

- [flow.lua](mods/prism-reskin/flow.lua) redirects sprite/texture/sound/music resource names to generated files, draws the F10 guide overlay and reminder, and returns finished local matches to the clear front-end. It does not alter combat state or step game logic while the guide is open.
- [launch.lua](mods/prism-reskin/launch.lua) replaces only `base/ui/launch` with text-rendered local menus: main menu, four-set Controls, per-player in-place fighter/team selection, countdown and total-fighter popup.
- [move_guide.lua](mods/prism-reskin/move_guide.lua) is the structured reference data used by the overlay.
- **651 generated assets**: fighter sprite sheets, portraits, small icons, hit sparks, projectiles, weapons/items, every background layer, 64 UI bitmap resources/font atlases, 107 SFX and 8 WMA v2 music tracks.
- Every pixel and sound sample was generated by [generate_reskin.py](tools/generate_reskin.py) or synthesized from our own code. No original sprite, bitmap or audio bytes are copied into this project.
- Source installer data was used for **geometry only**: resource names, bitmap width/height, sprite-sheet cell grids, original frame state/picture indices, `centerx/centery`, and body width/height. This keeps our new art aligned with the original frame scripts and hitboxes.

## Verified parity

[verify_equivalence.ps1](tools/verify_equivalence.ps1) runs two headless matches with the same RNG seed and input trace:

1. stock OpenLF2 + a tiny test-only bootstrap decorator that jumps into Versus;
2. reskinned OpenLF2 with the same bootstrap + `prism-reskin`.

The trace includes movement, attacks and a special over 189 Lua frames. **The screen state and action output were identical between stock and reskin**, including fighter positions/HP/MP/frames, camera, items and projectiles. The only differing line is the diagnostic `Indexed … distinct bitmap resources … music=…`, because the reskin loads our presentation files.

Run the check yourself:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\verify_equivalence.ps1
```

Additional headless trace coverage for the new selection flow:

- One human: Attack → Random → Attack → Attack → five-second countdown → total popup (`humans=1 total=2`) → Attack → real match with 1 CPU.
- Two humans simultaneously: `c/c` joins both; one frame of `r/l` changes both fighters immediately; `c/c` confirms both; `r/l` changes both teams; `c/c` confirms both; countdown → total popup showing `humans=2 total=2`; three Right presses set total 5; Attack starts a match with exactly 2 humans and 3 CPU entries (`item12`, `item13`, `item14`).
- Four humans simultaneously joined, confirmed fighters and teams, and reached the popup with `humans=4 total=4`.
- Raw default keys for all four players (`J`, `,`, `Num5`, `R`) joined the four separate slots simultaneously.
- Jump stepped one human READY → team → fighter → empty. When a second human joined during countdown, it paused and reset to 150 frames.
- F10 Move Guide still opens, freezes the match, pages with arrows, and closes with F10 or Esc; the match then resumed to frame 20 with movement processed. Esc closure did not open the quit dialog.

The reskin also runs with `--headless` through the real stock executable with no script errors.

## Local visual state

- Characters have new original pixel-art cosmic-gladiator silhouettes built from per-fighter palettes, headgear and weapons.
- Backgrounds are original layered prism worlds cropped into the original layer tiles.
- Main menu, Controls, Versus selection, total-fighter popup and Move Guide use real TrueType text over a high-contrast dark panel layout. They no longer rely on the old atlas-sliced launch screen.
- In-match HUD and secondary screens use the generated bitmap art (font atlases, panels, portrait icons and score frames).
- Music is original synthesized WMA v2 encoded through FFmpeg so OpenLF2's bundled decoder can play it.

This is a reskin, not an art-direction retune of every original cinematic. Some secondary OpenLF2 screens (network, advanced options, endings) inherit the same generated panel art and retain the original engine's layout/text. No original bitmap is used there either.

## Regenerate

Python dependencies are listed in [requirements.txt](requirements.txt).

```powershell
python -m pip install -r requirements.txt
python tools\generate_reskin.py
```

The generator preserves the package declarations for `flow.lua`, `launch.lua` and the `move_guide` module in the manifest. It reads `..\OpenLF2-main\LF2_v2.0a.exe`; adjust its constants if the workspace layout changes. At the end it automatically runs the RLE8/palette compaction so regenerated art stays lightweight.

To compact an existing generated asset tree without regenerating it:

```powershell
python tools\compact_assets.py
```

Direct edits to `launch.lua`, `flow.lua`, `move_guide.lua` are preserved by regeneration; the generator only writes the manifest, art and audio.

## Layout

| Path | Purpose |
| --- | --- |
| `mods/prism-reskin/flow.lua` | Resource-remap decorator, F10 guide overlay, local-match return routing |
| `mods/prism-reskin/launch.lua` | Text-rendered main menu, 4-set Controls, in-place per-player selection, countdown and total popup |
| `mods/prism-reskin/move_guide.lua` | Structured 23-fighter special-move reference |
| `mods/prism-reskin/package.manifest` | Package declarations and 651 mounted generated assets |
| `mods/prism-reskin/assets/pe/*.bmp` | Generated UI bitmaps and bitmap-font atlases |
| `mods/prism-reskin/assets/res/**` | Generated sprites, portraits, backgrounds, SFX, music |
| `tools/generate_reskin.py` | Original art/audio generator |
| `tools/compact_assets.py` | 8-bit palette + RLE8 BMP encoder and exact-colour/quantisation compactor |
| `tools/lf2_archive.py` | Metadata-only archive reader |
| `tools/verify_equivalence.ps1` | Stock vs. reskin state-trace comparison |
| `tests/trace-bootstrap/` | Test-only local-match entry for parity comparison |
| `tests/guide-preview/` | Screenshot/test helper that opens the guide for visual checks; the launcher never loads it |

## Fidelity boundaries

- **Local gameplay rules: identical by construction and verified by trace.** We have not rewritten or tuned any combat or AI module.
- **Versus accessibility:** every human can cycle through all 23 real character records, including hidden/NPC ones, instead of requiring the original unlock flag. Their stats, moves and AI are unchanged. Random still uses the original regular-fighter pool. CPU opponents added after the total popup are random from that same pool.
- **Local human limit:** OpenLF2 has four local control sets, so up to four humans can select simultaneously; the other slots up to eight are original CPU fighters.
- **Move Guide commands** are normalized action names from the official LF2 v2.0a readme. The actual physical keys come from the current Controls page, so remapping does not change the commands shown.
- **Animation artwork** is mapped from original state names to corresponding new poses. Some shared/unused picture cells get neutral idle/attack poses; the underlying original frame timing/hitboxes are untouched.
- **No network work** was done for this first pass, per request.
