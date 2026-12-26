"""Run from run.sh. The last stdout line is the complete JSON result."""
import hashlib
import json
import math
import os
from collections import defaultdict, namedtuple
from pathlib import Path
from statistics import mean
import subprocess
import sys
import tempfile

# The bands are this game's own: what a held slide, its three rewards and a recovery should measure at its speeds
# (31.5 m/s, KartSim.h) and road widths (courses.json). Rewards come at about .81, 1.73 and 2.64 s of tight sliding and last
# .3 to 3 s. Controls are read 60 times a second, as in the game.
BASE = "799d757b64d370b788235f7ce2f16c0ce4602c0243d2dad13f49f6c9871cd27e"
# Recorded at 68e7322 with the quicker keys introduced in 24a92c8.
QUICK_KEYS = "d910bafc4ed63350d4f32af2f8f05a3b6073fed018ddc3626173f76ea516cc1c"
Frame = namedtuple("Frame", "speed slip yaw angle won boost forward")
traces = defaultdict(list)
laps = []
rows = []


def run():
    exe, survey = map(Path, sys.argv[1:])
    data = []
    names = []
    for course in json.loads(survey.read_text()):
        # Separate score so an improvement elsewhere cannot hide a regression.
        if (course["id"] == "street") != (os.getenv("HOLDOUT") == "1"):
            continue
        names.append(course["id"])
        n = len(course["x"])
        road = course.get("r") or [0]
        data.append(str(n))
        for i in range(n):
            values = [course[k][i] for k in "xyzwov"]
            values.append(int(road[int(i * (len(road)-1)/(n-1))] > .5))
            data.append(" ".join(map(str, values)))
    fingerprint = exe.with_name("simulation")
    original = exe.with_name("original-keys")
    # The driver emits the pad traces before reading any courses. With two
    # full pipes, macOS can block both processes in write() indefinitely.
    with tempfile.TemporaryFile(mode="w+", dir=exe.parent) as survey_input:
        survey_input.write("\n".join(data)+"\n")
        survey_input.seek(0)
        output = subprocess.check_output([exe, fingerprint, original], text=True, stdin=survey_input)
    for line in output.splitlines():
        key, *args = line.split()
        if key == "lap":
            seed, slide, time, touches, rub, requests, awards, along, resets = map(float, args)
            laps.append(dict(course=names[len(laps)//6], seed=int(seed), slide=bool(slide),
                             seconds=time, touches=int(touches), rubbing_s=round(rub/60, 3),
                             requests=int(requests), awards=int(awards), meters=along, resets=int(resets)))
        else:
            v, side, duration, i = map(int, args[:4])
            frame = Frame(*map(float, args[4:]))
            if not all(map(math.isfinite, frame)):
                raise ValueError("Nonfinite driving state")
            traces[key, v, side, duration].append(frame)
    if not names or len(laps) != 6*len(names):
        raise ValueError("Incomplete survey runs")
    return hashlib.sha256(fingerprint.read_bytes()).hexdigest(), hashlib.sha256(original.read_bytes()).hexdigest()


def band(x, low, high, fade):
    return max(0, 1-max(low-x, x-high, 0)/fade)


def row(name, value, target, weight, quality):
    rows.append(dict(measure=name, value=value, target=target, points=round(weight*quality, 2), maximum=weight))


def settle(frames):
    # Last excursion, so crossing zero during a fishtail doesn't qualify.
    return max([0]+[i+1 for i, f in enumerate(frames) if abs(f.slip)>3 or abs(f.yaw)>6])/60


def arc(frames):
    return sum(math.remainder(b.angle-a.angle, 360) for a,b in zip(frames, frames[1:]))*60/(len(frames)-1)


def drifting():
    starts, holds, speed, exits, arcs = [], [], [], [], []
    for v in (10,16,22,26,29):
        for side in (-1,1):
            h = traces["hold", v, side, 204]
            # [A,E] 12 input frames to bite. Signed velocity-to-body angle,
            # never the low-speed sentinel returned by SlipAngle().
            starts.append(any(all(6<=f.slip<=35 and f.forward>6 and f.yaw>0 for f in h[i:i+3]) for i in range(12)))
            steady = h[24:204]
            angles = [f.slip for f in steady]
            # [A,C] Three full seconds of visible slip with continuous turn.
            valid = all(8<=f.slip<=32 and 5<=f.yaw<=120 and f.forward>6 for f in steady)
            holds.append(valid and max(angles)-min(angles)<=12)
            speed.append(min(f.speed for f in steady)/v*100)
            exits.append(settle(h[204:]) if valid else 1.6)
            if v in (16,22,29):
                # Compare traveled arcs after the same .9 s entry, allowing
                # .35 s for the keyboard ramp. All three must stay in drift.
                branches = [h[75:114], traces["neutral",v,side,0][21:], traces["wide",v,side,54][75:]]
                tight, neutral, wide = map(arc, branches)
                good = all(5<=f.slip<=36 and f.forward>6 for b in branches for f in b)
                arcs.append(min(tight-neutral,neutral-wide) if good and -14<=wide<tight<=115 else 0)
    # A turn in only one direction cannot earn entry credit at that speed.
    paired = mean(a and b for a,b in zip(starts[::2],starts[1::2]))
    row("Entry in 0.20 s", sum(starts), "10/10 paired at 6-35 deg", 10, paired)
    row("Steady 3 s", sum(holds), "10/10 at 8-32 deg, span <=12", 12, mean(holds))
    row("Arc control, deg/s", round(min(arcs),2), "both gaps 5-45, wide >=-14", 10,
        mean(band(x,5,45,5) for x in arcs))
    # [A,E] Preserve most entry speed even at the fastest approach.
    row("Worst speed kept, %", round(min(speed),2), ">=90", 6,
        band(min(speed),90,1000,25)*mean(starts))
    row("Exit, worst s", round(max(exits),3) if all(holds) else "failed hold",
        "<=0.35 to 3 deg, 6 deg/s", 6, mean(band(x,0,.35,.45) for x in exits))
    return mean(holds), mean(starts), mean(x>=2 for x in arcs)


def rewards():
    stages, kicks, bad = [], [], False
    for side in (-1,1):
        payouts = []
        for n in (12,63,78,120,135,186,201):
            h = traces["boost",22,side,n]
            tail = h[n:]
            won = max(f.won for f in tail[:13])
            if any(f.boost>0 for f in h[:n]) or sum(f.won>0 for f in tail)>1 or tail[-1].boost>0:
                bad = True
            if n==12:
                bad |= any(f.boost>0 for f in h)
                continue
            # [B,D] Require a real held slide and prompt payout. Duration
            # alone is insufficient. Measure actual speed after release too.
            valid = all(6<=f.slip<=35 for f in h[24:n])
            payouts.append(won if valid else 0)
            gain = 100*(max(f.speed for f in tail[:61])/max(1,h[n-1].speed)-1)
            kicks.append(band(gain,6,32,6) if won and valid and min(f.speed for f in h[24:n])>=19 else 0)
        levels = []
        for a,b in zip(payouts[::2],payouts[1::2]):
            if .3<=a<=3.1 and abs(a-b)<=.055 and (not levels or a>=levels[-1]+.18):
                levels.append(a)
        stages.append(len(levels))
    # [A,C] No award for ordinary steering, free acceleration or a short tap.
    bad |= any(f.boost>0 for k,h in traces.items() if k[0] in ("launch","tap","lock") for f in h)
    row("Release stages", min(stages), "3, 0.30-3.10 s, gap >=0.18", 9, 0 if bad else min(stages)/3)
    row("Clean kicks", sum(x==1 for x in kicks), "12/12 gain 6-32% in 1 s", 6, 0 if bad else mean(kicks))
    return bad


def handling():
    taps, locks, returns = [], [], []
    for side in (-1,1):
        tap, lock = traces["tap",29,side,6], traces["lock",29,side,120]
        # [C,E] A six-frame correction moves the path less than a lane
        # over 30 m. Full lock must turn substantially without a spin.
        taps.append(tap[-1].angle)
        locks.append(25<=lock[119].angle<=120 and all(abs(f.slip)<=12 and abs(f.yaw)<110
                                                     and f.speed>=21 for f in lock[:120]))
        returns.append(settle(lock[120:]))
    row("Tap, deg", [round(x,2) for x in taps], "0.4-3 each", 4, min(band(x,.4,3,.4) for x in taps))
    row("Lock without spin", sum(locks), "2/2, 25-120 deg in 2 s", 5, mean(locks))
    row("Straighten, s", round(max(returns),3), "<=0.30", 3, mean(locks)*band(max(returns),0,.3,.5))
    # [C,E] Return to 95% of 26 m/s, aligned and stable, within one
    # short straight. Require sustained recovery after the initial impact.
    for name in ("scrape","nudge"):
        h = traces[name,26,1,0]
        t = max([0]+[i+1 for i,f in enumerate(h) if f.forward<24.7 or abs(f.slip)>4 or abs(f.yaw)>8])/60
        row(name.capitalize()+" recovery, s", round(t,3) if t<3 else ">=3", "<=1.25", 2.5, band(t,0,1.25,1.25))
    # [E] 20 m/s off the grid in a short straight, 26 to walking
    # speed before the next corner, no unrealistically instant stops.
    launch, stop = traces["launch",0,1,0], traces["stop",26,1,-1]
    for label,value,lo,hi,fade in (
        ("0 to 20 m/s, s",next(((i+1)/60 for i,f in enumerate(launch) if f.speed>=20),15),1.3,3,1.3),
        ("Top speed, m/s",mean(f.speed for f in launch[-60:]),29,33,4),
        ("26 to 2 m/s, s",next(((i+1)/60 for i,f in enumerate(stop) if f.speed<=2),4),1,2.3,1)):
        row(label,round(value,3),f"{lo}-{hi}",2,band(value,lo,hi,fade))


def courses():
    # [A,E] A useful advantage at this scale is about 1-4 s per minute.
    # Match noise seeds. Require rewards on course, penalize prolonged
    # wall riding as well as separate touches and unfinished runs.
    gains, clean, wins = [], [], []
    for a,b in zip(laps[::2],laps[1::2]):
        gain = 100*(1-b["seconds"]/a["seconds"])
        finished = max(a["seconds"],b["seconds"])<300
        if finished:
            gains.append(gain)
        valid = finished and not (a["resets"] or b["resets"]) and b["awards"] and b["requests"]
        wins.append(band(gain,1.5,7,1.5) if valid else 0)
        for lap in (a,b):
            km = max(.1,lap["meters"]/1000)
            clean.append(min(band(lap["touches"]/km,0,2,6),band(lap["rubbing_s"]/km,0,.6,2))
                         if lap["seconds"]<300 and not lap["resets"] and lap["meters"]/lap["seconds"]>=16 else 0)
    row("Paired gain, %",round(mean(gains),2) if len(gains)==len(wins) else "DNF","1.5-7 each with award",10,mean(wins))
    row("Clean runs",sum(x==1 for x in clean),f"{len(clean)}/{len(clean)}, <=2 hits + 0.6 s/km",8,mean(clean))


fingerprint, original = run()
matched = original == BASE and fingerprint == QUICK_KEYS
hold, entry, control = drifting()
bad = rewards()
handling()
courses()
assert sum(r["maximum"] for r in rows)==100
# Hard ceilings prevent easy straight-line points from masking broken play.
caps = {}
if entry<.8 or hold<.6:
    caps["unreliable slide"] = 39
if control<.5:
    caps["no usable arc control"] = 44
if bad:
    caps["unearned or lasting boost"] = 0
if any(l["seconds"]>=300 for l in laps):
    caps["unfinished course"] = 0
raw = round(sum(r["points"] for r in rows),2)
total = min([raw]+list(caps.values()))
print(f"{'Measure':24} {'Value':>16}  {'Target':32} Points   ({', '.join(dict.fromkeys(l['course'] for l in laps))})")
for r in rows:
    print(f"{r['measure']:24} {str(r['value']):>16}  {r['target']:32} {r['points']:5.2f}/{r['maximum']}")
print(f"Total {total:.2f}/100   raw {raw:.2f}   caps {caps}")
print("Original keys",original,"MATCH" if original==BASE else "CHANGED")
print("Simulation",fingerprint,"MATCH" if fingerprint==QUICK_KEYS else "CHANGED")
print(json.dumps(dict(total=total,raw=raw,caps=caps,simulation=fingerprint,original_keys=original,simulation_match=matched,
                      measures=rows,laps=laps),allow_nan=False))
sys.exit(0 if matched else 1)
