# Tayelet Racer | December 24, 2026

Starting revision 5716925, browser and Mac 1.3.0. Released as 1.4.0 on December 25, 2026. Preserve the original four courses, Hebrew, both race modes, private links, keyboard layouts, controller labels and Show Controls preference. Target a quick first finish and another attempt tomorrow. The first in-house campaign promotes baba. There are no paid placements or player charges.

## Tel Aviv vs Jerusalem

The second build expands the original four courses to ten. See the [route and Blender notes](../scripts/race/cities/README.md), [mobile build guide](../mobile/README.md), [competition contract](club-api.md) and [player decisions](player-requests.md). The first playtest documents the earlier four-course milestone. The [expansion report](Tayelet-Racer-expansion.docx) supersedes its backlog.

1. Test the original field and all six additions with eight drivers each. Match every delayed pickup and hit. Check zero events across the 780 to 970 meter Kotel section. Run `python3 scripts/race/check_field.py "$FIELD_LOGS"` with ten course logs.
2. Exercise three independent Mac games with five computer rivals. A finish counts only when all three tables match and all eight times are positive. Test dropped links, jitter and reconnects after the last human finishes. Keep the race server isolated from local asset reloads during measurement.
3. Check linked profiles, standings, ghost uploads, weekly competition, office membership, sponsor metrics and quotas against the local Worker and SQLite fixtures. Never send an external invitation during testing.
4. Check both browser texture packages, the native Mac game, mobile builds and offline sprint simulations. Separate measured rendering times from simulated frame times. The browser combines a small sprint, a full game with streamed city data and a deferred Uman download. The six new worlds are assembled at runtime from shared materials and Blender geometry.

### Jaffa Gate and the Kotel

The [Old City build notes](../scripts/race/cities/README.md#jerusalem-architecture)
describe the current route and 31 reproducible Unreal cameras. The gate turns
into the hotel square before the market. Stepped storefronts flank the smooth
racing surface. The plaza has 97 worshippers in 20 animated groups. The flag
over the dome is a fictional addition.

The six expansion courses passed the mesh and clearance checks. Jerusalem
measured 597,142 triangles in 58 chunks including tree proxies. The packaged
Mac game loaded 698 scenery instances in 16 batches. In an eight-driver race
all eight finished with no resets or falls. The delayed replay matched 216
of 216 events. The Kotel section logged 4,129 simulation steps without item
events. This was a fixed-step simulation, so the timing table below remains
specific to the earlier build.

### Earlier Jerusalem detail pass

The earlier offline mesh check measured 443,555 triangles in 16 chunks for Jerusalem,
including tree proxies. It passed the sampled clearance and winding checks. The
packaged Mac game logged 711 instances in 16 batches of people and trees. These
counts measure different parts of the scene. Neither is a Tel Aviv fidelity score.

All eight racers finished Jerusalem without resets or falls. The local delayed
playback check matched 240 of 240 events. The quiet zone recorded 4,155 steps
without item events. The Mac package matched the development binary. The BC and
ASTC browser packages passed the stage checks and all seven loading and touch
tests. The isolated browser exposed no WebGPU adapter, so the browser race below
predates this detail pass.

The following 1280 × 720 Low races used the packaged Mac development game, racer
13, real time and no screenshot capture. Both finished with zero resets and falls.

| Run on the shared 18-core Mac | Median | 95th percentile | 99th percentile |
| --- | ---: | ---: | ---: |
| During browser compilation, load average reached 79 | 24.24 ms | 147.81 ms | 280.90 ms |
| After packaging, load average 48 to 57 | 16.83 ms | 30.76 ms | 84.28 ms |

The second run met the 40 ms threshold for 30 fps on Low and missed the 22 ms
threshold for 60 fps. Other workloads were active in both samples. Neither run
isolates the effect of the extra geometry.

### Local results for the expansion before the Jerusalem detail pass

The ten-course solo field finished 80 of 80 with zero resets or falls and 3,714 of 3,714 delayed events matched. Jerusalem recorded 4,155 simulation steps in the quiet section with no item events. In the online sweep, every course returned eight matching positive times to all three clients. The three courses with raised lanes ran again on the later build. See the report for course-level figures and which runs used fixed clocks.

The browser electric bike finished Jerusalem eighth in 1:35.42. Replay ran and the personal best persisted after reload. The browser sprint finished fourth in 45.80 seconds. The two clocks stay separate. Android and unsigned iOS builds packaged identical 304,170-byte sprints. No phone or simulator was used.

Stage both clients together with protocol v2 rooms and the Club v3 SQLite Durable Object addition. The configuration is in source only. The release scan found only two warnings for the same stock font import path across texture variants. Test results establish local behavior only.

## Original evidence and priorities

Research checked November and December 2026 and the underlying design references. The earlier launch snapshot had 405 finish events from 907 starts (44.7%), including 85 from 123 online starts that day. Events can include retries, testing and multiple devices. Do not infer retention or a causal effect from those ratios. Measure human completion separately after release.

1. Protect the 120 Hz local simulation. Shorten keyboard response without amplifying tiny stick drift. Reduce sustained rubbing, camera impulses and sudden body movement. Keep the three drift rewards. Avoid free jumps on the narrow ramps where an airborne shortcut can bypass a fence. Make full coolers available to trailing drivers faster.
2. Keep one public queue and code-based private rooms. Exercise the eight-seat fill, join-in-progress, authority transfer, stale messages and eventual exit. Bound reconnects. Never allow a new protocol to misinterpret items. Ship client and server together when authorized.
3. Add rear hookah smoke, a separate smokescreen, shoko and Arak. Each needs a recognizable silhouette or HUD graphic, feedback, counterplay, finite lifetime, bot decision and the same ownership path online. Add a lime-green scooter as a selectable rider pairing. Keep the temporary autopilot distinct.
4. Save personal records per course and mode, surface a daily course challenge and recognize repeat finishes. Keep first entry free of sign-up and use the existing share card. Prevent mid-race takeovers from setting records.
5. Use local, replaceable roadside spots, an outside-race contact and a lightweight touch path. Show recovery from slow or failed loading. Verify both formats, offline races, network faults and human-facing layouts.
6. Build Jerusalem from surveyed landmarks and elevation samples. Keep prayer areas outside play. Use marked jump pads and an elevated shortcut with a continuous recovery surface.

## First milestone comparison

| Reference | Existing game | Decision |
|---|---|---|
| Mario Kart race series, configurable VS, local and online multiplayer | Single course races, private rules, public race | Keep the population in one queue. Daily course before cups, split screen or elimination |
| Time trials, ghosts, medals | Finish order, timer, photo | Save comparable full-run bests. Avoid global rankings until times can be validated |
| Weighted items, shields, coins, assists, drifting, tricks | Position weights, Krembo, chickpeas, auto rescue, three drift stages | Faster restock, meaningful counters and input response. Skip double inventory and additional buttons |
| Karts, bikes, unlocks | Paired driver and kart | Add a scooter with a handling tradeoff. Reward mastery without stats for sale |
| Battle, free roam, rail and wall riding, shortcuts, rewind, weather | Linear real streets, traffic, sunset | Skip separate modes, content-heavy traversal and online rewind |
| Rocket League | Fixed steps, prediction, boost, rematch | Preserve local authority and transferable skill. Expose bad connections, smooth corrections and let records drive replay |
| Trackmania | Four routes | Rotate a shared target by UTC day without splitting matchmaking |

Sources: [Nintendo modes and movement](https://www.nintendo.com/us/whatsnew/3-2-1-go-mario-kart-world-is-here-and-available-only-on-nintendo-switch-2/), [Rocket League training and personal records](https://www.rocketleague.com/news/rocket-league-season-25-celebrates-the-legends?lang=en), [connection indicators](https://www.rocketleague.com/news/tournaments-update-connection-quality-indicators?lang=en), [Track of the Day](https://doc.trackmania.com/play/what-is-totd/), [player motivation and competence](https://selfdeterminationtheory.org/player-experience-of-needs-satisfaction-pens/). These are design references. Test the retention hypothesis with real cohorts.

## Measurement plan

Use the same Mac, settings, four routes, eight seats and default Balagan. Fixed-clock runs measure completion and recoveries only. Target 32/32 with at most one reset per driver. Compare contact counts and time spread. Target 60 fps with rendered p95 under 22 ms, or 30 with p95 under 40 ms on low. Local cold ready under 30 s, repeat under 5 s, 50% of available high-speed keyboard steer within 150 ms, no lost control or inconsistent results at 180 ms RTT with jitter, return within 20 s of interruption. Target human completion above 60% and compare next-day return with same-day acquisition source after a release. No marketing claims from bot runs.

## Budget ledger

Hard cap $50 incremental spend. Research through included tools and read-only X $0. Local code, art, audio, Unreal, browser and Worker testing $0. No paid model API, external asset purchase, production load, ad integration or deploy. Running total $0. Keep the remaining $50 uncommitted.

## Four-course baseline results and limits

See the [playtest report](Tayelet-Racer-playtest.docx) for the course table and the [X request ledger](player-requests.md) for individual decisions. All four courses finished with eight automated drivers in each solo field. Three automated Mac game clients and five bots then agreed on all four results with one jittery link. A final optimized Uman race dropped that link after 19 seconds and reconnected it about 0.28 seconds later. All eight finished, with no resets by the three clients. The earlier development runs emitted position traces. The optimized executable records final results only.

The local browser race used the development build. The optimized browser package opened its menu and passed both the release validator and a cached stylesheet test. An unattended preview timed out waiting for the render thread after 120 seconds. A retry waited at the first frame until the preview rendered. A fresh origin with active rendering reached Play at 4.60 seconds after transferring 202 MB locally, then 3.66 seconds cached. The final cover layout change produced a 4.13 second cached launch. Treat those as local observations. Downloading 202 MB at 10 Mbps alone would take about 162 seconds. Keep the retry and share options, and measure real startup abandonment before buying traffic.

The room suite passed 26 tests. Six input and loader tests passed. The site, live-room invitation HTML and game loader each passed four layout sizes with warnings, including contrast over artwork. One earlier combined run missed two short timers under CPU load. Both passed in isolation with unchanged assertions. No physical phone, controller, WAN, weaker machine, Safari, Firefox or separate Edge run was made. The audio cues reuse original game sounds. Listening quality and subjective comfort on other screens are unverified.

### Reproduce the checks

Run from the project root. Use a new output directory for each online run. For the expansion, supply all ten course logs. The example needs a local room Worker on 8879 and a local browser build on 8897. Start the proxy as a managed service and stop it after the test. Its first connection drops once. The client with racer ID 9 uses Lime.

```sh
node --test scripts/web/test/touch.test.mjs
WASM_STAGE="$HOME/Library/Caches/tayelet-racer/web/out/Wasm" node --test scripts/web/test/stage.test.mjs
clang++ -std=c++17 -O2 -Iscripts/race/feel -Iunreal/Source/TayeletRacer/Race -include KartSim.cpp -include Hands.cpp scripts/race/feel/response.cpp -o "$OUT/response"
"$OUT/response"
python3 scripts/race/check_field.py "$FIELD_LOGS"
agent-resource-control start --name tayelet-jitter --kind service --log "$OUT/proxy.log" -- node scripts/web/test/race-proxy.mjs 8898 8897 8879 90 19
python3 scripts/race/online.py "$OUT/online" uman --proxy 8898 --binary "$GAME_BINARY"
```

`FIELD_LOGS` contains one Unreal log per course named boardwalk.log, street.log, mixed.log and uman.log from full `-RaceAuto=<course> -RaceEcho` runs. Use a development executable for the position comparison. `GAME_BINARY` names the executable inside the app bundle. `OUT` is an existing scratch directory. Use `agent-resource-control stop` with the exact ID returned by start.

## Sponsorship

Unreal and Quick Race use six stations at 10%, 25.8%, 41.6%, 57.4%, 73.2% and 89% of each course. Slots 0, 3 and 4 carry the offline baba artwork. Slots 1, 2 and 5 are blank. Jerusalem omits slots 0 and 2 and hides all boards from Jaffa Gate through the shops (0 to 266 survey meters) and at the Kotel (780 to 970 meters). This leaves two baba boards and two blank boards there. Quick Race scales those distances to the sprint and places the signpost on the outside of bends.

Unreal places the entire sign beyond the barrier in the 3D scene. A passing driver can see it from an angle or lose sight of it behind a building. The sign never moves to stay in the camera frame. Run `python3 scripts/race/feel/check_boards.py "$SCRATCH"` with NumPy and Clang to check all 58 footprints against the survey, including other parts of the route on tight bends. The minimum sampled clearance from the driving surface was 0.759 m. In Quick Race, the projected frame and footing stay beyond the painted shoulder. Run `node --test scripts/web/quick/billboards.test.mjs` to check both sides of the road and the mix of artwork on every course.

Unreal bookings live in `unreal/Source/TayeletRacer/Race/RaceSeries.h`. Select a course, inclusive UTC day numbers and six board bits. Bit zero also controls the menu credit, with daily or race night copy when enabled. The first active match replaces that slot's default face outside protected stretches. No paid booking is active. Unreal estimates time in view from recent rendering and screen bounds for baba and partner boards. This does not verify that a person saw the ad. Quick Race uses local artwork without exposure reporting.

A custom ride uses the material palette in `Kart.cpp` and scarf colors in `RideArt.h`. A commissioned course starts with the survey and geometry checks above. Both require a new build. The Race Club inquiry form collects a brief for the player to copy and send.

Sell a named course and date range at a flat fee, with approved local creative and a sample drive. No personalized inventory. Report starts and finishes separately from exposures. Only offer viewable CPM after measuring on-screen area, angle, visibility, duration, occlusion, invalid traffic and deduplication independently. See [IAB gaming guidance](https://www.iab.com/wp-content/uploads/2024/03/IAB_Creative_Guidelines_Best_Practices_Advertising_Gaming_March_2024.pdf). Test private office race nights and sponsor-funded challenges first. Later consider cosmetic liveries and commissioned courses. Clear art, music and likeness rights before selling. Never interrupt a race or sell a performance advantage.
