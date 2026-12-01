"""Write one day of buyer leads for the Mahmoole app, encrypted with the app's public key.
Input JSON: {"day": "YYYY-MM-DD", "brief": "...", "leads": [{"n": name, "city", "ind", "g": [group ids],
 "kind": "buyer|tender|news", "why", "ev": [{"u": url, "t": title}], "ph", "w", "conf": "high|med|low"}]}
The app itself hides companies it already knows or that were rejected; nothing about them is stored here.
Usage: python3 tools/seal_leads.py leads_today.json"""
import json, os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seal

src = json.load(open(sys.argv[1], encoding='utf-8'))
day = src['day']
os.makedirs('leads', exist_ok=True)
G = {'isp', 'gua', 'xan', 'pho', 'cit', 'dex', 'asc'}
out = []
for l in src.get('leads', []):
    if not l.get('n') or not l.get('ev'):
        continue  # every lead needs at least one evidence link
    l['g'] = [g for g in l.get('g', []) if g in G]
    l['ev'] = [e for e in l['ev'] if str(e.get('u', '')).startswith('http')][:4]
    if l['ev']:
        out.append(l)
json.dump(seal.seal({'day': day, 'brief': src.get('brief', ''), 'leads': out}), open(f'leads/{day}.json', 'w'))
files = sorted(f for f in os.listdir('leads') if re.match(r'\d{4}-\d\d-\d\d\.json$', f))
json.dump({'files': files[-90:]}, open('leads/index.json', 'w'))
print(f'{day}: {len(out)} new leads written')
