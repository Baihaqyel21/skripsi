"""Pemetaan bukti acuan ke chunk (protokol Bagian 10). Tidak memakai retrieval atau keluaran model.

python gold_map.py <folder_pdf> <folder_keluaran>
Keluaran: gold_map.json (per pasangan: unit bukti, chunk pendukung, jenis), tinjau_manual.csv (kasus parsial & tidak terpetakan).
Keputusan manual ditulis di manual_override.json: {"IE12_2|Research design|1": {"chunks": ["..."], "alasan": "..."}}.
"""
import sys, os, re, json, glob, csv
B = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf-8')
from preprocess import process, alnum
from chunking import chunk_article

# kutipan yang merupakan satu kalimat terputus pergantian halaman (diperiksa di PDF, 2026-11-25)
MERGE = {('IE03_1', 'Research gap'): [1, 2], ('IE06_2', 'Dataset'): [1, 2], ('IE07_2', 'Research contribution'): [1, 2]}


def merge_units(art, aspek, bukti):
    units = []
    m = MERGE.get((art, aspek), [])
    for k, e in enumerate(bukti, 1):
        if k in m and k != m[0]:
            units[-1]['parts'].append(e); units[-1]['idx'].append(k)
        else:
            units.append({'parts': [e], 'idx': [k]})
    return units


def run_len(a, b):
    lo, hi = 0, len(a)
    while lo < hi:
        m = (lo + hi + 1) // 2
        if any(a[i:i + m] in b for i in range(len(a) - m + 1)):
            lo = m
        else:
            hi = m - 1
    return lo


def support(unit, A):
    """(jenis, {indeks chunk}): utuh = seluruh teks unit; parsial = >= 1 kalimat utuh atau >= 50% bersambung."""
    q = ''.join(alnum(p['kutipan']) for p in unit['parts'])
    hit = {i for i, t in enumerate(A) if q in t}
    if hit:
        return 'utuh', hit
    sents = [x for p in unit['parts'] for x in (alnum(s) for s in re.split(r'(?<=[.!?;])\s+|\s*[•–]\s+', p['kutipan'])) if len(x) >= 25]
    hit = {i for i, t in enumerate(A) if any(x in t for x in sents) or run_len(q, t) >= 0.5 * len(q)}
    return ('parsial', hit) if hit else ('hilang', set())


def main(src, out):
    os.makedirs(out, exist_ok=True)
    ov_path = os.path.join(out, 'manual_override.json')
    ov = json.load(open(ov_path, encoding='utf-8')) if os.path.exists(ov_path) else {}
    used, gold, review, cnt = set(), {}, [], {'utuh': 0, 'parsial': 0, 'hilang': 0, 'manual': 0}
    merged = []
    for f in sorted(glob.glob(os.path.join(src, '*.pdf'))):
        art = os.path.basename(f)[:-4]
        pre = process(f, art)
        C = chunk_article(pre, pre['segmentation_version'])
        ids = {c['chunk_id'] for c in C}
        A = [alnum(c['text']) for c in C]
        for a in json.load(open(os.path.join(B, 'anotasi_draft_json', art + '.json'), encoding='utf-8')):
            rec = {'status': a['status'], 'segmentation_version': pre['segmentation_version'], 'units': []}
            for u in merge_units(art, a['aspek'], a['bukti']):
                if len(u['idx']) > 1:
                    merged.append((art, a['aspek'], u['idx']))
                kind, hit = support(u, A)
                chunks = sorted(C[i]['chunk_id'] for i in hit)
                key = f"{art}|{a['aspek']}|{u['idx'][0]}"
                text = ' … '.join(p['kutipan'] for p in u['parts'])
                if key in ov:
                    used.add(key)
                    assert set(ov[key]['chunks']) <= ids, (key, 'chunk tidak ada')
                    kind, chunks = 'manual', ov[key]['chunks']
                cnt[kind] += 1
                if kind in ('parsial', 'hilang'):
                    review.append([key, kind, u['parts'][0]['halaman'], text, ' '.join(chunks)])
                rec['units'].append({'idx': u['idx'], 'kind': kind, 'chunks': chunks, 'pages': [p['halaman'] for p in u['parts']]})
            rec['eligible'] = a['status'] == 'tersedia' and any(x['chunks'] for x in rec['units'])
            gold[f"{art}|{a['aspek']}"] = rec
    assert used == set(ov), f'override tidak terpakai: {set(ov) - used}'
    json.dump(gold, open(os.path.join(out, 'gold_map.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(os.path.join(out, 'tinjau_manual.csv'), 'w', encoding='utf-8-sig', newline='') as g:
        w = csv.writer(g); w.writerow(['kunci', 'jenis', 'halaman', 'kutipan', 'chunk_kandidat']); w.writerows(review)
    print('pasangan', len(gold), '| layak', sum(x['eligible'] for x in gold.values()), '| unit', sum(len(x['units']) for x in gold.values()), cnt)
    print('unit gabungan:', merged)
    for x in review:
        print('TINJAU', x[0], x[1], 'hlm', x[2], '|', x[3][:110], '|', x[4])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
