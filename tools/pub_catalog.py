"""Update the static fallback from the public mh_catget envelope only."""
import argparse
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

TEHRAN = timezone(timedelta(hours=3, minutes=30))
PRODUCTS = {f'P0{i}': ('مونوهیدرات', 'انیدروس') if i in (3, 6) else ('',)
            for i in range(1, 8)}
DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')
FIELDS = {'brand': 'brand', 'origin': 'origin', 'pack': 'packKg',
          'moq': 'moqKg', 'st': 'status', 'eta': 'eta'}
BLOCK = re.compile(r'\{ id:"(P[0-9]+)",[^\n]*\n(?:[^\n]*\n)*?[^\n]*docs:\[[^\]]*\] \}')
VARIANT = re.compile(r'(\{label:"([^"]*)", price:)(null|[0-9]+)(, prev:[0-9]+)?(?=, f:)')
ISO = r'[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,3})?(?:Z|[+-][0-9]{2}:[0-9]{2})'


def require(ok):
    if not ok:
        raise ValueError("Invalid, stale or incomplete public catalog")


def timestamp(value):
    require(isinstance(value, str) and re.fullmatch(ISO, value))
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(TEHRAN)


def number(value):
    if value is None or value == '':
        return None
    if isinstance(value, str):
        value = value.translate(DIGITS)
        require(re.fullmatch(r'(?:[0-9]+|[0-9]{1,3}(?:[,٬ ][0-9]{3})+)', value))
        value = int(re.sub(r'[,٬ ]', '', value))
    require(type(value) is int and 0 <= value <= (2**53 - 1) // 55000)
    return value or None


def metadata(key, value):
    if key in ('moq', 'pack'):
        value = number(value)
        require(value and value <= 50000)
        return str(value)
    require(isinstance(value, str) and len(value) <= 80 and value.replace('\u200c', '').isprintable())
    if key == 'st':
        require(value in ('in', 'incoming', 'out'))
    return json.dumps(value, ensure_ascii=False).replace('<', r'\u003c').replace('>', r'\u003e')


def render(html, envelope, now):
    require(isinstance(envelope, dict) and set(envelope) <= {'data', 'at'})
    data = envelope.get('data')
    require(isinstance(data, dict) and set(data) == {'pubAt', 'days', 'it'})
    items, days = data['it'], data['days']
    require(isinstance(items, dict) and items.keys() == PRODUCTS.keys())
    require(type(days) is int and 1 <= days <= 365)
    published = timestamp(data['pubAt'])
    expiry = (published + timedelta(days=days)).replace(hour=23, minute=59, second=0, microsecond=0)
    require(published <= now + timedelta(minutes=5) and now < expiry)
    old_dates = {}
    for field in ('updatedAt', 'validUntil'):
        matches = re.findall(field + r': "([^"]+)"', html)
        require(len(matches) == 1)
        old_dates[field] = timestamp(matches[0])
    require(published >= old_dates['updatedAt'])
    same = published == old_dates['updatedAt']
    require(not same or expiry == old_dates['validUntil'])
    seen = set()

    def product(match):
        pid, block = match.group(1), match.group()
        require(pid in PRODUCTS and pid not in seen and block.count('{ id:') == 1)
        seen.add(pid)
        item = items[pid]
        require(isinstance(item, dict) and set(item) <= set(FIELDS) | {'v'})
        values = item.get('v')
        require(isinstance(values, dict) and set(values) == set(PRODUCTS[pid]))
        require(tuple(m[1] for m in VARIANT.findall(block)) == PRODUCTS[pid])
        require(block.count('{label:') == len(values))

        def variant(m):
            prefix, label, price, prev = m.groups()
            old = None if price == 'null' else int(price)
            new = number(values[label])
            if old == new:
                return m.group()
            require(not same)
            previous = f', prev:{old}' if old and new else ''
            return prefix + str(new or 'null') + previous

        block = VARIANT.sub(variant, block)
        for key, field in FIELDS.items():
            if item.get(key) in (None, ''):
                continue
            value = metadata(key, item[key])
            pattern = r'(\b' + field + r':)("(?:[^"\\]|\\.)*"|[0-9]+)'
            block, count = re.subn(pattern, lambda m: m[1] + value, block)
            require(count == 1)
        amounts = re.findall(r'\b(?:packKg|moqKg):([0-9]+)', block)
        require(len(amounts) == 2 and all(0 < int(x) <= 50000 for x in amounts))
        require(not same or block == match.group())
        return block

    result = BLOCK.sub(product, html)
    require(seen == PRODUCTS.keys())
    for name, dt in [('updatedAt', published), ('validUntil', expiry)]:
        stamp = dt.isoformat(timespec='milliseconds')
        result = re.sub(name + r': "[^"]+"', f'{name}: "{stamp}"', result)
    return result


def unique_keys(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input', type=Path)
    cli.add_argument('--dry', action='store_true')
    args = cli.parse_args()
    path = Path('catalog/index.html')
    try:
        payload = json.loads(args.input.read_text(encoding='utf-8'), object_pairs_hook=unique_keys)
        original = path.read_text(encoding='utf-8')
        result = render(original, payload, datetime.now(TEHRAN))
    except (ValueError, TypeError, OverflowError, OSError):
        raise SystemExit('Catalog validation failed. Static copy unchanged.') from None
    if not args.dry and result != original:
        with NamedTemporaryFile('w', dir=path.parent, encoding='utf-8', delete=False) as out:
            out.write(result)
        temp = Path(out.name)
        try:
            temp.chmod(path.stat().st_mode)
            if original != path.read_text(encoding='utf-8'):
                raise SystemExit('Catalog changed during publishing')
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    print('Validated all nine public prices.')


if __name__ == '__main__':
    main()
