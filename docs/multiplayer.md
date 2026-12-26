# Multiplayer

Up to eight people race each other from any mix of browsers and Macs. Empty places are filled with computer rivals.

## Who decides what

- **Your game** drives your kart and is the only judge of what happens to it: where it is, what it picks up, what hits it, when it finishes. Steering never waits for the network.
- **The host's game** does the same for the computer rivals. The first player to connect hosts the room. When the host leaves, the player who has been there longest takes over.
- **Somebody who stops answering** is not waited for. A browser freezes a game whose tab is hidden, so when nothing has come from a person for 2.5 seconds of a race, their seat is marked `away` and the host's game drives their kart. The same goes for somebody who left. If the one who went quiet is the host, the host changes first. When two or more drivers all go quiet together, the room waits 10 seconds before marking them away.
- **The room** (a Cloudflare Durable Object, one per room) passes messages on, keeps the clock, and checks sizes, rates and turns. It knows nothing about karts.

Karts are numbered by their place in the `grid` list of the `start` message, the same in every game.

## Connecting

| Request | Answer |
|---|---|
| `POST /api/rooms` `{"v":2}` | `{"code":"48213"}`: a new private room |
| `POST /api/rooms/quick?enter=1&course=1&balagan=1&sunset=0&level=1` `{"v":2}` | `{"code":"90077"}`: a public room somebody is waiting in, else a public race to enter, else a new room set up like this. Without `enter=1` a race that is on is never the answer |
| `GET /api/rooms/48213?v=2` | `{"open":true,"players":3}` or 404 |
| WebSocket `/api/rooms/48213/ws?v=2&id=<32 hex>&racer=2&name=<up to 12 letters>&enter=1` | the room |

Version 2 is required for room creation, matchmaking, lookup and sockets. Version 1 gets HTTP 426 with `{"refused":4001}` or a socket close with code 4001. Rooms saved by an earlier protocol close when restored. Release both clients and the room server together.

Codes are five digits, 10000 to 99999. `id` is a random number for this visit; the same id coming back within 20 seconds gets its seat back, marked away while a race is on, and is sent the same `start` message again. A reconnect during a public race also receives the current `grid` if the game supports mid-race entry. The room replays accepted finishes to a reconnecting driver in either mode. A returning driver who missed the end receives the results before the room update. Refusals come as a close code: 4001 old version, 4002 room full, 4003 no such room, 4004 rooms are switched off, 4005 broke a limit, 4006 the same player joined somewhere else.

`enter=1` says that the game understands a newcomer in the middle of a race (below).

The invite link is `https://tayelet.ziplyne.agency/r/48213`. A supported desktop navigation to an open room redirects to `/play/?room=48213`. Safari and link previews receive the invitation page. Phones get the demo notice with a button to share the invitation. `/play/?room=new` makes a private room.

The three web requests refuse with `{"refused":<code>}` and status 426 (old version), 404 (no such room), 503 (switched off, or too many rooms open) or 429 (too many from one address). A full room reports `open: false` on lookup and closes an attempted new socket with code 4002.

## Text messages (JSON)

From a game:

| Message | Who | Meaning |
|---|---|---|
| `{"t":"ping","c":123.4}` | anyone | answered with `{"t":"pong","c":123.4,"s":<room clock, ms>}` |
| `{"t":"me","racer":2,"name":"Noa","ready":true}` | anyone, in the lobby | any of the three |
| `{"t":"set","setup":{…}}` | host of a private room, in the lobby | new rules |
| `{"t":"go"}` | host of a private room, in the lobby | start |
| `{"t":"done","race":3,"k":1,"ms":187432,"hits":4}` | the kart's owner | it crossed the line |
| `{"t":"back"}` | a seat marked away | its game is running again: the seat stops being away. The room first sends it the newest state message it has from every other seat (the host's holds the returning player's own kart), then the `room` message, and the game takes its kart over from there |
| `{"t":"again"}` | anyone, after the race | back to the lobby; the first one moves the room there |

<a id="vehicle-ids"></a>
Racer IDs run from 0 through 21. IDs 0 through 15 retain their original meanings. The appended labels are 16 Eisenkot, 17 Netanyahu, 18 Bennett, 19 Liberman, 20 Golan and 21 Ben Gvir. The JSON `racer` field holds the full integer. Binary packets identify a grid position independently of the vehicle. Private rooms support all ten courses and up to eight seats. Public rooms use 0 through 2 and 4 through 9. Uman (3) downloads separately. A grid entry can carry a style from 0 through 63, computed as paint + 4 × scarf + 16 × plate. Missing styles default to zero.

In a public lobby the game may send a private `club` message containing a Race Club bearer token. The server resolves it once per connection. Only distinct, linked original entrants who finish count toward rating and city wins. No token belongs in a URL or a broadcast. See [the club contract](club-api.md).

`setup` is `{"course":0..9,"balagan":true,"sunset":false,"level":0..2,"field":1..8}`. `field` is the number of karts; people beyond it still get a kart.

From the room:

- `{"t":"room","code":"48213","public":false,"you":0,"host":0,"state":"lobby|race|over","setup":{…},"startsAt":0,"players":[{"seat":0,"racer":2,"name":"Noa","ready":true,"away":false}]}`: sent to everyone after every change. `startsAt` is a room clock time, 0 when nothing is planned.
- `{"t":"start","race":3,"at":<room clock, ms>,"seed":12345,"setup":{…},"grid":[{"seat":-1,"racer":4,"name":""},…]}`: the start signal is at `at`, 7.2 seconds after this is sent. Seats -1 are computer rivals and never use a racer a person picked while others are free.
- `{"t":"grid","race":3,"grid":[…]}`: somebody has entered the race and has a computer rival's kart now.
- `{"t":"done",…}`: as sent, passed to everyone else.
- `{"t":"over","race":3,"results":[{"k":1,"ms":187432,"hits":4},{"k":2,"ms":0,"hits":0}]}`: after everyone present finishes, the room allows up to 10 seconds for moving computer rivals to finish. The existing 60 second limit after the first person still applies. The room supplies final times to all players, including on reconnect. `ms` 0 did not finish, and `hits` is 0 with it.

A public room starts by itself 10 seconds after the first person arrives; with everyone in it "ready" it starts at once.

**Entering a race.** Somebody who joins a public room while its race is on takes over a computer rival's kart, from where it is. The newcomer gets the race's `start` message after the `room` message, and the others get `grid`. The seat begins `away`, so the host drives the kart until the newcomer's `back`. A race takes newcomers until 75 seconds after its start signal, as long as no human driver has finished, a rival is left, and every game in the room sent `enter=1`. An expired reservation returns its kart to the computer pool, even when eight people started. The room announces that vacancy with `grid` before reusing its seat. Matchmaking skips races with no active driver and completed races until someone requests a rematch. A direct connection can still wait for the next race.

Names are kept only in private rooms. In a public room every name is empty and the game shows the racer's own.

## Binary messages

Little endian. The room passes them to everybody else unchanged, except to seats that are away. It does so only from 5 seconds before the start signal until the race is over, and only when the race number fits and the karts belong to the sender. A kart belongs to its seat, or to the host when it is a computer rival or its seat is away or empty. Messages that fail this are dropped without a word, because they can cross a change of owner on the way. For `back`, the room keeps the newest state message of each seat in memory while a race is on.

**State**, 15 times a second: `u8 1`, `u8 race & 255`, `u16 0`, `i32 milliseconds since the start signal`, `u8 count`, 3 bytes of padding, then for each kart 40 bytes:

| Bytes | Field |
|---|---|
| `u8` | kart |
| `u8` | flags: 1 throttle, 2 brake, 4 handbrake, 8 just put back on the track, 16 finished, 32 ghost |
| `i8` | steer, -127 to 127 |
| `i8` | item held, -1 none |
| `i32` × 3 | position, millimetres |
| `i16` × 4 | rotation x y z w, × 32767 |
| `i16` × 3 | velocity, cm/s |
| `i16` | turn rate, milliradians a second |
| `u8` × 4 | boost, spin-out, shield, schug left, tenths of a second |
| `u8` × 4 | bytes 36 through 39, Smoke, Arak, Ride and Mercy remaining in tenths of a second |

The server drops state with duplicate karts, invalid held items, nonzero padding, or timestamps that go backward for that sender. Only valid state refreshes a driver's presence. A reconnect starts a new timestamp sequence when the driver takes control.

**Event** (32 bytes total): `u8 2`, `u8 race & 255`, `u16 0`, then the 28 bytes of `FItemEvent` in `Net.h`. Byte 5 of the message is the kart it belongs to. Byte 4 is the event kind (0 Use, 1 Hit, 2 Box, 3 Grab, 4 Horn, 5 Other). Byte 7 is the item ID, 0 through 21. The additions are 11 Hookah, 12 Smoke, 13 Shoko, 14 Arak, 15 Bamba, 16 Bourekas, 17 Amba, 18 Inspector, 19 Pipe, 20 Pigeons and 21 Taxi. Bytes 6 and 10 must refer to a kart on this grid or use 255 for no source or target. The five little-endian floats at offsets 12 through 28 must be finite and have absolute value at most 2²⁴. A `Hit` requires a damaging item, duration above zero and at most 10 seconds, direction −1 or 1 and outcome 0, 1 or 2. A `Grab` with `Id` 65535 means the kart drove through a shower.

## Limits, enforced by the room

8 people, 2,048 bytes a message (UTF-8 for text), 60 messages a second and 24 kB a second for each person (the host 90 and 40 kB), 10 minutes a race, 2 hours a room, 10 minutes with nobody doing anything. Pings and unchanged settings do not extend the idle deadline. An empty room closes after 30 seconds. Message and byte limits allow a three-second burst. Matchmaking holds a seat in memory for eight seconds and skips rooms within three seconds of their start or entry deadline. Lobby restarts clear these holds. The lobby allows up to 500 rooms total and 40 per address. Setting `ROOMS` to `off` stops new admissions. Existing rooms close when their updated code loads.
