# Race club API

JSON under `/api/club`. Authenticated requests send `Authorization: Bearer TOKEN`. Never put a token, device code or office invite in a URL. POST JSON objects, up to 32 KiB. Errors return `{error:string}` with HTTP 400, 401, 403, 404, 405, 409, 413, 429 or 503. Play continues offline on failure.

## Player and devices

* POST /guest {} without auth returns {token,id,name}. Store token privately on this device. IDs are public lowercase hex, 16 characters. Tokens are 64 lowercase hex characters.
* GET /me with auth returns {id,name,xp,rating,races,ranked,team,friends,offices,bests}. team is "tlv", "jerusalem" or null. friends is an array of {id,name}. offices is an array of {id,name,course,items}. bests is an array of time rows (below).
* POST /profile {name?,team?} returns the updated /me. Use 1 to 16 letters, digits, spaces or underscores. POST /friend {id,remove?:boolean} follows a public player ID or removes it, returns /me.
* POST /link {} on the old device returns {code,expires} (Unix milliseconds). POST /claim {code} without auth on the new device returns the same shape as /guest with a new token. One use, five minutes. POST /logout {} revokes the current device and returns {ok:true}.

## A race

* POST /start {run,course,racer,items,challenge?,office?} with auth near the starting signal returns {run}. Generate a fresh opaque run ID per race (8 to 64 ASCII letters, digits, underscores or hyphens, UUID works). One active run per player. Course 0 to 9, racer 0 to 21 (see [vehicle IDs](multiplayer.md#vehicle-ids)) and items is a boolean (Balagan on/off). Optional challenge and office are IDs, must match course and items. Only start complete races, never a late join, practice or replay.
* POST /finish {run,course,racer,items,ms,place,ghost?,visibleMs?} with auth returns {challenge,xp,rating,best,beat}. challenge is the new public share ID for /club/?challenge=ID, best is the player's best ms, beat is boolean or null. Integer ms 15000 to 600000, place 1 to 16. Send immediately after crossing. Optional visibleMs is measured time the demo placement was visible, 0 to ms. Omit when unknown.
* Optional ghost is an array of 3 to 512 [tMs,alongMetres,sideMetres] triples, increasing integer tMs from near start to near finish, within 5 seconds of each end. Use finite coordinates, absolute side <= 100, sample from the grid to the finish. The first sample can lead the grid by up to 100 meters plus 55 meters per second elapsed. Between samples, forward travel may reach 65 meters per second plus 30 meters. The last point must be within 35 meters of the finish, allowing another 55 meters per second of unsampled time before the line. Omit or send [] if unavailable.
* Public GET /challenge/ID returns {challenge,id,name,course,racer,items,ms,ghost}, with [] for no recording. Challenges expire after seven days or earlier at capacity.
* Public GET /board?course=0&items=1&scope=all returns {rows,teams}. Use items=0 or 1, scope all, week (Monday UTC), friends (auth, includes self) or ranked. Time rows are {id,name,course,racer,items,ms,challenge}, challenge nullable. Ranked rows are {id,name,rating,ranked} across courses. teams is {tlv,jerusalem}, each a count of ranked wins.

## Private office events

Authenticated POST /office {name,course,items} creates a tournament and returns {id,name,course,items,code}. Share code privately. POST /join {code} returns {id,name,course,items}. Member GET /office/ID returns {id,name,course,items,rows} with time rows. Only explicitly entered runs count. Office membership and standings are private. Individual times and share IDs use the normal public rules.

## Server integration

Import from site/src/club.ts. Use `await clubIdentity(env, token)` for a bearer supplied privately at room entry (returns player ID or null). Keep that ID on the server only. Call `await rankRace(env, key, startedAt, results, course)` once when a public race ends. key is a unique stable string per race, max 128 characters. startedAt is the server start time in epoch milliseconds. results is an array of {id:string,ms:number,late:boolean} for authenticated human finishers only, with late derived from the server's original grid. Never accept IDs from clients for ranking. No HTTP route awards rating.

POST /inquiry {} with auth counts an inquiry copy request at most once against the current completed run, within 24 hours of starting it. The service stores no proposal text. It cannot establish that a message was sent.

GET /stats/club uses the existing Access gate. It returns {courses:[{course,starts,finishes,visibleRuns,visibleMs}],contacts:[{course,inquiries}],passes:[{course,runs}]} for demo placements. A matched run requires at least one second of reported visibility and a continuous second of samples in a sign approach, 14 to 82 meters before the sign. Gaps above 600 ms break the sequence. The two intervals need not be simultaneous. Both signals originate on the device. These counts cannot establish human attention or support impression billing.

## Scoring and limits

The service checks elapsed time against the start it recorded. Solo submissions allow up to three seconds of network skew and up to sixty extra seconds for countdown, pauses and delivery. Ranked rooms allow 3.5 seconds of skew. Retrying a start must match the saved tournament and challenge target time. Challenges with identical times on the same course and mode share that target. A run must cover the surveyed course length minus 100 meters at no more than 55 m/s on average. Send a fresh start at least five seconds after the last one. Resending the same finish before the next start returns its receipt. A successful finish grants 10 Club XP once. Linking restores at least 100 garage XP per accepted run, capped at the last unlock (750). The larger local value wins. Local bonuses, outfit selections, ghost files and Quick Race records stay on each device. Claims of place, rating and XP cannot increase it. These checks reject implausible submissions but cannot establish that a human drove a client simulation.

Rank starts at 1000. At least two distinct eligible finishers are required. The server averages pairwise Elo changes with K = 32, splitting tied results. An outright winner earns one win for their selected city. The room submits at most eight finishers within twelve minutes of the signal. Race keys deduplicate throughout that window. Expired keys are pruned on later results.

One SQLite Durable Object serves the club. Set CLUB_ENABLED to off and deploy to stop admission. The Worker limits public traffic to 240 requests per address per minute. The object admits at most 1,200 commands per minute and 100,000 per UTC day across HTTP, room calls and reports. At most 2,000 guests per UTC day, 50,000 players total and 5,000 offices total. At capacity, creation fails with 429. No retries, scheduled tasks or per-player objects. Rejected requests can still incur Worker and storage costs. These quotas do not cap the provider bill.

Each account has up to eight active devices, one outstanding link, 50 friends, eight offices and one current race. The ninth device retires the oldest session. Codes are 16 hex characters and only their digest is stored. Offices admit up to 128 members. Boards show the first 50 entries. Each course and mode keeps one lifetime best and one weekly slot per player. At most 10,000 challenge recordings are stored. The oldest is replaced when full. Expired shares stop resolving after seven days even if their storage has yet to be reused.
