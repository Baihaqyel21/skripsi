"""Refined Prompt (RP): perbaikan Baseline Prompt (BP) setelah analisis kesalahan pilot. Protokol v1.1.

RP = BP (rag.build_messages, protokol v1.0) + dua baris setelah "Aspect rule":
  "Aspect boundary: <batas aspek>" dan batas panjang "information" satu sampai tiga kalimat.
Retrieval, model, decoding, parser, dan evaluasi sama dengan BP. Lima chunk per pasangan dibaca dari keluaran BP,
sehingga satu-satunya perbedaan BP dan RP adalah prompt.

Folder:
  hasil_ie/pilot/                 BP (protokol v1.0, hanya dibaca)
  hasil_ie/pilot_RP/             RP: keluaran, evaluasi, uji antar-lambda, lembar pemeriksaan bukti
  hasil_ie/perbandingan_prompt/   BP vs RP
"""
import os, sys, json, glob, csv, shutil, time
H = os.path.dirname(os.path.abspath(__file__))
IE = os.path.dirname(H)
sys.path.insert(0, os.path.join(IE, 'pipeline'))
import evaluate as ev
import compare

BP_DIR = os.path.join(IE, 'hasil_ie', 'pilot')
RP_DIR = os.path.join(IE, 'hasil_ie', 'pilot_RP')
CMP_DIR = os.path.join(IE, 'hasil_ie', 'perbandingan_prompt')
GOLD, ANN, PDF = os.path.join(IE, 'gold_map', 'gold_map.json'), os.path.join(IE, 'anotasi_draft_json'), os.path.join(IE, 'Sample IE')
P = json.load(open(os.path.join(H, 'prompt_refined_config.json'), encoding='utf-8'))
CONF = compare.CONF
LABEL = {c: (f'λ = {v:.2f}'.replace('.', ',') if v else 'λ = 0') for c, v in ev.CFG['section_priority']['configurations'].items()}
ASP = {a['aspect']: a for a in ev.CFG['aspects']}
mean = compare.mean


# ---------- prompt dan generasi ----------
def build_messages(asp, ctx):
    """Prompt RP. Sama dengan rag.build_messages kecuali dua baris sisipan."""
    import rag
    m = rag.build_messages(asp, ctx)
    old = f"Aspect rule: {asp['rule']}\n\n"
    assert m[1]['content'].count(old) == 1
    m[1]['content'] = m[1]['content'].replace(old, f"Aspect rule: {asp['rule']}\nAspect boundary: {P['batas_aspek'][asp['aspect']]}\n{P['batas_panjang']}\n\n", 1)
    return m


def articles(d, conf):
    return sorted(os.path.basename(f)[:-5] for f in glob.glob(os.path.join(d, conf, 'IE*.json')) if not f.endswith('_chunks.json'))


def load_article(conf, aid):
    """Rekaman BP dan lima chunk tiap aspek (urutan retrieval BP)."""
    r = json.load(open(os.path.join(BP_DIR, conf, aid + '.json'), encoding='utf-8'))
    C = {c['chunk_id']: c for c in json.load(open(os.path.join(BP_DIR, conf, aid + '_chunks.json'), encoding='utf-8'))['chunks']}
    return r, [(ASP[a['aspect']], [C[h['chunk_id']] for h in a['retrieved']], a) for a in r['aspects']]


def run_config(conf, gen, on_article=None):
    """Generasi RP satu konfigurasi; artikel yang sudah ada dilewati (dapat dilanjutkan)."""
    import rag
    d = os.path.join(RP_DIR, conf)
    os.makedirs(d, exist_ok=True)
    for aid in articles(BP_DIR, conf):
        dst = os.path.join(d, aid + '.json')
        if not os.path.exists(dst):
            base, data = load_article(conf, aid)
            t0, out = time.time(), []
            for asp, ctx, pd_rec in data:
                t1 = time.time()
                raw, ni, no, tr = gen(build_messages(asp, ctx))
                o, err = rag.parse(raw)
                fl, q = rag.check(o, asp, ctx) if o else ([], [])
                out.append({'article_id': aid, 'aspect': asp['aspect'], 'raw': raw, 'parsed': o, 'processing_failure': err, 'truncated': tr,
                            'structure_flags': fl, 'quote_checks': q, 'tokens_in': ni, 'tokens_out': no,
                            'latency_s': round(time.time() - t1, 2), 'retrieved': pd_rec['retrieved']})
            rec = {k: base[k] for k in ('article_id', 'trial', 'configuration', 'lambda', 'segmentation_version', 'ocr_candidates', 'n_chunks')}
            rec.update(variant='RP', aspects=out,
                       latency_s={'preprocess_index': 0.0, 'retrieval': 0.0, 'generation': time.time() - t0, 'total': time.time() - t0})
            shutil.copyfile(os.path.join(BP_DIR, conf, aid + '_chunks.json'), dst[:-5] + '_chunks.json')
            json.dump(rec, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if on_article:
            on_article(aid)


# ---------- evaluasi dan uji antar-lambda (kode terkunci compare.main) ----------
def evaluate_and_compare(bertscore=True, reuse=True):
    """compare.main untuk RP. reuse=True: hasil evaluate.main per konfigurasi yang sudah ada dibaca ulang, tidak dihitung lagi."""
    out = os.path.join(RP_DIR, 'evaluasi')
    orig = compare.ev.main
    if reuse and all(os.path.exists(os.path.join(out, c, 'hasil.json')) for c in CONF):
        compare.ev.main = lambda run, gold, ann, o, bs=True: json.load(open(os.path.join(o, 'hasil.json'), encoding='utf-8'))
    try:
        return compare.main(RP_DIR, GOLD, ANN, out, bertscore)
    finally:
        compare.ev.main = orig


NM = {'hit@5': 'Hit@5', 'mrr@5': 'MRR@5', 'coverage': 'Evidence coverage', 'status_macro_f1': 'Macro-F1 status',
      'bertscore_complete_case': 'BERTScore F1 (complete-case)', 'rougeL_complete_case': 'ROUGE-L F1 (complete-case)',
      'bertscore_available_case': 'BERTScore F1 (available-case)', 'rougeL_available_case': 'ROUGE-L F1 (available-case)'}


def tables_lambda(R):
    """Tabel kinerja per konfigurasi, Friedman, dan Wilcoxon-Holm (format sama dengan notebook utama)."""
    K = [{'Konfigurasi': LABEL[c], **{NM[k]: R['konfigurasi'][c][k]['nilai'] for k in NM}} for c in CONF]
    U = R['uji_statistik']
    F = [{'Metrik': NM[m], 'n artikel': x['n_artikel'], 'Statistik': x['friedman']['statistik'], 'p': x['friedman']['p'],
          'Kesimpulan': 'berbeda' if x['friedman_signifikan'] else 'tidak terbukti berbeda'} for m, x in U.items()]
    nama = lambda p: ' − '.join(LABEL[x] for x in p.split(' - '))
    W = [{'Metrik': NM[m], 'Perbandingan': nama(w['pasangan']), 'Selisih rata-rata': w['selisih_rata_rata'], 'Artikel naik': w['artikel_naik'],
          'Artikel turun': w['artikel_turun'], 'p': w['p'], 'p Holm': w['p_holm'],
          'Kesimpulan': 'berbeda' if x['friedman_signifikan'] and w['p_holm'] < compare.ALPHA else 'tidak terbukti berbeda'}
         for m, x in U.items() for w in x['wilcoxon']]
    return K, F, W


def write_csv(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8-sig', newline='') as g:
        w = csv.DictWriter(g, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def extraction_table():
    """hasil_ekstraksi.csv, format sama dengan notebook utama."""
    rows = []
    for c in CONF:
        for aid in articles(RP_DIR, c):
            r = json.load(open(os.path.join(RP_DIR, c, aid + '.json'), encoding='utf-8'))
            for a in r['aspects']:
                p = a['parsed']
                ok = bool(p) and p.get('status') == 'available'
                E = p['evidence'] if ok and isinstance(p.get('evidence'), list) else []
                rows.append({'konfigurasi': c, 'lambda': ev.CFG['section_priority']['configurations'][c], 'artikel': aid, 'aspek': a['aspect'],
                             'status': p['status'] if p else 'processing_failure', 'informasi': p['information'] if ok else '',
                             'kutipan': ' || '.join(str(e.get('quote', '')) for e in E if isinstance(e, dict)),
                             'halaman': ' || '.join(str(e.get('pages', '')) for e in E if isinstance(e, dict)),
                             'chunk_terambil': ' '.join(h['chunk_id'] for h in a['retrieved'])})
    write_csv(os.path.join(RP_DIR, 'hasil_ekstraksi.csv'), rows)
    return rows


def chart(R, path, title):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    Pm = {'hit@5': 'Hit@5', 'mrr@5': 'MRR@5', 'coverage': 'Evidence\ncoverage', 'status_macro_f1': 'Macro-F1\nstatus',
          'bertscore_complete_case': 'BERTScore F1\n(complete-case)', 'rougeL_complete_case': 'ROUGE-L F1\n(complete-case)'}
    fig, ax = plt.subplots(figsize=(9, 3.6), layout='constrained')
    for i, (c, w) in enumerate(zip(CONF, ('#9ec5f4', '#2a78d6', '#184f95'))):
        y = [R['konfigurasi'][c][k]['nilai'] for k in Pm]
        ax.bar_label(ax.bar([x + (i - 1) * .27 for x in range(len(Pm))], y, .25, color=w, label=LABEL[c]), fmt='%.3f', fontsize=7, padding=1)
    ax.set_xticks(range(len(Pm)), Pm.values(), fontsize=9); ax.set_ylim(0, 1.08)
    ax.set_title(title, fontsize=10, loc='left'); ax.spines[['top', 'right']].set_visible(False)
    ax.grid(axis='y', alpha=.25); ax.set_axisbelow(True); ax.legend(frameon=False, ncols=3, fontsize=9, loc='upper right', bbox_to_anchor=(1, 1.13))
    fig.savefig(path, dpi=180, facecolor='white')
    plt.close(fig)


# ---------- BP vs RP ----------
def _rows(path):
    R = list(csv.DictReader(open(path, encoding='utf-8-sig')))
    for r in R:
        for k in ('rougeL', 'bertscore'):
            r[k] = float(r[k]) if r[k] != '' else None
    return {r['key']: r for r in R}


def compare_prompts():
    """BP vs RP per konfigurasi: available-case, complete-case, Wilcoxon per artikel, matriks status, per aspek."""
    from scipy.stats import wilcoxon
    A, S, PA = [], [], []
    for c in CONF:
        B = _rows(os.path.join(BP_DIR, 'evaluasi', c, 'per_pasangan.csv'))
        V = _rows(os.path.join(RP_DIR, 'evaluasi', c, 'per_pasangan.csv'))
        assert set(B) == set(V)
        hb = json.load(open(os.path.join(BP_DIR, 'evaluasi', c, 'hasil.json'), encoding='utf-8'))
        hv = json.load(open(os.path.join(RP_DIR, 'evaluasi', c, 'hasil.json'), encoding='utf-8'))
        for m, nm in (('bertscore', 'BERTScore F1'), ('rougeL', 'ROUGE-L F1')):
            comp = [k for k in B if B[k][m] is not None and V[k][m] is not None]
            avB, avV = [k for k in B if B[k][m] is not None], [k for k in V if V[k][m] is not None]
            eq = lambda D, keys: mean([mean([D[k][m] for k in keys if D[k]['aspek'] == a]) for a in ev.ASP if any(D[k]['aspek'] == a for k in keys)])
            art = sorted({B[k]['artikel'] for k in comp})
            sb = [mean([B[k][m] for k in comp if B[k]['artikel'] == a]) for a in art]
            sv = [mean([V[k][m] for k in comp if V[k]['artikel'] == a]) for a in art]
            d = [y - x for x, y in zip(sb, sv)]
            p = 1.0 if not any(d) else float(wilcoxon(sv, sb, zero_method='zsplit').pvalue)
            A.append({'Konfigurasi': LABEL[c], 'Metrik': nm, 'BP available-case': eq(B, avB), 'RP available-case': eq(V, avV),
                      'n BP': len(avB), 'n RP': len(avV), 'BP complete-case': eq(B, comp), 'RP complete-case': eq(V, comp),
                      'n complete-case': len(comp), 'Selisih complete-case': eq(V, comp) - eq(B, comp),
                      'Artikel naik': sum(x > 0 for x in d), 'Artikel turun': sum(x < 0 for x in d), 'n artikel': len(art), 'p Wilcoxon': p})
        A.append({'Konfigurasi': LABEL[c], 'Metrik': 'Macro-F1 status', 'BP available-case': hb['summary']['status_macro_f1']['mean_over_aspects'],
                  'RP available-case': hv['summary']['status_macro_f1']['mean_over_aspects']})
        for nama, D in (('BP', B), ('RP', V)):
            n = lambda ref, pred: sum(r['ref_status'] == ref and (r['pred_status'] or 'gagal') == pred for r in D.values())
            nq = sum(int(r['n_quotes']) for r in D.values())
            S.append({'Konfigurasi': LABEL[c], 'Prompt': nama,
                      'Acuan tersedia → tersedia': n('tersedia', 'tersedia'), 'Acuan tersedia → not reported': n('tersedia', 'not reported'),
                      'Acuan not reported → tersedia': n('not reported', 'tersedia'), 'Acuan not reported → not reported': n('not reported', 'not reported'),
                      'Gagal format': sum(not r['pred_status'] for r in D.values()),
                      'Kutipan': nq, 'Kutipan di konteks (%)': 100 * sum(int(r['q_context']) for r in D.values()) / max(1, nq)})
        for a in ev.ASP:
            PA.append({'Konfigurasi': LABEL[c], 'Aspek': a, 'BERTScore BP': hb['aspects'][a]['bertscore'], 'BERTScore RP': hv['aspects'][a]['bertscore'],
                       'Selisih': (hv['aspects'][a]['bertscore'] or 0) - (hb['aspects'][a]['bertscore'] or 0),
                       'ROUGE-L BP': hb['aspects'][a]['rougeL'], 'ROUGE-L RP': hv['aspects'][a]['rougeL']})
    return A, S, PA


def answer_profile():
    """Panjang jawaban dan jawaban Research problem yang diawali 'To' (bentuk tujuan), per prompt dan konfigurasi."""
    import statistics as st
    out = []
    for nama, d in (('BP', BP_DIR), ('RP', RP_DIR)):
        for c in CONF:
            w, to, rp = [], 0, 0
            for aid in articles(d, c):
                for a in json.load(open(os.path.join(d, c, aid + '.json'), encoding='utf-8'))['aspects']:
                    p = a['parsed']
                    if p and p.get('status') == 'available':
                        w.append(len(p['information'].split()))
                        if a['aspect'] == 'Research problem':
                            rp += 1
                            to += p['information'].strip().lower().startswith('to ')
            out.append({'Konfigurasi': LABEL[c], 'Prompt': nama, 'Jawaban available': len(w), 'Rata-rata kata': st.mean(w), 'Median kata': st.median(w),
                        'Research problem available': rp, 'Research problem diawali "To"': to})
    return out


def missed_breakdown():
    """Pasangan acuan tersedia yang dijawab not reported oleh RP tetapi tersedia oleh BP, dipisah menurut hasil retrieval."""
    out = []
    for c in CONF:
        B = _rows(os.path.join(BP_DIR, 'evaluasi', c, 'per_pasangan.csv'))
        V = _rows(os.path.join(RP_DIR, 'evaluasi', c, 'per_pasangan.csv'))
        k = [x for x in V if V[x]['ref_status'] == 'tersedia' and V[x]['pred_status'] == 'not reported' and B[x]['pred_status'] == 'tersedia']
        j = [x for x in V if V[x]['ref_status'] == 'not reported' and V[x]['pred_status'] == 'tersedia' and B[x]['pred_status'] == 'not reported']
        out.append({'Konfigurasi': LABEL[c], 'Baru not reported pada RP': len(k), 'Bukti ada di lima chunk (Hit = 1)': sum(V[x]['hit'] == '1' for x in k),
                    'Bukti tidak terambil (Hit = 0)': sum(V[x]['hit'] != '1' for x in k), 'Baru tersedia pada RP (acuan not reported)': len(j)})
    return out
