"""Jalankan prapemrosesan pada satu folder PDF; tulis JSON terstruktur dan ringkasan bacaan manusia.

Pemakaian: python run_preprocess.py <folder_pdf> <folder_keluaran>
"""
import sys, os, glob, json
sys.path.insert(0, os.path.dirname(__file__))
from preprocess import process, SEG_VERSION

sys.stdout.reconfigure(encoding='utf-8')
src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
for f in sorted(glob.glob(os.path.join(src, '*.pdf'))):
    aid = os.path.basename(f)[:-4]
    try:
        r = process(f, aid)
    except Exception as e:
        print(f'{aid}: GAGAL {type(e).__name__}: {e}')
        json.dump({'article_id': aid, 'failure': f'{type(e).__name__}: {e}'}, open(os.path.join(out, aid + '.json'), 'w'))
        continue
    json.dump(r, open(os.path.join(out, aid + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(os.path.join(out, aid + '_outline.txt'), 'w', encoding='utf-8') as g:
        g.write(f"{aid} | {SEG_VERSION} | halaman {r['n_pages']} | body {r['body_size']} | mode {r['log']['heading_mode']}\n")
        for s in r['sections']:
            kinds = {}
            for p in s['paragraphs']:
                kinds[p['kind']] = kinds.get(p['kind'], 0) + 1
            n = sum(len(p['text']) for p in s['paragraphs'])
            g.write(f"{'  ' * (s['level'] - 1)}[{s['kind']}] {s['label']} {s['title']}  (hlm {s['page']}, {n} char, {kinds})\n")
        g.write('\nLOG\n')
        for k, v in r['log'].items():
            g.write(f'{k}: {v}\n')
        g.write('\nTEKS\n')
        for s in r['sections']:
            g.write(f"\n=== {' > '.join(s['path'])}\n")
            for p in s['paragraphs']:
                g.write(f"[{p['kind']} p{','.join(map(str, p['pages']))}] {p['text']}\n")
    heads = [s for s in r['sections'] if s['kind'] in ('numbered', 'run-in', 'appendix', 'style')]
    print(f"{aid}: {r['n_pages']} hlm | mode {r['log']['heading_mode']} | {len(r['sections'])} bagian "
          f"({len(heads)} bernomor/gaya) | ref hlm {r['log']['references_pages']} | sampul {r['log']['cover_pages']} | "
          f"abstrak {r['log']['abstract_marker_found']} | OCR {r['log']['ocr_candidates']}")
