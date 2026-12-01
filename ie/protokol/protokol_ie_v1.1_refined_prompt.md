# Protokol Information Extraction — Addendum v1.1: Refined Prompt (RP)

Status: disusun 2026-11-30 atas keputusan penulis, dengan persetujuan dosen pembimbing (bukti tertulis disimpan penulis). Addendum ini
menambah satu prompt; seluruh isi protokol v1.0 (`protokol_ie.md`, `protokol_ie_config.json`, `LOCK.json`) tetap berlaku dan tidak diubah.
Penguncian: `LOCK_v1.1.json` (berkas v1.0 dan berkas RP).

## 1. Penamaan

| Nama di skripsi | Singkatan | Nama di berkas lama | Isi |
|---|---|---|---|
| Baseline Prompt | BP | prompt B, v1.0 | `rag.build_messages` (protokol v1.0 Bagian 8.2) |
| Refined Prompt | RP | P1 (uji prompt ketiga, `_arsip/ie/hasil_ie/pilot_eksplorasi/P1`) | BP + batas isi per aspek + batas panjang |

Kedua prompt bersifat zero-shot (tanpa contoh). Baseline Prompt adalah titik pembanding, Refined Prompt adalah hasil perbaikannya.
Konfigurasi section priority tetap ditulis λ = 0, λ = 0,05, dan λ = 0,10 (kode berkas SP0, SP05, SP10). Kombinasi ditulis, misalnya, "RP, λ = 0,10".
Isi berkas keluaran tidak diubah, sehingga rekaman lama masih memuat `"variant": "P1"`.

## 2. Alur penelitian

1. BP dijalankan pada 30 artikel pilot (protokol v1.0, 2026-11-26).
2. Analisis kesalahan hasil BP. Pada λ = 0,05 dan 0,10, retrieval menemukan bukti acuan pada sebagian besar pasangan (Hit@5 0,82), tetapi
   kemiripan jawaban rendah. Kesalahan yang paling sering: jawaban memuat isi aspek lain (misalnya 17 dari 30 jawaban Research problem pada
   λ = 0,10 berbentuk tujuan, diawali "To ...") dan sebagian jawaban yang lebih dari dua kali panjang human reference karena menyalin paragraf utuh (sekitar 14% jawaban; kemiripannya lebih rendah). Rincian di `Analisis_Kesalahan_IE.ipynb`.
3. Rancangan perbaikan diuji lebih dahulu pada artikel cadangan, bukan pada artikel pilot (`hasil_uji_coba/uji_prompt2`, `uji_prompt3`;
   ringkasan di Bagian 6). RP dipilih karena jawaban benar setara dengan BP dan jawaban salah aspek lebih sedikit.
4. RP dijalankan pada 30 artikel pilot (2026-11-26, notebook eksplorasi P1, kini dihapus), lalu disusun ulang sebagai hasil v1.1 (`pilot_RP`).
5. BP dan RP dibandingkan.

## 3. Refined Prompt

RP sama dengan BP, kecuali dua baris yang disisipkan setelah baris `Aspect rule`:

```
Aspect rule: <aturan aspek, sama dengan BP>
Aspect boundary: <batas isi aspek>
Write "information" in one to three sentences.
```

Teks batas isi untuk 13 aspek ada di `ie/refined_prompt/prompt_refined_config.json`. Fungsi `rp.build_messages` menghasilkan prompt yang identik dengan prompt
saat run untuk seluruh 1.170 pasangan (diperiksa oleh `refined_prompt/siapkan_refined.py`).

## 4. Yang sama dengan BP

Model (Qwen2.5-7B-Instruct, revisi terkunci), greedy decoding, `max_new_tokens` 2048, parser, pemeriksaan struktur, evaluasi (`evaluate.py`,
`compare.py`), dan uji statistik. Retrieval tidak dijalankan ulang: lima chunk dan urutannya dibaca dari keluaran BP, sehingga Hit@5, MRR@5,
dan evidence coverage RP sama persis dengan BP.

## 5. Analisis

| Analisis | Berkas |
|---|---|
| Kinerja RP per konfigurasi; Friedman dan Wilcoxon-Holm antarkonfigurasi (prosedur v1.0 Bagian 11) | `hasil_ie/pilot_RP/evaluasi/` |
| BP vs RP per konfigurasi: available-case, complete-case, Wilcoxon signed-rank per artikel (tiga konfigurasi × dua metrik, tanpa koreksi) | `hasil_ie/perbandingan_prompt/perbandingan_BP_RP.csv` |
| Matriks status dan kutipan di konteks | `perbandingan_prompt/status_BP_RP.csv` |
| Per aspek, profil jawaban, pasangan yang menjadi not reported | `perbandingan_prompt/` |
| BERTScore skala asli dan pembanding acuan artikel lain (butuh GPU) | `Information_Extraction_Refined.ipynb` Bagian 6, keluaran `hasil_ie/pilot_RP/evaluasi_tambahan/` |
| Pemeriksaan bukti manual atas jawaban RP | `hasil_ie/pilot_RP/pemeriksaan_bukti/` |

Lembar pemeriksaan bukti BP (`hasil_ie/pilot/pemeriksaan_bukti`) tidak dipakai sebagai hasil.

## 6. Ringkasan uji pada artikel cadangan (lampiran)

| Uji | Varian | Hasil |
|---|---|---|
| Uji prompt kedua, 12 artikel | gaya penulisan; gaya + definisi + pemeriksaan; + dua contoh fiktif | Jawaban benar turun (BP 88 dari 156; varian 57–77); tidak dipakai |
| Uji prompt ketiga, dev 6 artikel | batas aspek (RP); pilih bukti lalu ekstrak; verifikasi; RP + aturan kutipan; pilih bukti longgar | Jawaban benar BP 43 dari 78; RP 43 dengan salah aspek 4 vs 6; varian lain 33–43 |
| Uji prompt ketiga, holdout 6 artikel | RP | Jawaban benar 47 vs 45, salah 5 vs 3; tidak memenuhi aturan pemilihan yang ditetapkan sebelumnya |

Penilaian jawaban pada uji cadangan dilakukan secara buta dengan aturan tertulis (`uji_prompt2/aturan_nilai.md`).

## 7. Keterbatasan yang wajib ditulis

1. RP dirancang dan dipilih setelah hasil pilot BP terlihat. Perbandingan BP dan RP adalah evaluasi pada data pengembangan dan dapat
   optimistis; belum ada konfirmasi pada artikel yang belum pernah dipakai.
2. Pada artikel cadangan, RP tidak menunjukkan keunggulan yang jelas atas BP.
3. Efek batas isi aspek dan batas panjang tidak dipisahkan.
4. Sebagian kenaikan BERTScore dan ROUGE-L dapat berasal dari jawaban yang lebih ringkas sehingga panjangnya lebih mirip human reference.
5. Nilai p perbandingan BP dan RP tidak dikoreksi untuk enam uji.
