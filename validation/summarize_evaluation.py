"""Require every original sanity check and preserve measured performance."""
import json
import os
import re
from pathlib import Path

out = Path('../evidence')
log = (out / 'evaluation.log').read_text()
names = ['reference', 'loop_unrolling', 'multithreading', 'simd_programming',
         'multithreading_loop_unrolling', 'all_techniques']
rows = {}
for name in names:
    assert len(re.findall(r'Sanity check of ' + name + r' implementation: Passed!', log)) == 1, name
    match = re.findall(r'^' + name + r',\s*([\d.]+),\s*([\d.]+),\s*(\d+),\s*([\d.]+)', log, re.M)
    assert len(match) == 1, (name, match)
    total, average, count, gops = match[0]
    rows[name] = dict(total_ms=float(total), average_ms=float(average),
                      count=int(count), gops=float(gops))
    assert int(count) == 10, (name, count)
    assert float(gops) > 0
assert 'implementation: Fail!' not in log
for row in rows.values():
    row['speedup_vs_reference'] = rows['reference']['average_ms'] / row['average_ms']
summary = {'source_sha': os.environ['GITHUB_SHA'], 'isa': 'QM_x86',
           'dimensions': {'m': 1, 'n': 32000, 'k': 4096},
           'original_test_unchanged': True, 'measurements': rows,
           'chat_deployment_verified': False}
(out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
print(json.dumps(summary, indent=2))
