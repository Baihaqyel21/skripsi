"""Embedding BGE-M3, indeks FAISS per artikel, retrieval top-5, dan ekstraksi Qwen (protokol IE Bagian 5-9).

Seluruh nilai dibaca dari protokol_ie_config.json; tidak ada pengaturan yang ditulis ulang di sini.
"""
import os
import re
import json

os.environ['HF_HOME'] = r'D:\haqy\Skripsi\hf_cache'
os.environ['HF_HUB_OFFLINE'] = '1'
import numpy as np
import torch
import faiss
from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer
import chunking
from preprocess import alnum

CFG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'protokol', 'protokol_ie_config.json')
CFG = json.load(open(CFG_PATH, encoding='utf-8'))
G, E, R, SP = CFG['generation'], CFG['embedding'], CFG['retrieval'], CFG['section_priority']
assert (chunking.MODEL, chunking.REVISION) == (G['model'], G['revision'])
assert (chunking.MAX_TOKENS, chunking.OVERLAP) == (CFG['chunking']['max_tokens_including_overlap'],
                                                   CFG['chunking']['overlap_tokens'])


def hub_path(model, rev):
    return os.path.join(os.environ['HF_HOME'], 'hub', 'models--' + model.replace('/', '--'), 'snapshots', rev)


class Embedder:
    """Dense BGE-M3: vektor token CLS lapisan terakhir, dinormalisasi L2 (sama dengan keluaran dense resmi).

    Dimuat langsung dengan transformers karena FlagEmbedding 1.4.2 tidak kompatibel dengan transformers 4.51.3,
    sedangkan versi transformers dipertahankan agar sama dengan eksperimen screening.
    """
    def __init__(self):
        path = hub_path(E['model'], E['revision'])
        self.tok = AutoTokenizer.from_pretrained(path, local_files_only=True)
        self.m = AutoModel.from_pretrained(path, torch_dtype=torch.float16, device_map={'': 0}, local_files_only=True).eval()

    @torch.inference_mode()
    def __call__(self, texts, batch=16):
        out = []
        for k in range(0, len(texts), batch):
            enc = self.tok(texts[k:k + batch], padding=True, truncation=True, max_length=E['max_length'],
                           return_tensors='pt').to(0)
            h = self.m(**enc).last_hidden_state[:, 0].float()
            out.append(torch.nn.functional.normalize(h, dim=-1).cpu().numpy())
        return np.concatenate(out).astype('float32')


def build_index(emb, chunks):
    assert E['embed_text'] == 'article_title | section_path \\n chunk_text'
    title = chunks[0]['text'].replace('\n', ' ')
    v = emb([title + ' | ' + ' > '.join(c['section_path']) + '\n' + c['text'] for c in chunks])
    ix = faiss.IndexFlatIP(v.shape[1])
    ix.add(v)
    return ix


def section_match(aspect, chunk):
    """1 bila jalur bagian chunk termasuk daftar bagian aspek (section priority), 0 bila tidak."""
    return int(bool(re.search(SP['sections'][aspect], ' > '.join(chunk['section_path']), re.I)))


def retrieve(ix, qvec, chunks, aspect, lam):
    """Top-5 menurut cosine + lam * kecocokan bagian; semua chunk tetap dapat terpilih. lam = 0 -> cosine murni."""
    scores, ids = ix.search(qvec[None], len(chunks))
    rows = []
    for cos, j in zip(scores[0].tolist(), ids[0].tolist()):
        m = section_match(aspect, chunks[j])
        rows.append((cos + lam * m, cos, m, j))
    rows.sort(key=lambda x: (-x[0], chunks[x[3]]['order']))
    return [{'rank': i + 1, 'score': sc, 'cosine': cos, 'section_match': m, 'chunk_id': chunks[j]['chunk_id'], 'i': j}
            for i, (sc, cos, m, j) in enumerate(rows[:R['top_k']])]


def pages_str(p):
    # daftar lengkap, bukan rentang: "10-11" ditiru model menjadi JSON tidak sah "[10-11]" (uji coba 2026-11-25)
    return ', '.join(map(str, p))


def build_messages(asp, ctx):
    blocks = '\n\n'.join(
        G['context_header'].format(i=k, pages=pages_str(c['pages']), section=' > '.join(c['section_path']))
        + '\n' + c['text'] for k, c in enumerate(ctx, 1))
    user = (f"Aspect: {asp['aspect']}\nQuestion: {asp['query']}\nAspect rule: {asp['rule']}\n\n"
            f"Instructions: {G['general_instruction']}\n\nRetrieved context:\n{blocks}\n\n{G['output_format']}")
    return [{'role': 'system', 'content': G['system_prompt']}, {'role': 'user', 'content': user}]


class Generator:
    def __init__(self):
        self.tok = chunking.tokenizer()
        self.m = AutoModelForCausalLM.from_pretrained(G['model'], revision=G['revision'], torch_dtype=torch.bfloat16,
                                                      device_map={'': 0}, local_files_only=True).eval()
        self.m.generation_config.update(do_sample=False, temperature=None, top_p=None, top_k=None,
                                        repetition_penalty=G['repetition_penalty'])

    @torch.inference_mode()
    def __call__(self, messages):
        torch.manual_seed(G['seed'])
        enc = self.tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors='pt',
                                           return_dict=True).to(0)
        n = enc['input_ids'].shape[1]
        out = self.m.generate(**enc, max_new_tokens=G['max_new_tokens'], do_sample=False,
                              repetition_penalty=G['repetition_penalty'], pad_token_id=self.tok.pad_token_id)[0, n:]
        return self.tok.decode(out, skip_special_tokens=True), n, len(out), len(out) >= G['max_new_tokens']


def parse(raw):
    """Buang pagar kode, ambil objek JSON seimbang pertama. Gagal -> (None, alasan); tanpa percobaan ulang."""
    t = re.sub(r'```(?:json)?', '', raw)
    st = t.find('{')
    if st < 0:
        return None, 'no_json_object'
    depth, instr, esc = 0, False, False
    for i in range(st, len(t)):
        c = t[i]
        if instr:
            if esc:
                esc = False
            elif c == '\\':
                esc = True
            elif c == '"':
                instr = False
        elif c == '"':
            instr = True
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                try:
                    o = json.loads(t[st:i + 1])
                except json.JSONDecodeError as e:
                    return None, f'json_error: {e.msg}'
                miss = [k for k in ('aspect', 'status', 'information', 'evidence') if k not in o]
                return (None, f'missing_keys: {miss}') if miss else (o, None)
    return None, 'unbalanced_json'


def check(o, asp, ctx):
    """Bendera pemeriksaan; jawaban tidak diubah."""
    flags, quotes = [], []
    if o['aspect'] != asp['aspect']:
        flags.append('aspect_name_differs')
    if o['status'] not in G['status_map']:
        flags.append('invalid_status')
    ev = o['evidence'] if isinstance(o['evidence'], list) else []
    if not isinstance(o['evidence'], list):
        flags.append('evidence_not_list')
    info = o['information'] if isinstance(o['information'], str) else ''
    if not isinstance(o['information'], str):
        flags.append('information_not_string')
    if o['status'] == 'available' and (not info.strip() or not ev):
        flags.append('available_without_information_or_evidence')
    if o['status'] == 'not reported' and (ev or info.strip()):
        flags.append('not_reported_with_content')
    for e in ev:
        if not (isinstance(e, dict) and isinstance(e.get('quote'), str) and isinstance(e.get('pages'), list)):
            flags.append('malformed_evidence_item')
            continue
        a = alnum(e['quote'])
        hit = [c for c in ctx if a and a in alnum(c['text'])]
        allowed = {p for c in hit for p in c['pages']}
        pg = [p for p in e['pages'] if isinstance(p, int)]
        if len(pg) != len(e['pages']):
            flags.append('page_not_integer')
        quotes.append({'in_context': bool(hit), 'chunk_ids': [c['chunk_id'] for c in hit],
                       'pages_in_chunk_metadata': bool(hit) and bool(pg) and len(pg) == len(e['pages']) and set(pg) <= allowed})
    return flags, quotes
