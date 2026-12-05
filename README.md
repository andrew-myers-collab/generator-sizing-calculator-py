# generator-sizing-calculator-py

[![ci](https://github.com/andrew-myers-collab/generator-sizing-calculator-py/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/generator-sizing-calculator-py/actions/workflows/ci.yml)

During a power outage, people guess how big a generator they need and often overload it or run it in an unsafe place. This tool adds up running and starting watts for a list of appliances, shows which generator sizes the numbers fit, and prints safety text from public sources with every result. It is a Python port of `generator-sizing-calculator` (JavaScript) with the same rules and the same numbers.

## Quick start

```
python -m gensizing demo
python -m unittest discover -s tests -t .
```

Python 3.12 or newer, standard library only. `python -m gensizing demo [appliances.json]` reads an optional appliance file and exits 2 if it is missing or invalid.

## Sample output

```
Selection: Refrigerator, Freezer, LED lights (5 bulbs), Router, Fan
Running 1350 W   Peak 3550 W (surge: Freezer)   Running 11.3 A
2000/2200 W  TOO_SMALL  starting 3550 W is above 2200 W
3500/4375 W  OK         margin 1450 W
7500/9375 W  OK         margin 4650 W
SAFETY (6 statements)
- Run a portable generator outdoors only, far from doors, windows, and vents. ...
```

## How the numbers work

- `LOAD001`: running watts = sum of `runningW * qty` over ticked items.
- `LOAD002`: surge rule. The tool takes the single largest extra start load, `max(startingW - runningW)` per unit. Starting watts = running watts + that surge. This is a planning simplification, not a measurement.
- `LOAD003`: peak watts = starting watts from `LOAD002`.
- `FIT001`: usable watts = rated watts * headroom. Headroom is 0.5 to 1.0. The default 0.8 is a conservative planning choice, not a published limit.
- `FIT002`: `OK` when running <= usable and peak <= generator starting watts.
- `FIT003`: `TIGHT` when running <= rated and peak <= starting watts, but running > usable.
- `FIT004`: `TOO_SMALL` otherwise. The reasons list the failed value with numbers. Margin = usable - running and can be negative.
- `AMP001`: amps = watts / volts at 120 V, rounded to 0.1.
- `VAL001` to `VAL004`: name, watts range, starting >= running, quantity 1 to 20. Invalid items are never counted.

## Safety

The demo prints six safety statements with their sources. This tool gives no wiring instructions. The statements cover: run a generator outdoors only, away from doors, windows, and vents (CO can kill within minutes); keep it 20 feet from the house; use CO alarms; never plug it into a wall outlet or house wiring (backfeed risk; only a licensed electrician can add a code-compliant connection, and that is outside this tool); use outdoor-rated cords, keep it dry, cool it before refueling, store fuel outside living space; do not depend on a generator alone for life-support or powered medical equipment. Sources: U.S. Consumer Product Safety Commission (CPSC) portable generator safety alerts; U.S. Department of Energy and local utility guidance; NFPA 70 (National Electrical Code), 2026 edition, Article 702, named only as the code the electrician follows. The tool quotes no code text.

The wording was written from the author's knowledge of these public sources and was not re-checked against the live CPSC, DOE, or utility pages at build time. Check the current pages before you rely on it.

## Design notes

- `gensizing/sizing.py` holds the pure functions: `validate_item`, `total_load`, `verdict`, `amps_at`, `safety_text`, `load_sample`. Report fields keep the original names (`runningW`, `peakW`, `surgeItem`, `usableW`, `marginW`).
- `gensizing/__main__.py` is the command line. Only `demo` exists, as in the original.
- Round-half-up is explicit (`floor(x + 0.5)`) to match JavaScript `Math.round`. Whole-number floats print without `.0`.
- `verdict` raises `ValueError` for a bad headroom (the original raises `RangeError`).
- Golden tests in `golden/` compare the port with results of the original.

## Differences from the original

- Left out: `index.html` (the browser page) and the UMD wrapper.
- The original library has no JSON report. The golden files hold the function results of the original (see `golden/README.md`).
- Error text for an unreadable sample file comes from Python, not Node. The exit code (2) is the same.
- The port adds a usage check: an unknown command or option exits 2.
- Every rule (`LOAD001` to `LOAD003`, `FIT001` to `FIT004`, `AMP001`, `VAL001` to `VAL004`) is ported.

## Limits

- Watts are example values. Read your own labels.
- The surge rule is simple. Real start loads overlap in ways this tool does not model.
- The tool does not check any circuit, cord, or breaker.
- Out of scope: any wiring, panel, or connection guidance; cord sizing; run time; costs; purchase advice; 240 V loads beyond a watt entry; solar or battery systems.
- The tool does not claim to follow any standard. The result states what the numbers show.

All data is synthetic.

## License

MIT. See [LICENSE](LICENSE).
