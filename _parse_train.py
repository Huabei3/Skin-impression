import re

with open('/root/autodl-tmp/deepskin/predict_p/output/training_nohup.log') as f:
    lines = f.readlines()

current_exp = 'mobilenetv3s_v3 / CA'
best = {}
milestones = set()
last_lines = []

for line in lines:
    line = line.strip()
    # Track milestone changes
    m_section = re.match(r'^===== (Training .+):', line)
    if m_section:
        current_exp = m_section.group(1)
        milestones.add(current_exp)
    # Parse epoch
    m_epoch = re.search(r'Epoch (\d+)/\d+.*pearson=([\d.]+)', line)
    if m_epoch:
        ep = int(m_epoch.group(1))
        pr = float(m_epoch.group(2))
        if pr > best.get(current_exp, -999):
            best[current_exp] = pr
        last_lines.append(line)

print('=== Training Status ===')
print('Current experiment: %s' % current_exp)
print('Best val_pearson so far: %.4f' % best.get(current_exp, 0))
print('Progress: %d epochs logged' % sum(1 for l in last_lines if current_exp in l))
print()
print('All milestones:')
for m in sorted(milestones):
    print('  ', m)
print()
print('Last 5 epochs:')
for l in last_lines[-5:]:
    print(l)
