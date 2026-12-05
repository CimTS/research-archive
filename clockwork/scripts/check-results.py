"""Recalculate the public tables from archived observations, without invoking a compiler."""
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
import csv
import json

evidence = Path(__file__).resolve().parents[1] / 'evidence'
def records(name):
    with (evidence/name).open(newline='') as src:
        return list(csv.DictReader(src))
def require(condition, label):
    if not condition:
        raise ValueError(label)
for stage in ('c0','c2','c3a'):
    ops = defaultdict(Counter)
    execs = Counter()
    for r in records(stage+'-opcodes.csv'):
        key = (r['arm'], r['kernel'])
        ops[key][r.get('op') or r['opcode']] += int(r['count'])
        execs[key] += int(r.get('exec_mentions', 0))
    counts = records(stage+'-kernels.csv')
    require(set(ops)=={(r['arm'],r['kernel']) for r in counts}, 'missing opcode histogram')
    for r in counts:
        key = (r['arm'],r['kernel'])
        h = ops[key]
        n = lambda prefix: sum(count for mnemonic,count in h.items() if mnemonic.startswith(prefix))
        expect = {'instructions':sum(h.values()),'scratch':n('scratch_')}
        if stage=='c3a':
            expect.update(exec_mentions=execs[key],wait=n('s_wait'),delay=h['s_delay_alu'],wmma=n('v_wmma'),
                          carry=n('v_add_co_u32'),carry_in=n('v_add_co_ci_u32'),
                          saveexec=sum(v for op,v in h.items() if 'saveexec' in op))
        else:
            expect.update(wait_delay=n('s_wait')+h['s_delay_alu'],v_wmma=n('v_wmma'),
                          s_and_saveexec_b32=h['s_and_saveexec_b32'])
        for k,v in expect.items():
            require(v==int(r[k]), f'{key} {k}')
    if stage=='c0':
        family={r['arm']:r for r in records('c0-metrics.csv') if r['scope']=='family'}
        published=json.loads((evidence/'c0-crosschecks.json').read_text())
        for arm,totals in family.items():
            got=[sum(int(r[k]) for r in counts if r['arm']==arm) for k in ('instructions','scratch','wait_delay')]
            require(got==[int(totals[k]) for k in ('instructions','scratch','wait_delay')],arm)
            if arm in ('A1','B1','B2'):require(got==published[arm]['readme'], arm+' README')
    print(stage, len(counts), 'symbol histograms checked')
pairs=defaultdict(list)
for r in records('store-pairs.csv'):
    match=(r['basis_dynamic']==r['candidate_dynamic'] and int(r['candidate_bytes'])-int(r['basis_bytes'])==256)
    pairs[r['arm'],r['checkpoint']].append(match)
for r in records('pair-checkpoints.csv'):
    observations=pairs[r['arm'],r['checkpoint']]
    require(len(observations)==64 and sum(observations)==int(r['pairs']),r['arm'])
q=records('q-fingerprints.csv')
require(len(q)==96 and all(len({r[k] for k in ('base','mask','wide','split')})==1 for r in q),'Q-load receipts')
require(len(records('dominance.csv'))==64 and all(r['dominates']=='True' for r in records('dominance.csv')),'dominance ledger')
wrap=next(r for r in records('c3a-kernels.csv') if r['arm']=='wrap-control' and r['kernel']=='F')
dll=next(r for r in records('windows-dll-comparator.csv') if r['arm']=='B1' and r['scope'].startswith('issue-reported'))
a=[int(dll[k]) for k in ('instructions','scratch','wait_delay','vgpr','wmma')]
b=[int(wrap['instructions']),int(wrap['scratch']),int(wrap['wait'])+int(wrap['delay']),int(wrap['vgpr_count']),int(wrap['wmma'])]
require(a==b,'five-metric comparison')
ledger=records('metered-jobs.csv')
total=sum(Decimal(r['cpu_seconds']) for r in ledger).quantize(Decimal('0.000000001'))
require(len(ledger)==117 and sum(r['exit_status']!='0' for r in ledger)==3 and total==Decimal('1184.680585052'),'resource ledger')
print('All',len(pairs),'pair checkpoints agree. Windows DLL / Linux wrap:',a)
print('Metered compiler and analysis job CPU seconds:',total)
