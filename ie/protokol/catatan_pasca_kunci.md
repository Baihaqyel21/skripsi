# Catatan Setelah Protokol Dikunci (v1.0)

Berkas ini mencatat tambahan setelah run pilot. Berkas terkunci, jawaban model, dan evaluasi utama tidak diubah.

| Tanggal | Tambahan | Alasan | Diputuskan setelah melihat hasil? |
|---|---|---|---|
| 2026-11-26 | BERTScore F1 skala asli dilaporkan berdampingan dengan skala rescaled (protokol) | Memberi konteks terhadap studi yang melaporkan skala asli; skala rescaled tetap dipakai sesuai protokol | Ya, disetujui penulis |
| 2026-11-26 | Pembanding acuan artikel lain (aspek sama, 5 ulangan, seed 42) untuk BERTScore dan ROUGE-L | Menunjukkan nilai dasar bila jawaban tidak berkaitan dengan artikelnya | Ya, analisis deskriptif tambahan |

Notebook: `Information_Extraction_Analisis_Tambahan.ipynb`. Keluaran: `hasil_ie/pilot/evaluasi_tambahan/`.

Nilai p BERTScore pada evaluasi utama dapat bergeser sedikit karena galat numerik sekitar 1e-6 memecah nilai seri pada satu artikel
(λ = 0,10 dibanding 0,05: p = 0,452 pada evaluasi utama; 0,447 bila dibulatkan lima desimal). Nilai resmi tetap nilai evaluasi utama; kesimpulan sama.

| Tanggal | Tambahan | Alasan | Diputuskan setelah melihat hasil? |
|---|---|---|---|
| 2026-11-26 | Lembar pemeriksaan bukti dibuat dengan `compare.evidence_sheet` (seed 42: 710 jawaban, 1.385 kutipan) lalu disalin ke Excel, diurutkan menurut artikel; nomor acak dipertahankan, nama konfigurasi tidak ditampilkan | Memudahkan pengecekan per PDF | Ya, penyajian saja; aturan penilaian tetap Bagian 11 |
| 2026-11-26 | Kolom bantu tambahan: halaman ditemukan dan teks terdekat | Mempercepat pencarian; tidak mengisi penilaian | Ya |

Batas kebutaan: penilai sudah melihat ringkasan hasil per konfigurasi dan beberapa contoh jawaban λ = 0,10 sebelum pemeriksaan dimulai.

| Tanggal | Tambahan | Alasan | Diputuskan setelah melihat hasil? |
|---|---|---|---|
| 2026-11-26 | Lembar pemeriksaan bukti disederhanakan menjadi satu sheet bergaya anotasi; kolom bantu dihapus | Permintaan penulis | Ya, penyajian saja |
| 2026-11-26 | Penilaian benchmark pembanding, tanpa membuka kunci konfigurasi | Pembanding bagi penulis; menurut penulis tidak dipakai dalam penelitian | Ya |

Bila benchmark dilihat sebelum penulis selesai menilai, penilaian penulis dapat terpengaruh dan hal itu perlu diungkap.

| Tanggal | Tambahan | Alasan | Diputuskan setelah melihat hasil? |
|---|---|---|---|
| 2026-11-26 | Uji prompt kedua (varian B, E1 gaya, E2 gaya + definisi + pemeriksaan, F = E2 + dua contoh fiktif) pada 12 artikel cadangan; rancangan dan aturan pemilihan di `hasil_uji_coba/uji_prompt2/RANCANGAN.md`, disetujui penulis sebelum run (hash di `hash_sebelum_run.txt`) | Angka agregat pilot menunjukkan kelemahan terbesar di tahap generasi | Ya. Hasil utama tetap v1.0 (prompt B); varian terpilih dijalankan sekali pada pilot sebagai analisis tambahan |

Gaya `information` mengikuti sheet Petunjuk template anotasi (aturan 4 dan format RQ), bukan isi human reference pilot.

Hasil uji prompt kedua (2026-11-26, `hasil_uji_coba/uji_prompt2/hasil_uji_prompt2.txt`): 446 jawaban unik dinilai secara buta.
S (benar) per varian: B 88, E1 62, E2 57, F 77 dari 156; W+NK: B 10, E1 14, E2 12, F 14; kutipan di konteks: B 94,5%, E1 88,2%,
E2 87,2%, F 86,2%. Tidak ada varian yang lolos aturan, sehingga prompt B tetap dipakai dan tidak ada run tambahan pada pilot.
Blok gaya menggandakan panjang jawaban (rerata 54,5 -> 99-101 kata) karena model menyalin kalimat penulis secara utuh; satu jawaban F
memuat kalimat dari contoh fiktif (bocoran contoh). Cek ulang penulis (`Cek_Ulang_Penulis.xlsx`, 37 W/NK + 30 acak) belum dilakukan.

Uji prompt ketiga (2026-11-26, `hasil_uji_coba/uji_prompt3/`): dev 6 artikel, 2 putaran (P1 kartu batas aspek, P2 pilih-lalu-ekstrak,
P3 verifikasi, P4 = P1 + aturan kutipan, P5 = P2 longgar). Dev (78 pasangan) S: B 43, P1 43, P2 33, P3 43, P4 39, P5 33; tidak ada
yang melampaui B. Kandidat terbaik menurut S-W-NK (P1) diuji sekali pada holdout 6 artikel: S 47 vs 45, W+NK 5 vs 3, kutipan sama
(94,7%) -> TIDAK LOLOS. Prompt B tetap; tidak ada run tambahan pada pilot. Catatan: id lembar dev putaran 1 sempat dibuat ulang;
nilai dipulihkan berdasarkan isi jawaban (`nilai3/dev1_bykey.json`), sehingga perhitungan memakai kunci isi, bukan id.

| Tanggal | Tambahan | Alasan | Diputuskan setelah melihat hasil? |
|---|---|---|---|
| 2026-11-26 | Run eksploratif P1 dan P2 pada 30 artikel pilot (`Eksplorasi_IE_P1.ipynb`, `Eksplorasi_IE_P2.ipynb`; keluaran `hasil_ie/pilot_eksplorasi/`). Retrieval tidak diulang (lima chunk dari v1.0), evaluasi dengan `evaluate.py` terkunci, dibandingkan dengan v1.0 per konfigurasi | Permintaan penulis untuk melihat perilaku varian; keduanya tidak lolos aturan pemilihan | Ya. Ditetapkan sebelum run: hasil tidak menggantikan v1.0 apa pun hasilnya dan dilaporkan sebagai analisis eksploratif |

Hasil run eksploratif (2026-11-26; `pilot_eksplorasi/<varian>/perbandingan_dengan_v1.csv`, `status_dengan_v1.csv`). Nilai p deskriptif, enam uji per varian, tanpa koreksi.
P1 vs v1.0, BERTScore complete-case: λ = 0 0,3042 vs 0,2969 (p = 0,33); λ = 0,05 0,3628 vs 0,3476 (p = 0,029); λ = 0,10 0,3685 vs 0,3516
(p = 0,004; 22 artikel naik, 8 turun). ROUGE-L searah. Macro-F1 status naik sedikit (0,571 -> 0,580 pada λ = 0,10). Tersedia -> not reported
naik (36 -> 45 pada λ = 0,10), not reported -> tersedia turun (21 -> 18). Kutipan di konteks setara (93,3% vs 93,1%); jawaban sedikit lebih
pendek (median 44,5 -> 41 kata). Penanda `aspect_name_differs` naik karena nama aspek ditulis huruf kecil, bukan isi yang salah.
P2: banyak pasangan berstatus not reported karena tahap pilih kosong (tersedia -> not reported 36 -> 108 pada λ = 0,10); BERTScore
complete-case tidak lebih baik (λ = 0: 0,302 vs 0,328, p = 0,025; λ = 0,10: setara). Macro-F1 status naik karena not reported lebih sering benar, bukan
karena ekstraksi lebih baik. Kesimpulan: v1.0 tetap hasil utama; P1 dilaporkan sebagai temuan eksploratif yang perlu konfirmasi pada data baru.

| Tanggal | Tambahan | Alasan | Diputuskan setelah melihat hasil? |
|---|---|---|---|
| 2026-11-30 | Protokol v1.1: Refined Prompt (RP, nama lama P1) menjadi prompt hasil perbaikan dan dibandingkan dengan Baseline Prompt (BP, nama lama prompt B). Addendum `protokol_ie_v1.1_refined_prompt.md`, kunci `LOCK_v1.1.json`, hasil `hasil_ie/pilot_RP/` dan `hasil_ie/perbandingan_prompt/`, notebook `Information_Extraction_Refined.ipynb` | Keputusan penulis dengan persetujuan dosen pembimbing; alur skripsi: BP, analisis kesalahan, perbaikan prompt, perbandingan | Ya. Ditulis sebagai evaluasi pada data pengembangan; keterbatasan di addendum Bagian 7. Lembar pemeriksaan bukti BP tidak dipakai; pemeriksaan bukti dilakukan pada jawaban RP |

Pembersihan berkas (2026-11-30, atas permintaan penulis): berkas usang dihapus (notebook screening lama, run v2, zip cadangan, `.venv` lama,
laporan 13-11, notebook eksplorasi P1, lembar bukti Baseline Prompt beserta benchmark pembanding). Jejak proses dipindah ke `D:\haqy\Skripsi\_arsip\`
(run eksploratif `pilot_eksplorasi` termasuk P2, notebook P2 dan UjiCD, berkas perantara pemilihan artikel, segmentasi seg-0.1 sampai seg-0.4,
uji coba IE 1 sampai 4). `siapkan_refined.py`, addendum v1.1, dan README `pilot_RP` disesuaikan dengan lokasi arsip, lalu `LOCK_v1.1.json` dibuat ulang;
isi hasil tidak berubah.

Analisis kesalahan (2026-11-30, `Analisis_Kesalahan.ipynb`; keluaran `outputs/analisis_kesalahan/` dan `ie/hasil_ie/pilot/analisis_kesalahan/`): hanya membaca hasil tersimpan.
Koreksi: median panjang jawaban Baseline Prompt (44,5 kata) justru sedikit di bawah median human reference (48 kata); yang terlalu panjang hanya sebagian
jawaban (sekitar 14% lebih dari dua kali panjang acuan, dengan kemiripan lebih rendah). Kalimat di addendum v1.1 Bagian 2 dan pengantar notebook Refined
diperbaiki sesuai temuan ini, lalu `LOCK_v1.1.json` dibuat ulang.

Penggabungan notebook (2026-11-30, atas permintaan penulis): analisis tambahan BERTScore dipindah dari notebook terpisah ke
`Information_Extraction.ipynb` (Bagian 10, Baseline Prompt) dan `Information_Extraction_Refined.ipynb` (Bagian 6, Refined Prompt); kedua
notebook terpisah dihapus. Kode analisis sama (templat `ie/refined_prompt/sel_analisis_tambahan.json`), hanya nama variabel diberi akhiran `_BS`
agar tidak menimpa variabel notebook utama. Sel kode v1.0 pada `Information_Extraction.ipynb` tidak berubah: hash-nya cocok dengan `LOCK.json`
setelah satu spasi di akhir baris `PDF_DIR` (sudah ada sebelum penggabungan) diabaikan. Hash kode kedua notebook baru dicatat di `LOCK_v1.1.json`.

Pemisahan analisis kesalahan (2026-11-30, atas permintaan penulis): `Analisis_Kesalahan.ipynb` dipecah menjadi `Analisis_Kesalahan_Screening.ipynb`
dan `Analisis_Kesalahan_IE.ipynb`. Analisis screening kini dihitung untuk ketiga seed M1 dan M2. M0 tidak dijalankan dengan seed tambahan karena
tidak dilatih dan inferensinya deterministik (log-probabilitas keputusan, greedy decoding penjelasan); seed hanya dipakai pada training. M0 dipakai
sebagai pembanding tetap untuk setiap seed, dan hal ini perlu disebut di metodologi.

Pemeriksaan bukti Baseline Prompt (2026-12-01, atas permintaan penulis; menyimpang dari addendum v1.1 yang menyatakan lembar BP tidak dipakai):
lembar BP dibuat ulang dengan `compare.evidence_sheet` (seed 42) dari `hasil_ie/pilot/` ke `hasil_ie/pilot/pemeriksaan_bukti/`; isinya sama dengan
lembar 26-11 yang telah dihapus (710 jawaban, 1.385 kutipan). Excel dibuat dengan format yang sama dengan lembar RP, lalu dinilai dengan aturan
Bagian 11 dan cara pemeriksaan yang sama dengan lembar RP; rekap di `hasil_pemeriksaan_bukti.json`. Tujuannya agar pemeriksaan bukti BP dan RP
dapat dibandingkan. Kode, keluaran model, dan metrik otomatis tidak berubah.

Bagian Pemeriksaan Bukti di notebook (2026-12-01, atas permintaan penulis): `Information_Extraction.ipynb` mendapat Bagian 11 (Berkas Keluaran
menjadi Bagian 12) dan Bagian 7 `Information_Extraction_Refined.ipynb` diganti, keduanya dari `ie/refined_prompt/sel_pemeriksaan_bukti.py`.
Sel hanya membaca lembar yang sudah direkap beserta kuncinya, menghitung skor dengan aturan `compare.evidence_result` (hasilnya dicek sama dengan
`hasil_pemeriksaan_bukti.json`), menambah kolom "Ketiganya" (lulus tiga kriteria sekaligus), rincian per aspek, dan pada RP tabel BP vs RP
(`hasil_ie/perbandingan_prompt/pemeriksaan_bukti_BP_RP.csv`). Hanya sel baru yang dijalankan; sel lain dan outputnya tidak berubah.
`LOCK_v1.1.json` dibuat ulang karena hash kode notebook berubah.
