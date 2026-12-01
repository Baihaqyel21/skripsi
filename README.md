# Automatic Screening dan Information Extraction pada SLR dengan Open-Source LLM

Kode skripsi Shidqy Baihaqy El Muhammady (Teknologi Sains Data, FTMM Universitas Airlangga).

## Isi repositori

```
notebooks/
  Automatic_Screening_M0.ipynb         M0 zero-shot (Qwen2.5-7B-Instruct, Llama-3.1-8B-Instruct)
  Automatic_Screening_M1.ipynb         M1 QLoRA: HPO, 5-fold CV, final training, data uji
  Automatic_Screening_M2.ipynb         M2 QLoRA + knowledge distillation (teacher GPT-6 Luna)
  Analisis_Kesalahan_Screening.ipynb   analisis kesalahan screening
  Information_Extraction.ipynb         IE berbasis RAG, section priority λ = 0; 0,05; 0,10 (baseline prompt)
  Information_Extraction_Refined.ipynb refined prompt dan perbandingan dengan baseline prompt
  Analisis_Kesalahan_IE.ipynb          analisis kesalahan IE
ie/
  pipeline/            prapemrosesan PDF, chunking, retrieval, ekstraksi, evaluasi
  refined_prompt/      refined prompt dan lembar pemeriksaan bukti
  protokol/            protokol IE, konfigurasi, dan LOCK (hash berkas yang dikunci)
  anotasi_draft_json/  human reference 30 artikel × 13 aspek
  gold_map/            pemetaan bukti acuan ke chunk
  hasil_ie/            hasil ekstraksi baseline prompt (BP) dan refined prompt (RP)
  ie_manifest.csv      daftar 30 artikel IE beserta DOI
  rekap_penilaian.py   rekap pemeriksaan bukti manual
```

Keluaran setiap sel notebook disimpan, sehingga hasil dapat dibaca tanpa menjalankan ulang.

## Menjalankan ulang

1. **Lingkungan.** Gunakan Python 3.11 dan GPU NVIDIA (eksperimen dijalankan pada RTX 6000 Ada, 48 GB), lalu instal paket:
   ```
   pip install -r requirements.txt
   ```
2. **Data screening.** Unduh SESR-Eval (Huotala et al., 2025) dari repositori resminya ke `data/SESR-Eval/`.
3. **PDF artikel IE.** PDF tidak disertakan karena hak cipta. Unduh artikel sesuai DOI di `ie/ie_manifest.csv` ke `ie/Sample IE/`, dengan nama `IE01_1.pdf`, `IE01_2.pdf`, dan seterusnya.
4. **Kredensial.** Simpan kredensial di `.env` pada akar repositori (lihat `.env.example`). `OPENAI_API_KEY` hanya diperlukan bila anotasi teacher M2 dibuat ulang. Token Hugging Face diperlukan untuk mengunduh Llama-3.1-8B-Instruct.
5. **Menjalankan notebook.** Jalankan notebook dari folder `notebooks/`. Urutannya: M0 → M1 → M2 → Analisis_Kesalahan_Screening, lalu Information_Extraction → Information_Extraction_Refined → Analisis_Kesalahan_IE.

Berkas di `ie/pipeline/` sengaja tidak diubah, karena hash-nya diperiksa terhadap `ie/protokol/LOCK.json` sebelum run pilot. Lokasi cache model Hugging Face (`HF_HOME`) masih tertulis `D:\haqy\Skripsi\hf_cache` di `rag.py`, `evaluate.py`, dan `chunking.py`. Ubah lokasi itu bila dijalankan di komputer lain; perubahan tersebut membuat pemeriksaan LOCK gagal sampai LOCK.json diperbarui.
