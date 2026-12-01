"""Lembar pemeriksaan bukti RP (format sama dengan lembar BP). Jalankan dengan Python yang memiliki openpyxl."""
import csv, json, math, os, re, sys
from openpyxl import Workbook, load_workbook
from openpyxl.comments import Comment
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as L
from openpyxl.worksheet.datavalidation import DataValidation

IE = 'D:/haqy/Skripsi/ie/'
O = IE + 'hasil_ie/pilot_RP/pemeriksaan_bukti/'
S = list(csv.DictReader(open(O + 'lembar_pemeriksaan_bukti.csv', encoding='utf-8-sig')))
ASP = [a['aspect'] for a in json.load(open(IE + 'protokol/protokol_ie_config.json', encoding='utf-8'))['aspects']]
TITLE = {r['id_ie']: r['Title'] for r in csv.DictReader(open(IE + 'ie_manifest.csv', encoding='utf-8-sig'))}
S.sort(key=lambda r: (r['artikel'], ASP.index(r['aspek']), int(r['no_jawaban']), int(r['no_kutipan'])))
clean = lambda t: re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', t)
f, fb = Font(name='Arial', size=10), Font(name='Arial', size=10, bold=True)
HEAD, INP = PatternFill('solid', fgColor='D9D9D9'), PatternFill('solid', fgColor='FFF2CC')
thin = Border(*[Side(style='thin', color='D9D9D9')] * 4)
KOL = [('id_ie', 10), ('judul', 30), ('no_jawaban', 11), ('aspek', 20), ('bukti_no', 8), ('informasi', 50), ('kutipan_verbatim', 60), ('halaman_pdf', 10),
       ('kutipan_ada_di_sumber', 13), ('mendukung_aspek', 13), ('halaman_tepat', 13), ('catatan', 32)]
NOTE = {'no_jawaban': 'Nomor acak jawaban model. Jangan diubah.',
        'informasi': 'Jawaban model. Ditulis pada bukti_no 1 saja dan berlaku untuk semua bukti bernomor jawaban sama.',
        'halaman_pdf': 'Halaman yang disebut model; urutan halaman pada berkas PDF, mulai dari 1.',
        'kutipan_ada_di_sumber': 'ya: kutipan ada bersambung di PDF (spasi, ligatur, pemenggalan, huruf besar/kecil diabaikan).\ntidak: diubah, dipotong elipsis, atau digabung dari dua tempat.',
        'mendukung_aspek': 'ya: kutipan mendukung jawaban dan isinya sesuai aspek.\ntidak: tidak mendukung, atau isinya milik aspek lain.',
        'halaman_tepat': 'ya: setiap halaman yang disebut memuat bagian kutipan.\ntidak: ada halaman yang tidak memuatnya.'}


def buat(dst, isi):
    wb = Workbook()
    w = wb.active
    w.title = 'Penilaian'
    K = KOL + ([('ragu', 8)] if isi else [])
    for j, (h, wd) in enumerate(K, 1):
        c = w.cell(1, j, h)
        c.font, c.fill, c.border = fb, HEAD, thin
        c.alignment = Alignment(wrap_text=True, vertical='center')
        w.column_dimensions[L(j)].width = wd
        if h in NOTE:
            c.comment = Comment(NOTE[h], 'Petunjuk', width=320, height=110)
    for i, r in enumerate(S, 2):
        awal = r['no_kutipan'] == '1'
        v = [r['artikel'], TITLE[r['artikel']], int(r['no_jawaban']), r['aspek'], int(r['no_kutipan']), clean(r['jawaban_model']) if awal else None, clean(r['kutipan']), r['halaman_disebut']]
        if isi:
            tanda = [x for x in ('k1', 'k2', 'k3') if n[x] == 'tidak']
            cat = []
            if 'k1' in tanda:
                cat.append('kutipan tidak bersambung atau tidak sama dengan PDF')
            if 'k3' in tanda:
                cat.append('ditemukan di hlm. ' + (', '.join(map(str, n['hal_ditemukan'])) or '-'))
            if n['alasan'] and ('k2' in tanda or awal):
                cat.append(n['alasan'])
            v += [n['k1'], n['k2'], n['k3'], '; '.join(cat) or None, 'ragu' if n['ragu'] else None]
        else:
            v += [None] * 4
        for j, x in enumerate(v, 1):
            c = w.cell(i, j, x)
            if isinstance(x, str) and x[:1] in '=+-@':
                c.data_type = 's'
            c.font, c.border = f, thin
            c.alignment = Alignment(wrap_text=True, vertical='top')
            if 9 <= j <= 12 and not isi:
                c.fill = INP
        w.row_dimensions[i].height = min(405, 13.2 * max(1, *(sum(math.ceil(max(1, len(p)) / k) for p in str(t or '').split('\n')) for t, k in ((v[1], 30), (v[5], 54), (v[6], 66), (v[11], 34)))))
    n = len(S) + 1
    if not isi:
        dv = DataValidation(type='list', formula1='"ya,tidak"', allow_blank=True, showErrorMessage=True, errorTitle='Isian', error='Isi dengan ya atau tidak')
        w.add_data_validation(dv)
        dv.add(f'I2:K{n}')
    w.freeze_panes = 'E2'
    w.auto_filter.ref = f'A1:{L(len(K))}{n}'
    wb.save(dst)


old = O + 'Lembar_Pemeriksaan_Bukti.xlsx'
if os.path.exists(old):
    wb = load_workbook(old)
    w, kol = (wb['Penilaian'], (9, 10, 11, 12)) if 'Penilaian' in wb.sheetnames else (wb['Lembar'], (9, 10, 11, 12))
    assert not any(w.cell(i, j).value for i in range(2, w.max_row + 1) for j in kol), 'lembar sudah berisi penilaian, jangan ditimpa'
buat(old, False)
print('ok', len(S))
