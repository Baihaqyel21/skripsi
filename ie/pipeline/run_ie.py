"""Jalankan alur IE pada satu folder PDF untuk ketiga konfigurasi section priority.

python run_ie.py <folder_pdf> <folder_keluaran> [--trial] [--config SP0,SP05,SP10]

Keluaran: <folder_keluaran>/<konfigurasi>/<artikel>.json. Tiap konfigurasi dijalankan terpisah penuh (prapemrosesan sampai jawaban)
agar latency sebanding. Tanpa --trial, run ditolak kecuali protokol/LOCK.json ada dan semua hash cocok (protokol Bagian 13).
Dengan --trial, artikel pilot ditolak berdasarkan hash isi PDF. Dipakai juga oleh Information_Extraction.ipynb.
"""
import sys
import os
import glob
import json
import time
import hashlib
import subprocess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))


def sha(f):
    return hashlib.sha256(open(f, 'rb').read()).hexdigest()


def guard(src, trial):
    """Kembalikan daftar PDF bila run diizinkan; hentikan bila tidak."""
    pilot_hash = {sha(f) for f in glob.glob(os.path.join(ROOT, 'Sample IE', '*.pdf'))}
    pdfs = sorted(glob.glob(os.path.join(src, '*.pdf')))
    assert pdfs, 'tidak ada PDF'
    assert len(pilot_hash) == 30, 'folder pilot tidak lengkap'
    if trial:
        bad = [f for f in pdfs if sha(f) in pilot_hash]
        assert not bad, f'run uji coba tidak boleh memakai artikel pilot: {bad}'
    else:
        path = os.path.join(ROOT, 'protokol', 'LOCK.json')
        assert os.path.exists(path), 'LOCK.json belum ada; run pilot ditolak'
        for rel, h in json.load(open(path, encoding='utf-8'))['files'].items():
            assert sha(os.path.join(ROOT, rel)) == h, f'hash berbeda: {rel}'
    return pdfs


def run_article(f, lam, emb, gen, trial, config):
    import torch
    import rag
    from preprocess import process
    from chunking import chunk_article

    def now():
        torch.cuda.synchronize()
        return time.perf_counter()

    aid = os.path.basename(f)[:-4]
    rec = {'article_id': aid, 'trial': trial, 'configuration': config, 'lambda': lam}
    t0 = now()
    try:
        pre = process(f, aid)
        chunks = chunk_article(pre, pre['segmentation_version'])
        ix = rag.build_index(emb, chunks)
    except Exception as e:
        rec['failure'] = {'stage': 'preprocess_index', 'error': f'{type(e).__name__}: {e}'}
        return rec, None
    t_pre, t_ret, t_gen = now() - t0, 0.0, 0.0
    rec.update(segmentation_version=pre['segmentation_version'], ocr_candidates=pre['log']['ocr_candidates'],
               n_chunks=len(chunks), aspects=[])
    for asp in rag.CFG['aspects']:
        a = now()
        hits = rag.retrieve(ix, emb([asp['query']])[0], chunks, asp['aspect'], lam)
        ctx = [chunks[h.pop('i')] for h in hits]
        b = now()
        raw, n_in, n_out, trunc = gen(rag.build_messages(asp, ctx))
        c = now()
        t_ret += b - a
        t_gen += c - b
        o, err = rag.parse(raw)
        flags, quotes = rag.check(o, asp, ctx) if o else ([], [])
        rec['aspects'].append({'aspect': asp['aspect'], 'retrieved': hits, 'raw': raw, 'parsed': o,
                               'processing_failure': err, 'truncated': trunc, 'structure_flags': flags,
                               'quote_checks': quotes, 'tokens_in': n_in, 'tokens_out': n_out})
    rec['latency_s'] = {'preprocess_index': t_pre, 'retrieval': t_ret, 'generation': t_gen, 'total': now() - t0}
    return rec, chunks


def summary(rec):
    if 'failure' in rec:
        return {'artikel': rec['article_id'], 'gagal_prapemrosesan': rec['failure']['error']}
    A = rec['aspects']
    Q = [q for x in A for q in x['quote_checks']]
    return {'artikel': rec['article_id'], 'chunk': rec['n_chunks'],
            'gagal_format': sum(bool(x['processing_failure']) for x in A),
            'available': sum(bool(x['parsed']) and x['parsed']['status'] == 'available' for x in A),
            'not_reported': sum(bool(x['parsed']) and x['parsed']['status'] == 'not reported' for x in A),
            'kutipan': len(Q), 'kutipan_di_konteks': sum(q['in_context'] for q in Q),
            'halaman_cocok': sum(q['pages_in_chunk_metadata'] for q in Q), 'detik': round(rec['latency_s']['total'], 1)}


def run_config(pdfs, out, config, emb, gen, trial, on_article=None):
    """Jalankan satu konfigurasi; artikel yang keluarannya sudah ada dilewati (dapat dilanjutkan)."""
    import rag
    d = os.path.join(out, config)
    os.makedirs(d, exist_ok=True)
    cfgfile = os.path.join(d, 'config_used.json')
    if os.path.exists(cfgfile):
        assert json.load(open(cfgfile, encoding='utf-8')) == rag.CFG, f'{d}: config berbeda dari run sebelumnya'
    else:
        json.dump(rag.CFG, open(cfgfile, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        open(os.path.join(d, 'pip_freeze.txt'), 'w', encoding='utf-8').write(
            subprocess.run([sys.executable, '-m', 'pip', 'freeze'], capture_output=True, text=True).stdout)
    lam = rag.SP['configurations'][config]
    res = []
    for f in pdfs:
        dst = os.path.join(d, os.path.basename(f)[:-4] + '.json')
        if os.path.exists(dst):
            rec = json.load(open(dst, encoding='utf-8'))
        else:
            rec, chunks = run_article(f, lam, emb, gen, trial, config)
            if chunks is not None:
                json.dump({'chunks': chunks}, open(dst[:-5] + '_chunks.json', 'w', encoding='utf-8'), ensure_ascii=False)
            json.dump(rec, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        res.append(summary(rec))
        if on_article:
            on_article(res[-1])
    return res


def load_models():
    """Muat BGE-M3 dan Qwen, lalu pemanasan agar artikel pertama tidak menanggung waktu inisialisasi."""
    import rag
    emb, gen = rag.Embedder(), rag.Generator()
    emb(['warm-up'])
    gen([{'role': 'user', 'content': 'Say ok.'}])
    return emb, gen


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    src, out, trial = sys.argv[1], sys.argv[2], '--trial' in sys.argv
    pdfs = guard(src, trial)
    import rag
    names = sys.argv[sys.argv.index('--config') + 1].split(',') if '--config' in sys.argv else list(rag.SP['configurations'])
    emb, gen = load_models()
    for n in names:
        run_config(pdfs, out, n, emb, gen, trial, lambda r, n=n: print(n, r, flush=True))
