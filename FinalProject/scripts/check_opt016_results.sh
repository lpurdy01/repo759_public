#!/bin/bash
# Script to check opt016 job results and update proposal when job finishes.
# Run this when job 86f42fc87547 (Slurm 233513) or fc809d8e5450 (Slurm 233729) completes.

GATEWAY="http://localhost:8080"
MAIN_JOB="86f42fc87547"
DIAG_JOB="fc809d8e5450"
AGENT_ID="opt016"
ATTEMPT="1"
COMMIT="2bbf8e2adb5130e886843dc7182ecc95a34509c8"

echo "=== opt016 Result Checker ==="
echo "Main job: $MAIN_JOB (Slurm 233513)"
echo "Diag job: $DIAG_JOB (Slurm 233729)"
echo ""

# Check status of main job
MAIN_STATUS=$(curl -s "$GATEWAY/jobs/$MAIN_JOB" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['status'])" 2>/dev/null)
DIAG_STATUS=$(curl -s "$GATEWAY/jobs/$DIAG_JOB" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['status'])" 2>/dev/null)

echo "Main job status: $MAIN_STATUS"
echo "Diag job status: $DIAG_STATUS"
echo ""

if [ "$MAIN_STATUS" = "finished" ]; then
    echo "=== Main job finished! Retrieving output... ==="
    OUTPUT=$(curl -s "$GATEWAY/jobs/$MAIN_JOB/output" | python3 -c "
import sys, json
d = json.load(sys.stdin)
print(d.get('stdout', '')[-4000:])
" 2>/dev/null)
    echo "$OUTPUT"

    # Parse gate2_result.json
    echo ""
    echo "=== Parsing gate2_result.json ==="
    echo "$OUTPUT" | python3 -c "
import sys, re, json
text = sys.stdin.read()
m = re.search(r'--- gate2_result\.json ---\n({.*?})\n---', text, re.DOTALL)
if m:
    try:
        d = json.loads(m.group(1))
        print('Gate 2:', 'PASS' if d.get('pass') else 'FAIL')
        print('max_relative_error:', d.get('max_relative_error'))
        print('mean_relative_error:', d.get('mean_relative_error'))
    except:
        print('Could not parse gate2_result.json')
else:
    print('gate2_result.json not found in output')
" 2>/dev/null

    echo ""
    echo "=== Parsing bench_result.json ==="
    echo "$OUTPUT" | python3 -c "
import sys, re, json
text = sys.stdin.read()
m = re.search(r'--- bench_result\.json ---\n({.*?})\n---', text, re.DOTALL)
if m:
    try:
        d = json.loads(m.group(1))
        print('CPU ms/step:', d.get('cpu_ms_per_step'))
        print('CUDA ms/step:', d.get('cuda_ms_per_step'))
        print('Speedup:', d.get('speedup'))
    except:
        print('Could not parse bench_result.json')
else:
    print('bench_result.json not found in output')
" 2>/dev/null

    echo ""
    echo "=== Parsing bench_scale_result.json ==="
    echo "$OUTPUT" | python3 -c "
import sys, re, json
text = sys.stdin.read()
m = re.search(r'--- bench_scale_result\.json ---\n({.*?})\n---', text, re.DOTALL)
if m:
    try:
        d = json.loads(m.group(1))
        scales = d.get('scales', {})
        for grid, info in scales.items():
            print(f'{grid}: speedup={info.get(\"speedup\")}, cuda={info.get(\"cuda_ms_per_step\")}ms, cpu={info.get(\"cpu_ms_per_step\")}ms')
    except:
        print('Could not parse bench_scale_result.json')
else:
    print('bench_scale_result.json not found in output')
" 2>/dev/null

elif [ "$DIAG_STATUS" = "finished" ]; then
    echo "=== Diagnostic job finished! ==="
    curl -s "$GATEWAY/jobs/$DIAG_JOB/output" | python3 -c "
import sys, json
d = json.load(sys.stdin)
print(d.get('stdout', '')[-3000:])
" 2>/dev/null
else
    echo "Neither job finished yet. Check back later."
    echo "To poll: curl -s $GATEWAY/jobs/$MAIN_JOB | python3 -m json.tool"
fi
