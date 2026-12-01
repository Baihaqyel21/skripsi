"""Perbandingan tiga konfigurasi section priority dan lembar pemeriksaan bukti (protokol Bagian 11 dan 12e).

python compare.py <folder_run> <gold_map.json> <folder_anotasi_json> <folder_keluaran> [--no-bertscore]
"""
import sys, os, json, glob, csv, random
from itertools import combinations
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evaluate as ev

CONF = list(ev.CFG['section_priority']['configurations'])
LABEL = ev.CFG['section_priority']['labels']
ALPHA = ev.CFG['evaluation']['comparison']['statistics']['alpha']
mean = lambda v: sum(v) / len(v) if v else None


def load_rows(out, config):
    rows = list(csv.DictReader(open(os.path.join(out, config, 'per_pasangan.csv'), encoding='utf-8-sig')))
    for r in rows:
        for k in ('hit', 'units_total', 'units_covered', 'n_quotes', 'q_context'):
            r[k] = int(r[k])
        for k in ('rr', 'rougeL', 'bertscore'):
            r[k] = float(r[k]) if r[k] != '' else None
        r['eligible'] = r['eligible'] == 'True'
    return {r['key']: r for r in rows}


def equal_aspect(pairs, rows, field):
    """Rata-rata per aspek, lalu bobot sama antaraspek (proposal 3.3.9). Kembalikan (nilai, jumlah aspek)."""
    v = []
    for a in ev.ASP:
        x = [rows[k][field] for k in pairs if rows[k]['aspek'] == a and rows[k][field] is not None]
        if x:
            v.append(mean(x))
    return mean(v), len(v)


def holm(p):
    """Nilai p terkoreksi Holm, urutan masukan dipertahankan."""
    order = sorted(range(len(p)), key=lambda i: p[i])
    adj, cur = [0.0] * len(p), 0.0
    for r, i in enumerate(order):
        cur = max(cur, (len(p) - r) * p[i])
        adj[i] = min(1.0, cur)
    return adj


def article_scores(rows, pairs, value):
    """Rata-rata nilai pasangan dalam tiap artikel."""
    d = {}
    for k in pairs:
        d.setdefault(rows[k]['artikel'], []).append(value(rows[k]))
    return {a: mean(v) for a, v in d.items()}


def test_metric(S):
    """S: {konfigurasi: {artikel: skor}}. Friedman, lalu Wilcoxon signed-rank (zsplit) dengan Holm."""
    from scipy.stats import friedmanchisquare, wilcoxon
    arts = sorted(set.intersection(*(set(S[c]) for c in CONF)))
    X = {c: [S[c][a] for a in arts] for c in CONF}
    r = {'n_artikel': len(arts), 'rata_rata': {c: mean(X[c]) for c in CONF}}
    same = all(X[a] == X[b] for a, b in combinations(CONF, 2))
    if same or len(arts) < 3:
        r['friedman'] = {'statistik': 0.0, 'p': 1.0} if same else {'statistik': None, 'p': None}
    else:
        f = friedmanchisquare(*(X[c] for c in CONF))
        r['friedman'] = {'statistik': float(f.statistic), 'p': float(f.pvalue)}
    raw, pairs = [], list(combinations(CONF, 2))
    for a, b in pairs:
        d = [y - x for x, y in zip(X[a], X[b])]
        p = 1.0 if not any(d) else float(wilcoxon(X[b], X[a], zero_method='zsplit', alternative='two-sided').pvalue)
        raw.append((mean(d), sum(x > 0 for x in d), sum(x < 0 for x in d), p))
    adj = holm([x[3] for x in raw])
    r['wilcoxon'] = [{'pasangan': f'{b} - {a}', 'selisih_rata_rata': x[0], 'artikel_naik': x[1], 'artikel_turun': x[2], 'p': x[3], 'p_holm': q}
                     for (a, b), x, q in zip(pairs, raw, adj)]
    r['friedman_signifikan'] = r['friedman']['p'] is not None and r['friedman']['p'] < ALPHA
    return r


def main(run, gold_path, ann, out, bertscore=True):
    os.makedirs(out, exist_ok=True)
    res = {c: ev.main(os.path.join(run, c), gold_path, ann, os.path.join(out, c), bertscore) for c in CONF}
    rows = {c: load_rows(out, c) for c in CONF}
    keys = sorted(set.intersection(*(set(rows[c]) for c in CONF)))
    assert all(set(rows[c]) == set(keys) for c in CONF), 'pasangan antarkonfigurasi berbeda (ada artikel gagal prapemrosesan?)'
    elig = [k for k in keys if rows[CONF[0]][k]['eligible']]
    cov = [k for k in elig if rows[CONF[0]][k]['units_total'] >= 2]
    sim = ['rougeL'] + (['bertscore'] if bertscore else [])
    avail = {c: [k for k in keys if rows[c][k]['rougeL'] is not None] for c in CONF}
    comp = sorted(set.intersection(*(set(avail[c]) for c in CONF)))
    R = {'n_pasangan': len(keys), 'n_layak_retrieval': len(elig), 'n_coverage': len(cov),
         'n_available_case': {c: len(avail[c]) for c in CONF}, 'n_complete_case': len(comp), 'konfigurasi': {}}
    for c in CONF:
        x = {'hit@5': equal_aspect(elig, rows[c], 'hit'), 'mrr@5': equal_aspect(elig, rows[c], 'rr'),
             'coverage': (res[c]['summary']['coverage']['mean_over_aspects'], res[c]['summary']['coverage']['n_aspects']),
             'status_macro_f1': (res[c]['summary']['status_macro_f1']['mean_over_aspects'], res[c]['summary']['status_macro_f1']['n_aspects'])}
        for m in sim:
            x[m + '_available_case'] = equal_aspect(avail[c], rows[c], m)
            x[m + '_complete_case'] = equal_aspect(comp, rows[c], m)
        R['konfigurasi'][c] = {k: {'nilai': v[0], 'n_aspek': v[1]} for k, v in x.items()}
        R['konfigurasi'][c].update(gagal_format=res[c]['processing_failures'], prapemrosesan_gagal=res[c]['prefail'],
                                   sumber_kesalahan_status=res[c]['status_error_source'], latency=res[c].get('latency'))
    T = {'hit@5': {c: article_scores(rows[c], elig, lambda r: r['hit']) for c in CONF},
         'mrr@5': {c: article_scores(rows[c], elig, lambda r: r['rr']) for c in CONF},
         'coverage': {c: article_scores(rows[c], cov, lambda r: r['units_covered'] / r['units_total']) for c in CONF}}
    for m in sim:
        T[m + '_complete_case'] = {c: article_scores(rows[c], comp, lambda r, m=m: r[m]) for c in CONF}
    R['uji_statistik'] = {m: test_metric(S) for m, S in T.items()}
    json.dump(R, open(os.path.join(out, 'perbandingan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return R


def quote_flags(quote, pages, doc, joined):
    """Bendera bantu: kutipan bersambung di teks PDF; setiap halaman yang disebut memuat bagian dari kutipan."""
    q = ev_alnum(quote)
    if not q:
        return False, False
    found = q in joined['text']
    where = set()
    st = joined['text'].find(q)
    while st >= 0:
        where |= {p for p, a, b in joined['spans'] if a < st + len(q) and b > st}
        st = joined['text'].find(q, st + 1)
    pg = [p for p in pages if isinstance(p, int)] if isinstance(pages, list) else []
    return found, bool(pg) and len(pg) == len(pages) and bool(where) and set(pg) <= where


def ev_alnum(t):
    from preprocess import alnum
    return alnum(t)


def pdf_text(path):
    import pymupdf
    d = pymupdf.open(path)
    out = []
    for mode in (False, True):                       # urutan asli PDF dan urutan posisi; kutipan cukup ditemukan di salah satunya
        text, spans = '', []
        for i, p in enumerate(d, 1):
            a = ev_alnum(p.get_text(sort=mode))
            spans.append((i, len(text), len(text) + len(a)))
            text += a
        out.append({'text': text, 'spans': spans})
    return out


def chunk_text(chunks):
    """Teks hasil prapemrosesan (urutan baca dan pemenggalan sudah diperbaiki), untuk kutipan yang terpecah di teks PDF mentah."""
    return [(ev_alnum(c['text']), set(c['pages'])) for c in chunks]


def evidence_sheet(run, pdf_dir, out, seed=42):
    """Lembar pemeriksaan bukti: satu baris per kutipan, jawaban identik antarkonfigurasi sekali saja, urutan acak, tanpa nama konfigurasi."""
    os.makedirs(out, exist_ok=True)
    rule = {a['aspect']: a['rule'] for a in ev.CFG['aspects']}
    U, text, ctext = {}, {}, {}
    for c in CONF:
        for f in sorted(glob.glob(os.path.join(run, c, '*.json'))):
            if f.endswith('_chunks.json') or os.path.basename(f) == 'config_used.json':
                continue
            r = json.load(open(f, encoding='utf-8'))
            if 'failure' in r:
                continue
            for a in r['aspects']:
                p = a['parsed']
                if not (p and p.get('status') == 'available'):
                    continue
                key = (r['article_id'], a['aspect'], json.dumps([p['information'], p['evidence']], ensure_ascii=False, sort_keys=True))
                U.setdefault(key, {'p': p, 'conf': []})['conf'].append(c)
                if r['article_id'] not in text:
                    text[r['article_id']] = pdf_text(os.path.join(pdf_dir, r['article_id'] + '.pdf'))
                    ctext[r['article_id']] = chunk_text(json.load(open(f[:-5] + '_chunks.json', encoding='utf-8'))['chunks'])
    items = sorted(U.items())
    random.Random(seed).shuffle(items)
    sheet, keymap = [], []
    for n, ((aid, asp, _), v) in enumerate(items, 1):
        E = v['p']['evidence'] if isinstance(v['p']['evidence'], list) else []
        keymap.append([n, aid, asp, ' '.join(v['conf'])])
        for j, e in enumerate(E or [{}], 1):
            q = e.get('quote', '') if isinstance(e, dict) else ''
            pg = e.get('pages', []) if isinstance(e, dict) else []
            F = [quote_flags(q, pg, None, t) for t in text[aid]] if q else [(False, False)]
            fs, fp = any(x[0] for x in F), any(x[1] for x in F)
            if q and not fs:                          # cadangan: teks hasil prapemrosesan
                hit = [pgs for t, pgs in ctext[aid] if ev_alnum(q) and ev_alnum(q) in t]
                fs = bool(hit)
                fp = bool(hit) and bool(pg) and set(pg) <= set().union(*hit)
            sheet.append([n, j, len(E), aid, asp, rule[asp], v['p']['information'], q, ', '.join(map(str, pg)) if isinstance(pg, list) else str(pg),
                          'ya' if fs else 'tidak', 'ya' if fp else 'tidak', '', '', '', ''])
    H = ['no_jawaban', 'no_kutipan', 'jumlah_kutipan', 'artikel', 'aspek', 'aturan_aspek', 'jawaban_model', 'kutipan', 'halaman_disebut',
         'bantu_kutipan_di_sumber', 'bantu_halaman_tepat', 'PENILAIAN_kutipan_di_sumber', 'PENILAIAN_mendukung_aspek', 'PENILAIAN_halaman_tepat', 'catatan']
    for name, head, data in (('lembar_pemeriksaan_bukti.csv', H, sheet), ('kunci_JANGAN_DIBUKA.csv', ['no_jawaban', 'artikel', 'aspek', 'konfigurasi'], keymap)):
        with open(os.path.join(out, name), 'w', encoding='utf-8-sig', newline='') as g:
            csv.writer(g).writerows([head] + data)
    return len(items), len(sheet)


def evidence_result(out):
    """Gabungkan penilaian penulis dengan kunci: pasangan lulus hanya bila semua kutipannya lulus."""
    S = list(csv.DictReader(open(os.path.join(out, 'lembar_pemeriksaan_bukti.csv'), encoding='utf-8-sig')))
    K = {r['no_jawaban']: r for r in csv.DictReader(open(os.path.join(out, 'kunci_JANGAN_DIBUKA.csv'), encoding='utf-8-sig'))}
    cols = ['PENILAIAN_kutipan_di_sumber', 'PENILAIAN_mendukung_aspek', 'PENILAIAN_halaman_tepat']
    kosong = sum(r[c].strip().lower() not in ('ya', 'tidak') for r in S for c in cols)
    if kosong:
        return {'belum_lengkap': kosong}
    res = {}
    for n, k in K.items():
        rs = [r for r in S if r['no_jawaban'] == n]
        ok = {c: all(r[c].strip().lower() == 'ya' for r in rs) for c in cols}
        for conf in k['konfigurasi'].split():
            res.setdefault(conf, []).append((k['aspek'], ok))
    return {c: {col: mean([mean([o[col] for a, o in v if a == asp]) for asp in ev.ASP if any(a == asp for a, _ in v)]) for col in cols} | {'n': len(v)}
            for c, v in res.items()}


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    print(json.dumps(main(a[0], a[1], a[2], a[3], '--no-bertscore' not in sys.argv), ensure_ascii=False, indent=1))
