"""Compare all six original complete chat turns on one runner."""
import json
import os
from pathlib import Path

out = Path('../evidence')
names = ['reference', 'loop_unrolling', 'multithreading', 'simd_programming',
         'multithreading_loop_unrolling', 'all_techniques']
rows = {}
for name in names:
    row = json.loads((out/(name+'-chat-summary.json')).read_text())
    assert row['implementation'] == name and row['completed_turn']
    assert row['source_sha'] == os.environ['GITHUB_SHA']
    assert row['original_n_predict'] == 512 and row['original_chat_source_unchanged']
    log = (out/(name+'-evaluation.log')).read_text()
    assert f'Sanity check of {name} implementation: Passed!' in log
    assert 'implementation: Fail!' not in log
    rows[name] = row
reference = rows['reference']
for row in rows.values():
    assert row['prompt'] == reference['prompt']
    row['observed_whole_turn_speedup_vs_reference'] = reference['wall_seconds_launch_to_next_prompt']/row['wall_seconds_launch_to_next_prompt']
    row['observed_decode_step_speedup_vs_reference'] = reference['decode_average_ms']/row['decode_average_ms']
summary = dict(source_sha=os.environ['GITHUB_SHA'], status='six_original_complete_chat_turns_verified',
               same_prompt=True, same_original_sampling_configuration=True,
               responses_identical=len({r['response'] for r in rows.values()}) == 1,
               decode_counts_identical=len({r['decode_profile_count'] for r in rows.values()}) == 1,
               execution_order=names, repetitions_per_implementation=1,
               timing_scope='Whole turn includes process/model initialization, prompt processing, sampling, decode and next USER prompt. Original decode profiler excludes initial prompt processing.',
               limitation='One sequential observation per implementation, no confidence interval or random-order control. Ratios are runner observations, not universal speedups; differing responses/counts must be disclosed.',
               results=rows)
(out/'chat-comparison-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
