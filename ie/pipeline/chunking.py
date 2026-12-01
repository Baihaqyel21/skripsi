"""Chunking (protokol IE Bagian 4).

- Tokenizer Qwen2.5-7B-Instruct (revisi terkunci).
- Per bagian/subbagian: paragraf dikemas berurutan ke chunk <= 512 token TERMASUK overlap.
- Paragraf terlalu panjang dipotong per kalimat; kalimat terlalu panjang dipotong per token.
- Overlap <= 64 token dari ekor chunk sebelumnya di bagian yang sama, dipangkas ke batas kata.
- Pergantian bagian mengakhiri kelompok; pergantian halaman tidak.
"""
import os, re

os.environ.setdefault('HF_HOME', r'D:\haqy\Skripsi\hf_cache')
from transformers import AutoTokenizer

MODEL = 'Qwen/Qwen2.5-7B-Instruct'
REVISION = 'a09a35458c702b33eeacc393d103063234e8bc28'
MAX_TOKENS = 512
OVERLAP = 64
_tok = None


def tokenizer():
    global _tok
    if _tok is None:
        _tok = AutoTokenizer.from_pretrained(MODEL, revision=REVISION, local_files_only=True)
    return _tok


def ntok(text):
    return len(tokenizer()(text, add_special_tokens=False)['input_ids'])


ABBR = r'(?<!\bet al\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<!\bFig\.)(?<!\bfig\.)(?<!\bEq\.)(?<!\bvs\.)(?<!\bNo\.)(?<!\bSec\.)(?<!\bRef\.)(?<!\bcf\.)(?<!\bal\.)'
SENT_SPLIT = re.compile(ABBR + r'(?<=[.!?])\s+(?=[A-Z(\["“])')


def sentences(text):
    """Kembalikan (awal, akhir) rentang kalimat dalam teks."""
    spans, start = [], 0
    for m in SENT_SPLIT.finditer(text):
        spans.append((start, m.start()))
        start = m.end()
    spans.append((start, len(text)))
    return [(a, b) for a, b in spans if text[a:b].strip()]


def pieces_of_paragraph(text, budget):
    """Pecah paragraf menjadi potongan (awal, akhir) yang masing-masing <= budget token."""
    if ntok(text) <= budget:
        return [(0, len(text))]
    out = []
    for a, b in sentences(text):
        if ntok(text[a:b]) <= budget:
            out.append((a, b))
            continue
        # kalimat sangat panjang: potong per token, lalu kembalikan ke rentang karakter
        enc = tokenizer()(text[a:b], add_special_tokens=False, return_offsets_mapping=True)
        offs = enc['offset_mapping']
        for i in range(0, len(offs), budget):
            seg = offs[i:i + budget]
            out.append((a + seg[0][0], a + seg[-1][1]))
    return out


def overlap_tail(text, n=OVERLAP):
    """Ekor teks <= n token, dimulai di batas kata."""
    enc = tokenizer()(text, add_special_tokens=False, return_offsets_mapping=True)
    offs = enc['offset_mapping']
    if not offs:
        return ''
    start = offs[max(0, len(offs) - n)][0]
    tail = text[start:]
    if start > 0 and not text[start - 1].isspace():
        m = re.search(r'\s', tail)
        tail = tail[m.end():] if m else ''
    tail = tail.strip()
    # tokenisasi ulang potongan bisa sedikit berbeda; buang kata terdepan sampai <= n token
    while tail and ntok(tail) > n:
        m = re.search(r'\s', tail)
        tail = tail[m.end():].strip() if m else ''
    return tail


def page_of(par, a, b):
    """Halaman yang tercakup rentang karakter (a, b) dalam paragraf."""
    pgs = [pg for s, e, pg in par['spans'] if s < b and e > a]
    return sorted(set(pgs)) or par['pages']


def chunk_article(pre, seg_version):
    chunks = []
    aid = pre['article_id']
    for sec in pre['sections']:
        units = []                     # (teks, par_id, a, b, halaman)
        for p in sec['paragraphs']:
            for a, b in pieces_of_paragraph(p['text'], MAX_TOKENS - OVERLAP):
                units.append((p['text'][a:b], p['par_id'], a, b, page_of(p, a, b)))
        if not units:
            continue
        cur, cur_tok, prev_text, prev_units = [], 0, None, []
        pars = {p['par_id']: p for p in sec['paragraphs']}
        sec_chunks = []

        def flush():
            nonlocal cur, cur_tok, prev_text, prev_units
            if not cur:
                return
            body = '\n\n'.join(u[0] for u in cur)
            ov = overlap_tail(prev_text) if prev_text else ''
            text = (ov + '\n\n' + body) if ov else body
            # halaman asal teks overlap ikut dicatat: teks itu juga dilihat model dan dapat dikutip
            ov_pages = set()
            if ov:
                ov_start, pos = prev_text.rindex(ov), 0
                for t_, pid, a, b, _ in prev_units:
                    s_, e_ = pos, pos + len(t_)
                    if e_ > ov_start:
                        ov_pages |= set(page_of(pars[pid], a + max(0, ov_start - s_), b))
                    pos = e_ + 2
            sec_chunks.append({'text': text, 'overlap_text': ov, 'units': [
                {'par_id': u[1], 'start': u[2], 'end': u[3]} for u in cur],
                'pages': sorted({pg for u in cur for pg in u[4]} | ov_pages),
                'overlap_pages': sorted(ov_pages)})
            prev_text, prev_units = body, cur
            cur, cur_tok = [], 0

        for u in units:
            t = ntok(u[0]) + (2 if cur else 0)
            ov_budget = OVERLAP if (prev_text is not None) else 0
            if cur and cur_tok + t + ov_budget > MAX_TOKENS:
                flush()
                t = ntok(u[0])
            cur.append(u)
            cur_tok += t
        flush()
        for c in sec_chunks:
            n = ntok(c['text'])
            assert n <= MAX_TOKENS, (aid, sec['section_id'], n)
            chunks.append({'article_id': aid, 'segmentation_version': seg_version,
                           'chunk_id': f'{aid}_C{len(chunks):04d}', 'order': len(chunks),
                           'section_id': sec['section_id'], 'section_path': sec['path'], 'pages': c['pages'], 'overlap_pages': c['overlap_pages'],
                           'units': c['units'], 'n_tokens': n, 'overlap_tokens': ntok(c['overlap_text']) if c['overlap_text'] else 0,
                           'text': c['text']})
    return chunks
