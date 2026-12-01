"""Pindahkan penilaian dari Lembar_Pemeriksaan_Bukti.xlsx ke CSV, lalu hitung dengan compare.evidence_result (protokol Bagian 11).

Jalankan setelah seluruh penilaian selesai. Kolom teks harus sama dengan lembar awal.
"""
import csv, json, os, re, sys
from openpyxl import load_workbook

sys.stdout.reconfigure(encoding='utf-8')
D = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, 'D:/haqy/Skripsi/ie/pipeline')
import compare

CSV = os.path.join(D, 'lembar_pemeriksaan_bukti.csv')
clean = lambda t: re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]|_x000D_', '', str(t or '')).replace('\r\n', '\n').replace('\r', '\n')
with open(CSV, encoding='utf-8-sig', newline='') as g:
    R = list(csv.DictReader(g))
W = {}
for x in load_workbook(os.path.join(D, 'Lembar_Pemeriksaan_Bukti.xlsx'), data_only=True)['Penilaian'].iter_rows(min_row=2, values_only=True):
    if x[0] is None:
        continue
    key = (str(x[2]), str(x[4]))
    assert key not in W, f'baris ganda: {key}'
    W[key] = x
assert len(W) == len(R), f'jumlah baris berbeda: {len(W)} dan {len(R)}'
kosong = []
for r in R:
    x = W[(r['no_jawaban'], r['no_kutipan'])]
    for i, kol in ((0, 'artikel'), (3, 'aspek'), (5, 'jawaban_model'), (6, 'kutipan'), (7, 'halaman_disebut')):
        if kol == 'jawaban_model' and r['no_kutipan'] != '1':
            continue
        assert clean(x[i]) == clean(r[kol]), f"teks berubah: jawaban {r['no_jawaban']} kutipan {r['no_kutipan']} kolom {kol}"
    for i, kol in ((8, 'PENILAIAN_kutipan_di_sumber'), (9, 'PENILAIAN_mendukung_aspek'), (10, 'PENILAIAN_halaman_tepat')):
        r[kol] = str(x[i] or '').strip().lower()
        if r[kol] not in ('ya', 'tidak'):
            kosong.append((r['artikel'], r['no_jawaban'], r['no_kutipan'], kol))
    r['catatan'] = str(x[11] or '')
if kosong:
    print(f'Belum lengkap: {len(kosong)} sel. Contoh: {kosong[:5]}')
    sys.exit(1)
with open(CSV, 'w', encoding='utf-8-sig', newline='') as g:
    w = csv.DictWriter(g, R[0].keys())
    w.writeheader()
    w.writerows(R)
H = compare.evidence_result(D)
json.dump(H, open(os.path.join(D, 'hasil_pemeriksaan_bukti.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps(H, ensure_ascii=False, indent=1))
