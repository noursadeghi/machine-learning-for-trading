# CME review map — 2026-12-29

Open `graph.html` for the interactive map or read `GRAPH_REPORT.md`. `scope.json` lists the 34 selected files and hashes recorded at build finalization. `extraction.json` retains raw relations; `health.json` records unresolved endpoints and graph simplification. `review-query.txt` is a saved example query.

This is a static working-tree snapshot, not an execution audit. Some sources were locally modified or untracked, including `WORKPLAN-cme-session-policy.md`; those unrelated source changes are not included in this graph commit. A clean checkout may therefore lack a source or fail source-hash verification. Hashes were recorded at build finalization, not before extraction.

## Check

From the repository root:

```sh
python3 graphify-out/verify.py
```

At publication: PASS for 34 source hashes, 966 unique nodes, 2,244 valid links, and HTML/report presence. Of those nodes, 174 are unsourced boundary/reference nodes. No notebook, model, backtest, or market-data read was performed.

## Contents and limits

Only shareable map artifacts are versioned. Local interpreter paths, build settings, caches, and manifests stay local. Actual semantic token usage was unavailable. The map is undirected; inferred links, unresolved references, and proposed policy documents cannot establish runtime enforcement.

Next review: trace session-to-label dependencies, then check current source and focused tests independently.
