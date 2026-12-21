#!/usr/bin/env python3
"""Build repdigit + notable-word tables for fragment-id-report.

Inputs (scratch, not committed):
  /tmp/namesniper_repdigits_raw.json  NameSniper MCP API responses for 182 repdigits
  /tmp/salestracker_repdigits.csv     Sales Tracker extracts (partial if rate-limited)
  /tmp/notable_words_raw.json         NameSniper MCP API responses for curated words
  /tmp/ton_ohlcv.json                 cryptopapi.dev TON/GRAM daily OHLCV (UTC)
Outputs (committed / published):
  repdigit-sales.csv, repdigit-latest.csv, repdigit-sales.json
  notable-words.csv, notable-words.json
  index.html sections 1 and 3 regenerated between the existing <h2> markers
"""
import csv, html, json, re, statistics, string
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = [c * n for n in range(4, 11) for c in string.ascii_lowercase]

ns = json.load(open('/tmp/namesniper_repdigits_raw.json'))
words_raw = json.load(open('/tmp/notable_words_raw.json'))
ohlcv = json.load(open('/tmp/ton_ohlcv.json'))['data']
CLOSE = {r[0][:10]: r[4] for r in ohlcv}

def usd(price_ton, d):
    rate = CLOSE.get(d)
    return round(price_ton * rate, 2) if rate else None

# ---------- repdigit sales: NameSniper primary, Sales Tracker merged ----------
sales = []
for name in NAMES:
    rec = ns.get(name, {})
    for s in rec.get('recentSales') or []:
        sales.append({
            'username': name, 'length': len(name), 'letter': name[0],
            'date': s['at'][:10], 'datetime_utc': s['at'],
            'price_ton': float(s['priceTon']), 'venue': 'Fragment',
            'sale_type': '', 'sources': [f'https://namesniper.pro/telegram/usernames/{name}'],
            'source_names': ['NameSniper'],
            'date_basis': 'NameSniper記録日（落札入札日を含む可能性）',
        })

st_rows = []
for _p in ('/tmp/salestracker_repdigits.csv', '/tmp/fragment_repdigits.csv'):
    if Path(_p).exists():
        st_rows += list(csv.DictReader(open(_p, encoding='utf-8')))
st_checked = set()
for r in st_rows:
    name = (r.get('username') or '').strip().lstrip('@')
    if name:
        st_checked.add(name)
    if not r.get('date') or r['date'] in ('no_record', 'not_retrieved_429'):
        continue
    d = r['date'].strip()
    price = float(str(r['price_ton']).replace(',', ''))
    match = None
    for s in sales:
        if s['username'] != name:
            continue
        if abs(s['price_ton'] - price) <= max(1.0, price * 0.001):
            if abs((date.fromisoformat(s['date']) - date.fromisoformat(d)).days) <= 21:
                match = s
                break
    src = r.get('source_url') or f'https://salestracker.tg/usernames/{name}'
    if match:
        match['date'] = d
        match['venue'] = r.get('venue') or match['venue']
        match['sale_type'] = r.get('sale_type') or ''
        match['date_basis'] = 'Fragment公式成立日' if 'fragment.com' in src else 'Sales Tracker成立日'
        if src not in match['sources']:
            match['sources'].append(src)
        if 'Sales Tracker' not in match['source_names']:
            match['source_names'].append('Sales Tracker')
    else:
        sales.append({
            'username': name, 'length': len(name), 'letter': name[0], 'date': d,
            'datetime_utc': '', 'price_ton': price, 'venue': r.get('venue') or '',
            'sale_type': r.get('sale_type') or '', 'sources': [src],
            'source_names': ['Fragment公式' if 'fragment.com' in src else 'Sales Tracker'],
            'date_basis': 'Fragment公式成立日' if 'fragment.com' in src else 'Sales Tracker成立日',
        })

for s in sales:
    s['ton_usd_close'] = CLOSE.get(s['date'])
    s['price_usd_at_sale'] = usd(s['price_ton'], s['date'])
sales.sort(key=lambda x: (x['length'], x['letter'], x['date']))

latest = {}
counts = {}
for name in NAMES:
    ss = [s for s in sales if s['username'] == name and s['venue'].startswith('Fragment')]
    counts[name] = len(ss)
    latest[name] = max(ss, key=lambda x: x['date']) if ss else None

stats = {}
for n in range(4, 11):
    vals = [latest[c * n]['price_ton'] for c in string.ascii_lowercase if latest[c * n]]
    usds = [latest[c * n]['price_usd_at_sale'] for c in string.ascii_lowercase
            if latest[c * n] and latest[c * n]['price_usd_at_sale'] is not None]
    stats[n] = {
        'confirmed_names': len(vals), 'total_names': 26,
        'confirmation_rate': round(len(vals) / 26, 4),
        'sale_count': sum(1 for s in sales if s['length'] == n and s['venue'].startswith('Fragment')),
        'latest_median_ton': statistics.median(vals) if vals else None,
        'latest_min_ton': min(vals) if vals else None,
        'latest_max_ton': max(vals) if vals else None,
        'latest_median_usd': statistics.median(usds) if usds else None,
        'latest_min_usd': min(usds) if usds else None,
        'latest_max_usd': max(usds) if usds else None,
    }

# ---------- notable words ----------
word_rows = []
for name, rec in words_raw.items():
    ss = rec.get('recentSales') or []
    sales_w = []
    for s in ss:
        d = s['at'][:10]
        sales_w.append({'date': d, 'price_ton': float(s['priceTon']),
                        'price_usd_at_sale': usd(float(s['priceTon']), d)})
    sales_w.sort(key=lambda x: x['date'])
    last = sales_w[-1] if sales_w else None
    word_rows.append({
        'username': name, 'length': len(name), 'reason': rec.get('_reason', ''),
        'sale_count': len(sales_w), 'sales': sales_w,
        'latest_date': last['date'] if last else None,
        'latest_price_ton': last['price_ton'] if last else None,
        'latest_price_usd': last['price_usd_at_sale'] if last else None,
        'peak_price_ton': max((x['price_ton'] for x in sales_w), default=None),
        'source': f'https://namesniper.pro/telegram/usernames/{name}',
    })
word_rows.sort(key=lambda x: (x['length'], -(x['latest_price_ton'] or 0), x['username']))

# ---------- write data files ----------
def fmt_ton(v):
    if v is None:
        return ''
    return f'{v:,.2f}'.rstrip('0').rstrip('.') if v != int(v) else f'{int(v):,}'

def fmt_usd(v):
    return '' if v is None else f'${v:,.0f}'

with open(ROOT / 'repdigit-sales.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['username', 'length', 'letter', 'date', 'price_ton', 'ton_usd_close',
                'price_usd_at_sale', 'venue', 'sale_type', 'date_basis', 'sources'])
    for s in sales:
        w.writerow([s['username'], s['length'], s['letter'], s['date'], s['price_ton'],
                    s['ton_usd_close'], s['price_usd_at_sale'], s['venue'], s['sale_type'],
                    s['date_basis'], ' '.join(s['sources'])])

with open(ROOT / 'repdigit-latest.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['username', 'length', 'letter', 'sale_count', 'latest_date',
                'latest_price_ton', 'latest_price_usd_at_sale', 'status'])
    for name in NAMES:
        s = latest[name]
        w.writerow([name, len(name), name[0], counts[name],
                    s['date'] if s else '', s['price_ton'] if s else '',
                    s['price_usd_at_sale'] if s else '',
                    'sale_confirmed' if s else 'no_record_found'])

json.dump({'generated_at': '2026-12-21', 'stats_by_length': stats, 'sales': sales,
           'latest': latest, 'sale_counts': counts,
           'ton_usd_daily_close_source': 'cryptopapi.dev OHLCV (GRAM/TON, UTC daily close)',
           'sales_tracker_names_checked': sorted(st_checked)},
          open(ROOT / 'repdigit-sales.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)

with open(ROOT / 'notable-words.csv', 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f)
    w.writerow(['username', 'length', 'reason', 'sale_count', 'latest_date',
                'latest_price_ton', 'latest_price_usd_at_sale', 'peak_price_ton', 'source'])
    for r in word_rows:
        w.writerow([r['username'], r['length'], r['reason'], r['sale_count'],
                    r['latest_date'] or '', r['latest_price_ton'] or '',
                    r['latest_price_usd'] or '', r['peak_price_ton'] or '', r['source']])

json.dump({'generated_at': '2026-12-21', 'words': word_rows,
           'ton_usd_daily_close_source': 'cryptopapi.dev OHLCV (GRAM/TON, UTC daily close)'},
          open(ROOT / 'notable-words.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)

# ---------- HTML section 1: repdigits ----------
def esc(x):
    return html.escape(str(x))

def src_links(s):
    labels = {'namesniper.pro': 'NameSniper', 'salestracker.tg': 'Sales Tracker',
              'fragment.com': 'Fragment'}
    out = []
    for u in s['sources']:
        label = next((v for k, v in labels.items() if k in u), '出典')
        out.append(f'<a href="{esc(u)}">{label}</a>')
    return '／'.join(out)

h = []
h.append('<h2>1. 英字完全ゾロ目 全件リスト（4〜10文字 × a〜z ＝ 182名前）</h2>')
h.append('<p>NameSniperのオンチェーン記録（全182名前をAPIで取得）を主データとし、'
         'Sales Trackerで照合できた分は成立日・会場を補正した。ドル換算は成立日当日のTON終値'
         '（cryptopapi.dev、UTC日次終値）。現在の出品価格・入札額は含めていない。'
         '「確認できず」は両情報源で売却記録が見つからなかったという意味で、未売却の証明ではない。</p>')
h.append('<div class="tablewrap"><table class="data"><tr><th>文字数</th><th>売却確認</th>'
         '<th>売却件数</th><th>最新売却 中央値</th><th>最新売却 範囲（TON）</th>'
         '<th>最新売却 中央値（当時$）</th><th>最新売却 範囲（当時$）</th></tr>')
for n in range(4, 11):
    st = stats[n]
    h.append(f"<tr><td>{n}文字</td><td>{st['confirmed_names']}／26"
             f"（{st['confirmation_rate']*100:.0f}%）</td><td>{st['sale_count']}件</td>"
             f"<td>{fmt_ton(st['latest_median_ton'])} TON</td>"
             f"<td>{fmt_ton(st['latest_min_ton'])}〜{fmt_ton(st['latest_max_ton'])}</td>"
             f"<td>{fmt_usd(st['latest_median_usd'])}</td>"
             f"<td>{fmt_usd(st['latest_min_usd'])}〜{fmt_usd(st['latest_max_usd'])}</td></tr>")
h.append('</table></div>')
h.append('<p class="small">中央値・範囲は「各名前の最新売却価格」を1名前1サンプルとして集計'
         '（複数回売却の名前による偏りを避けるため）。売却確認率は26文字中、売却記録が確認できた名前の割合。</p>')

# matrix
h.append('<h3>文字数 × 文字マトリクス（最新売却：TON／当時$／成立日）</h3>')
h.append('<div class="tablewrap"><table class="data matrix"><tr><th class="sticky">文字数＼文字</th>'
         + ''.join(f'<th>{c}</th>' for c in string.ascii_lowercase) + '</tr>')
for n in range(4, 11):
    cells = [f'<th class="sticky">{n}文字</th>']
    for c in string.ascii_lowercase:
        s = latest[c * n]
        if s:
            cells.append(f"<td><strong>{fmt_ton(s['price_ton'])}</strong><br>"
                         f"{fmt_usd(s['price_usd_at_sale'])}<br>"
                         f"<span class='small'>{s['date']}</span></td>")
        else:
            cells.append('<td class="none">確認できず</td>')
    h.append('<tr>' + ''.join(cells) + '</tr>')
h.append('</table></div>')

# latest list by length
h.append('<h3>各ゾロ目の最新売却リスト（全182名前）</h3>')
for n in range(4, 11):
    st = stats[n]
    open_attr = ' open' if n <= 6 else ''
    h.append(f"<details{open_attr}><summary>{n}文字（売却確認 {st['confirmed_names']}／26、"
             f"中央値 {fmt_ton(st['latest_median_ton'])} TON）</summary>")
    h.append('<div class="tablewrap"><table class="data"><tr><th>名前</th><th>最新売却 TON</th>'
             '<th>当時$</th><th>成立日</th><th>売却回数</th><th>出典</th></tr>')
    for c in string.ascii_lowercase:
        name = c * n
        s = latest[name]
        if s:
            h.append(f"<tr><td>@{name}</td><td>{fmt_ton(s['price_ton'])}</td>"
                     f"<td>{fmt_usd(s['price_usd_at_sale'])}</td><td>{s['date']}</td>"
                     f"<td>{counts[name]}</td><td>{src_links(s)}</td></tr>")
        else:
            h.append(f'<tr><td>@{name}</td><td colspan="4" class="none">売却記録を確認できず</td>'
                     f'<td><a href="https://namesniper.pro/telegram/usernames/{name}">NameSniper</a></td></tr>')
    h.append('</table></div></details>')

# full history
h.append('<h3>全売却履歴（複数回売却を含む）</h3>')
h.append('<p class="small">会場がMarket Appの2件はFragment外の参考記録で、上の最新売却・中央値・確認率には含めていない。</p>')
for n in range(4, 11):
    rows = [s for s in sales if s['length'] == n]
    h.append(f'<details><summary>{n}文字 全{len(rows)}件</summary>')
    h.append('<div class="tablewrap"><table class="data"><tr><th>名前</th><th>成立日</th>'
             '<th>価格 TON</th><th>当時$</th><th>会場／種別</th><th>出典</th></tr>')
    for s in sorted(rows, key=lambda x: (x['letter'], x['date'])):
        venue = s['venue'] + (f"／{s['sale_type']}" if s['sale_type'] else '')
        h.append(f"<tr><td>@{s['username']}</td><td>{s['date']}</td>"
                 f"<td>{fmt_ton(s['price_ton'])}</td><td>{fmt_usd(s['price_usd_at_sale'])}</td>"
                 f"<td>{esc(venue)}</td><td>{src_links(s)}</td></tr>")
    h.append('</table></div></details>')
h.append('<p class="small">日付の注意：NameSniperの記録日は落札入札日を含む場合があり、'
         'Sales Trackerの成立日と最大で約1週間ずれることがある。照合できた売却はSales Trackerの成立日を採用した。'
         '生データ：<a href="repdigit-sales.csv">repdigit-sales.csv</a>／'
         '<a href="repdigit-latest.csv">repdigit-latest.csv</a>／'
         '<a href="repdigit-sales.json">repdigit-sales.json</a></p>')
h.append('<p>数字ゾロ目（88888等）はTelegramユーザー名が英字始まり必須のためFragmentでは成立せず、'
         '売却事例なし。数字系の高額取引は+888匿名番号という別カテゴリ。</p>')
section1 = '\n'.join(h)

# ---------- HTML section 3: notable words ----------
h = []
h.append('<h2>3. 注目すべきワード リスト（辞書単語・商業語・象徴語）</h2>')
h.append('<p>商業需要・象徴性・短さの観点で選んだ候補ワードをNameSniperのオンチェーン記録で全件照合した。'
         '高額事例だけでなく「意味はあるが安かった」事例と、売却記録を確認できなかった注目ワードも含める。'
         'ドル換算は成立日当日のTON終値。候補の選び方自体に偏りがあるため、市場全体の中央値ではない。</p>')
for n in sorted(set(r['length'] for r in word_rows)):
    rows = [r for r in word_rows if r['length'] == n]
    sold = [r for r in rows if r['sale_count']]
    h.append(f'<h3>{n}文字（候補{len(rows)}語中、売却確認{len(sold)}語）</h3>')
    h.append('<div class="tablewrap"><table class="data"><tr><th>ワード</th><th>最新成立日</th>'
             '<th>最新価格 TON</th><th>当時$</th><th>最高価格 TON</th><th>売却回数</th>'
             '<th>注目理由</th><th>出典</th></tr>')
    for r in rows:
        if r['sale_count']:
            h.append(f"<tr><td>@{r['username']}</td><td>{r['latest_date']}</td>"
                     f"<td>{fmt_ton(r['latest_price_ton'])}</td><td>{fmt_usd(r['latest_price_usd'])}</td>"
                     f"<td>{fmt_ton(r['peak_price_ton'])}</td><td>{r['sale_count']}</td>"
                     f"<td>{esc(r['reason'])}</td><td><a href=\"{r['source']}\">NameSniper</a></td></tr>")
        else:
            h.append(f"<tr><td>@{r['username']}</td><td colspan=\"5\" class=\"none\">売却記録を確認できず</td>"
                     f"<td>{esc(r['reason'])}</td><td><a href=\"{r['source']}\">NameSniper</a></td></tr>")
    h.append('</table></div>')
h.append('<p class="small">生データ：<a href="notable-words.csv">notable-words.csv</a>／'
         '<a href="notable-words.json">notable-words.json</a>。'
         '売却記録なしのワードは、未出品・予約・場外取引の可能性を含み、価値がないという意味ではない。</p>')
section3 = '\n'.join(h)

# ---------- splice into index.html ----------
index = (ROOT / 'index.html').read_text(encoding='utf-8')
index = re.sub(r'<h2>1\..*?(?=<h2>2\.)', section1 + '\n\n', index, flags=re.S)
index = re.sub(r'<h2>3\..*?(?=<h2>4\.)', section3 + '\n\n', index, flags=re.S)
# mobile-friendly table CSS (idempotent)
css = ('.tablewrap{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:12px 0}'
       'table.data{display:table;width:100%;margin:0}'
       'table.data td,table.data th{white-space:nowrap}'
       '.matrix td{text-align:right;font-size:12px;line-height:1.45}'
       '.sticky{position:sticky;left:0;background:#1a1f38;z-index:1}'
       '.none{color:#7d86a8}'
       'details{margin:10px 0}summary{cursor:pointer;padding:8px 4px;color:#b9a8ff;font-weight:600}')
if '.tablewrap' not in index:
    index = index.replace('</style>', css + '\n</style>')
(ROOT / 'index.html').write_text(index, encoding='utf-8')
print(json.dumps(stats, ensure_ascii=False, indent=2))
print('sales', len(sales), 'names with sales', sum(1 for v in latest.values() if v),
      'words', len(word_rows), 'words with sales', sum(1 for r in word_rows if r['sale_count']))
