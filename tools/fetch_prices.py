"""Collect current prices for the 7 product groups and write the encrypted feed.json.

Domestic (toman/kg): Bismoot, Namashimi, Chemicenter (WooCommerce Store API) and Torob search.
Global (USD/kg, China): Expert Market Research (quarterly) and IMARC (monthly or quarterly).
Each value keeps its source, link and date. Prices far from the group median are kept
but marked as rejected, so the app never shows them as the market price.

Writes feed.json (latest) and data/<day>.json snapshots; the app keeps the history.
Local test: python3 fetch_prices.py --local DIR  (reads files saved by the probe)."""
import json, os, re, sys, html, time, math, datetime, statistics, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seal

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36'
LOCAL = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == '--local' else None
TODAY = datetime.date.today().isoformat()
ERR = []

G = {
    'isp': dict(q='ایزوله سویا', need=['ایزوله'], excl=['لسیتین', 'فیبر', 'روغن', 'کنسانتره', 'بدنسازی', 'شیک', 'وی ']),
    'gua': dict(q='گوار گام', need=['گوار'], excl=['زانتان', 'دارویی']),
    'xan': dict(q='زانتان', need=['زانتان'], excl=['گوار', 'دارویی']),
    'cit': dict(q='اسید سیتریک', need=['سیتریک'], excl=['سدیم', 'پتاسیم', 'کلسیم', 'سیترات', 'محلول']),
    'pho': dict(q='اسید فسفریک خوراکی', need=['فسفریک'], need2=['خوراکی', 'غذایی', 'food', 'Food'], excl=['کشاورزی', 'صنعتی', '80%', '۸۰٪', '75%', 'فسفرس']),
    'dex': dict(q='دکستروز', need=['دکستروز'], excl=['مالتو', 'آگار', 'سرم']),
    'asc': dict(q='اسکوربیک', need=['سکوربیک'], excl=['سدیم', 'پالمیتات', 'کلسیم']),
}
WC = [('bismoot.com', 'بیسموت'), ('namashimi.com', 'نماشیمی'), ('chemicenter.com', 'شیمی سنتر')]
EMR = {'isp': 'soy-protein-isolate', 'gua': 'guar-gum', 'xan': 'xanthan-gum', 'cit': 'citric-acid',
       'asc': 'ascorbic-acid', 'dex': 'dextrose', 'pho': 'phosphoric-acid'}
IMARC = {'gua': 'guar-gum', 'xan': 'xanthan-gum', 'cit': 'citric-acid', 'asc': 'vitamin-c',
         'dex': 'dextrose', 'pho': 'phosphoric-acid'}
FA = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')
MON = {m: i for i, m in enumerate(['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
                                     'September', 'October', 'November', 'December'], 1)}


def get(url, local=None):
    if LOCAL:
        p = os.path.join(LOCAL, local or '')
        return open(p, encoding='utf-8', errors='ignore').read() if local and os.path.exists(p) else ''
    for i in range(3):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'fa,en'}), timeout=40)
            return r.read().decode('utf-8', 'ignore')
        except Exception as e:
            err = str(e)
            time.sleep(3 + 4 * i)
    ERR.append(f'{url[:80]}: {err[:80]}')
    return ''


def ok_name(g, n):
    n2 = G[g].get('need2')
    return any(w in n for w in G[g]['need']) and not any(w in n for w in G[g]['excl']) and (not n2 or any(w in n for w in n2))


def pack(n):
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*(?:کیلو|كيلو|kg|KG|Kg)', n.translate(FA))
    return float(m.group(1).replace(',', '.')) if m else None


def domestic():
    out = {g: [] for g in G}
    for gi, g in enumerate(G, 1):
        q = urllib.parse.quote(G[g]['q'])
        for host, name in WC:
            t = get(f'https://{host}/wp-json/wc/store/v1/products?search={q}&per_page=20', f'wc_{host}_{g}.json')
            try:
                items = json.loads(t) if t.strip().startswith('[') else []
            except Exception:
                items = []
            for p in items:
                n = html.unescape(p.get('name', ''))
                pr = p.get('prices') or {}
                try:
                    v = int(pr.get('price') or 0) / (10 ** int(pr.get('currency_minor_unit') or 0))
                except Exception:
                    continue
                if not v or not ok_name(g, n) or not p.get('is_in_stock', True):
                    continue
                if pr.get('currency_code') == 'IRR':
                    v /= 10
                out[g].append(dict(s=name, n=n, v=round(v), u=p.get('permalink', f'https://{host}'), k='shop'))
        t = get(f'https://api.torob.com/v4/base-product/search/?q={q}&page=0&size=24&sort=popularity', f'torob_{g}.json')
        try:
            res = json.loads(t).get('results', []) if t else []
        except Exception:
            res = []
        for p in res:
            n = p.get('name1', '') or ''
            pk = pack(n)
            v = p.get('price') or 0
            if not v or not ok_name(g, n) or not pk or pk < 5:
                continue
            shop = (p.get('shop_text') or '').strip()
            shop = shop[2:].strip() if shop.startswith('در ') else shop
            shop = shop.translate(FA)
            multi = bool(re.match(r'^\d+ فروشگاه$', shop))
            out[g].append(dict(s='ترب' + ('' if multi else ' · ' + shop), n=n, v=round(v), pk=pk,
                               u=p.get('web_client_absolute_url') and 'https://torob.com' + p['web_client_absolute_url'] or 'https://torob.com',
                               k='torob', shop=None if multi else shop))
    # Each listing may be per kg or per bag; choose by distance to the group median, then reject outliers.
    for g, L in out.items():
        if not L:
            continue
        # anchor: Bismoot (checked by hand before) else the median of shop prices
        bis = [x['v'] for x in L if x['s'] == 'بیسموت']
        a = statistics.median(bis or [x['v'] for x in L if x['k'] == 'shop'] or [x['v'] for x in L])
        for x in L:
            if x.get('pk'):
                per = x['v'] / x['pk']
                x['v'] = round(per) if abs(math.log(per / a)) < abs(math.log(x['v'] / a)) else x['v']
        med = statistics.median([x['v'] for x in L])
        for x in L:
            r = x['v'] / med
            x['ok'] = 1 if 0.6 <= r <= 1.7 else 0
            if not x['ok']:
                x['why'] = 'خیلی کمتر از بقیه؛ احتمالاً قیمت قدیمی' if r < 0.6 else 'خیلی بیشتر از بقیه؛ احتمالاً بسته کوچک یا گرید دیگر'
    return out


def text(h):
    h = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', h, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', h)))


def q_end(per):
    m = re.match(r'Q(\d) (\d{4})', per)
    if m:
        q, y = int(m.group(1)), int(m.group(2))
        return datetime.date(y, q * 3, 30 if q in (2, 3) else 31).isoformat()
    m = re.match(r'([A-Z][a-z]+) (\d{4})', per)
    if m and m.group(1) in MON:
        mo, y = MON[m.group(1)], int(m.group(2))
        nx = datetime.date(y + (mo == 12), mo % 12 + 1, 1)
        return (nx - datetime.timedelta(days=1)).isoformat()
    return None


def num(s, unit):
    v = float(s.replace(',', ''))
    return v / 1000 if unit.upper() in ('MT', 'TON') else v


def global_():
    out = {g: [] for g in G}
    for g, slug in EMR.items():
        u = f'https://www.expertmarketresearch.com/price-forecast/{slug}-price-trends'
        t = text(get(u, f'emr_{slug}.html'))
        m = None
        for reg, fa in ([('India', 'هند'), ('China', 'چین')] if g == 'gua' else [('China', 'چین')]):
            m = re.search(r'Prices (Q\d \d{4}):(.{0,400}?)' + reg + r':\s*USD\s*([\d,.]+)\s*/\s*(MT|KG)', t)
            if m:
                break
        if m:
            out[g].append(dict(s='Expert Market Research', v=round(num(m.group(3), m.group(4)), 3), per=m.group(1), d=q_end(m.group(1)), u=u, r=fa))
        else:
            ERR.append(f'EMR {g}: الگو پیدا نشد')
    for g, slug in IMARC.items():
        u = f'https://www.imarcgroup.com/{slug}-pricing-report'
        t = text(get(u, f'imarc_{slug}.html'))
        m = re.search(r'Prices ([A-Z][a-z]+ \d{4}) Region Price \(USD/K[Gg]\) Latest Movement .{0,300}?Northeast Asia ([\d.]+)', t)
        if m:
            out[g].append(dict(s='IMARC', v=float(m.group(2)), per=m.group(1), d=q_end(m.group(1)), u=u, r='شمال‌شرق آسیا'))
            continue
        m = re.search(r'Outlook (Q\d \d{4})(.{0,300}?)China:\s*US?\$?D?\s*([\d,.]+)\s*/\s*(MT|KG)', t)
        if m:
            out[g].append(dict(s='IMARC', v=round(num(m.group(3), m.group(4)), 3), per=m.group(1), d=q_end(m.group(1)), u=u, r='چین'))
        else:
            ERR.append(f'IMARC {g}: الگو پیدا نشد')
    return out


def main():
    ir, gl = domestic(), global_()
    sel = {}
    for g, L in ir.items():
        for x in L:
            nm = x.get('shop') or (x['s'] if x['k'] == 'shop' else None)
            if nm:
                e = sel.setdefault(nm, {'n': nm, 'g': [], 'u': x['u']})
                if g not in e['g']:
                    e['g'].append(g)
    n_ir = sum(len(L) for L in ir.values()); n_gl = sum(len(L) for L in gl.values())
    feed = dict(v=2, at=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None).isoformat() + 'Z',
                day=TODAY, ir=ir, gl=gl, sel=list(sel.values()), err=ERR[:30], n=[n_ir, n_gl])
    print('domestic', n_ir, 'global', n_gl, 'errors', len(ERR))
    for e in ERR:
        print(' !', e)
    if n_ir + n_gl == 0:
        print('nothing fetched; keep old feed'); return
    if LOCAL:
        json.dump(feed, open('feed_plain.json', 'w'), ensure_ascii=False, indent=1)
    box = seal.seal(feed)
    json.dump(box, open('feed.json', 'w'))
    # one encrypted snapshot per day, so the app can rebuild the price history (last 120 days)
    os.makedirs('data', exist_ok=True)
    json.dump(box, open(f'data/{TODAY}.json', 'w'))
    days = sorted(f[:-5] for f in os.listdir('data') if re.match(r'\d{4}-\d\d-\d\d\.json$', f))
    for d in days[:-120]:
        os.remove(f'data/{d}.json')
    json.dump({'days': days[-120:]}, open('data/index.json', 'w'))


if __name__ == '__main__':
    main()
