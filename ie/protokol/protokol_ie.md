# Protokol Information Extraction (IE) — v1.0 (dikunci 2026-11-26)

Status: **bagian [USULAN] disetujui penulis pada 2026-11-20; bagian prapemrosesan dan chunking diisi dari uji coba (v0.3 disetujui 2026-11-25; v0.4 memperbaiki judul run-in bertanda tanya, seg-0.2); v0.5 memperbaiki halaman overlap (seg-0.3), format halaman pada header konteks, dan menetapkan `max_new_tokens` 2048 (disetujui 2026-11-25); v0.6 query; v0.7 seg-0.4 (Bagian 12a); v0.8-v0.12 alat penilaian, embedding judul dan bagian, prompt B, query objective netral, section priority, evaluasi tiga konfigurasi (Bagian 12b-12g); v1.0 dikunci atas persetujuan penulis 2026-11-26**. Penanda [USULAN] yang tersisa menandai asal keputusan; seluruhnya telah disetujui penulis. Disusun 2026-11-20 berdasarkan Subbab 3.3.3, 3.3.8, dan 3.3.9 proposal
`Revisi Final Sempro`. Bagian bertanda **[USULAN]** adalah keputusan yang tidak tertulis di proposal dan perlu
disetujui penulis. Bagian bertanda **[UJI COBA]** baru diisi setelah uji coba pada artikel cadangan
(`ie/uji_coba_segmentasi_unduh.csv`). Setelah semua bagian disetujui, protokol ini dan
`protokol_ie_config.json` dikunci dengan SHA-256 (Bagian 13) **sebelum** sistem dijalankan pada 30 artikel pilot.
Perubahan sesudah penguncian dicatat sebagai penyimpangan, bukan diam-diam diubah.

---

## 1. Bahan

| Bahan | Isi | Fungsi |
|---|---|---|
| Pilot evaluation | 30 artikel di `ie/Sample IE/` (manifest `ie/ie_manifest.csv`) | Evaluasi akhir; tidak dipakai untuk menyesuaikan apa pun |
| Human reference | `ie/IE_human_reference_draft.xlsx` + `ie/anotasi_draft_json/` (390 pasangan, 1.061 kutipan) | Pembanding; tidak dipakai untuk menyusun query, embedding, atau prompt |
| Uji coba | Artikel cadangan di `ie/uji_coba_segmentasi_unduh/` | Menetapkan aturan segmentasi, ambang OCR, dan memeriksa kestabilan format keluaran |

Penyimpangan pemilihan sampel yang sudah terjadi (dicatat terpisah untuk Bab 3/4): artikel diwajibkan INCLUDE pada
semua run dan open access; topik 14–15 dilonggarkan; IE14_2 non-OA lewat akses kampus. Human reference berupa draf
LLM yang diverifikasi penuh oleh penulis (cara pengungkapan masih dibahas).

## 2. Lingkungan komputasi

| Komponen | Nilai |
|---|---|
| GPU | NVIDIA RTX 6000 Ada Generation, 48 GB |
| Python env | `.venv_skripsi` |
| torch / transformers / accelerate | 2.6.0+cu126 / 4.51.3 / 1.6.0 |
| PyMuPDF / pypdfium2 / OCRmyPDF / Tesseract | 2.1 / 5.14.0 / 17.13.0 / terpasang (Ghostscript: **belum**) |
| BGE-M3 / faiss-cpu | dimuat dengan transformers (dense = CLS ternormalisasi) karena FlagEmbedding 1.4.2 tidak kompatibel dengan transformers 4.51.3; cocok dengan skor contoh resmi / 1.15.1 |
| bert-score / rouge-score / scikit-learn | 0.3.13 / 0.1.2 / 1.9.1 |
| HF cache | `HF_HOME` dipaksa ke `D:\haqy\Skripsi\hf_cache` (PC dipakai bersama) |

Versi lengkap (`pip freeze`) disimpan otomatis di setiap folder keluaran run.

## 3. Prapemrosesan PDF

Aturan final bagian ini ditetapkan lewat uji coba pada 12 artikel cadangan (laporan:
`ie/hasil_uji_coba/laporan_uji_coba_segmentasi.md`; kode: `ie/pipeline/preprocess.py`). Butir bertanda
**[HASIL UJI COBA]** menggantikan nilai awal draf.

1. **Ekstraksi teks**: PyMuPDF (`get_text('dict')`), per blok dengan posisi, ukuran, dan ketebalan huruf.
   Teks yang diputar (arah baris tidak horizontal) dibuang dan jumlah barisnya dicatat.
2. **Urutan baca** [HASIL UJI COBA]: halaman dianggap dua kolom bila teks di kolom kiri dan kanan masing-masing
   ≥ 15% karakter halaman (tengah kolom = tengah rentang teks, seg-0.4); blok selebar halaman memisahkan segmen, dan dalam segmen kolom kiri dibaca sebelum
   kolom kanan. Halaman satu kolom diurutkan dari atas ke bawah.
3. **Normalisasi karakter**: NFKC; glyph ligatur khusus (`↵` di antara huruf → `ff`); soft hyphen dibuang.
   Tanda kutip dan tanda hubung tipografis dipertahankan di teks, dinormalisasi hanya saat pencocokan.
4. **Pemenggalan kata di akhir baris** [HASIL UJI COBA]: tanda hubung di akhir baris **dipertahankan** bila bentuk
   bertanda hubung kata itu muncul di bagian lain dokumen, atau bila bentuk gabungannya tidak pernah muncul dan
   bagian depannya termasuk daftar awalan majemuk (`non`, `self`, `multi`, `real`, `third`, `peer`, `model`, dst.,
   daftar lengkap di kode); selain itu tanda hubung dihapus dan kata digabung.
5. **Header/footer** [HASIL UJI COBA]: baris pada pita 8% atas/bawah halaman yang (dengan angka dinormalisasi) muncul
   di ≥ 30% halaman dan minimal 3 halaman dibuang; nomor halaman berdiri sendiri pada pita itu dibuang.
   Teks boilerplate berukuran kecil (hak cipta, lisensi, "View publication stats") dibuang dan dicatat.
6. **Halaman sampul repositori** [HASIL UJI COBA]: halaman 1 dibuang bila memuat penanda sampul repositori
   (ResearchGate "See discussions, stats, and author profiles", "deposited by … Repository", dsb.).
7. **Bagian depan** [HASIL UJI COBA]: judul artikel = rangkaian item pertama berukuran huruf terbesar pada halaman
   isi pertama (maks. 3 item, tanpa e-mail/afiliasi). Bila penanda abstrak (`Abstract`, `ABSTRACT`, `Abstract—`,
   `Abstract.`, `Abstract:`) ditemukan, semua item di antara judul dan abstrak (penulis, afiliasi, info terbitan)
   dibuang dan dicatat; bila tidak ditemukan, seluruh bagian depan tetap diindeks.
8. **Judul bagian** [HASIL UJI COBA]:
   (a) *Bernomor* (aturan utama): skema ditentukan dari judul "Introduction" — Romawi (`I.`, lalu huruf `A.` sebagai
   subbagian) atau angka bertingkat (`1`, `2.1`, `3.2.1`, titik akhir opsional). Judul diterima hanya bila
   **nomornya berurutan** terhadap judul sebelumnya, ukuran huruf maksimum barisnya ≥ ukuran badan − 0,3 pt (atau
   ≥ badan − 1,2 pt bila tebal/kapital), dan judulnya berawalan huruf kapital, ≤ 15 kata, tanpa titik akhir.
   Label nomor yang terpisah dari judul pada baris yang sama digabung dulu.
   (b) *Run-in*: judul bernomor ≥ 2 tingkat yang diikuti kalimat isi pada baris yang sama ("2.1. Judul. Kalimat …")
   dipisah pada titik (judul maks. 10 kata) atau tanda tanya (maks. 15 kata) pertama, asalkan masih di baris
   berfont sama dengan baris judul. Label kurung `1)` dijadikan judul tingkat 3 menurut Bagian 12a (seg-0.5).
   (c) *Kata kunci tanpa nomor*: baris utuh berupa Abstract, Keywords, Index Terms, CCS Concepts, ACM Reference
   Format, Article History, Acknowledg(e)ments, References, Bibliography, Literature Cited, Data Availability,
   Conflicts of Interest, Funding, Author Contributions, Appendix, About the Authors (ukuran ≥ badan − 2,5 pt).
   (d) *Lampiran* sesudah daftar pustaka: label huruf (`A`, `B`, `B.1`) dengan gaya judul tingkat 1.
   (e) *Cadangan tanpa nomor*: bila < 3 judul bernomor diterima, gaya (font, ukuran, tebal) judul jangkar
   ("Introduction", "Conclusion(s)", "References", dll.) dipakai untuk mengenali judul tingkat 1 lain.
9. **Daftar pustaka**: dibuang dari judul References/Bibliography/Literature Cited **terakhir** (termasuk yang bernomor) sampai lampiran berikutnya atau
   akhir dokumen; biografi penulis ("About the authors" atau sesudah daftar pustaka) ikut terbuang. Lampiran tetap
   diindeks.
10. **Tabel, keterangan, catatan kaki** [HASIL UJI COBA]: keterangan = blok yang diawali "Fig./Figure/Table N"
    diikuti `. : -` atau seluruhnya kapital; catatan kaki = blok berukuran < badan − 0,8 pt di 28% bawah halaman
    yang diawali angka/simbol; teks kecil lain (isi tabel/gambar) = jenis `small`. Semua jenis tetap diindeks
    sebagai paragraf terpisah di bagian tempatnya muncul; label < 4 karakter alfanumerik dibuang. Isi bagian
    Abstract/Keywords selalu dianggap teks badan.
11. **Paragraf terputus**: paragraf badan yang tidak berakhir dengan tanda akhir kalimat digabung dengan paragraf
    badan berikutnya yang diawali huruf kecil/tanda baca (melintasi kolom/halaman); keterangan atau catatan kaki
    yang tersisip ditempatkan sesudahnya.
12. **OCR** [HASIL UJI COBA]: halaman dengan < 50 karakter alfanumerik **dan** berisi gambar diproses dengan
    OCRmyPDF/Tesseract (`eng`) lalu dicek terhadap PDF asli (nilai awal 200 diturunkan karena halaman gambar ber-
    keterangan berisi ±150 karakter dan bukan halaman pindaian). Jalur ini **belum teruji** karena bahan uji coba
    tidak memuat halaman pindaian; Ghostscript harus terpasang sebelum run bila ada kandidat OCR.
13. **Kegagalan**: PDF yang tidak terbaca, atau halaman yang tetap kosong sesudah OCR, dicatat sebagai kegagalan
    prapemrosesan beserta tahapnya; tidak diubah menjadi `not reported`.

Keluaran: satu file teks terstruktur per artikel (bagian → paragraf → teks, halaman, posisi) dengan
`segmentation_version`.

## 4. Chunking (sesuai proposal)

- Tokenizer: tokenizer Qwen2.5-7B-Instruct (revisi yang sama dengan model).
- Teks dalam bagian/subbagian yang sama dikelompokkan menjadi chunk **≤ 512 token termasuk overlap**.
- Pemotongan mengutamakan batas paragraf, lalu batas kalimat, lalu token bila satu kalimat > kapasitas.
- **Overlap 64 token** hanya antara potongan berurutan di bagian yang sama; bila teks sebelumnya < 64 token, hanya
  teks yang tersedia dipakai. Konsekuensinya, isi baru per chunk lanjutan ≤ 448 token.
- Pergantian halaman bukan batas wajib; pergantian bagian/subbagian mengakhiri kelompok.
- Segmen tanpa struktur yang dapat dikenali: pemotongan berbasis token sebagai cadangan, tanpa melintasi batas
  bagian yang dikenali; segmen dan alasannya dicatat.
- Metadata chunk: `article_id`, `segmentation_version`, `chunk_id` (unik), `order`, `section_id`, `section_path`,
  `units` (daftar `par_id` + rentang karakter pada teks terstruktur), `pages` (semua halaman sumber, termasuk halaman teks overlap), `overlap_pages`, `n_tokens`,
  `overlap_tokens`.
- [HASIL UJI COBA] Overlap diambil dari ekor isi chunk sebelumnya, dimulai di batas kata, dan dipangkas per kata
  sampai ≤ 64 token bila ditokenisasi ulang. Pemecah kalimat tidak memotong singkatan umum (et al., e.g., i.e.,
  Fig., Eq., vs., No., Sec., Ref., cf.). Kode: `ie/pipeline/chunking.py`.

## 5. Embedding dan indeks (sesuai proposal)

- Model: `BAAI/bge-m3`, revisi `5617a9f61b028005a4858fdac845db406aefb181`, keluaran **dense** saja, fp16, vektor dinormalisasi L2 (perlu diunduh ke HF cache).
- Teks yang di-embed (v0.9, pilihan uji coba): **judul artikel | jalur bagian, lalu isi chunk**. Isi chunk yang masuk ke
  prompt tidak berubah, dan judul bagian tidak membatasi pencarian. Ini mengganti usulan awal (isi chunk saja). `max_length` encoder = 1024 token BGE agar chunk 512 token Qwen tidak terpotong.
- Indeks: FAISS `IndexFlatIP`, **satu indeks per artikel**; semua bagian yang terindeks dapat dicari oleh semua aspek.

## 6. Retrieval (sesuai proposal, dengan section priority sebagai penyimpangan yang diizinkan dosen; Bagian 12e)

- Satu query bahasa Inggris per aspek (Bagian 7), sama untuk semua artikel, di-embed dengan BGE-M3 tanpa awalan
  instruksi.
- Top-5 berdasarkan skor = inner product (≈ cosine) + lambda * kecocokan bagian; lambda = 0 (SP0), 0,05 (SP05), 0,10 (SP10); tanpa ambang;
  bila < 5 chunk, semua chunk dipakai. Daftar bagian per aspek pada config `section_priority`.
- [USULAN] Skor seri diurutkan menurut `order` chunk (lebih awal di dokumen lebih dulu).
- Konteks maksimum 5 × 512 = 2.560 token teks. Disimpan: `chunk_id`, peringkat, skor, cosine, dan kecocokan bagian.

## 7. Query dan aturan pengambilan per aspek

Query dan aturan disusun dengan bahan Tabel 3.8 (definisi dan batas operasional), bukan dari isi human reference.
Keterbatasan: delapan query tambahan ditulis oleh penyusun draf human reference yang sama, sehingga
keterpisahannya tidak dapat dijamin sepenuhnya. Tiga aturan prapemrosesan juga dipengaruhi pengetahuan tentang
artikel pilot: tanda hubung akhir baris, pengindeksan tabel, dan cadangan judul tanpa nomor.
Lima aspek bertanda ✓ diambil apa adanya dari Tabel 3.9; delapan lainnya **[USULAN]** dengan pola yang sama.

| # | Aspek | Query retrieval | Aturan dalam prompt |
|---|---|---|---|
| 1 ✓ | Research problem | What main research problem does this study aim to address? | Extract the explicitly stated problem addressed by the current study. Do not substitute limitations of previous studies for the current research problem. |
| 2 | Research objective | What are the objectives or aims of this study? | Extract the objectives or aims stated by the authors for the current study. Do not formulate new objectives and do not infer them from the results. |
| 3 ✓ | Research questions | What research questions are explicitly stated in this study? | Extract all explicitly stated research questions and preserve their order. Do not turn research objectives into research questions. |
| 4 | Research contribution | What does this paper propose or introduce that is new compared with previous work? | Extract the contributions (methods, artifacts, systems, or knowledge) explicitly claimed by the authors. Do not add contributions that the authors do not claim. |
| 5 | Previous method | What approaches have other authors proposed in related work? | Extract methods, techniques, or tools attributed to previous or related studies. Do not report the methods used in the current study. |
| 6 ✓ | Research gap | What limitations or unresolved issues in previous research motivate this study? | Extract the explicitly stated gap in previous knowledge, methods, or evidence. Do not report limitations of the current study as the research gap. |
| 7 | Research design | What are the steps of the proposed approach or the experimental design of this study? | Extract the research design, approach, or procedure of the current study as described by the authors. Do not assign a design category that is not supported by the text. |
| 8 ✓ | Dataset | What data or research objects are actually used in this study? | Extract the names and sources of datasets, repositories, projects, participants, documents, systems, or other research objects actually used. Exclude data mentioned only in previous studies. |
| 9 | Validation | What experimental setup and evaluation metrics are used to assess the results? | Extract the testing or evaluation procedures actually carried out in the current study. Do not report evaluations that are only planned for future work. |
| 10 ✓ | Main finding | What main findings are reported from the analysis or evaluation? | Extract the main findings, including reported values, directions, and relevant conditions. Do not substitute claimed contributions or future expectations for findings. |
| 11 | Main conclusion | What are the final conclusions and implications of the proposed work? | Extract the conclusions stated by the authors based on their results. Do not substitute numerical results or untested expectations for conclusions. |
| 12 | Future direction | What is planned as future work? | Extract only future work or research directions explicitly suggested by the authors. Do not generate new recommendations. |
| 13 | Limitation | What are the limitations and threats to validity of this study? | Extract the limitations of the current study acknowledged by the authors. Do not add your own criticism or limitations, and do not report gaps in previous research as limitations. |

**Pemilihan query (2026-11-25).** Pada uji coba pertama bagian simpulan hanya terambil di 2 dari 12 artikel cadangan.
Tiga kandidat per aspek dibandingkan untuk delapan aspek di luar Tabel 3.9, hanya pada artikel cadangan
(`ie/hasil_uji_coba/uji_query.py`, `uji_query_hasil.txt`). Aturan ditetapkan sebelum skor dilihat: query diganti hanya
bila Hit@5 naik >= 2 artikel; teks embedding diganti ke judul+isi hanya bila total naik >= 10 poin persen. Hasil: tiga query
diganti (Previous method 6->8 dari 10, Research design 5->7 dari 7, Future direction 4->6 dari 8; total 42->48 dari 71);
teks embedding tetap isi chunk (48 vs 51 dari 71, +4,2 poin). Main conclusion tidak terperbaiki (2->3 dari 12, tidak memenuhi
syarat) dan dilaporkan sebagai kelemahan. Label relevansi berupa penanda kata/judul bagian (kasar), dan skor sesudah
pemilihan optimistis karena query dipilih pada artikel yang sama.

**Putaran kedua (2026-11-25, keputusan penulis: maksimalkan pencarian).** Aturan lama (syarat +10 poin) dilonggarkan setelah
hasilnya terlihat; ini harus diungkapkan. Gantinya: label relevansi disusun dari pembacaan artikel cadangan (120 pasangan),
query dipilih dengan leave-one-article-out (LOAO), dan kombinasi baru hanya dipakai bila skor LOAO mengungguli konfigurasi
lama (`ie/hasil_uji_coba/uji_query2.py`, `uji_query2_hasil.txt`). Hit@5 dari 120: isi chunk 72 (60,0%); judul bagian+isi 86 LOAO
(71,7%); judul artikel+bagian+isi 87 LOAO (72,5%), dipakai sesuai aturan walau hanya unggul satu pasangan dan MRR-nya lebih
rendah (0,397 vs 0,446). Pemeriksaan panjang token pada 30 artikel pilot (tanpa retrieval): tidak ada teks > 1.024 token.
Query Tabel 3.9 tidak diubah. Query berubah: Research objective ("What objectives or aims of this study are explicitly stated?" -> "In this paper we aim to: what is the objective of this work?"); Research contribution ("What contributions does this study claim?" -> "What does this paper propose or introduce that is new compared with previous work?"); Validation ("How were the approach and the results of this study tested or evaluated?" -> "What experimental setup and evaluation metrics are used to assess the results?"); Main conclusion ("What conclusions do the authors draw from the results of this study?" -> "What are the final conclusions and implications of the proposed work?"); Limitation ("What limitations of this study do the authors acknowledge?" -> "What are the limitations and threats to validity of this study?"). Skor pilihan penuh 91
optimistis; angka yang jujur adalah LOAO. Label ini telah dikonfirmasi penulis.

## 8. Model dan prompt

### 8.1 Model dan decoding

| Parameter | Nilai |
|---|---|
| Model | `Qwen/Qwen2.5-7B-Instruct`, revisi `a09a35458c702b33eeacc393d103063234e8bc28`, tanpa adapter M1/M2 |
| Presisi [USULAN] | bf16 penuh (tanpa kuantisasi; VRAM cukup) |
| Decoding | greedy: `do_sample=False`; `temperature`, `top_p`, `top_k` tidak dipakai |
| `repetition_penalty` [USULAN] | **1.0** (bawaan model 1.05 dimatikan agar tidak menghambat penyalinan kutipan verbatim) |
| `max_new_tokens` [USULAN, disetujui 2026-11-25] | 2048 (semula 1024; satu dari 156 respons uji coba terpotong dengan 17 kutipan berbeda) |
| Panggilan | satu panggilan per aspek (13 per artikel), batch size 1, seed 42 |
| Template | chat template bawaan tokenizer Qwen |

### 8.2 Susunan prompt

**System**:
`You are an information extraction assistant for systematic literature reviews.`

**User**:
```
Aspect: {aspect_name}
Question: {query}
Aspect rule: {aspect_rule}

Instructions: Use only the retrieved context from the current article. Extract information only when it is
explicitly supported by the text. Return the aspect name, extracted information, verbatim textual evidence, and
source page number(s). If the retrieved context does not provide sufficient support, return "not reported". Do not
use external knowledge or invent missing information.

Retrieved context:
[Context 1 | pages: 3, 4 | section: 2 Background > 2.1 Related Work]
{chunk text}

[Context 2 | pages: 7 | section: 4 Results]
{chunk text}
...

Output format: return only one JSON object, without any other text, with these keys in this order:
{"aspect": "<aspect name>",
 "information": "<extracted information in English; empty string if not reported>",
 "evidence": [{"quote": "<text copied verbatim from the context>", "pages": [<page numbers>]}],
 "status": "available" or "not reported"}
If status is "not reported", evidence must be an empty list.
```

- Kalimat `Instructions` disalin **persis** dari proposal.
- [USULAN] Konteks disusun menurut peringkat retrieval (peringkat 1 di atas). Header konteks hanya memuat halaman dan
  judul bagian; `chunk_id` dan skor tidak diperlihatkan ke model.
- Pemetaan status: `available` ↔ `tersedia`, `not reported` ↔ `not reported`.

## 9. Pemeriksaan sesudah ekstraksi (hanya mencatat, tidak mengubah jawaban)

1. **Parsing** [USULAN]: buang pagar ```` ```json ````, ambil objek JSON seimbang pertama, `json.loads`.
   **Tanpa percobaan ulang.** Gagal parse atau kunci wajib hilang → `processing_failure` (bukan `not reported`).
2. **Kelengkapan struktur**: kunci wajib ada; `status` bernilai sah; konsistensi `status`–`information`–`evidence`.
   Pelanggaran dicatat sebagai bendera `structure_flags`, jawaban tetap disimpan apa adanya.
3. **Kutipan ada di konteks**: kutipan dicocokkan ke gabungan konteks terambil dengan normalisasi alfanumerik
   (huruf kecil, buang spasi/tanda baca/pemenggalan). Hasil: bendera per kutipan.
4. **Halaman sesuai metadata**: halaman yang disebut harus termasuk `pages` chunk yang memuat kutipan itu.
5. Keluaran mentah, hasil parse, dan semua bendera disimpan **sebelum** penilaian penulis.

Rekaman per artikel: 13 hasil aspek, konteks terambil (id, peringkat, skor), bendera pemeriksaan, catatan OCR,
waktu per tahap.

## 10. Pemetaan bukti acuan ke chunk (gold mapping)

Dilakukan sesudah segmentasi dan indeks dikunci, terpisah dari hasil retrieval dan keluaran model.

1. **Unit bukti** = satu kutipan human reference. [USULAN] Kutipan yang merupakan potongan dari satu kalimat yang
   terputus pergantian halaman/kolom digabung menjadi satu unit (mis. IE07_2 Research contribution bukti 1–2;
   IE03_1 Research gap bukti 1–2). Daftar penggabungan dibuat sebelum melihat hasil retrieval.
2. **Otomatis**: chunk *mendukung* unit bila teks unit (normalisasi alfanumerik) terkandung utuh di teks chunk.
3. **Kutipan terpotong batas chunk** [USULAN]: chunk tetap *mendukung* bila memuat sedikitnya **satu kalimat utuh**
   dari unit, atau ≥ 50% karakter alfanumerik unit secara bersambung. Semua kasus kategori ini diperiksa manual oleh
   penulis dengan memperhatikan makna, bagian, dan halaman; keputusan dicatat.
4. Satu unit boleh dipetakan ke beberapa chunk (termasuk akibat overlap); kemunculan berulang karena overlap tidak
   menambah unit.
5. Unit yang tidak terpetakan ke chunk mana pun dicatat sebagai **bukti hilang saat prapemrosesan** beserta
   penyebabnya (ekstraksi, OCR, pembuangan header/daftar pustaka, chunking).
6. **Kelayakan pasangan** untuk evaluasi retrieval: referensi `tersedia` dan sedikitnya satu unit terpetakan ke chunk
   di indeks — ditentukan dari indeks dan referensi, bukan dari hasil top-5.

## 11. Evaluasi (sesuai Subbab 3.3.9)

| Ukuran | Unit | Ketentuan |
|---|---|---|
| Hit@5 | pasangan layak | 1 bila ≥ 1 dari 5 chunk terambil mendukung sedikitnya satu unit |
| MRR@5 | pasangan layak | 1/peringkat chunk pendukung pertama; 0 bila tidak ada |
| Evidence coverage (tambahan) | pasangan layak dengan ≥ 2 unit | unit tercakup gabungan konteks / seluruh unit; tidak disebut Recall@5 |
| Macro-F1 status | respons valid, aspek dengan kedua status | `sklearn.metrics.f1_score(average='macro', zero_division=0)`; aspek satu status = tidak berlaku (RQ, Contribution, Gap, Validation, Main finding, Future direction, Limitation punya kedua status pada referensi saat ini) |
| BERTScore F1 | pasangan `tersedia` di referensi **dan** model | [USULAN] `bert-score` 0.3.13, `lang='en'`, model `roberta-large`, lapisan bawaan (17), `idf=False`, `rescale_with_baseline=True`; teks = kolom informasi |
| ROUGE-L F1 | pasangan yang sama | [USULAN] `rouge-score` 0.1.2, `RougeScorer(['rougeL'], use_stemmer=True)`, nilai F-measure (β = 1) |
| Pemeriksaan bukti (manual) | pasangan yang keluaran modelnya `available` | tiga lulus/tidak lulus, lihat di bawah |
| Latency IE | artikel | `time.perf_counter()` dengan sinkronisasi CUDA; rincian prapemrosesan+indeks, retrieval, generation, total; rata-rata dan median |

Semua skor dirata-ratakan per aspek lalu diringkas dengan bobot sama antaraspek, disertai jumlah pasangan per aspek,
jumlah respons gagal, dan jumlah kegagalan prapemrosesan.

**Pemeriksaan bukti** [USULAN untuk rincian penilaian]:
- *Kutipan ada di sumber*: lulus bila setiap kutipan ditemukan bersambung di teks PDF (normalisasi spasi, ligatur,
  pemenggalan, huruf besar/kecil). Kutipan yang dipotong dengan elipsis atau digabung dari dua tempat = tidak lulus.
- *Kutipan mendukung jawaban sesuai aspek*: penilaian makna oleh penulis.
- *Halaman tepat*: lulus bila setiap halaman yang disebut memuat bagian dari kutipan itu.
- Untuk pasangan dengan beberapa kutipan, pasangan **lulus hanya bila semua kutipannya lulus**. Bukti atau halaman
  yang tidak dicantumkan = tidak lulus.
- Pemeriksaan otomatis hanya membantu menandai; keputusan akhir oleh penulis dan tidak mengubah human reference.

## 12. Uji coba pada artikel cadangan

Yang **boleh** ditetapkan atau diubah berdasarkan uji coba: aturan pengenalan judul bagian, pembersihan
header/footer, penempatan catatan kaki, ambang OCR, ketahanan parser JSON, dan perbaikan bug kode. Bila uji coba
memperlihatkan prompt menghasilkan format yang tidak stabil, perubahan prompt dicatat beserta alasannya sebelum
penguncian. Yang **tidak boleh**: melihat keluaran model pada 30 artikel pilot sebelum penguncian.

Hasil uji coba yang dicatat: jumlah bagian yang dikenali vs judul di PDF, persentase teks yang jatuh ke cadangan
token, header/footer yang lolos, halaman OCR, distribusi panjang chunk, dan contoh keluaran JSON.

## 12a. Pemeriksaan pra-penguncian yang memakai artikel pilot

Pada 2026-11-25, atas permintaan penulis dan sesudah query dipilih, prapemrosesan + chunking (seg-0.3) dijalankan pada 30
artikel pilot untuk menghitung jumlah chunk minimum yang memuat kutipan acuan (`ie/analisis_kebutuhan_chunk/`). Tidak ada
embedding, retrieval, atau keluaran model. Hasil: 338 dari 339 pasangan yang punya kutipan terpetakan cukup dengan <= 5 chunk;
1.026 dari 1.061 kutipan terpetakan. Pemeriksaan ini memperlihatkan kehilangan teks (35 kutipan; 24 di IE11_2 karena kata
"References" pada kepala tabel halaman 14 dianggap awal daftar pustaka). Top-k, query, dan embedding tidak diubah karenanya.

**Perbaikan seg-0.4 (keputusan penulis 2026-11-25: perbaiki semua kehilangan).** Aturan berikut diubah SESUDAH dan KARENA
pemeriksaan pada artikel pilot, sehingga menyimpang dari ketentuan proposal 3.3.8 bahwa aturan segmentasi ditetapkan di luar
bahan pilot. Penyimpangan ini harus diungkapkan di skripsi. Perbaikan berupa aturan umum, tidak menyebut artikel tertentu:
1. Daftar pustaka dimulai dari judul References/Bibliography **terakhir** (ketentuan draf v0.1 yang hilang saat kode
   ditulis); judul bernomor ("5 REFERENCES") ikut dikenali. [IE11_2: 24 kutipan; IE12_2: daftar pustaka ikut terindeks]
2. Tengah kolom dihitung dari rentang teks halaman, bukan lebar kertas. [IE14_2: 5; IE07_2: 1]
3. Blok panjang (>= 300 karakter) yang memuat kata hak cipta tidak dibuang utuh, hanya barisnya. [IE15_2: 2]
4. Highlights (Elsevier, termasuk huruf berspasi) dipertahankan sebagai bagian sendiri. [IE11_1: 2]
Hasil: kutipan tidak terpetakan 35 -> 1 (IE12_2, baris tabel yang selnya terbaca dalam urutan lain; teksnya ada, dipetakan
manual). Regresi pada 12 artikel cadangan: tidak ada judul berubah; 3 baris tambahan tertahan; 11 paragraf yatim tetap.
Sesudah seg-0.4: 343 dari 344 pasangan cukup dengan <= 5 chunk.

**Perbaikan seg-0.5 (keputusan penulis 2026-11-25: perbaiki juga judul yang luput).** Penyimpangan yang sama dengan seg-0.4
(ditemukan di artikel pilot, berupa aturan umum): (1) judul anak pertama pada blok yang sama dengan induknya (3 -> 3.1, III ->
A, B -> 1)); (2) label kurung `1)` pada skema Romawi dijadikan judul tingkat 3 bila berurutan dan fontnya bukan font badan
(kapital berdiri sendiri, atau run-in berakhiran titik dua); (3) judul kapital 2-3 baris berfont badan; (4) batas judul 20 kata
bila fontnya bukan font badan; (5) mode tanpa nomor: judul boleh menempel dengan paragraf, dan judul tingkat 2 dikenali dari
gaya blok berdiri sendiri yang muncul >= 2 kali; (6) "Article history/info" tidak memutus abstrak; judul sebagian besar
kapital diterima. Regresi artikel cadangan: 8 judul CD01_4 yang luput kini cocok dengan bookmark PDF; baris tertahan 7.284 dan
paragraf yatim 11 tidak berubah; 410 chunk. Kutipan acuan yang bagiannya tidak cocok: 90 -> 18 (dua pengukur berbeda; sisanya
keterangan tabel/gambar, subjudul run-in, beberapa letak bagian yang belum dipastikan, dan 4 kolom bagian anotasi yang keliru:
IE01_2, IE02_1, IE11_1 (8.4), IE13_1). Cakupan tetap 343 dari 344 pasangan dengan <= 5 chunk.

## 12b. Alat penilaian dan diagnosis uji coba (2026-11-25)

- `ie/pipeline/gold_map.py` memetakan bukti acuan ke chunk (hasil `ie/gold_map/`): 1.058 unit, 1.054 utuh, 4 lewat
  `manual_override.json` (usulan, disetujui penulis). Penggabungan kutipan terputus halaman memakai daftar
  eksplisit: IE03_1 Research gap 1-2, IE06_2 Dataset 1-2, IE07_2 Research contribution 1-2.
- `ie/pipeline/evaluate.py` menghitung ukuran Bagian 11 dan asal kesalahan status (prapemrosesan, retrieval, generation).
  Diuji dengan keluaran sintetis (bukan model): sempurna 1,0; kosong 0; peringkat 4 -> MRR 0,25; macro-F1 sama dengan sklearn.
  BERTScore: `FacebookAI/roberta-large` revisi `722cf37b1afa9454edce342e7895e588b6ff1d59`, lapisan 17, baseline bawaan bert-score.
- Diagnosis 54 jawaban "not reported" uji coba ketiga pada artikel cadangan (`hasil_uji_coba/cek_not_reported_trial3.csv`,
  telah dikonfirmasi penulis): 11 benar tidak ada, 22 ada tetapi tidak terambil, 12 ada di lima potongan
  tetapi tidak dipakai model, 9 meragukan. Tidak ada pengaturan yang diubah karenanya.

## 12c. Uji varian prompt pada artikel cadangan (2026-11-25)

Konteks sama (ie_trial5), hanya prompt berbeda (`hasil_uji_coba/uji_prompt.py`, `nilai_prompt.py`, `uji_prompt_hasil.txt`); aturan
ditetapkan sebelum hasil dilihat. Pada 91 pasangan yang chunk jawabannya ada di lima potongan, jawaban available: A (sekarang)
76; B (status di akhir) 86; C (B + definisi aspek) 85; D (C + bukti dulu, langkah pemeriksaan, pertanyaan diulang) 86. Pagar 11 kasus
yang memang tidak ada: keliru 0, 1, 2, 1. Kegagalan format: 0, 1, 1, 1, sehingga TIDAK ADA varian yang lolos aturan.
Pembacaan 26 jawaban baru varian B (`cek_jawaban_baru_promptB.csv`, telah dikonfirmasi penulis): 8 sesuai aspek, 11 salah aspek, 7 lemah.
Artinya B lebih sering menjawab, tetapi sebagian besar tambahannya bukan jawaban yang benar; label 'terjawab' hanya mengukur keberadaan
jawaban, bukan ketepatan isinya.

**Keputusan penulis (2026-11-25): varian B dipakai**, walau tidak memenuhi aturan pemilihan yang ditetapkan sebelumnya
(kegagalan format bertambah 0 -> 1 dari 156). Alasan yang dapat dikemukakan: urutan keluaran mengikuti urutan penyebutan pada
proposal (aspek, informasi, bukti, halaman, status). Penyimpangan dari aturan ini harus diungkapkan, bersama temuan bahwa dari 26
jawaban tambahan B hanya 8 yang dinilai sesuai aspek.

## 12d. Uji kalimat pertanyaan netral (2026-11-25, artikel cadangan, prompt B)

Empat aspek, 12 artikel (`hasil_uji_coba/uji_netral.py`, `uji_netral_hasil.txt`, `uji_netral_penilaian.csv`). E1 = pencarian memakai query
sekarang, Question netral; E2 = kalimat netral untuk keduanya. Isi dinilai pada daftar tanpa nama varian (tidak sepenuhnya
buta: sebagian jawaban B sudah pernah dibaca), telah dikonfirmasi penulis. Jawaban sesuai/salah aspek dari 12: Research objective
B 10/0, E1 10/0, E2 11/0; Research contribution B 9/1, E1 10/0, E2 4/2; Validation B 4/2, E1 7/1, E2 6/2; Future direction B 5/3,
E1 5/5, E2 4/7. Menurut aturan yang ditetapkan sebelumnya: objective E2, contribution E1, validation E1, future direction B.
Keputusan penulis (2026-11-25): hanya Research objective yang memakai kalimat netral (E2, untuk pencarian dan prompt), berlaku pada
ketiga konfigurasi; contribution, validation, dan future direction tetap. Alasan tidak menerapkan seluruh aturan: pada leave-one-article-out
gabungan empat aspek tidak lebih baik dari B.

## 12e. Rencana perbandingan prioritas bagian (keputusan penulis 2026-11-25)

- Pada 30 artikel pilot dibandingkan tiga konfigurasi yang diperlakukan setara: tanpa prioritas (lambda 0), +0,05, dan +0,10
  (skor = cosine + lambda bila bagian chunk cocok dengan daftar bagian aspek). Semua komponen lain sama. Tidak ada konfigurasi utama
  yang ditetapkan di muka (keputusan penulis 2026-11-25, mengganti rencana dua konfigurasi pada hari yang sama).
- Ketiganya mendapat metrik dan pemeriksaan bukti manual yang sama, dan ketiganya dilaporkan apa pun hasilnya. Pilihan +0,10 menurut
  aturan Bagian 12f adalah hasil artikel cadangan dan dilaporkan sebagai itu saja.
- **Keputusan penulis (2026-11-26):** daftar bagian per aspek (config `section_priority.sections`) disetujui; semua bukti diperiksa manual.
- Penamaan analisis BERTScore dan ROUGE-L: **available-case analysis** (analisis kasus tersedia) = tiap konfigurasi pada pasangan yang acuan
  dan keluarannya sama-sama memuat informasi (aturan proposal 3.3.9); **complete-case analysis** (analisis kasus lengkap) = hanya pasangan yang
  acuannya memuat informasi dan dijawab ketiga konfigurasi. Keduanya dilaporkan; jumlah pasangan dicantumkan.
- Uji statistik (disetujui 2026-11-25): blok = artikel, skor = rata-rata pasangan dalam artikel; Hit@5, MRR@5, coverage, BERTScore dan ROUGE-L
  complete-case. Friedman (alpha 0,05), lalu Wilcoxon signed-rank dua sisi berpasangan dengan koreksi Holm atas tiga pasangan per metrik. Selisih nol
  dibagi rata (zsplit). Wilcoxon dilaporkan untuk semua metrik; ditafsirkan sebagai perbedaan hanya bila Friedman signifikan. Artikel tanpa nilai
  pada salah satu konfigurasi dikeluarkan dari metrik itu dan n dicantumkan. Macro-F1 status deskriptif. Tidak ada koreksi antarmetrik.
- Ketiga konfigurasi dijalankan terpisah penuh (prapemrosesan sampai jawaban) agar latency sebanding. Pemeriksaan manual pada daftar acak tanpa nama
  konfigurasi; jawaban identik diperiksa sekali.
- Prioritas bagian menyimpang dari Subbab 3.3.8 proposal; menurut penulis, dosen pembimbing mengizinkan.
- Jumlah chunk tetap 5 (proposal); perbandingan k tidak dilakukan pada pilot. Dasar kecukupan: batas atas dari gold_map final
  (`analisis_kebutuhan_chunk/hasil_gold_map.txt`): seluruh kutipan termuat dengan <=3 chunk pada 307/344 pasangan (89,2%), <=4
  335/344 (97,4%), <=5 343/344 (99,7%); pengecualian IE15_1 Validation (6). Angka ini menunjukkan ruang 5 chunk cukup bila
  pemilihannya tepat, bukan hasil retrieval.
- Uji k pada artikel cadangan (retrieval saja, sudah dijalankan sebelum keputusan ini) disimpan apa adanya:
  `hasil_uji_coba/uji_k.py`, `uji_k_hasil.txt`.
- Istilah cadangan, tidak dipakai: skor struktural berbasis bagian (section-based structural score):
  S(a,c) = cos(q_a, c) + lambda * h(a, s_c); h = 1 bila bagian chunk termasuk daftar bagian aspek, 0 bila tidak. Rujukan utama (naskah dibaca):
  Theobald dkk. 2008, The VLDB Journal 17:81-115, doi 10.1007/s00778-007-0072-z, Subbab 4.2 (skor konstan yang dapat diatur untuk setiap kondisi
  struktur yang cocok, dijumlahkan dengan skor isi; kondisi struktur boleh tidak terpenuhi). Kamps dkk. 2006, ACM TOIS 24(4):407-436,
  doi 10.1145/1185877.1185879 (struktur sebagai petunjuk pencarian, bukan syarat ketat; presisi awal naik, recall keseluruhan turun). Boudin
  dkk. 2010, NAACL-HLT, 822-830 (bobot lokasi berdasarkan sebaran elemen PICO). Pembanding yang tidak mendukung: Trotman & Lalmas 2006
  (petunjuk struktur tidak menaikkan presisi; baru abstrak/ringkasan). Usulan sebelumnya (structural prior, arXiv 2601.10681) menjadi cadangan.

- Istilah sebelumnya, tidak dipakai lagi: section prior (prior bagian): S(a,c) = cos(q_a, c) + lambda * prior(a, s_c). Rujukan:
  Chen dkk. 2026, HC-RAG, arXiv 2608.12335 (preprint), Pers. 4: s_S(q, v_S) = sim(q, v_S) + alpha_S * prior(q, v_S), prior = preferensi bagian
  menurut pertanyaan; diterapkan pada peringkat bagian, bukan chunk; nilai alpha_S
  dan ablasi khusus prior tidak ada di naskah (dibaca utuh lewat pencarian teks, hanya v1); pada kode penulisnya (anonymous.4open.science/r/HC-RAG-Repo-9366,
  src/retriever.py, diperiksa 2026-11-25) peringkat bagian hanya memakai cosine, tanpa prior. HC-RAG karena itu hanya rujukan konsep, bukan bukti nilai. Khurshid & Sehgal
  2026 (arXiv 2601.10681, preprint; structural prior, section-specific boost). Wang dkk. 2025, FinSage, CIKM 2025, 6144-6152,
  doi 10.1145/3746252.3761587 (bonus skalar dari metadata, dikali beta, dijumlahkan sebelum sigmoid pada reranker; metadata waktu, bukan bagian;
  isi yang dibaca versi arXiv 2504.14493). Penjumlahan skor tetap didukung TopX (2008) di atas.

- Rujukan RAG yang paling dekat (ditemukan 2026-11-25, naskah dibaca pada bagian terkait): Mehdi & Jami 2026, RE-SciVQA, arXiv 2611.00242
  (preprint), Pers. 2: S_final = cosine + jumlah beta_k * I_k, I_k = 1 bila blok memiliki atribut (termasuk jenis bagian); section priority +0,08,
  figure ID +0,15, caption +0,10; bobot dipilih heuristik; artikel ilmiah. Ablasinya gabungan dengan query expansion (jawaban ada di
  konteks 32,2% -> 36,8%), tidak khusus section priority; pemetaan bagian ke pertanyaan untuk bonus tidak dijelaskan. Xu dkk. 2026, Computers,
  Materials & Continua 89(3), doi 10.32604/cmc.2026.088407, Pers. 6: BM25 + cosine + 0,1 * I_entity (bonus entitas, bukan bagian; tanpa
  entity linking answer correctness turun 0,014). Pembanding: Ahuja dkk. 2026, arXiv 2608.31139: 70% cosine + 30% skor struktural menurunkan F1 3,2.
- Usulan istilah section priority bonus tidak dipakai.

- Rujukan jurnal yang memakai RAG dan prioritas bagian (ditemukan 2026-11-25, bagian metode dibaca): Rao dkk. 2026, Hepatology Communications
  10(3) e00895, doi 10.1097/HC9.0000000000000895 (skor gabungan cosine + drug relevance boosting + section-aware prioritization, FAISS, 5 potongan teratas;
  nilai bobot dan cara penggabungan rinci tidak ada di naskah utama, suplemen belum dapat dibuka). Nandi dkk. 2026, Scientific Reports,
  doi 10.1038/s41598-026-80099-8 (Article in Press; section priority weight 1,0 untuk Results/Discussion/Methods/Conclusion dan 0,0 untuk
  Abstract/Introduction, dikalikan dan tidak bergantung pertanyaan; tiga kondisi bagian memberi skor jawaban dalam rentang sempit).
- **Istilah final, disetujui penulis (2026-11-25):** prioritas bagian (section priority), lambda = bobot prioritas bagian (section priority weight); penggabungan aditif
  mengikuti Theobald dkk. 2008.
- **Rujukan baru dibatasi (permintaan penulis):** Rao dkk. 2026, Nandi dkk. 2026, Theobald dkk. 2008 (section priority), Yousuf dkk. 2026 (judul dan
  bagian pada teks embedding); Demsar 2006 hanya bila uji Friedman/Wilcoxon disetujui. Rujukan lain pada bagian ini adalah arsip pencarian.

## 12f. Hasil uji prioritas bagian sampai jawaban (2026-11-25, 12 artikel cadangan)

Prompt B, Objective netral, 156 jawaban per varian (`hasil_uji_coba/uji_prioritas_jawab.py/.json`, `_hasil.txt`,
`uji_prioritas_penilaian.csv`). P0 tanpa prioritas, P05 +0,05, P10 +0,10. Aturan ditetapkan sebelum hasil dilihat (di kepala skrip).
- Otomatis: kegagalan format 1/1/1; available 132/135/133; kutipan ada di konteks 248/269 (92,2%), 271/286 (94,8%), 273/289 (94,5%);
  halaman cocok 81,4%, 83,9%, 82,4%.
- Penilaian isi atas 114 pasangan yang jawabannya berbeda antarvarian (42 lainnya identik): sesuai 66/86/89, salah aspek 26/12/7,
  lemah 16/13/13, not reported 6/3/5. Kedua varian lolos aturan; sesuai - salah: P05 74, P10 82, sehingga aturan memilih +0,10.
- Batas: dinilai pada daftar tanpa nama varian, telah dikonfirmasi penulis; jawaban serupa sebagian pernah dibaca; yang dinilai
  kecocokan dengan aspek dari jawaban dan kutipannya, bukan kelengkapan dan bukan pembandingan dengan PDF. Selisih P05 dan P10 kecil.
- Objective netral ikut dipakai dalam ketiga varian dan sudah dipasang pada konfigurasi v0.11. Structural prior belum dipasang pada kode.

## 12g. Uji akhir di artikel cadangan dengan kode final (2026-11-26)

`Information_Extraction.ipynb` (MODE uji_cd) dijalankan utuh pada 12 artikel dan tiga konfigurasi; keluaran `hasil_ie/uji_akhir_cd/`, salinan
`Information_Extraction_UjiCD.ipynb`. 78 sel tanpa kesalahan (tampilan kemudian dirapikan menjadi 59 sel tanpa mengubah perhitungan; pemeriksaan bukti manual dibuat terpisah dengan `compare.evidence_sheet`); prapemrosesan 12/12; chunk sama antarkonfigurasi; 468/468 jawaban dan top-5 sama
persis dengan uji 12f. Kegagalan format 1 per konfigurasi (CD11_3 Previous method, terpotong di 2048 token). Rata-rata total per artikel 89,3;
89,6; 93,1 detik. Sel evaluasi dan statistik diuji pada salinan dengan acuan buatan, bukan human reference. Pilot belum dijalankan.

## 13. Penguncian

Sebelum run pada 30 artikel, file `ie/protokol/LOCK.json` dibuat berisi tanggal dan SHA-256 dari:
`protokol_ie.md`, `protokol_ie_config.json`, `IE_human_reference_draft.xlsx`, semua file `anotasi_draft_json/*.json`,
`ie_manifest.csv`, `gold_map.json`, `manual_override.json`, 30 PDF pilot, dan kode pipeline IE. Hash kode sel `Information_Extraction.ipynb`
dicatat sebagai keterangan (tidak menghentikan run). Run tanpa LOCK.json yang cocok dihentikan; konfigurasi dicatat di folder keluaran tiap
konfigurasi.

Pemeriksaan sesaat sebelum penguncian (2026-11-26): Excel = JSON (390 pasangan, 1.061 kutipan, 0 beda); gold_map dibangun ulang dari PDF dan
identik (344 pasangan layak, 1.058 unit); manifest = 30 PDF; tidak ada PDF pilot yang dipakai pada uji coba artikel cadangan; folder keluaran
pilot belum ada.
