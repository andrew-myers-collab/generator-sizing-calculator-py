"""Sizing math and safety text. Rule IDs match the original tool."""
import math

# Synthetic example values. Users must read their own labels.
_SAMPLE = [
    ("fridge", "Refrigerator", 700, 2200),
    ("freezer", "Freezer", 500, 2700),
    ("led", "LED lights (5 bulbs)", 50, 50),
    ("chargers", "Phone chargers", 25, 25),
    ("router", "Router", 10, 10),
    ("laptop", "Laptop", 65, 65),
    ("tv", "Television", 120, 120),
    ("fan", "Fan", 90, 90),
    ("heater", "Space heater (1500 W)", 1500, 1500),
    ("microwave", "Microwave", 1000, 1000),
    ("coffee", "Coffee maker", 900, 900),
    ("sump", "Sump pump", 800, 2400),
    ("well", "Well pump", 1000, 3000),
    ("ac", "Window air conditioner", 1200, 3600),
]

_CPSC = ("U.S. Consumer Product Safety Commission (CPSC), "
         "portable generator safety alerts")

_SAFETY = [
    ("SAFE-CO",
     "Run a portable generator outdoors only, far from doors, windows, and "
     "vents. Never run it in a garage, basement, or shed, even with the "
     "doors open. Carbon monoxide (CO) from a generator can kill within "
     "minutes.", _CPSC),
    ("SAFE-DIST",
     "Place the generator at least 20 feet from the house with the exhaust "
     "pointing away from the house.", _CPSC),
    ("SAFE-ALARM",
     "Use battery-powered or plug-in CO alarms in the home.", _CPSC),
    ("SAFE-BACKFEED",
     "Never plug a generator into a wall outlet or connect it to house "
     "wiring. This can send power back to the grid (backfeed) and kill "
     "utility workers and neighbors. Only a licensed electrician can add a "
     "code-compliant connection, and that is outside this tool.",
     "U.S. Department of Energy and local utility backfeed guidance; "
     "NFPA 70 (National Electrical Code), 2026 edition, Article 702, as the "
     "code the electrician follows"),
    ("SAFE-CORDS",
     "Connect appliances with outdoor-rated extension cords that are in good "
     "condition. Keep the generator dry. Let it cool before you refuel it. "
     "Store fuel outside living space.", _CPSC),
    ("SAFE-MEDICAL",
     "Do not depend on a generator alone for life-support or powered medical "
     "equipment. Talk to the device supplier and the utility about a backup "
     "plan.", "Device supplier and local electric utility (ask them directly)"),
]


def _is_whole(n):
    """True for a whole number (bool excluded; 10.0 counts, as in JSON)."""
    if isinstance(n, bool):
        return False
    if isinstance(n, int):
        return True
    return isinstance(n, float) and math.isfinite(n) and n.is_integer()


def _is_watts(n):
    return _is_whole(n) and 0 <= n <= 20000


def _round_half_up(x):
    return math.floor(x + 0.5)


def num(x):
    """Format a number without a trailing .0, like the original output."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)


def validate_item(item):
    """Return {'ok': bool, 'errors': [...]} using VAL001 to VAL004."""
    it = item if isinstance(item, dict) else {}
    name, running, starting, qty = (it.get(k) for k in
                                    ("name", "runningW", "startingW", "qty"))
    errors = []
    if not isinstance(name, str) or name.strip() == "":
        errors.append("VAL001 name is empty")
    if not _is_watts(running):
        errors.append("VAL002 runningW must be a whole number from 0 to 20000")
    if not _is_watts(starting):
        errors.append("VAL002 startingW must be a whole number from 0 to 20000")
    if _is_watts(running) and _is_watts(starting) and starting < running:
        errors.append("VAL003 startingW is below runningW")
    if not _is_whole(qty) or qty < 1 or qty > 20:
        errors.append("VAL004 qty must be a whole number from 1 to 20")
    return {"ok": not errors, "errors": errors}


def total_load(items):
    """LOAD001 to LOAD003. Unticked and invalid items are not counted."""
    running = surge = 0
    surge_item = None
    for it in items or []:
        if it.get("ticked") is False or not validate_item(it)["ok"]:
            continue
        running += it["runningW"] * it["qty"]
        extra = it["startingW"] - it["runningW"]
        if extra > surge:
            surge, surge_item = extra, it["name"]
    starting = running + surge
    return {"runningW": running, "startingW": starting,
            "peakW": starting, "surgeItem": surge_item}


def verdict(total, gen, headroom=0.8):
    """FIT001 to FIT004. Raise ValueError when headroom is not 0.5 to 1.0."""
    ok_type = isinstance(headroom, (int, float)) and not isinstance(headroom, bool)
    if not ok_type or not (0.5 <= headroom <= 1.0):
        raise ValueError("headroom must be from 0.5 to 1.0")
    usable = gen["ratedW"] * headroom
    margin = usable - total["runningW"]
    run_ok = total["runningW"] <= gen["ratedW"]
    start_ok = total["peakW"] <= gen["startingW"]
    reasons = []
    if total["runningW"] <= usable and start_ok:
        status = "OK"
    elif run_ok and start_ok:
        status = "TIGHT"
        reasons.append("running %s W is above usable %s W (%s%% of %s W)" % (
            num(total["runningW"]), num(usable),
            _round_half_up(headroom * 100), num(gen["ratedW"])))
    else:
        status = "TOO_SMALL"
        if not run_ok:
            reasons.append("running %s W is above %s W" % (
                num(total["runningW"]), num(gen["ratedW"])))
        if not start_ok:
            reasons.append("starting %s W is above %s W" % (
                num(total["peakW"]), num(gen["startingW"])))
    return {"status": status, "usableW": usable, "marginW": margin,
            "reasons": reasons}


def amps_at(watts, volts=120):
    """AMP001: amps rounded to 0.1."""
    return _round_half_up(watts / volts * 10) / 10


def safety_text():
    return [{"id": i, "text": t, "source": s} for i, t, s in _SAFETY]


def load_sample():
    return [{"id": i, "name": n, "runningW": r, "startingW": s, "qty": 1}
            for i, n, r, s in _SAMPLE]
