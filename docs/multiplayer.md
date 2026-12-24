# Multiplayer

Up to eight people race each other from any mix of browsers and Macs. Empty places are filled with computer rivals.

## Who decides what

- **Your game** drives your kart and is the only judge of what happens to it: where it is, what it picks up, what hits it, when it finishes. Steering never waits for the network.
- **The host's game** does the same for the computer rivals. The host is whoever made the room. When the host leaves, the player who has been there longest takes over.
- **Somebody who stops answering** is not waited for. A browser freezes a game whose tab is hidden, so when nothing has come from a person for 2.5 seconds of a race, their seat is marked `away` and the host's game drives their kart. The same goes for somebody who left. If the one who went quiet is the host, the host changes first. When everybody goes quiet at the same moment, the line or the room stood still, so nobody is marked away until that has lasted 10 seconds.
- **The room** (a Cloudflare Durable Object, one per room) passes messages on, keeps the clock, and checks sizes, rates and turns. It knows nothing about karts.

Karts are numbered by their place in the `grid` list of the `start` message, the same in every game.

## Connecting

| Request | Answer |
|---|---|
| `POST /api/rooms` `{"v":1}` | `{"code":"48213"}`: a new private room |
| `POST /api/rooms/quick?enter=1&course=1&balagan=1&sunset=0&level=1` `{"v":1}` | `{"code":"90077"}`: a public room somebody is waiting in, else a public race to enter, else a new room set up like this. Without `enter=1` a race that is on is never the answer |
| `GET /api/rooms/48213?v=1` | `{"open":true,"players":3}` or 404 |
| WebSocket `/api/rooms/48213/ws?v=1&id=<32 hex>&racer=2&name=<up to 12 letters>&enter=1` | the room |

Codes are five digits, 10000 to 99999. `id` is a random number for this visit; the same id coming back within 20 seconds gets its seat back, marked away while a race is on, and is sent the same `start` message again. Refusals come as a close code: 4001 old version, 4002 room full, 4003 no such room, 4004 rooms are switched off, 4005 broke a limit, 4006 the same player joined somewhere else.

`enter=1` says that the game understands a newcomer in the middle of a race (below).

The invite link is `https://tayelet.ziplyne.agency/r/48213`. It leads to `/play/?room=48213`. `/play/?room=new` makes a private room.

The three web requests refuse with `{"refused":<code>}` and status 426 (old version), 409 (full), 404 (no such room), 503 (switched off, or too many rooms open) or 429 (too many from one address).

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

`setup` is `{"course":0..3,"balagan":true,"sunset":false,"level":0..2,"field":1..8}`. `field` is the number of karts; people beyond it still get a kart.

From the room:

- `{"t":"room","code":"48213","public":false,"you":0,"host":0,"state":"lobby|race|over","setup":{…},"startsAt":0,"players":[{"seat":0,"racer":2,"name":"Noa","ready":true,"away":false}]}`: sent to everyone after every change. `startsAt` is a room clock time, 0 when nothing is planned.
- `{"t":"start","race":3,"at":<room clock, ms>,"seed":12345,"setup":{…},"grid":[{"seat":-1,"racer":4,"name":""},…]}`: the start signal is at `at`, 7.2 seconds after this is sent. Seats -1 are computer rivals and never use a racer a person picked while others are free.
- `{"t":"grid","race":3,"grid":[…]}`: somebody has entered the race and has a computer rival's kart now.
- `{"t":"done",…}`: as sent, passed to everyone else.
- `{"t":"over","race":3,"results":[{"k":1,"ms":187432,"hits":4},{"k":2,"ms":0,"hits":0}]}`: every person who is still there and not away has finished, or 60 seconds after the first person finished. `ms` 0 did not finish, and `hits` is 0 with it.

A public room starts by itself 10 seconds after the first person arrives; with everyone in it "ready" it starts at once.

**Entering a race.** Somebody who joins a public room while its race is on takes over a computer rival's kart, from where it is. The newcomer gets the race's `start` message after the `room` message, and the others get `grid`. The seat begins `away`, so the host drives the kart until the newcomer's `back`. A race takes newcomers until 75 seconds after its start signal, as long as nobody has finished, a rival is left, and every game in the room sent `enter=1`. After that they get another room.

Names are kept only in private rooms. In a public room every name is empty and the game shows the racer's own.

## Binary messages

Little endian. The room passes them to everybody else unchanged, except to seats that are away. It does so only from 5 seconds before the start signal until the race is over, and only when the race number fits and the karts belong to the sender. A kart belongs to its seat, or to the host when it is a computer rival or its seat is away or empty. Messages that fail this are dropped without a word, because they can cross a change of owner on the way. For `back`, the room keeps the newest state message of each seat in memory while a race is on.

**State**, 15 times a second: `u8 1`, `u8 race & 255`, `u16 0`, `i32 milliseconds since the start signal`, `u8 count`, 3 bytes of padding, then for each kart 36 bytes:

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

**Event**: `u8 2`, `u8 race & 255`, `u16 0`, then the 28 bytes of `FItemEvent` in `Net.h`. Byte 5 of the message is the kart it belongs to. A `Grab` with `Id` 65535 means the kart drove through a shower.

## Limits, enforced by the room

8 people, 2,048 bytes a message, 60 messages a second and 24 kB a second for each person (the host 90 and 40 kB), 10 minutes a race, 2 hours a room, 10 minutes with nobody doing anything. An empty room closes after 30 seconds. `ROOMS` set to `off` in `wrangler.jsonc` closes all of it at once.
