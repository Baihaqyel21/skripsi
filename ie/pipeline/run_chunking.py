"""Chunk semua hasil prapemrosesan dalam satu folder dan cetak statistik uji coba.
Pemakaian: python run_chunking.py <folder_hasil_prapemrosesan>
"""
import sys, os, glob, json, statistics, collections
sys.path.insert(0, os.path.dirname(__file__))
from chunking import chunk_article, ntok, MAX_TOKENS, OVERLAP

sys.stdout.reconfigure(encoding='utf-8')
res = sys.argv[1]
allc = []
for f in sorted(glob.glob(os.path.join(res, '*.json'))):
    if f.endswith('_chunks.json'):
        continue
    pre = json.load(open(f, encoding='utf-8'))
    if 'failure' in pre:
        continue
    ch = chunk_article(pre, pre['segmentation_version'])
    json.dump(ch, open(f[:-5] + '_chunks.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    # cakupan: setiap karakter paragraf masuk ke satu chunk (di luar overlap)
    pars = {p['par_id']: p for s in pre['sections'] for p in s['paragraphs']}
    cov = collections.defaultdict(list)
    for c in ch:
        for u in c['units']:
            cov[u['par_id']].append((u['start'], u['end']))
    gaps = 0
    for pid, p in pars.items():
        iv = sorted(cov.get(pid, []))
        pos = 0
        for a, b in iv:
            if p['text'][pos:a].strip():
                gaps += 1
            pos = max(pos, b)
        if p['text'][pos:].strip():
            gaps += 1
    nt = [c['n_tokens'] for c in ch]
    small = sum(1 for n in nt if n < 100)
    secs = collections.Counter(c['section_id'] for c in ch)
    cross = sum(1 for c in ch if len(c['pages']) > 1)
    print(f"{pre['article_id']}: {len(ch)} chunk | token min {min(nt)} median {statistics.median(nt):.0f} maks {max(nt)} | "
          f"<100 token {small} | lintas halaman {cross} | bagian {len(secs)} | celah cakupan {gaps} | "
          f"overlap>0 {sum(1 for c in ch if c['overlap_tokens'])}")
    allc += ch
nt = [c['n_tokens'] for c in allc]
print(f"TOTAL {len(allc)} chunk | median {statistics.median(nt):.0f} | maks {max(nt)} (batas {MAX_TOKENS}) | "
      f"overlap maks {max(c['overlap_tokens'] for c in allc)} (batas {OVERLAP})")
