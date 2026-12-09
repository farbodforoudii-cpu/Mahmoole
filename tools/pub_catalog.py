"""Publish "our sell prices" from the Mahmoole app (BZ.catp) into catalog/index.html.
Input: decrypted state JSON (from mhsync.py open) — uses state['bz']['catp'].
Only what the owner typed is published; an empty price shows as «استعلام». Prints a diff summary.
Usage: python3 tools/pub_catalog.py state.json [--dry]"""
import json, re, sys
from datetime import datetime, timedelta, timezone
st = json.load(open(sys.argv[1], encoding='utf-8'))
C = (st.get('bz') or st).get('catp') or {}
it = C.get('it') or {}
dry = '--dry' in sys.argv
P = 'catalog/index.html'
h = open(P, encoding='utf-8').read()
fa = lambda s: str(s).translate(str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹'))
def num(x):
    x = str(x or '').translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789'))
    x = re.sub(r'[٫٬,،\s]', '', x)
    try: return int(float(x)) if float(x) > 0 else None
    except ValueError: return None
q = lambda s: json.dumps(str(s), ensure_ascii=False)
log = []
for pid, o in it.items():
    m = re.search(r'\{ id:"%s".*?docs:\[[^\]]*\] \}' % pid, h, re.S)
    if not m: log.append(f'{pid}: not found'); continue
    b = m.group(0); nb = b
    for lab, val in (o.get('v') or {}).items():
        new = num(val)
        vm = re.search(r'\{label:%s, price:([^,]+?)(, prev:[^,]+)?, f:' % re.escape(q(lab)), nb)
        if not vm: log.append(f'{pid} {lab}: variant not found'); continue
        old = vm.group(1).strip(); oldv = None if old == 'null' else int(old)
        prev = f', prev:{oldv}' if (oldv and new and oldv != new) else (vm.group(2) or '') if new == oldv else ''
        nb = nb[:vm.start()] + '{label:%s, price:%s%s, f:' % (q(lab), new if new else 'null', prev) + nb[vm.end():]
        if oldv != new: log.append(f'{pid} {lab or "-"}: {oldv} → {new}')
    for f, key, isnum in (('brand', 'brand', 0), ('origin', 'origin', 0), ('pack', 'packKg', 1), ('moq', 'moqKg', 1), ('st', 'status', 0), ('eta', 'eta', 0)):
        if o.get(f) in (None, ''): continue
        v = num(o[f]) if isnum else q(o[f])
        if v is None: continue
        nb2 = re.sub(r'(\b%s:)("[^"]*"|\d+)' % key, lambda mm: mm.group(1) + str(v), nb, count=1)
        if nb2 != nb: log.append(f'{pid} {key} → {o[f]}'); nb = nb2
    h = h.replace(b, nb)
now = datetime.now(timezone(timedelta(hours=3, minutes=30)))
vu = (now + timedelta(days=int(C.get('days') or 7))).replace(hour=23, minute=59, second=0, microsecond=0)
h = re.sub(r'demo: true,', 'demo: false,', h, count=1)
h = re.sub(r'updatedAt: "[^"]*"', 'updatedAt: "%s"' % now.strftime('%Y-%m-%dT%H:%M:00+03:30'), h, count=1)
h = re.sub(r'validUntil: "[^"]*"', 'validUntil: "%s"' % vu.strftime('%Y-%m-%dT%H:%M:00+03:30'), h, count=1)
h = re.sub(r'قیمت‌های فعلی: [^*]*\*/', 'قیمت‌های فعلی: قیمت فروش ما از اپ محموله */', h, count=1)
print('\n'.join(log) or 'no product changes'); print('valid until', vu.date())
if not dry: open(P, 'w', encoding='utf-8').write(h)
