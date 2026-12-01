"""Prapemrosesan PDF untuk IE (protokol IE Bagian 3).

PDF -> teks terstruktur: bagian/subbagian -> paragraf (teks, jenis, halaman, rentang karakter per halaman).
Semua yang dibuang dicatat di `log` agar bukti yang hilang dapat ditelusuri.
"""
import re
import collections
import unicodedata
import pymupdf

SEG_VERSION = 'seg-0.5'

# ---------------------------------------------------------------- normalisasi
def norm_text(s):
    s = re.sub(r'(?<=[A-Za-z])↵|↵(?=[a-z])', 'ff', s)          # glyph ligatur 'ff' (font CM)
    s = unicodedata.normalize('NFKC', s)
    s = s.replace('­', '').replace('￾', '-').replace('​', '')
    return s


def alnum(s):
    return re.sub(r'[^0-9a-z]+', '', norm_text(s).lower())


COMPOUND_PREFIX = {'non', 'self', 'cross', 'multi', 'semi', 'well', 'high', 'low', 'long', 'short', 'real', 'third',
                   'first', 'second', 'two', 'three', 'four', 'data', 'model', 'user', 'time', 'rule', 'domain', 'task',
                   'platform', 'open', 'end', 'state', 'zero', 'peer', 'post', 'pre', 'co', 'sub', 'meta', 'black',
                   'white', 'fine', 'large', 'small', 'object', 'text', 'web', 'cyber', 'run', 'trial', 'case', 'off',
                   'on', 'in', 'out', 'up', 'top', 'bottom', 'one', 'all', 'full', 'half', 'built', 'state-of-the'}


# ---------------------------------------------------------------- pembacaan
LABEL_ONLY = re.compile(r'^(\d{1,2}(\.\d{1,2}){0,3}\.?|[IVX]{1,5}\.?|[A-H](\.\d{1,2}){0,2}\.?)$')


def is_bold(span):
    return bool(span['flags'] & 16) or bool(re.search(r'bold|black|heavy|semibold|medi', span['font'], re.I))


def read_pages(doc):
    """Kembalikan daftar blok per halaman; tiap blok berisi baris visual (label nomor yang terpisah digabung)."""
    pages = []
    rotated = 0
    for pno, page in enumerate(doc):
        W, H = page.rect.width, page.rect.height
        blocks = []
        for b in page.get_text('dict')['blocks']:
            if b['type'] != 0:
                continue
            lines = []
            for l in b['lines']:
                if abs(l['dir'][0] - 1) > 0.05:          # teks diputar (kepala tabel vertikal, tepi halaman)
                    rotated += 1
                    continue
                spans = [s for s in l['spans'] if s['text'].strip()]
                if not spans:
                    continue
                text = norm_text(''.join(s['text'] for s in l['spans'])).strip()
                if not text:
                    continue
                n = sum(len(s['text']) for s in spans)
                size = sum(s['size'] * len(s['text']) for s in spans) / n
                lines.append({'text': text, 'size': round(size, 1), 'maxsize': round(max(s['size'] for s in spans), 1),
                              'bold': all(is_bold(s) for s in spans),
                              'font': spans[0]['font'], 'bbox': l['bbox'], 'page': pno + 1,
                              'first_bold': is_bold(spans[0])})
            if lines:
                blocks.append({'page': pno + 1, 'bbox': b['bbox'], 'lines': lines})
        # gabungkan blok yang hanya berisi label nomor dengan teks di kanannya pada baris yang sama
        merged, used = [], set()
        for i, b in enumerate(blocks):
            if i in used:
                continue
            if len(b['lines']) == 1 and LABEL_ONLY.match(b['lines'][0]['text']):
                L = b['lines'][0]
                yc = (L['bbox'][1] + L['bbox'][3]) / 2
                best = None
                for j, c in enumerate(blocks):
                    if j == i or j in used:
                        continue
                    M = c['lines'][0]
                    if abs((M['bbox'][1] + M['bbox'][3]) / 2 - yc) < 0.6 * L['size'] and 0 <= M['bbox'][0] - L['bbox'][2] < 40:
                        best = j
                        break
                if best is not None:
                    c = blocks[best]
                    c['lines'][0] = dict(c['lines'][0], text=L['text'] + ' ' + c['lines'][0]['text'],
                                         bbox=(L['bbox'][0],) + tuple(c['lines'][0]['bbox'][1:]))
                    c['bbox'] = (min(L['bbox'][0], c['bbox'][0]),) + tuple(c['bbox'][1:])
                    used.add(i)
                    continue
            merged.append(b)
        # dalam blok: label nomor sebaris dengan judul pada baris terpisah
        for b in merged:
            out = []
            for L in b['lines']:
                if out and LABEL_ONLY.match(out[-1]['text']) and abs(out[-1]['bbox'][1] - L['bbox'][1]) < 0.6 * L['size']:
                    out[-1] = dict(L, text=out[-1]['text'] + ' ' + L['text'])
                else:
                    out.append(L)
            b['lines'] = out
        pages.append({'W': W, 'H': H, 'blocks': order_blocks(merged, W)})
    return pages, rotated


def order_blocks(blocks, W):
    """Urutan baca: deteksi dua kolom; blok selebar halaman memisahkan segmen; kiri lalu kanan dalam segmen."""
    # tengah kolom dari rentang teks (bukan lebar kertas): margin bisa tidak simetris atau halaman landscape
    body_b = [b for b in blocks if len(b['lines']) >= 3] or blocks
    mid = (min(b['bbox'][0] for b in body_b) + max(b['bbox'][2] for b in body_b)) / 2 if body_b else W / 2

    def kind(b):
        x0, _, x1, _ = b['bbox']
        if x1 <= mid + 15:
            return 'L'
        if x0 >= mid - 15:
            return 'R'
        return 'F'
    chars = collections.Counter()
    for b in blocks:
        chars[kind(b)] += sum(len(l['text']) for l in b['lines'])
    tot = sum(chars.values()) or 1
    if chars['L'] / tot < 0.15 or chars['R'] / tot < 0.15:          # satu kolom
        return sorted(blocks, key=lambda b: (round(b['bbox'][1]), b['bbox'][0]))
    out, seg = [], []
    for b in sorted(blocks, key=lambda b: b['bbox'][1]):
        if kind(b) == 'F':
            out += sorted([x for x in seg if kind(x) == 'L'], key=lambda x: x['bbox'][1])
            out += sorted([x for x in seg if kind(x) == 'R'], key=lambda x: x['bbox'][1])
            seg = []
            out.append(b)
        else:
            seg.append(b)
    out += sorted([x for x in seg if kind(x) == 'L'], key=lambda x: x['bbox'][1])
    out += sorted([x for x in seg if kind(x) == 'R'], key=lambda x: x['bbox'][1])
    return out


# ---------------------------------------------------------------- pembersihan
COVER_MARKERS = re.compile(r'see discussions, stats, and author profiles|deposited by .* repository|'
                           r'copyright and moral rights|this document is the author.s post-print|'
                           r'downloaded from http|original citation & hyperlink', re.I)
BOILER = re.compile(r'^©|\bcopyright\b|permission to make digital|creative commons|licensee|published by elsevier|'
                    r'peer-review under responsibility|this is an open access article|view publication stats|'
                    r'oa articles are governed|terms and conditions \(https', re.I)


# blok pernyataan izin/lisensi utuh: dibuang seluruhnya walau panjang
BOILER_BLOCK = re.compile(r'permission to make digital|this is an open access article|peer-review under responsibility', re.I)


def hf_key(t):
    return re.sub(r'\d+', '#', t.lower()).strip()


def header_footer(pages, band=0.08, frac=0.3):
    cnt = collections.Counter()
    for p in pages:
        seen = set()
        for b in p['blocks']:
            y0, y1 = b['bbox'][1], b['bbox'][3]
            if y1 < band * p['H'] or y0 > (1 - band) * p['H']:
                for l in b['lines']:
                    seen.add(hf_key(l['text']))
        cnt.update(seen)
    n = len(pages)
    rep = {k for k, c in cnt.items() if c >= max(3, frac * n)}
    return rep


PAGE_NO = re.compile(r'^(page\s*)?\d{1,4}(\s*(of|/)\s*\d{1,4})?$|^[-–]\s*\d+\s*[-–]$', re.I)


# ---------------------------------------------------------------- judul bagian
KEYWORD_HEAD = re.compile(
    r'^(abstract|keywords?|key words|index terms|ccs concepts|acm reference format|article history|highlights|'
    r'acknowledge?ments?|acknowledgement|references|bibliography|literature cited|references and notes|'
    r'data availability( statement)?|conflicts? of interest|competing interests?|declaration of competing interest|'
    r'funding|author contributions|appendix( [a-z0-9]+)?|appendices|about the authors?|author biographies|nomenclature)'
    r'[\s.:]*$', re.I)
HIGHLIGHTS = re.compile(r'^(highlights|h\s+i\s+g\s+h\s+l\s+i\s+g\s+h\s+t\s+s)[\s.:]*$', re.I)
REF_HEAD = re.compile(r'^(references|bibliography|literature cited|references and notes)[\s.:]*$', re.I)
DROP_HEAD = re.compile(r'^(about the authors?|author biographies)[\s.:]*$', re.I)
FALLBACK_ANCHOR = re.compile(r'^(introduction|background|related work|methods?|methodology|results?|discussion|'
                             r'conclusions?|conclusion and future work|conclusions and future work)[\s.:]*$', re.I)
ROMAN = {'I': 1, 'II': 2, 'III': 3, 'IV': 4, 'V': 5, 'VI': 6, 'VII': 7, 'VIII': 8, 'IX': 9, 'X': 10, 'XI': 11, 'XII': 12}
LAB_DOT = re.compile(r'^(\d{1,2}(?:\.\d{1,2}){0,3})\.?\s+(\S.*)$')
PAREN = re.compile(r'^(\d{1,2})\)\s+(\S.*)$')
LAB_ROM = re.compile(r'^([IVX]{1,4})\.\s+(\S.*)$')
LAB_LET = re.compile(r'^([A-H])\.\s+(\S.*)$')
LAB_APP = re.compile(r'^([A-H])((?:\.\d{1,2}){0,2})\.?\s+([A-Za-z].*)$')


def parse_label(text):
    m = LAB_ROM.match(text)
    if m and m.group(1) in ROMAN:
        return 'rom', [ROMAN[m.group(1)]], m.group(2)
    m = LAB_LET.match(text)
    if m:
        return 'let', [ord(m.group(1)) - 64], m.group(2)
    m = LAB_DOT.match(text)
    if m:
        return 'dot', [int(x) for x in m.group(1).split('.')], m.group(2)
    return None


def first_child(parent, child):
    """True bila `child` adalah subbagian pertama dari judul bernomor `parent` (3 -> 3.1, III. -> A., B. -> 1))."""
    a = parse_label(parent)
    if not a or not looks_title(a[2], 20) or not re.search(r'[A-Za-z]{4}', a[2]):
        return False
    if a[0] == 'let':
        m = PAREN.match(child)
        return bool(m and m.group(1) == '1' and re.search(r'[A-Za-z]{3}', m.group(2)))
    b = parse_label(child)
    if not b or not looks_title(b[2], 20) or not re.search(r'[A-Za-z]{3}', b[2]):
        return False
    if a[0] == 'rom':
        return b[0] == 'let' and b[1] == [1]
    return a[0] == b[0] == 'dot' and b[1] == a[1] + [1]


def seq_ok(state, c):
    k = len(c)
    if c[:-1] != state[:k - 1] or len(state) < k - 1:
        return False
    return c[-1] == (state[k - 1] + 1 if len(state) >= k else 1)


def looks_title(t, max_words=15):
    t = t.strip()
    if not t or not (t[0].isupper() or t[0].isdigit()):
        return False
    if len(t.split()) > max_words:
        return False
    if re.search(r'[.;,]$', t) and not t.endswith('etc.'):
        return False
    return True


# ---------------------------------------------------------------- utama
def process(pdf_path, article_id):
    doc = pymupdf.open(pdf_path)
    pages, rotated = read_pages(doc)
    log = {'rotated_lines_dropped': rotated, 'cover_pages': [], 'header_footer': collections.Counter(),
           'page_numbers': 0, 'boilerplate': [], 'front_matter_dropped': [], 'references_pages': [],
           'dropped_sections': [], 'tiny_labels': 0, 'ocr_candidates': [], 'heading_mode': None,
           'run_in_headings': []}

    # ukuran huruf badan teks
    sz = collections.Counter()
    for p in pages:
        for b in p['blocks']:
            for l in b['lines']:
                sz[l['size']] += len(l['text'])
    body = sz.most_common(1)[0][0]
    body_fonts = collections.Counter()
    for p in pages:
        for b in p['blocks']:
            for l in b['lines']:
                if abs(l['size'] - body) < 0.3:
                    body_fonts[(l['font'], l['bold'])] += len(l['text'])
    body_font = body_fonts.most_common(1)[0][0]

    # kandidat OCR: halaman hampir tanpa lapisan teks tetapi bergambar
    for i, page in enumerate(doc):
        a = len(alnum(page.get_text()))
        if a < 50 and page.get_images():
            log['ocr_candidates'].append(i + 1)

    # halaman sampul repositori
    first = 0
    if len(pages) > 1:
        t0 = ' '.join(l['text'] for b in pages[0]['blocks'] for l in b['lines'])
        if COVER_MARKERS.search(t0):
            first = 1
            log['cover_pages'].append(1)

    rep = header_footer(pages[first:])
    # kosakata untuk pemenggalan
    inline = collections.Counter()
    for p in pages:
        for b in p['blocks']:
            for l in b['lines']:
                for w in re.findall(r"[A-Za-z]+(?:-[A-Za-z]+)+", l['text'][:-1] if l['text'].endswith('-') else l['text']):
                    inline[w.lower()] += 1
                for w in re.findall(r'[A-Za-z]+', l['text']):
                    inline[w.lower()] += 1

    def join_lines(lines):
        out = ''
        for l in lines:
            t = l['text']
            if not out:
                out = t
                continue
            m = re.search(r'([A-Za-z]+)-$', out)
            n = re.match(r'([a-z]+)', t)
            if m and n:
                x, y = m.group(1), n.group(1)
                hy, jn = f'{x}-{y}'.lower(), f'{x}{y}'.lower()
                keep = inline[hy] > 0 or (inline[jn] == 0 and x.lower() in COMPOUND_PREFIX and len(y) >= 3)
                out = out + t if keep else out[:-1] + t
            else:
                out = out + ' ' + t
        return out

    # ---- linearisasi blok jadi item
    items = []
    for pi in range(first, len(pages)):
        p = pages[pi]
        for b in p['blocks']:
            lines = []
            for l in b['lines']:
                k = hf_key(l['text'])
                y0, y1 = l['bbox'][1], l['bbox'][3]
                in_band = y1 < 0.08 * p['H'] or y0 > 0.92 * p['H']
                if in_band and k in rep:
                    log['header_footer'][l['text'][:60]] += 1
                    continue
                if in_band and PAGE_NO.match(l['text']):
                    log['page_numbers'] += 1
                    continue
                lines.append(l)
            if not lines:
                continue
            # pecah blok bila judul (abstrak/kata kunci/bernomor) muncul di tengah blok
            groups, curg = [], []
            for k, l in enumerate(lines):
                t = l['text']
                starts_head = k > 0 and (
                    re.match(r'^(abstract|a b s t r a c t)\b', t, re.I) or KEYWORD_HEAD.match(t) or
                    (parse_label(t) and looks_title((parse_label(t) or ('', '', ''))[2], 15)
                     and re.search(r'[.:?!]$', lines[k - 1]['text'])) or
                    (len(curg) <= 2 and first_child(curg[0]['text'], t)))
                if starts_head and curg:
                    groups.append(curg)
                    curg = []
                curg.append(l)
            groups.append(curg)
            for g in groups:
                text = join_lines(g)
                size = max(l['size'] for l in g)
                if len(alnum(text)) < 4 and not LABEL_ONLY.match(text):
                    log['tiny_labels'] += 1
                    continue
                if BOILER.search(text) and len(text) >= 300 and not BOILER_BLOCK.search(text):
                    # blok panjang (mis. abstrak): buang hanya baris boilerplate-nya
                    for l in g:
                        if BOILER.search(l['text']):
                            log['boilerplate'].append((b['page'], l['text'][:100]))
                    g = [l for l in g if not BOILER.search(l['text'])]
                    text = join_lines(g)
                elif size < body - 0.5 and BOILER.search(text) or BOILER.search(text) and len(text) < 300 and pi == first:
                    log['boilerplate'].append((b['page'], text[:100]))
                    continue
                if re.search(r'view publication stats', text, re.I):
                    log['boilerplate'].append((b['page'], text[:100]))
                    continue
                bb = (b['bbox'][0], g[0]['bbox'][1], b['bbox'][2], g[-1]['bbox'][3])
                items.append({'page': b['page'], 'bbox': bb, 'lines': g, 'text': text, 'size': size,
                              'bold': all(l['bold'] for l in g), 'H': p['H']})

    # ---- deteksi skema penomoran
    scheme = None
    for it in items:
        for l in it['lines'][:1]:
            pl = parse_label(l['text'])
            if pl and re.match(r'introduction', pl[2], re.I):
                scheme = 'rom' if pl[0] == 'rom' else 'dot'
                break
        if scheme:
            break
    if scheme is None:
        c = collections.Counter(parse_label(it['lines'][0]['text'])[0] for it in items
                                if parse_label(it['lines'][0]['text']) and it['size'] >= body - 0.3)
        scheme = 'rom' if c['rom'] >= 3 else 'dot'

    # ---- pengenalan judul
    def head_style_ok(line):
        # huruf kapital kecil (small caps) IEEE: rata-rata ukuran kecil, huruf awal seukuran badan teks
        if line['maxsize'] >= body - 0.3:
            return True
        # judul tebal/kapital yang sedikit lebih kecil dari badan teks (mis. IEEE Access)
        letters = [ch for ch in line['text'] if ch.isalpha()]
        mostly_upper = bool(letters) and sum(ch.isupper() for ch in letters) > 0.8 * len(letters)
        return line['maxsize'] >= body - 1.2 and (line['bold'] or mostly_upper)

    def is_ref_line(it):
        t = it['lines'][0]['text']
        pl_ = parse_label(t)
        return bool(REF_HEAD.match(t) or (pl_ and REF_HEAD.match(pl_[2])))

    ref_last = max((k for k, it in enumerate(items) if is_ref_line(it) and it['lines'][0]['maxsize'] >= body - 2.5), default=None)
    def max_w(line):
        return 20 if (line['font'], line['bold']) != body_font else 15

    state, heads = [], []
    in_refs = in_app = False
    l1_style = None
    for idx, it in enumerate(items):
        L0 = it['lines'][0]
        t0 = L0['text']
        it['head'] = None
        # judul kata kunci (tanpa nomor): baris utuh persis daftar kata kunci
        if is_ref_line(it):
            if idx != ref_last:
                continue
            in_refs = True
            it['head'] = {'level': 1, 'label': '', 'title': 'References', 'kind': 'keyword', 'refs': True}
            it['head_lines'] = 1
            continue
        if KEYWORD_HEAD.match(t0) and L0['maxsize'] >= body - 2.5:
            it['head'] = {'level': 1, 'label': '', 'title': re.sub(r'[\s.:]+$', '', t0), 'kind': 'keyword'}
            it['head_lines'] = 1
            if REF_HEAD.match(t0):
                in_refs = True
            elif re.match(r'^appendi', t0, re.I):
                in_refs, in_app = False, True
            elif not DROP_HEAD.match(t0):
                in_refs = False
            continue
        if not head_style_ok(L0):
            continue
        if in_refs or in_app:
            # sesudah daftar pustaka hanya lampiran berlabel huruf (A, B, B.1) yang diterima
            m = LAB_APP.match(t0)
            ok_title = looks_title(m.group(3)[0].upper() + m.group(3)[1:]) if m else False
            if m and l1_style and ok_title and (abs(L0['maxsize'] - l1_style) < 0.3 or (in_app and m.group(2))):
                it['head'] = {'level': 1 + m.group(2).count('.'), 'label': m.group(1) + m.group(2),
                              'title': m.group(3), 'kind': 'appendix'}
                in_refs, in_app = False, True
            continue
        mp = PAREN.match(t0)
        if mp and scheme == 'rom' and state and (L0['font'], L0['bold']) != body_font:
            # "1) JUDUL" berdiri sendiri (kapital) atau run-in "1) Judul: isi" berfont bukan font badan, berurutan
            base = (state + [0])[:2]
            exp = state[2] + 1 if len(state) > 2 else 1
            m_col = re.match(r'^\d{1,2}\)\s+(.{3,90}?):(?:\s+(.*))?$', it['text'])
            if int(mp.group(1)) == exp:
                if m_col and looks_title(m_col.group(1), 12):
                    state = base + [exp]
                    it['head'] = {'level': 3, 'label': f'{exp})', 'title': m_col.group(1), 'kind': 'run-in'}
                    it['run_in_rest'] = m_col.group(2) or ''
                elif mp.group(2).upper() == mp.group(2) or sum(ch.isupper() for ch in mp.group(2)) > 0.7 * sum(ch.isalpha() for ch in mp.group(2)):
                    tl = [L0]
                    for L in it['lines'][1:]:
                        if (L['font'], L['size']) == (L0['font'], L0['size']) and len(tl) < 3:
                            tl.append(L)
                        else:
                            break
                    state = base + [exp]
                    it['head'] = {'level': 3, 'label': f'{exp})', 'title': PAREN.match(' '.join(x['text'] for x in tl)).group(2), 'kind': 'numbered'}
                    it['head_lines'] = len(tl)
            continue
        pl = parse_label(t0)
        if pl is None:
            continue
        typ, num, rest = pl
        # gabungkan baris judul lanjutan dengan gaya sama
        title_lines = [L0]
        for L in it['lines'][1:]:
            if abs(L['size'] - L0['size']) < 0.2 and L['bold'] == L0['bold'] and L['font'] == L0['font'] \
                    and len(' '.join(x['text'] for x in title_lines + [L]).split()) <= 20 \
                    and not (L0['font'], L0['bold']) == body_font:
                title_lines.append(L)
            else:
                break
        if len(title_lines) == 1 and 2 <= len(it['lines']) <= 3 and all(x['text'].isupper() for x in it['lines']):
            title_lines = list(it['lines'])
        title = ' '.join(x['text'] for x in title_lines)
        title = (parse_label(title) or (None, None, title))[2]
        if scheme == 'rom':
            if typ == 'rom' and (not state or num[0] == state[0] + 1) and looks_title(title, max_w(L0)):
                state = [num[0]]
                it['head'] = {'level': 1, 'label': t0.split()[0], 'title': title, 'kind': 'numbered'}
                l1_style = L0['maxsize']
            elif typ == 'let' and state and num[0] == (state[1] + 1 if len(state) > 1 else 1) and looks_title(title, max_w(L0)):
                state = [state[0], num[0]]
                it['head'] = {'level': 2, 'label': t0.split()[0], 'title': title, 'kind': 'numbered'}
            if it['head']:
                it['head_lines'] = len(title_lines)
            continue
        if typ != 'dot':
            continue
        if not seq_ok(state, num):
            continue
        # judul run-in diakhiri titik atau tanda tanya; akhirnya harus masih di baris berfont sama dengan baris judul,
        # supaya kalimat pertama paragraf biasa tidak terbawa ke judul
        m_run = re.match(r'^(\d{1,2}(?:\.\d{1,2}){1,3})\.?\s+(.{2,140}?\S)([.?!])\s+([A-Z(].*)$', it['text'])
        same_font = []
        for L in it['lines']:
            if L['font'] != L0['font']:
                break
            same_font.append(L)
        if len(num) >= 2 and m_run and len(m_run.group(2).split()) <= (15 if m_run.group(3) == '?' else 10) \
                and looks_title(m_run.group(2), 15) and m_run.end(3) <= len(join_lines(same_font)) \
                and len(m_run.group(1).split('.')) == len(num):
            state = num
            it['head'] = {'level': len(num), 'label': m_run.group(1), 'title': m_run.group(2) + ('' if m_run.group(3) == '.' else m_run.group(3)), 'kind': 'run-in'}
            it['run_in_rest'] = m_run.group(4)
            log['run_in_headings'].append(f'{m_run.group(1)} {m_run.group(2)}')
            continue
        standalone = looks_title(title) and (len(title_lines) == len(it['lines']) or
                                             (L0['font'], L0['bold']) != body_font or len(title_lines) < len(it['lines']))
        if standalone and (len(it['lines']) == len(title_lines) or (L0['font'], L0['bold']) != body_font):
            state = num
            it['head'] = {'level': len(num), 'label': '.'.join(map(str, num)), 'title': title, 'kind': 'numbered'}
            it['head_lines'] = len(title_lines)
            if len(num) == 1:
                l1_style = L0['maxsize']
            continue
        # judul run-in: "2.1. Judul Bagian. Kalimat isi ..."
        if len(num) >= 2:
            m = re.match(r'^(\d{1,2}(?:\.\d{1,2}){1,3})\.?\s+(.{3,120}?[^A-Z])\.\s+([A-Z(].*)$', it['text'])
            if m and looks_title(m.group(2) + '', 12):
                state = num
                it['head'] = {'level': len(num), 'label': m.group(1), 'title': m.group(2), 'kind': 'run-in'}
                it['run_in_rest'] = m.group(3)
                log['run_in_headings'].append(f'{m.group(1)} {m.group(2)}')

    n_numbered = sum(1 for it in items if it['head'] and it['head']['kind'] in ('numbered', 'run-in'))
    log['heading_mode'] = f'numbered-{scheme}'
    if n_numbered < 3:
        # cadangan: pelajari gaya judul dari judul jangkar tanpa nomor
        log['heading_mode'] = 'style-fallback'
        anchors = [it['lines'][0] for it in items if it['lines'][0]['maxsize'] >= body - 0.3 and
                   (FALLBACK_ANCHOR.match(it['lines'][0]['text']) or KEYWORD_HEAD.match(it['lines'][0]['text']))]
        styles = {(a['font'], a['size'], a['bold']) for a in anchors}
        styles = {x for x in styles if (x[0], x[2]) != body_font or x[1] > body + 0.5}

        def lead(it, st):
            k = 0
            while k < len(it['lines']) and k < 3 and (it['lines'][k]['font'], it['lines'][k]['size'], it['lines'][k]['bold']) == st:
                k += 1
            return k
        for k, it in enumerate(items):
            if it['head'] is not None or (ref_last is not None and k > ref_last):
                continue
            L0 = it['lines'][0]
            st = (L0['font'], L0['size'], L0['bold'])
            n = lead(it, st)
            title = ' '.join(l['text'] for l in it['lines'][:n])
            if st in styles and looks_title(title, 15):
                it['head'] = {'level': 1, 'label': '', 'title': title, 'kind': 'style'}
                it['head_lines'] = n
        # tingkat 2: gaya yang muncul >= 2 kali sebagai blok judul berdiri sendiri, bukan font badan, seukuran badan
        l2 = collections.defaultdict(list)
        for k, it in enumerate(items):
            L0 = it['lines'][0]
            st = (L0['font'], L0['size'], L0['bold'])
            t = ' '.join(l['text'] for l in it['lines'])
            letters = sum(ch.isalpha() or ch.isspace() for ch in t)
            if it['head'] is None and (ref_last is None or k < ref_last) and st[:1] + st[2:] != body_font and st not in styles \
                    and abs(L0['size'] - body) < 0.3 and len(it['lines']) <= 2 and lead(it, st) == len(it['lines']) \
                    and looks_title(t, 12) and len(t.split()) >= 1 and len(t) > 5 and letters > 0.9 * len(t) and not CAPTION.match(t):
                l2[st].append((it, t))
        for st, L in l2.items():
            if len(L) >= 2:
                for it, t in L:
                    it['head'] = {'level': 2, 'label': '', 'title': t, 'kind': 'style'}
                    it['head_lines'] = len(it['lines'])

    # ---- bagian depan: judul artikel + mulai abstrak
    title_items = []
    fm_end = None
    for k, it in enumerate(items):
        if it['head'] and it['head']['kind'] != 'keyword':
            fm_end = k
            break
        if re.match(r'^(abstract|a b s t r a c t)\b', it['text'], re.I):
            fm_end = k
            break
    if fm_end is None:
        fm_end = 0
    pg_items = [it for it in items[:fm_end] if it['page'] == items[0]['page']]
    if pg_items:
        mx = max(it['size'] for it in pg_items)
        k0 = next(k for k, it in enumerate(pg_items) if abs(it['size'] - mx) < 0.3)
        title_items = [pg_items[k0]]
        for it in pg_items[k0 + 1:]:
            if abs(it['size'] - mx) < 0.3 and it['bold'] == pg_items[k0]['bold'] and len(title_items) < 3 \
                    and not re.search(r'@|\d{4,}|university|institute', it['text'], re.I):
                title_items.append(it)
            else:
                break
    abstract_found = fm_end < len(items) and re.match(r'^(abstract|a b s t r a c t)\b', items[fm_end]['text'], re.I)
    hl_items = []
    if abstract_found:
        hl = False
        for it in items[:fm_end]:
            if HIGHLIGHTS.match(it['lines'][0]['text']):
                hl = True
                rest = it['lines'][1:]
                if rest:
                    hl_items.append(dict(it, lines=rest, text=join_lines(rest)))
                continue
            if hl and re.match(r'^[•▪■●]', it['text']):
                hl_items.append(it)
                continue
            hl = False
            if it not in title_items:
                log['front_matter_dropped'].append((it['page'], it['text'][:100]))
    log['abstract_marker_found'] = bool(abstract_found)

    # ---- susun bagian dan paragraf
    sections = []
    def new_section(title, level, label, kind, page):
        path = [s for s in (sections[-1]['path'] if sections else [])]
        path = path[:level - 1] + [((label + ' ') if label else '') + title]
        sec = {'section_id': f'{article_id}_S{len(sections):03d}', 'title': title, 'label': label, 'level': level,
               'kind': kind, 'path': path, 'page': page, 'paragraphs': []}
        sections.append(sec)
        return sec

    cur = new_section('Title', 1, '', 'title', items[0]['page'] if items else 1)
    for it in title_items:
        cur['paragraphs'].append(make_par(it, it['text'], 'title'))
    if hl_items:
        cur = new_section('Highlights', 1, '', 'keyword', hl_items[0]['page'])
        for it in hl_items:
            cur['paragraphs'].append(make_par(it, it['text'], 'body'))
    if abstract_found:
        start = fm_end
    else:
        start = 0
    dropping = False
    for it in items[start:]:
        if it in title_items:
            continue
        h = it.get('head')
        if h and h['kind'] == 'keyword' and re.match(r'article (history|info)', h['title'], re.I) and cur['title'].lower() == 'abstract':
            cur['paragraphs'].append(make_par(it, it['text'], 'small'))
            continue
        if h:
            t0 = it['lines'][0]['text']
            dropping = bool(h.get('refs') or DROP_HEAD.match(t0)) if h['kind'] == 'keyword' else False
            if h['kind'] == 'appendix':
                dropping = False
            if dropping:
                log['dropped_sections'].append(h['title'])
            cur = new_section(h['title'], h['level'], h['label'], h['kind'], it['page'])
            if h['kind'] == 'run-in' and it['run_in_rest'] and not dropping:
                cur['paragraphs'].append(make_par(it, it['run_in_rest'], 'body'))
            elif h['kind'] != 'run-in':
                rest = it['lines'][it.get('head_lines', 1):]
                if rest and not dropping:
                    cur['paragraphs'].append(make_par(it, join_lines(rest), 'body'))
            continue
        if dropping:
            if it['page'] not in log['references_pages']:
                log['references_pages'].append(it['page'])
            continue
        if re.match(r'^(abstract|a b s t r a c t)\b', it['text'], re.I) and (cur['kind'] == 'title' or re.match(r'highlights|article history|article info|keywords?', cur['title'], re.I)):
            cur = new_section('Abstract', 1, '', 'keyword', it['page'])
            txt = re.sub(r'^(abstract|a b s t r a c t)\s*[—–:.\-]*\s*', '', it['text'], flags=re.I)
            if txt:
                cur['paragraphs'].append(make_par(it, txt, 'body'))
            continue
        kind = classify(it, body)
        if cur['kind'] == 'keyword' and re.match(r'abstract|keywords?|index terms', cur['title'], re.I) and kind == 'small':
            kind = 'body'
        cur['paragraphs'].append(make_par(it, it['text'], kind))

    # ---- gabungkan paragraf yang terputus kolom/halaman
    for sec in sections:
        merged = []
        last_body = None      # indeks paragraf badan terakhir; sisipan (keterangan, catatan kaki) boleh di antaranya
        for p in sec['paragraphs']:
            if p['kind'] == 'body' and last_body is not None and continues(merged[last_body]['text'], p['text']):
                prev = merged[last_body]
                mode = keep_join(prev['text'], p['text'], inline)
                if mode == 'join':
                    prev['text'] = prev['text'][:-1]
                sep = '' if mode in ('join', 'keep') else ' '
                off = len(prev['text']) + len(sep)
                prev['text'] += sep + p['text']
                prev['spans'] += [(s + off, e + off, pg) for s, e, pg in p['spans']]
                prev['pages'] = sorted(set(prev['pages']) | set(p['pages']))
                # sisipan yang ada di antara keduanya tetap sesudah paragraf yang digabung
                continue
            merged.append(p)
            if p['kind'] == 'body':
                last_body = len(merged) - 1
        sec['paragraphs'] = merged
        for i, p in enumerate(sec['paragraphs']):
            p['par_id'] = f"{sec['section_id']}_P{i:03d}"

    sections = [s for s in sections if s['paragraphs'] or s['kind'] != 'title']
    log['header_footer'] = dict(log['header_footer'])
    return {'article_id': article_id, 'segmentation_version': SEG_VERSION, 'n_pages': len(pages),
            'body_size': body, 'sections': sections, 'log': log}


def keep_join(a, b, inline):
    m = re.search(r'([A-Za-z]+)-$', a)
    n = re.match(r'([a-z]+)', b)
    if not (m and n):
        return 'space'
    x, y = m.group(1), n.group(1)
    if inline[f'{x}-{y}'.lower()]:
        return 'keep'
    if not inline[f'{x}{y}'.lower()] and x.lower() in COMPOUND_PREFIX and len(y) >= 3:
        return 'keep'
    return 'join'


def continues(a, b):
    a = a.rstrip()
    if not a or not b:
        return False
    if re.search(r'[.!?:;]["”’)\]]?$', a):
        return False
    return bool(re.match(r'^[a-z(\[,;]', b)) or a.endswith('-') or a.endswith(',')


# keterangan: "Fig. 1. ...", "Figure 1: ...", "Table 2 - ...", "TABLE I EXAMPLE QUESTION 1";
# kalimat isi "Table I and Table II show ..." / "Fig. 1 presents ..." bukan keterangan
CAPTION = re.compile(r'^(fig\.?|figure|table|tab\.|algorithm|listing)\s*([0-9]+|[IVX]+)(\s*[.:|—–-]|\s*$)', re.I)
CAPTION_UPPER = re.compile(r'^(TABLE|FIGURE|FIG\.)\s+([0-9]+|[IVX]+)\s+[A-Z0-9 ,:;()&/-]+$')


def classify(it, body):
    if CAPTION.match(it['text']) or CAPTION_UPPER.match(it['text']):
        return 'caption'
    if it['size'] < body - 0.8:
        if it['bbox'][1] > 0.72 * it['H'] and re.match(r'^[\d*†‡§¶]', it['text']):
            return 'footnote'
        return 'small'
    return 'body'


def make_par(it, text, kind):
    # rentang karakter per halaman (satu item = satu halaman)
    return {'text': text, 'kind': kind, 'pages': [it['page']], 'spans': [(0, len(text), it['page'])]}


def section_text(sec):
    return '\n\n'.join(p['text'] for p in sec['paragraphs'])
