"""Command line: python -m gensizing demo [appliances.json]"""
import json
import sys
from pathlib import Path

from .sizing import (amps_at, num, safety_text, total_load, validate_item,
                     verdict)

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
PICK = ["fridge", "freezer", "led", "router", "fan"]


def _load_items(path):
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(items, list):
        raise ValueError("not a list")
    for i, it in enumerate(items):
        v = validate_item(it)
        if not v["ok"]:
            raise ValueError("item %d: %s" % (i, "; ".join(v["errors"])))
    return items


def demo(path):
    """Print the demo report. Return the exit code."""
    try:
        items = _load_items(path)
    except (OSError, ValueError) as e:  # JSONDecodeError is a ValueError
        print("Bad sample file: %s" % e, file=sys.stderr)
        return 2
    gens = json.loads((SAMPLES / "generators.json").read_text(encoding="utf-8"))
    chosen = [it for it in items if it.get("id") in PICK]
    print("Selection: " + ", ".join(it["name"] for it in chosen))
    t = total_load(chosen)
    print("Running %s W   Peak %s W (surge: %s)   Running %s A" % (
        t["runningW"], t["peakW"], t["surgeItem"], num(amps_at(t["runningW"]))))
    for g in gens:
        v = verdict(t, g)
        label = "%s/%s W" % (g["ratedW"], g["startingW"])
        note = ("; ".join(v["reasons"]) if v["status"] == "TOO_SMALL"
                else "margin %s W" % num(v["marginW"]))
        print(label.ljust(13) + v["status"].ljust(10) + " " + note)
    safety = safety_text()
    print("SAFETY (%d statements)" % len(safety))
    for s in safety:
        print("- %s [%s]" % (s["text"], s["source"]))
    return 0


def main(argv):
    if not argv or argv[0] != "demo" or len(argv) > 2:
        print("usage: python -m gensizing demo [appliances.json]", file=sys.stderr)
        return 2
    return demo(argv[1] if len(argv) == 2 else SAMPLES / "appliances.json")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
