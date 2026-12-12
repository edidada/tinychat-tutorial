"""Drive one complete turn through the unchanged interactive chat executable."""
import json
import argparse
import os
import re
import selectors
import subprocess
import time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--implementation', default='all_techniques', choices=['reference', 'loop_unrolling', 'multithreading', 'simd_programming', 'multithreading_loop_unrolling', 'all_techniques'])
parser.add_argument('--evidence-prefix', default='')
args = parser.parse_args()
assert '/' not in args.evidence_prefix and '\\' not in args.evidence_prefix
out = Path('../evidence')
out.mkdir(exist_ok=True)
prompt = 'Reply with one short sentence: What is 2 plus 2?'
summary = {'source_sha': os.environ['GITHUB_SHA'], 'model': 'LLaMA_7B_2_chat',
           'quantization': 'QM_x86', 'implementation': args.implementation,
           'prompt': prompt, 'original_n_predict': 512,
           'original_chat_source_unchanged': True, 'completed_turn': False}
started = time.monotonic()
process = subprocess.Popen(['./chat'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT)
stream = selectors.DefaultSelector()
stream.register(process.stdout, selectors.EVENT_READ)
data = bytearray()
sent = False
try:
    while time.monotonic() - started < 1800:
        for key, _ in stream.select(timeout=1):
            chunk = os.read(key.fileobj.fileno(), 4096)
            if not chunk:
                raise RuntimeError(f'chat exited before completing a turn: {process.poll()}')
            data.extend(chunk)
            print(chunk.decode(errors='replace'), end='', flush=True)
        if not sent and b'USER: ' in data:
            process.stdin.write((prompt + '\n').encode())
            process.stdin.flush()
            sent = True
            summary['prompt_sent_seconds_from_launch'] = time.monotonic() - started
        if sent and data.count(b'USER: ') >= 2:
            text = data.decode(errors='replace')
            assert 'Finished!' in text and 'ASSISTANT:' in text
            response = text.split('ASSISTANT:', 1)[1].split('Section, Total time', 1)[0].strip()
            assert response, 'No generated assistant text'
            match = re.search(r'^Inference latency,\s*([\d.]+),\s*([\d.]+),\s*(\d+),', text, re.M)
            assert match, 'Original generation profiler did not report completed decoding'
            total, average, count = match.groups()
            assert float(average) > 0 and int(count) > 0
            summary.update(completed_turn=True, response=response,
                           wall_seconds_launch_to_next_prompt=time.monotonic() - started,
                           decode_total_ms=float(total), decode_average_ms=float(average),
                           decode_profile_count=int(count),
                           stop_reason='Original app returned to next USER prompt; harness terminates interactive loop')
            break
    else:
        raise TimeoutError('Original chat did not finish a turn within 1800 seconds')
finally:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    summary['interactive_process_returncode'] = process.returncode
    (out / (args.evidence_prefix+'chat-transcript.log')).write_bytes(data)
    (out / (args.evidence_prefix+'chat-summary.json')).write_text(json.dumps(summary, indent=2) + '\n')
    stream.close()
print(json.dumps(summary, indent=2))
