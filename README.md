# PRISM RIOT — Standalone OpenLF2-Source Fork

**PRISM RIOT is now a self-contained standalone game.** It is built from the MIT-licensed OpenLF2 source fork in this repository, loads its own bundled gameplay data, and uses generated Prism Riot art/audio. A fresh repository download needs **no installed OpenLF2, no original LF2 installer, no download on first launch, and no internet connection**.

The original OpenLF2 frame VM, combat, hitboxes, timing, physics, guard rules, projectiles, items, RNG and AI are preserved. The reskin, menus and F10 Move Guide are layered on top as mod presentation.

![Reskinned Prism Riot main menu](screenshots/launch.png)

## Run

Double-click **[Play Faithful Reskin.bat](<Play Faithful Reskin.bat>)**. There is no installer step and no setup wizard.

The batch launches the bundled, freshly built executable directly:

```text
PrismRiot\PrismRiot.exe
  --game-data .\game-data
  --config-dir .\userdata
  --mod .\mods\prism-reskin
```

Everything it needs is in this repository:

| Included item | Purpose |
| --- | --- |
| `PrismRiot\PrismRiot.exe` + DLLs + `scripts` | Standalone fork executable built from `engine-src`, unmodified OpenLF2 base scripts, FFmpeg WMA decoder, SDL3, SDL3_ttf |
| `game-data\` | Extracted non-media gameplay data from LF2 v2.0a: 79 `.dat` records, text/catalogue data, stages, demos and recording constants — bundled beside the executable and loaded by the fork's `DirectoryArchive` |
| `mods\prism-reskin\` | Original generated Prism Riot visuals, music, SFX and UI, plus the local front-end Lua |
| `engine-src\` | MIT-licensed OpenLF2 fork source with the standalone loader changes; includes its README, licence and third-party notices |
| `userdata\config.json` | Starting controls/options; no installer or cache is required |
| `tools\`, `tests\`, `screenshots\` | Procedural art/audio generator, compacting tool, verification scripts, test helpers, docs |

The bundled `game-data\lf2.exe`, `uninstal.exe` and recording helper are **data files only**, not executed. They retain the original LF2 replay/version constants and supporting data. The original LF2 BMP/WAV/WMA art and audio are **not used** for presentation; the generated reskin assets replace all 651 of them. No runtime network or downloader is needed.

## Footprint

The original reskin stored **536 generated 24-bit BMPs = 266.7 MB**. They are now stored as **8-bit paletted RLE8 BMPs** (OpenLF2's own bitmap reader supports this natively), generated procedurally by the compact generator.

| Part | Size |
| --- | ---: |
| 536 generated visual BMPs (8-bit RLE8) | 14.31 MB |
| 8 WMA music tracks + 107 WAV effects | 2.87 MB |
| Bundled unmodified built OpenLF2-fork runtime (exe, DLLs, scripts, licences) | 17.50 MB |
| OpenLF2 fork source (`engine-src`) | 6.49 MB |
| Bundled gameplay data (`game-data`) | 5.66 MB |
| Docs, screenshots, tools, tests, config | about 0.6 MB |
| **Whole lightweight folder (fresh repo download)** | **about 47.4 MB** |

That is still far smaller than the earlier 270 MB BMP-heavy build. The mod-only portion before adding the standalone runtime was 17.76 MB (15.2× smaller than 270 MB). No original sprite/bitmap/audio bytes are copied into the reskin; a few palette-quantised images use 255 colours plus the reserved pure-black transparency key.

## Versus — in-place selection for up to four humans

Choose **START LOCAL DUEL** to open the eight-slot Versus character-select screen directly. Slots **P1–P4** are the four local keyboard sets; **P5–P8** become CPU fighters after the countdown.

![LF2-style in-place selection with countdown](screenshots/versus-setup.png)

Every human controls **their own card with their own keys**. There is no shared mouse focus and no popup while changing fighter or team, so multiple people can change their choices at the same time.

1. Press your **Attack** key to join your slot. The card shows your actual Attack key.
2. **CHOOSE FIGHTER**: press your **Left / Right** to cycle directly through **Random and all 23 real characters**, including hidden/NPC fighters (Bandit, Hunter, Knight, Sorcerer, Justin, Bat, LouisEX, Firzen, Julian, etc.).
3. Press **Attack** to confirm your fighter and enter **CHOOSE TEAM**.
4. Press **Left / Right** to cycle **SOLO → RED → BLUE → GREEN → GOLD** directly on your card.
5. Press **Attack** again to show **READY**.
6. Press **Jump** to undo one step: `READY → team → fighter → empty slot`. An empty slot can later be filled by a CPU.

The screen waits while any joined human is still choosing. **When every joined human is READY, a five-second countdown starts (5, 4, 3, 2, 1).** Another empty human slot can still press Attack to join during the countdown; that pauses and resets it to five seconds until the new human also confirms.

When the countdown ends, the **total-fighter popup** appears:

- **Left / Right** (any joined human's keys) changes total fighters from `max(humans, 2)` up to **8**.
- It shows the arithmetic directly, e.g. `HUMANS: 2 + CPU AI: 3` for a total of 5.
- **Attack** starts the fight.
- **Jump** returns to character selection.
- With `n` ready humans and choice `y`, exactly **`y − n` CPU AI fighters** are added as original OpenLF2 `kind="computer"` entries. CPU-added fighters use Random from LF2's regular random pool and are independent SOLO teams. The original OpenLF2 AI controls them.

![Total-fighter popup](screenshots/total-fighters.png)

Random for a human slot also uses LF2's original regular-fighter pool and resolves without duplicates before the match. Direct character cycling exposes every real record including original hidden/NPC ones; Template (record 0) is not selectable.

## Controls — four independent keyboard sets

Click **CONTROLS** on the main menu. The page shows all four editable sets in a 2×2 grid. Recommended defaults:

| Player | Move (up / down / left / right) | Attack | Jump | Guard |
| --- | --- | --- | --- | --- |
| P1 | **W / S / A / D** | **J** | **K** | **L** |
| P2 | **Arrow keys** | **,** | **.** | **/** |
| P3 | **Num8 / Num2 / Num4 / Num6** | **Num5** | **Num0** | **Num+** |
| P4 | **T / G / F / H** | **R** | **Y** | **U** |

Click a key box and press a new key to remap it. Esc cancels a capture. **RECOMMENDED DEFAULTS** restores all four sets; **SAVE & BACK** returns to the main menu. Changes use the original OpenLF2 `controls.save` API in this project's `userdata/config.json`.

![Four editable local keyboard sets](screenshots/controls.png)

## In-match Move Guide — F10

Press **F10** during a local match to open the full-screen **MOVE GUIDE**.

- **F10** or **Esc** closes it. **LEFT/RIGHT** or **UP/DOWN** browse the 24 cards.
- Card **1 / 24** — **UNIVERSAL ATTACKS**: punch/combo, jump attack, running attack, dash attack, weapon attack, guard and general special-input pattern.
- Cards **2–24** — every real fighter (all 23, including hidden/NPC records), with original special-move names, MP/HP costs and commands. Fighters without specials state that explicitly.
- Commands use action names — **GUARD, ATTACK, JUMP, FWD, UP, DOWN** — so they remain valid after remapping. FWD means the direction the fighter faces.
- The guide **suspends match updates while visible** and resumes at the same point when closed; it changes no combat state, MP or AI.
- A small `F10: MOVE GUIDE` reminder is at the bottom-left of the match HUD.
- Original **F1–F9** behavior is untouched; F10 was unused.

Move names, costs and inputs follow the official [LF2 v2.0a readme](https://github.com/sunyiex/lf2/blob/master/readme.txt), normalised for on-screen reading and cross-checked against original frame trigger fields (`hit_Fa`, `hit_Ua`, `hit_Da`, `hit_Fj`, `hit_Uj`, `hit_Dj`, `hit_ja`).

![In-match Move Guide](screenshots/move-guide.png)

## What changed — and what did not

### Unchanged gameplay

- `engine-src/scripts/base/game/*` — original OpenLF2 frame VM, combat, animation, physics, AI, guard/armor, items and rounds.
- All 79 original character/object `.dat` records in `game-data`: every fighter's moves, hitboxes, startup/active/recovery frames, damage, defense, guard force, jumps, speeds, projectiles and throws.
- Original input mapping, controls module and input trace/state format.
- Original Versus construction: the front-end fills existing `character_select` slot structures (`kind = human/computer`, `fighter`, `team`) and invokes the original `start_match` action.
- Original F1–F9 behavior and move data.

### Standalone fork changes (`engine-src`)

The fork is based on the MIT-licensed OpenLF2 1.2.1 source. The changes are deliberately narrow and documented by content:

- `src/app/application.cpp` — added `DirectoryArchive` and `--game-data DIR` (default `<exe>/game-data`) to read bundled gameplay files directly; it bypasses `InstallerArchive`/installer detection/download when the directory exists. Only if `game-data` is missing does the original installer fallback remain.
- `CMakeLists.txt` — output executable name `PrismRiot`.
- `src/adapters/sdl/platform.cpp` — window title `Prism Riot` and preference path name `PrismRiot`.
- `PrismRiot\PrismRiot.exe` — compiled from this fork and bundled with its runtime DLLs and original base scripts (with licence/third-party notices).
- No `scripts/base/game` logic was edited. `game-data` contains original non-media LF2 data (numbers and records); it is loaded from local files, not from the original installer.

### Presentation and menus

- [mods/prism-reskin/flow.lua](mods/prism-reskin/flow.lua) — resource remap decorator for generated assets, F10 guide overlay, and local-match return routing.
- [mods/prism-reskin/launch.lua](mods/prism-reskin/launch.lua) — text-rendered main menu, four-set Controls, per-player in-place fighter/team selection, countdown and total-fighter popup.
- [mods/prism-reskin/move_guide.lua](mods/prism-reskin/move_guide.lua) — structured 23-fighter special-move reference.
- **651 generated assets**: fighter sheets, portraits, small icons, hit sparks, projectiles, weapon/item art, every background layer, 64 UI bitmap resources/font atlases, 107 SFX and 8 WMA v2 music tracks.
- Every pixel and sound sample was generated by [generate_reskin.py](tools/generate_reskin.py) or synthesized from our own code. Source installer data was used for geometry/record metadata only, not as copied source art/audio.
- [compact_assets.py](tools/compact_assets.py) writes the legal 8-bit paletted RLE8 BMP representation; PNGs/screenshots are docs only.

## Verification

### Standalone proof

[verify_standalone.ps1](tools/verify_standalone.ps1) runs `PrismRiot.exe` in headless mode with a fresh empty config directory, the bundled `game-data` directory and the reskinned mod. It checks stderr for `opening bundled Prism Riot gameplay data`, rejects any installer lookup/download, and checks the 189-frame seeded match state. Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\verify_standalone.ps1
```

Result on this build: **STANDALONE PASS**, 103 bundled gameplay files indexed, no installer/OpenLF2 lookup occur, expected match state reached.

We also simulated a clean repo download in a fresh folder (47.43 MB, 1,090 files) outside the original workspace: no `OpenLF2`, no `OpenLF2-main`, no installer, no parent development directories. The batch opened `PrismRiot\PrismRiot.exe`, window title **Prism Riot**, and a headless match ran with `Indexed 103 files` / `opening bundled Prism Riot gameplay data`.

### Gameplay parity

- The standalone built `PrismRiot.exe` gameplay state was compared with a **stock OpenLF2** reference run over the same seeded 189-frame trace (Davis + Firzen, movement, attacks, special, items, projectiles). The screen-state/action output was **IDENTICAL**.
- [verify_equivalence.ps1](tools/verify_equivalence.ps1) remains as a developer-only comparison script for a workspace that still has stock OpenLF2 and the original installer; the standalone player does not need either.
- UI trace coverage: One human → countdown → popup → 1 CPU; two humans changing fighters/teams simultaneously; two humans + total 5 → 3 CPU entries; four humans simultaneous; real default keys for all four sets; Jump undo; late join resets countdown; F10 guide opens, pauses, pages and closes; parity still passes.
- `PrismRiot.exe` was compiled with MSVC 19.44 / C++23 from `engine-src` against SDL 3.4.16, SDL3_ttf 3.2.2, LuaJIT, zlib 1.3.2, bzip2 1.0.8, OpenSSL 3.5.7, libcurl 8.21.0, and FFmpeg 7.1.5 (ASF/WMAv2 decoder only).

## Regenerate presentation

Python dependencies are listed in [requirements.txt](requirements.txt).

```powershell
python -m pip install -r requirements.txt
python tools\generate_reskin.py
```

The generator writes all art/audio, writes the manifest with `flow.lua`, `launch.lua` and the `move_guide` module, then automatically compacts BMPs with RLE8. To compact an existing asset tree only:

```powershell
python tools\compact_assets.py
```

Building the engine again is optional — the compiled runtime is included. `engine-src/BUILDING.md` describes the upstream requirements (CMake, Ninja, C++23 compiler, Conan, SDL3/SDL3_ttf, LuaJIT, FFmpeg, etc.); additional changes for this fork are the bundled `game-data` loader and output naming above. Local `engine-src/build/` is ignored by git.

## Layout

| Path | Purpose |
| --- | --- |
| `Play Faithful Reskin.bat` | Starts the bundled standalone `PrismRiot.exe` with bundled data/mod, no installer |
| `PrismRiot/` | Built standalone executable, runtime DLLs, base scripts, licenses/attribution |
| `engine-src/` | MIT OpenLF2 source fork used to build `PrismRiot.exe` |
| `game-data/` | Bundled original LF2 gameplay data (extracted non-media records/text) |
| `mods/prism-reskin/flow.lua` | Resource remap decorator, F10 guide overlay, match return routing |
| `mods/prism-reskin/launch.lua` | Text menu, four-set Controls, in-place selection, countdown, total popup |
| `mods/prism-reskin/move_guide.lua` | Structured 23-fighter special-move reference |
| `mods/prism-reskin/package.manifest` | Package declarations and 651 mounted generated assets |
| `mods/prism-reskin/assets/pe/*.bmp` | Generated UI bitmaps / bitmap-font atlases (RLE8) |
| `mods/prism-reskin/assets/res/**` | Generated sprites, portraits, backgrounds, SFX, music |
| `tools/generate_reskin.py` | Original art/audio generator |
| `tools/compact_assets.py` | 8-bit palette + RLE8 BMP encoder |
| `tools/lf2_archive.py` | Metadata-only installer archive reader used by the generator |
| `tools/verify_standalone.ps1` | Reproducible bundled-data standalone trace check |
| `tools/verify_equivalence.ps1` | Optional developer parity check against stock OpenLF2 |
| `tests/trace-bootstrap/` | Test-only local-match entry for parity comparison |
| `tests/guide-preview/` | Screenshot/test helper that opens the guide for visual checks |
| `userdata/config.json` | Tracked default controls/options (no installer included) |

## Fidelity boundaries

- **Local gameplay rules are the original OpenLF2 code and data.** No combat, frame, physics, hitbox, guard, item or AI module was rewritten or tuned. The built standalone executable matched the stock reference output over the seeded 189-frame trace.
- **Versus accessibility:** the lobby directly exposes all 23 character records, including hidden/NPC ones, instead of requiring the original unlock flag. Their stats, moves and AI are unchanged. Random still uses the original regular-fighter pool; CPU-added opponents are random from that pool.
- **Local human limit:** OpenLF2 has four local control sets, so up to four humans can select simultaneously; the other slots up to eight are original CPU fighters.
- **Move Guide commands** are normalized action names from the official LF2 v2.0a readme; physical keys come from the current Controls page, so remapping does not change the commands shown.
- **Animation artwork** maps original state names to corresponding generated poses. All frame timing/hitboxes remain original.
- **Network play** is not part of this local-first reskin; the fork still contains the original network code but the custom UI exposes local play only.
- OpenLF2 is MIT-licensed and its licence, third-party notices and README are included in `engine-src` and `PrismRiot/`. The generated Prism art/audio is procedural and replaces the original LF2 presentation.
