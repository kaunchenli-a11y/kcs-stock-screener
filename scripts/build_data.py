#!/usr/bin/env python3
"""每日產生 docs/data/latest.json：抓證交所、櫃買中心、公開資訊觀測站、PTT 股板公開資料。
只用標準函式庫，Python 3.10 以上。
用法：python scripts/build_data.py [--cf-limit 900] [--no-cf] [--no-ptt]
"""
import argparse, html, json, os, re, ssl, sys, time, urllib.request
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, 'docs', 'data')
TPE = timezone(timedelta(hours=8))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'

SRC = {
    'tw_q': 'https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL',
    'tw_pe': 'https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL',
    'tw_f': 'https://openapi.twse.com.tw/v1/opendata/t187ap14_L',
    'tw_bs': 'https://openapi.twse.com.tw/v1/opendata/t187ap07_L_ci',
    'tw_is': 'https://openapi.twse.com.tw/v1/opendata/t187ap06_L_ci',
    'tp_q': 'https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes',
    'tp_pe': 'https://www.tpex.org.tw/openapi/v1/tpex_mainboard_peratio_analysis',
    'tp_f': 'https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap14_O',
    'tp_bs': 'https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap07_O_ci',
    'tp_is': 'https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap06_O_ci',
}

# 部分政府網站憑證在 Python 3.13 的嚴格檢查下會失敗，保留驗證但放寬 X509 strict 旗標
CTX = ssl.create_default_context()
if hasattr(ssl, 'VERIFY_X509_STRICT'):
    CTX.verify_flags &= ~ssl.VERIFY_X509_STRICT


def http(url, data=None, headers=None, timeout=120, tries=5):
    h = {'User-Agent': UA}
    h.update(headers or {})
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers=h, method='POST' if data else 'GET')
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as e:  # noqa: BLE001
            last = e
            if i < tries - 1:
                time.sleep(min(60, 8 * (i + 1)))
    raise RuntimeError(f'{url} 失敗：{last}')


def num(s):
    try:
        v = float(str(s).replace(',', '').strip())
        return v if v == v and abs(v) != float('inf') else None
    except (TypeError, ValueError):
        return None


def rnd(v, d=2):
    return None if v is None else round(v, d)


def build(mkt, q, pe, f, bs, is_, k):
    P, E, B, O = {}, {}, {}, {}
    for r in q:
        P[r.get(k['code'])] = (num(r.get(k['close'])), num(r.get(k['tv'])), num(r.get('Change')))
    for r in pe:
        E[r.get(k['code'])] = r
    for r in bs:
        B[r.get(k['fcode'])] = num(r.get('每股參考淨值'))
    for r in is_:
        O[r.get(k['fcode'])] = num(r.get('其他收益及費損淨額'))
    out = []
    for r in f:
        code = r.get(k['fcode'])
        p = P.get(code)
        if not p or not p[0]:
            continue
        close, tv, chg = p
        ytd = num(r.get(k['eps']))
        if ytd is None:
            continue
        e = E.get(code)
        per = num(e.get(k['per'])) if e else None
        pb = num(e.get(k['pb'])) if e else None
        bv = B.get(code)
        if not bv and pb:
            bv = close / pb
        if not bv:
            continue
        qn = int(num(r.get('季別') or r.get('Season')) or 4)
        rem = 4 - qn
        ttm = close / per if per else None
        last_rem = ttm - ytd if (ttm is not None and rem > 0) else None
        avg_q = ytd / qn
        est_rem = 0 if rem == 0 else (min(last_rem, avg_q * rem) if last_rem is not None else avg_q * rem)
        if rem > 0 and last_rem is not None and last_rem > 0:
            surge = avg_q / (last_rem / rem)
        elif rem > 0 and last_rem is not None:
            surge = 99.0
        else:
            surge = 1.0
        op = num(r.get('營業利益')) or 0.0
        no = num(r.get('營業外收入及支出')) or 0.0
        rev = num(r.get('營業收入'))
        pre = op + no
        oth = O.get(code)
        full = re.sub(r'股份有限公司|\(股\)公司|有限公司', '', str(r.get(k['name']) or ''))
        short = (e.get(k['sname']) if e else None) or full
        out.append({
            'code': code, 'name': short, 'full': full, 'mkt': mkt, 'ind': r.get('產業別') or '',
            'close': close, 'chgPct': rnd(chg / (close - chg) * 100) if chg is not None and close - chg else None,
            'tv': rnd(tv / 1e6, 1) if tv is not None else None,
            'ytd': ytd, 'qn': qn, 'yr': str(r.get('年度') or r.get('Year') or ''),
            'fy': rnd(ytd + est_rem, 3), 'bv': rnd(bv), 'surge': rnd(surge, 2),
            'opm': rnd(op / rev * 100) if rev else None,
            'coreOpm': rnd((op - oth) / rev * 100) if rev and oth is not None else (rnd(op / rev * 100) if rev else None),
            'opOther': oth, 'noShare': rnd(no / pre * 100, 1) if pre > 0 else None,
        })
    return out


def clean(s):
    return re.sub(r'[\s\u3000]', '', str(s or ''))


def parse_cf(lst):
    L = [{'n': clean(x[0]), 'c': num(x[1]), 'p': num(x[2])} for x in lst]
    end = next((i for i, x in enumerate(L) if '收益費損項目合計' in x['n']), -1)
    if end < 0:
        end = next((i for i, x in enumerate(L) if '與營業活動相關之資產' in x['n']), -1)
    if end < 0:
        end = min(len(L), 25)
    items = [x for x in L[:end] if x['c'] and re.search(r'處分|透過損益按公允價值衡量|減損|廉價購買|租賃修改|喪失控制|清算', x['n'])
             and not re.search(r'預期信用|呆帳|存貨', x['n'])]
    one_time = -sum(x['c'] for x in items)

    def get(pat):
        return next((x for x in L if re.search(pat, x['n'])), None)
    pt = get(r'^本期稅前淨利') or get(r'稅前淨利')
    oc = get(r'^營業活動之淨現金流入')
    cap = sum(x['c'] or 0 for x in L if x['n'] == '取得不動產、廠房及設備')
    dis = sum(x['c'] or 0 for x in L if x['n'] == '處分不動產、廠房及設備')
    ocf = oc['c'] if oc else None
    items.sort(key=lambda x: -abs(x['c']))
    return {'pretax': pt['c'] if pt else None, 'ocf': ocf, 'ocfPrev': oc['p'] if oc else None,
            'capex': cap, 'fcf': ocf + cap + dis if ocf is not None else None, 'oneTime': one_time,
            'items': [[x['n'], -x['c']] for x in items[:6]]}


def fetch_cf(code, yr, qn):
    body = json.dumps({'companyId': code, 'dataType': '2', 'year': str(yr), 'season': str(qn), 'subsidiaryCompanyId': ''}).encode()
    txt = http('https://mops.twse.com.tw/mops/api/t164sb05', data=body, timeout=45, tries=2, headers={
        'Content-Type': 'application/json', 'Origin': 'https://mops.twse.com.tw', 'Referer': 'https://mops.twse.com.tw/mops/'})
    j = json.loads(txt)
    if j.get('code') != 200 or not (j.get('result') or {}).get('reportList'):
        raise RuntimeError(j.get('message') or '無資料')
    return parse_cf(j['result']['reportList'])


STOP = {'中華', '台灣', '統一', '國際', '亞洲', '全國', '東南', '大同', '聯合', '新光', '第一', '中國', '台中', '光明', '正道',
        '三商', '美國', '日本', '國產', '永信', '大成', '長榮', '華新', '台新', '元大', '國泰', '富邦'}


def parse_ptt(pages):
    posts = []
    for h in pages:
        for blk in h.split('<div class="r-ent">')[1:]:
            a = re.search(r'<a href="(/bbs/Stock/M\.[^"]+)">([^<]+)</a>', blk)
            if not a:
                continue
            t = html.unescape(a.group(2)).strip()
            if t.startswith('[公告]'):
                continue
            nr = re.search(r'<div class="nrec">(?:<span[^>]*>)?([^<]*)', blk)
            nr = (nr.group(1) if nr else '').strip()
            push = 100 if nr == '爆' else (-10 if nr.startswith('X') else int(nr) if nr.isdigit() else 0)
            d = re.search(r'<div class="date">\s*([^<]+)<', blk)
            posts.append({'t': t, 'u': 'https://www.ptt.cc' + a.group(1), 'push': push, 'd': d.group(1).strip() if d else ''})
    return posts


def hot_from_posts(posts, rows):
    codes = {r['code'] for r in rows}
    names = sorted([(r['name'], r['code']) for r in rows if r['name'] and len(r['name']) >= 2 and r['name'] not in STOP],
                   key=lambda x: -len(x[0]))
    # 標題中與發文日期相同的四位數（如 1216 代表 12/16）視為日期，不當股票代號
    dates = {p['d'].replace('/', '').strip().zfill(4) for p in posts if p['d']}
    H = {}
    for p in posts:
        hit = set()
        for c in re.findall(r'(?<!\d)\d{4}(?!\d)', p['t']):
            if c in codes and c not in dates and not re.match(r'^20(1[5-9]|2\d|30)$', c):
                hit.add(c)
        rest = p['t']
        for n, c in names:
            if n in rest:
                hit.add(c)
                rest = rest.replace(n, '□')
        for c in hit:
            h = H.setdefault(c, {'n': 0, 'push': 0, 'titles': []})
            h['n'] += 1
            h['push'] += max(0, p['push'])
            if len(h['titles']) < 3:
                h['titles'].append({'t': p['t'], 'u': p['u']})
    return H


def load_json(path, default):
    try:
        with open(path, encoding='utf-8') as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001
        return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--cf-limit', type=int, default=900, help='本次最多新查幾檔現金流量表')
    ap.add_argument('--cf-gap', type=float, default=1.0, help='每檔間隔秒數')
    ap.add_argument('--no-cf', action='store_true')
    ap.add_argument('--no-ptt', action='store_true')
    a = ap.parse_args()
    os.makedirs(OUT_DIR, exist_ok=True)

    raw = {}
    for k, u in SRC.items():
        print('下載', k, flush=True)
        raw[k] = json.loads(http(u))
        time.sleep(1.5)
    rows = build('上市', raw['tw_q'], raw['tw_pe'], raw['tw_f'], raw['tw_bs'], raw['tw_is'],
                 {'code': 'Code', 'close': 'ClosingPrice', 'tv': 'TradeValue', 'per': 'PEratio', 'pb': 'PBratio',
                  'eps': '基本每股盈餘(元)', 'name': '公司名稱', 'fcode': '公司代號', 'sname': 'Name'})
    rows += build('上櫃', raw['tp_q'], raw['tp_pe'], raw['tp_f'], raw['tp_bs'], raw['tp_is'],
                  {'code': 'SecuritiesCompanyCode', 'close': 'Close', 'tv': 'TransactionAmount', 'per': 'PriceEarningRatio',
                   'pb': 'PriceBookRatio', 'eps': '基本每股盈餘', 'name': 'CompanyName', 'fcode': 'SecuritiesCompanyCode', 'sname': 'CompanyName'})
    print('股票數', len(rows), flush=True)

    # 現金流量表：查估值低於中性價（12 倍本益比或 0.9 倍淨值）與 PTT 熱門股，結果依季別快取
    hot, hot_meta = {}, ''
    if not a.no_ptt:
        try:
            first = http('https://www.ptt.cc/bbs/Stock/index.html', headers={'Cookie': 'over18=1'}, timeout=30)
            pages = [first]
            m = re.search(r'index(\d+)\.html"[^>]*>[^<]*上頁', first)
            if m:
                n = int(m.group(1))
                for i in range(11):
                    try:
                        pages.append(http(f'https://www.ptt.cc/bbs/Stock/index{n - i}.html', headers={'Cookie': 'over18=1'}, timeout=30, tries=2))
                    except Exception as e:  # noqa: BLE001
                        print('PTT 頁面失敗', e)
                    time.sleep(0.5)
            posts = parse_ptt(pages)
            hot = hot_from_posts(posts, rows)
            ds = [p['d'] for p in posts if p['d']]
            hot_meta = f'最近 {len(posts)} 篇文章標題（{ds[-1] if ds else ""}–{ds[0] if ds else ""}）中被提到的次數；依代號或簡稱比對，可能有誤判。'
            print('PTT 文章', len(posts), flush=True)
        except Exception as e:  # noqa: BLE001
            hot_meta = f'PTT 讀取失敗：{e}'
            print(hot_meta)

    cache_path = os.path.join(OUT_DIR, 'cf_cache.json')
    cache = load_json(cache_path, {})
    cf_status = ''
    if not a.no_cf:
        def neu(r):
            return max(12 * r['fy'], 0.9 * r['bv'])
        todo = [r for r in rows if (r['fy'] > 0 and r['close'] < neu(r)) or r['code'] in hot]
        todo.sort(key=lambda r: r['close'] / neu(r) if r['fy'] > 0 else 9)
        todo = [r for r in todo if f"{r['code']}_{r['yr']}_{r['qn']}" not in cache or 'err' in cache[f"{r['code']}_{r['yr']}_{r['qn']}"]][:a.cf_limit]
        ok = fail = 0
        for i, r in enumerate(todo):
            key = f"{r['code']}_{r['yr']}_{r['qn']}"
            try:
                cache[key] = fetch_cf(r['code'], r['yr'], r['qn'])
                ok += 1
            except Exception as e:  # noqa: BLE001
                cache[key] = {'err': str(e)[:80]}
                fail += 1
                if fail >= 15 and ok == 0:
                    print('公開資訊觀測站連續失敗，停止查詢：', e)
                    break
            if (i + 1) % 50 == 0:
                print(f'現金流 {i + 1}/{len(todo)}', flush=True)
            time.sleep(a.cf_gap)
        cf_status = f'本次新查 {ok} 檔，失敗 {fail} 檔'
        # 只保留目前季別的快取
        cur = {f"{r['code']}_{r['yr']}_{r['qn']}" for r in rows}
        cache = {k: v for k, v in cache.items() if k in cur}
        with open(cache_path, 'w', encoding='utf-8') as fh:
            json.dump(cache, fh, ensure_ascii=False, separators=(',', ':'))
        print(cf_status, flush=True)

    f0 = (raw['tw_f'] or [{}])[0]
    meta = {
        'generatedAt': datetime.now(TPE).strftime('%Y/%m/%d %H:%M'),
        'twDate': (raw['tw_q'] or [{}])[0].get('Date', ''), 'tpDate': (raw['tp_q'] or [{}])[0].get('Date', ''),
        'reportYear': f0.get('年度', ''), 'reportSeason': f0.get('季別', ''),
        'hotMeta': hot_meta, 'cfStatus': cf_status,
    }
    cf_out = {k: v for k, v in cache.items() if 'err' not in v}
    data = {'meta': meta, 'rows': rows, 'cf': cf_out, 'hot': hot}
    with open(os.path.join(OUT_DIR, 'latest.json'), 'w', encoding='utf-8') as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(',', ':'))
    print('完成', meta, flush=True)


if __name__ == '__main__':
    sys.exit(main())
