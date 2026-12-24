# Tel Aviv Tayelet Racer

A go-kart racing game on the real Tel Aviv seafront, from the Carlton Hotel to the end of Charles Clore Park. You throw falafel, slip on hummus and lose to a grandmother. Race the computer, or up to seven other people.

**[Play it free in your browser](https://tayelet.ziplyne.agency)** · Made by Isaac Horowitz, [@iowitz on X](https://x.com/iowitz)

[![Savta Shosh at the wheel of a teal go-kart on the Tel Aviv promenade](site/public/card.jpg)](https://tayelet.ziplyne.agency)

Built with Unreal Engine 5.9, Blender, Higgsfield and Claude Opus 5.6.

![The real square on the left and the game on the right](docs/2026-12-23-comparison/08-opera-fountain-square-146656673.jpg)

<sub>Left: photo by Oren Rozen, [CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Allenby_220324_HaKnesset_Square_01.jpg), cropped. Right: the game. [More comparisons](docs/2026-12-23-comparison).</sub>

## What's here

**Cloning this won't give you a playable game.** The 3D models, textures, maps and sound aren't included. They take up several gigabytes, and some come from Epic's templates, which can't be posted publicly. You can read and compile the code, and play the finished game at the link above.

| Folder | What it holds |
|---|---|
| `unreal/Source` | The game in C++: kart physics, rivals, items, menus, sound, light |
| `scripts/race` | Python and Blender scripts that build the course, landmarks, signs, props and materials |
| `scripts/web`, `scripts/release` | The browser version and the Mac release |
| `world/race` | Course lines, track pieces and placements |
| `site` | The website, the live player counter and the rooms for racing other people, on Cloudflare |
| `docs/multiplayer.md` | How a race with other people stays in step |

## Play

Play at https://tayelet.ziplyne.agency, in Chrome or Edge on a computer, or download the Mac version there (M2 or newer, macOS 15 or later).

| | Keyboard | Gamepad |
|---|---|---|
| Accelerate, brake and reverse | W, S (Z, S on AZERTY) or the up and down arrows | Right and left trigger |
| Steer | A, D (Q, D on AZERTY) or the left and right arrows | Left stick or D-pad |
| Slide | Space | B |
| Use item (Balagan mode) | E or Shift | X or LB |
| Change camera | C | Press the right stick |
| Back on track | R | Y |
| Horn | H | Press the left stick |
| Next radio station | N | D-pad up |
| Pause | Esc or P | Menu |

The controls you need show along the bottom of the screen as you race, with the letters of your own keyboard or the buttons of your gamepad. Each one goes away once you've used it. **Show Controls** on the pause screen turns them off.

Four courses: **Boardwalk** (3.5 km on the promenade), **Street** (3.5 km on Herbert Samuel and HaYarkon), **Sea to Street**, which changes between the two through the connecting ramps, and **Uman** (1.7 km at dusk, from the airport buses to the dancing past the narrow bridge).

**Simulation** is a plain kart race. **Balagan** adds items from the coolers on the road: hummus, falafel, a matkot ball, limonana, krembo, Savta's slipper, schug, chickpeas, a watermelon, a parking ticket and a scooter. In Balagan, hold a slide through a turn and let go for a boost: the longer the slide, the bigger the boost. Drive through all five words, Na, Nach, Nachma, Nachman and Me'uman, for eight seconds of full Na Nach.

**Race Online** puts you in a race with whoever else is playing. When a race is already on, you take over one of its computer rivals. **Race Solo** is you against the computer.

**Race Friends** makes a room for up to eight people. Send the link or read out the five digits. Computer rivals fill the empty karts, and drive for anybody who leaves or switches to another tab.

**Cool and Quiet**, in the menu and on the pause screen, draws less often and in less detail, for a computer whose fans are loud.

Finish cards are saved in `~/Pictures/Tayelet Racer/`.

## Build

These commands need the full project, including the art and maps that aren't in this repository (see [What's here](#whats-here)).

```bash
scripts/ue.sh build            # compile for the editor
scripts/race/package.sh        # compile, cook and package to unreal/Output (--cook skips compiling, --stage reuses the last cook)
```

## Release

Live at https://tayelet.ziplyne.agency, with the numbers at https://tayelet.ziplyne.agency/stats (sign-in required).

```bash
RELEASE=1 scripts/race/package.sh                                        # the public Mac build, in unreal/Release
scripts/release/mac.sh 1.0.1                                             # sign, make the disk image, notarize (needs an App Store Connect key in the environment)
scripts/release/try.sh "unreal/Release/dist/Tayelet Racer.app" <folder>  # race the signed game off screen; TIER=1 or 2 for the lighter picture settings
scripts/release/upload.sh unreal/Release/dist/TayeletRacer-1.0.1.dmg TayeletRacer-1.0.1.dmg    # put it in the bucket
cd site && npm test && npm run deploy                               # after pointing FILE in wrangler.jsonc at the new name
```

Copy `release.env.example` to `release.env` first and fill in your Cloudflare account and signing name. `npm test` needs `npm run dev` running, and `AT_ONCE=1 npm test` takes the tests one by one on a busy computer.

Setting `ROOMS` in `wrangler.jsonc` to anything but `on` and deploying closes racing with other people. Races already on the road go on for a few minutes, or stop at once with `npm run deploy -- --durable-objects-code-update-mode immediate`.

Every version gets a new file name, because the old one may be saved in caches. `site/` is a Cloudflare Worker: the page in `public/`, the counter in `src/counter.ts`, the browser version's files in `src/play.ts`, the rooms in `src/rooms.ts` and `src/room.ts`. `npm run dev` runs it at port 8799. Setting `COUNT` to `off` in `wrangler.jsonc` and deploying stops every game from reporting.

The game sends one small message a minute with a random player number, never a name or address. Test runs do not report. `-NoCount` keeps any run quiet, `-CountTo=http://127.0.0.1:8799/api/beat` sends to the local site, and `-RaceTier=0`, `1` or `2` fixes the picture setting, which the game otherwise picks by itself.

## Browser version

Live at https://tayelet.ziplyne.agency/play/, for Chrome and Edge on a computer. It is the same game built from a lighter copy of the project, because a browser has no Nanite. The copy lives in `~/Library/Caches/tayelet-racer/web/game`; nothing here changes the Mac game.

```bash
scripts/web/build.sh all                                                 # copy, lighten, build and pack
CONFIG=Development scripts/web/build.sh cook                             # a build that accepts test switches in the address
NAMES='C_ D_' scripts/web/build.sh copy light                            # redo some models from the originals
FRESH=1 scripts/web/build.sh all                                         # after a change to lighten.py; new content is found by itself
scripts/release/upload.sh ~/Library/Caches/tayelet-racer/web/out/Wasm web/1.3.0    # a new folder for every release
cd site && npm test && npm run deploy                               # after pointing PLAY in wrangler.jsonc at that folder
```

Set `PLAY` back to the earlier folder and deploy to undo a release. An empty `PLAY` sends `/play/` to the front page. `scripts/web/lighten.py` sets each model's triangle count and picture sizes, `scripts/web/project/` holds the browser settings and the loading screen, and `scripts/web/fixtures.json` is the full-race test for Epic's `webrun.py`. `?nocount=1` at the end of the address keeps a test visit out of the numbers.

`CONFIG=Shipping scripts/web/build.sh stage` is enough after a change to the code or the page. Safari visitors to `/play/` go to the front page, which offers them the Mac download first (`site/src/play.ts`, `site/public/app.js`), and phones get a link to send to a computer.

The browser tests run in hidden Chrome. Set `PW` to a `playwright-core` folder first, and give each one a folder for its pictures and log:

```bash
T=scripts/web/test; OUT=~/Library/Caches/tayelet-racer/web/out/Wasm
bash $T/with.sh 8811 none $OUT node $T/play.mjs http://localhost:8811/ <folder>              # clicks and drives like a visitor
bash $T/with.sh 8811 none $OUT node $T/mouse.mjs http://localhost:8811/ <folder>             # the pointer is never lost
MATCH=1 bash $T/with.sh 8811 none $OUT node $T/friends.mjs http://localhost:8811/ http://localhost:8799 <folder>    # two strangers in one race
bash $T/with.sh 8811 none $OUT node $T/tour.mjs "http://localhost:8811/?args=-RaceTour%20-RaceAuto%3Dboardwalk%20-NoCount" <folder> 230    # Development build: race, finish screen, sound, saved picture
node $T/again.mjs <folder>                                                                   # live: a first and a return visit
python3 $T/doctor.py "https://tayelet.ziplyne.agency/play/?nocount=1"                        # live: Epic's hosting check
```

## How the map is made

`scripts/race/rebuild.sh [--from course|track|dress|import]` turns map data into the playable level: `course` works out the three routes and their levels, `track` cuts the racing surface into the ground, fits the generated buildings to real plots and clears what they replace, `dress` places barriers, people, cars and street furniture, and `import` only loads the results into Unreal. `STEPS=` picks the Unreal steps, for example `STEPS=bake_race`.

- `world/` holds the map data (OpenStreetMap, height survey) and every engine-ready mesh in `world/race/art`.
- `world/race/source/` holds the generated models the converters read. `scripts/race/props_art.py` turns them into engine meshes at true size.
- `world/race/moves.json` lists pieces moved off the lane or left out, and `world/race/landmarks/open.json` lists city blocks removed where the real place is open. `scripts/race/clear_check.py` stops if anything still stands in a lane.
- `unreal/Source/TayeletRacer/Race/` is the game: `KartSim` (physics at 120 steps a second), `Course`, `RaceMode` (race, rivals, camera), `Balagan` (items), `Hands` (keys and sticks to steering), `Net` (races with other people), `Lobby` (their screens), `NaNach`, `Uman`, `RaceHud`, `RaceSound`, `RaceEnvironment` (light and look), `Traffic`.

## Test

```bash
scripts/race/drive.sh <folder> boardwalk street mixed        # a full computer-driven race on each course, no picture
scripts/ue.sh play -RaceTour -RaceAuto=boardwalk -RaceOut=<folder>    # a picture of every screen, race to restart
scripts/ue.sh play -RaceFakeRoom=8 -RaceFakeTour -RaceOut=<folder>    # a picture of every room screen, with a room that answers by itself
scripts/ue.sh play -RaceViews=street -RaceViewFile=<cameras.csv> -RaceOut=<folder>    # fixed cameras
scripts/ue.sh play -RaceWatch -RaceKeys=<list.txt> -RaceOut=<folder>    # plays keys or pad controls from a list, and logs the kart
scripts/race/compare.py pair <folder> <out>                  # those views beside the reference photographs
```

Racing other people, against the local site (`cd site && npm run dev`):

```bash
cd site && node test/ghosts.mjs http://localhost:8799 <code or quick> <1 to 8>    # pretend players for a room
scripts/ue.sh play -RoomTo=http://127.0.0.1:8799 -RaceRoom=create -RaceWait=2 -RaceAuto=boardwalk -RaceOut=<folder>    # makes a room and drives itself; -RaceRoom=<code> joins one
python3 scripts/net_compare.py a/log.txt b/log.txt                                # how far apart two games of one race saw the same karts
scripts/race/feel/run.sh                                                          # drives the kart without Unreal and scores the handling
```

Each race ends with a `RACE_RESULT` line: finishing time, resets, falls, frame times, GPU time and render scale.

Sources are in [CREDITS.md](CREDITS.md).

## License

The code is under the [MIT License](LICENSE). It doesn't cover these:

- **Characters, logo, screenshots and other pictures of the game:** © Isaac Horowitz, all rights reserved.
- **Map-based data in `world/race` and `unreal/Content/Survey`:** [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), © OpenStreetMap contributors and the other sources in [CREDITS.md](CREDITS.md).
- **Comparison pictures in `docs`:** each follows the license of its photo, listed in [the folder's credits](docs/2026-12-23-comparison/CREDITS.md).
- **The Na Nach song:** a live recording from [King David's Tomb](https://www.youtube.com/watch?v=NY6BbTLZaYs), [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/), edited to loop. It isn't in this repository, only in the game.
- **Rubik typeface:** [SIL Open Font License](site/public/OFL.txt).

Unreal Engine is a trademark of Epic Games, Inc. This project isn't affiliated with Epic Games, Anthropic, Higgsfield or any hotel or place shown in it.
