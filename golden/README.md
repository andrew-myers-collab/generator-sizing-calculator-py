# Golden files

Made by running the original `generator-sizing-calculator` (JavaScript) on synthetic data.
The original has no JSON report, so each `<case>.expected.json` holds the results of its
functions (`validateItem`, `totalLoad`, `verdict`, `ampsAt`, `safetyText`) for the inputs in
`<case>.input.json`. `demo.expected.txt` is the output of `node demo.js`.

Cases: `clean` (demo selection), `defects` (planted invalid and unticked items),
`edge_empty`, `edge_tight` (TIGHT, headroom 0.5 and 1.0, 240 V), `edge_small`
(TOO_SMALL), `edge_headroom_bad` (headroom out of range gives an error).
A `headroom` of `null` means the default of 0.8.
