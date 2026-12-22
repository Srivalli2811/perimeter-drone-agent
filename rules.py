import re, sqlite3
OBJ = {"person": r"person|man|woman|men|women|people|someone|intruder", "truck": r"truck|f-?150|pickup",
       "car": r"car|sedan|suv", "van": r"van", "motorcycle": r"motorcycle|motorbike|bike",
       "animal": r"dog|cat|cow|animal", "package": r"package|parcel|bag", "fire": r"fire|flames|smoke"}
SAMPLE = """00:01 | main gate | 30 | Man in a black hoodie standing at the gate
00:03 | main gate | 30 | Man in a black hoodie still waiting by the gate
00:20 | backyard | 28 | No people visible, empty lawn
02:10 | fence | 8 | Person climbing over the fence
09:15 | main gate | 35 | Blue Ford F150 entering through the gate
12:00 | garage | 30 | Blue Ford F150 parked at the garage
13:30 | driveway | 30 | Blue Ford F150 leaving the property
17:45 | main gate | 32 | Blue Ford F150 entering through the gate
18:20 | driveway | 30 | Unattended package on the driveway
23:50 | warehouse | 30 | Smoke rising near the warehouse"""

def mins(t): return int(t[:2]) * 60 + int(t[3:])

def analyse(text):
    rows, frames, alerts, bad, seen, entries = [], [], [], [], {}, {}
    for line in filter(str.strip, text.split("\n")):
        p = [s.strip() for s in line.split("|", 3)]
        if len(p) == 4 and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", p[0]) and re.fullmatch(r"\d+(\.\d+)?", p[2]):
            rows.append(p)
        else:
            bad.append(line)
    for time, zone, alt, desc in sorted(rows, key=lambda r: mins(r[0])):
        zone, t = zone.lower(), mins(time)
        d = re.sub(r"\b(no|without)\s+(\w+\s)?(people|persons?|one|men|vehicles?|cars?|trucks?|vans?|dogs?|animals?|packages?|bags?|smoke|fire)(\s+or\s+(people|persons?|one|men|vehicles?|cars?|trucks?|vans?|dogs?|animals?|packages?|bags?|smoke|fire))*\b", "", desc.lower())
        objs = [k for k, v in OBJ.items() if re.search(rf"\b({v})(s|es)?\b", d)]
        color = re.search(r"\b(blue|red|black|white|silver|green|grey|gray)\b", d)
        frames.append(dict(time=time, zone=zone, altitude=float(alt), description=desc, objects=", ".join(objs)))
        def add(level, msg, action):
            alerts.append(dict(time=time, zone=zone, level=level, alert=msg, action=action))
        night = t >= 1320 or t < 300
        if "fire" in objs: add("critical", "Smoke or fire", "Call fire services and verify")
        if "person" in objs:
            if re.search(r"climb|jump|break", d): add("critical", "Forced or unusual entry", "Alert the guard")
            elif night: add("high", "Person on property at night", "Turn on lights and check")
            clothes = re.search(r"(black|red|blue|white) (hoodie|shirt|jacket)", d)
            key = (zone, clothes.group() if clothes else "")
            prev = seen.get(key)
            same = prev is not None and t - prev["last"] <= 5
            first = prev["first"] if same else t
            flagged = same and prev["flagged"]
            loiter = "loiter" in d or t - first >= 2
            if loiter and not flagged: add("high", "Person loitering", f"Send the guard to {zone}")
            seen[key] = dict(first=first, last=t, flagged=flagged or loiter)
        vehicle = next((o for o in objs if o in ("truck", "car", "van", "motorcycle")), None)
        if vehicle and re.search(r"\benter", d):
            name = "Ford F150" if re.search(r"f-?150", d) else vehicle
            vid = f"{color.group()} {name}" if color else name
            entries[vid] = entries.get(vid, 0) + 1
            if entries[vid] > 1: add("notice", f"{vid} entered {entries[vid]} times today", "Check it is expected")
            elif night: add("high", f"{vid} entered at night", "Verify the driver")
        if "package" in objs and "unattended" in d: add("notice", "Unattended package", "Inspect before moving")
        if float(alt) < 10: add("notice", "Drone below 10 m", "Check the flight path")
    return dict(frames=frames, alerts=alerts, entries=entries, bad=bad)

def index(frames):
    db = sqlite3.connect(":memory:")
    db.execute("create table frames(time, zone, altitude, description, objects)")
    db.executemany("insert into frames values(:time,:zone,:altitude,:description,:objects)", frames)
    return db

def query(db, term="", start="00:00", end="23:59"):
    like = f"%{term.strip().lower().rstrip('s')}%"
    cur = db.execute("""select * from frames where time between ? and ? and
        lower(description||' '||zone||' '||objects) like ? order by time""", (start, end, like))
    names = [c[0] for c in cur.description]
    return [dict(zip(names, r)) for r in cur]