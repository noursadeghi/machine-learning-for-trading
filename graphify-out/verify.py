"""Verify generated map integrity and detect source drift; does not execute source."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]; out=root/'graphify-out'
g=json.loads((out/'graph.json').read_text()); raw=json.loads((out/'extraction.json').read_text()); s=json.loads((out/'scope.json').read_text())
ids={n['id'] for n in g['nodes']};assert len(ids)==len(g['nodes'])
links=g.get('links',g.get('edges',[]));assert all(e['source'] in ids and e['target'] in ids for e in links)
assert all(hashlib.sha256((root/f).read_bytes()).hexdigest()==h for f,h in s['source_sha256'].items()),'source drift since build'
assert '<html' in (out/'graph.html').read_text().lower()
assert 'Token usage' in (out/'GRAPH_REPORT.md').read_text()
sourced=sum(bool(n.get('source_file')) for n in g['nodes']); print(f'PASS: {len(s["files"])} source hashes unchanged; {len(ids)} unique nodes ({sourced} with source paths, {len(ids)-sourced} unsourced boundary/reference nodes); {len(links)} valid graph links; HTML/report present.')
print(f'Raw extraction retained: {len(raw["nodes"])} nodes, {len(raw["edges"])} edges. See health.json for extraction warnings.')
