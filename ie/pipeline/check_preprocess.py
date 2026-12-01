"""Pemeriksaan kualitas hasil prapemrosesan (untuk uji coba dan pencatatan bukti hilang).

Untuk tiap artikel:
- cakupan: baris teks PDF mentah (>= 25 karakter alfanumerik) yang isinya masih ada di teks terstruktur;
  baris yang hilang dikelompokkan: halaman daftar pustaka, header/footer/sampul/boilerplate (tercatat di log), lainnya;
- paragraf yatim: paragraf badan yang diawali huruf kecil (indikasi urutan baca/penggabungan gagal);
- jumlah bagian per jenis dan panjang teks per jenis paragraf.
Pemakaian: python check_preprocess.py <folder_pdf> <folder_hasil>
"""
import sys, os, glob, json, re, collections
sys.path.insert(0, os.path.dirname(__file__))
import pymupdf
from preprocess import alnum, norm_text

sys.stdout.reconfigure(encoding='utf-8')
src, res = sys.argv[1], sys.argv[2]
rows = []
for f in sorted(glob.glob(os.path.join(res, '*.json'))):
    if f.endswith('_chunks.json'):
        continue
    r = json.load(open(f, encoding='utf-8'))
    aid = r['article_id']
    if 'failure' in r:
        print(aid, 'GAGAL', r['failure']); continue
    kept = ''.join(alnum(((s['label'] + ' ') if s['label'] else '') + s['title']) + ''.join(alnum(p['text']) for p in s['paragraphs'])
                   for s in r['sections']) + alnum('Abstract')
    doc = pymupdf.open(os.path.join(src, aid + '.pdf'))
    log = r['log']
    logged = ' '.join([*log['header_footer'].keys(), *[t for _, t in log['boilerplate']], *[t for _, t in log['front_matter_dropped']]])
    lg = alnum(logged)
    tot = found = 0
    lost = collections.defaultdict(list)
    for pno, page in enumerate(doc, 1):
        for line in page.get_text().split('\n'):
            a = alnum(line)
            if len(a) < 25:
                continue
            tot += 1
            if a in kept or re.sub('^abstract', '', a) in kept:
                found += 1
            elif pno in log['references_pages']:
                lost['daftar pustaka/biografi'].append((pno, line))
            elif pno in log['cover_pages']:
                lost['halaman sampul'].append((pno, line))
            elif a[:40] in lg:
                lost['header/footer/boilerplate/bagian depan'].append((pno, line))
            else:
                lost['lainnya'].append((pno, line))
    kinds = collections.Counter()
    orphan = []
    for s in r['sections']:
        for p in s['paragraphs']:
            kinds[p['kind']] += len(p['text'])
            if p['kind'] == 'body' and re.match(r'^[a-z]', p['text']):
                orphan.append((p['pages'], p['text'][:80]))
    nb = sum(1 for s in r['sections'] for p in s['paragraphs'] if p['kind'] == 'body')
    heads = collections.Counter(s['kind'] for s in r['sections'])
    rows.append(aid)
    print(f"\n#### {aid}: baris PDF {tot}, tertahan {found} ({found / tot:.1%}); hilang: " +
          ', '.join(f'{k} {len(v)}' for k, v in lost.items()))
    print(f"  bagian {dict(heads)} | karakter per jenis {dict(kinds)} | paragraf badan {nb}, yatim {len(orphan)}")
    for pg, line in lost.get('lainnya', [])[:12]:
        print(f'    [hilang-lainnya p{pg}] {line[:110]}')
    for pg, t in orphan[:6]:
        print(f'    [yatim p{pg}] {t}')
