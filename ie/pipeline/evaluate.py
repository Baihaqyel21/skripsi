"""Penilaian IE (protokol Bagian 11 / proposal 3.3.9).

python evaluate.py <folder_run> <gold_map.json> <folder_anotasi_json> <folder_keluaran> [--no-bertscore]
"""
import sys, os, json, glob, csv, statistics as st
os.environ['HF_HOME'] = r'D:\haqy\Skripsi\hf_cache'
os.environ['HF_HUB_OFFLINE'] = '1'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'protokol', 'protokol_ie_config.json'), encoding='utf-8'))
ASP = [a['aspect'] for a in CFG['aspects']]
TOPK = CFG['retrieval']['top_k']
SMAP = CFG['generation']['status_map']


def f1(tp, fp, fn):
    return 2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0


def macro_f1(ref, pred):
    out = []
    for lab in ('tersedia', 'not reported'):
        tp = sum(r == lab == p for r, p in zip(ref, pred))
        out.append(f1(tp, sum(p == lab != r for r, p in zip(ref, pred)), sum(r == lab != p for r, p in zip(ref, pred))))
    return sum(out) / 2


def main(run, gold_path, ann, out, bertscore=True):
    os.makedirs(out, exist_ok=True)
    gold = json.load(open(gold_path, encoding='utf-8'))
    ref = {f"{os.path.basename(f)[:-5]}|{x['aspek']}": x for f in glob.glob(os.path.join(ann, '*.json')) for x in json.load(open(f, encoding='utf-8'))}
    assert set(gold) == set(ref), 'gold_map dan anotasi tidak sepasang'
    rows, lat, prefail = [], [], []
    for f in sorted(glob.glob(os.path.join(run, '*.json'))):
        b = os.path.basename(f)
        if b.endswith('_chunks.json') or b == 'config_used.json':
            continue
        r = json.load(open(f, encoding='utf-8'))
        if 'failure' in r:
            prefail.append((r['article_id'], r['failure']))
            continue
        lat.append(r['latency_s'])
        for a in r['aspects']:
            key = f"{r['article_id']}|{a['aspect']}"
            g, h = gold[key], ref[key]
            assert g['segmentation_version'] == r['segmentation_version'], (key, 'versi segmentasi berbeda')
            top = [x['chunk_id'] for x in a['retrieved'][:TOPK]]
            U = [set(u['chunks']) for u in g['units'] if u['chunks']]
            rel = set().union(*U) if U else set()
            first = next((i for i, c in enumerate(top, 1) if c in rel), None)
            p = a['parsed']
            valid = p is not None and p['status'] in SMAP
            rows.append({'key': key, 'artikel': r['article_id'], 'aspek': a['aspect'], 'ref_status': h['status'], 'eligible': g['eligible'],
                         'hit': int(first is not None), 'rr': 1 / first if first else 0.0,
                         'units_total': len(g['units']), 'units_covered': sum(bool(u & set(top)) for u in U),
                         'fail': a['processing_failure'] or ('' if valid else 'invalid_status'),
                         'pred_status': SMAP[p['status']] if valid else None,
                         'ref_info': h['informasi'], 'pred_info': p['information'] if valid and isinstance(p['information'], str) else '',
                         'n_quotes': len(a['quote_checks']), 'q_context': sum(q['in_context'] for q in a['quote_checks'])})
    both = [x for x in rows if x['ref_status'] == 'tersedia' and x['pred_status'] == 'tersedia' and x['pred_info'].strip()]
    if both:
        from rouge_score import rouge_scorer
        sc = rouge_scorer.RougeScorer(['rougeL'], use_stemmer=CFG['evaluation']['rougeL']['use_stemmer'])
        for x in both:
            x['rougeL'] = sc.score(x['ref_info'], x['pred_info'])['rougeL'].fmeasure
        if bertscore:
            from bert_score import score
            bs = CFG['evaluation']['bertscore']
            path = os.path.join(os.environ['HF_HOME'], 'hub', 'models--FacebookAI--roberta-large', 'snapshots', bs['revision'])
            import bert_score as _b
            base = os.path.join(os.path.dirname(_b.__file__), 'rescale_baseline', 'en', 'roberta-large.tsv')
            _, _, F = score([x['pred_info'] for x in both], [x['ref_info'] for x in both], model_type=path, num_layers=bs['num_layers'],
                            lang=bs['lang'], idf=bs['idf'], rescale_with_baseline=bs['rescale_with_baseline'], baseline_path=base, batch_size=16)
            for x, v in zip(both, F.tolist()):
                x['bertscore'] = v
    R = {'n_pairs': len(rows), 'prefail': prefail, 'processing_failures': sum(bool(x['fail']) for x in rows), 'aspects': {}}
    for asp in ASP:
        X = [x for x in rows if x['aspek'] == asp]
        E = [x for x in X if x['eligible']]
        V = [x for x in X if x['pred_status']]
        B_ = [x for x in both if x['aspek'] == asp]
        rs = {x['ref_status'] for x in V}
        mean = lambda v: sum(v) / len(v) if v else None
        mc = [x for x in E if x['units_total'] >= 2]
        R['aspects'][asp] = {
            'n_ref_available': sum(x['ref_status'] == 'tersedia' for x in X), 'n_eligible': len(E),
            'hit@5': mean([x['hit'] for x in E]), 'mrr@5': mean([x['rr'] for x in E]),
            'coverage': mean([x['units_covered'] / x['units_total'] for x in mc]), 'n_coverage': len(mc),
            'n_valid': len(V), 'n_ref_nr': sum(x['ref_status'] == 'not reported' for x in V),
            'n_pred_nr': sum(x['pred_status'] == 'not reported' for x in V),
            'status_macro_f1': macro_f1([x['ref_status'] for x in V], [x['pred_status'] for x in V]) if len(rs) == 2 else None,
            'n_both': len(B_), 'rougeL': mean([x['rougeL'] for x in B_]), 'bertscore': mean([x['bertscore'] for x in B_]) if B_ and bertscore else None}
    def avg(k):
        v = [a[k] for a in R['aspects'].values() if a[k] is not None]
        return (sum(v) / len(v), len(v)) if v else (None, 0)
    R['summary'] = {k: {'mean_over_aspects': avg(k)[0], 'n_aspects': avg(k)[1]} for k in ('hit@5', 'mrr@5', 'coverage', 'status_macro_f1', 'rougeL', 'bertscore')}
    if lat:
        R['latency'] = {k: {'mean': st.mean(l[k] for l in lat), 'median': st.median(l[k] for l in lat)} for k in lat[0]}
    # atribusi kesalahan status (proposal: prapemrosesan -> retrieval -> generation)
    err = {'ok': 0, 'hilang_prapemrosesan': 0, 'retrieval': 0, 'generation_ada_di_top5': 0}
    for x in rows:
        if x['ref_status'] != 'tersedia' or x['pred_status'] is None:
            continue
        if x['pred_status'] == 'tersedia':
            err['ok'] += 1
        elif not x['eligible']:
            err['hilang_prapemrosesan'] += 1
        elif not x['hit']:
            err['retrieval'] += 1
        else:
            err['generation_ada_di_top5'] += 1
    R['status_error_source'] = err
    json.dump(R, open(os.path.join(out, 'hasil.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    cols = ['key', 'artikel', 'aspek', 'ref_status', 'pred_status', 'fail', 'eligible', 'hit', 'rr', 'units_total', 'units_covered', 'n_quotes', 'q_context', 'rougeL', 'bertscore']
    with open(os.path.join(out, 'per_pasangan.csv'), 'w', encoding='utf-8-sig', newline='') as g:
        w = csv.DictWriter(g, cols, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    return R


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    r = main(a[0], a[1], a[2], a[3], '--no-bertscore' not in sys.argv)
    print(json.dumps(r['summary'], indent=1), r['status_error_source'])
