import re
from collections import defaultdict

with open('/root/autodl-tmp/deepskin/predict_p/output/inference_nohup.log') as f:
    lines = f.readlines()

results = {}
current = ''
for line in lines:
    line = line.strip()
    m = re.match(r'^\[[\d:]+\]\s+(.+?)\s+\.\.\.', line)
    if m:
        current = m.group(1)
    if 'pearson:' in line:
        m2 = re.search(r'pearson:\s+([\d.]+)', line)
        if m2:
            results[current] = ('OK', m2.group(1))
    if 'Traceback' in line:
        if current not in [k for k,v in results.items() if v[0]!='OK']:
            results[current] = ('CRASH','CUDA')
    if 'corrupted' in line or 'PytorchStreamReader' in line:
        results[current] = ('CORRUPT','checkpoint')

by_exp = defaultdict(list)
for k, v in sorted(results.items()):
    exp = k.split(' / ')[0]
    race = k.split(' / ')[1]
    by_exp[exp].append((race, v))

print('=' * 72)
header = '%-40s %6s %6s %6s %6s' % ('Experiment', 'SA', 'CA', 'AS', 'AF')
print(header)
print('=' * 72)
total_ok = 0
total_fail = 0
for exp in sorted(by_exp.keys()):
    races = dict(by_exp[exp])
    vals = []
    for r in ['SA','CA','AS','AF']:
        if r in races:
            val, status = races[r]
            if status == 'OK':
                vf = float(val)
                if vf >= 0.9: symbol = '*'
                elif vf >= 0.8: symbol = '+'
                elif vf >= 0.7: symbol = 'o'
                else: symbol = '-'
                vals.append('%s%s' % (symbol,val))
                total_ok += 1
            elif status == 'CRASH':
                vals.append('CRASH')
                total_fail += 1
            else:
                vals.append('CORRUPT')
                total_fail += 1
        else:
            vals.append(' N/A ')
    print('%-40s %6s %6s %6s %6s' % (exp, vals[0], vals[1], vals[2], vals[3]))

print('=' * 72)
print('OK=%d, FAIL=%d (*>=0.9  +>=0.8  o>=0.7  -<0.7)' % (total_ok, total_fail))

# List CRASH ones for rerun
print()
print('=== 需要重跑的 CUDA crash 实验 ===')
for k, v in sorted(results.items()):
    if v[0] == 'CRASH':
        print('  ', k)

print()
print('=== Checkpoint 损坏 ===')
for k, v in sorted(results.items()):
    if v[0] == 'CORRUPT':
        print('  ', k)
