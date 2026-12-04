# NES Dashboard — Demo (data sintetis)

Aplikasi demonstrasi tujuh halaman. Semua transaksi adalah fiktif, bukan data kinerja perusahaan. Hanya untuk demonstrasi, bukan pelaporan resmi.

## Jalankan di Windows
Ekstrak ZIP, buka folder proyek, klik `run_windows.bat` (Python dan koneksi internet diperlukan untuk instalasi awal). Alternatif terminal:

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Deploy
Setelah izin publikasi kode dan aturan bisnis diperoleh, buat repository GitHub baru khusus demo. Unggah **isi** folder proyek, termasuk `.streamlit/config.toml` dan 12 Excel demo. Jangan gunakan riwayat Git proyek internal. Pilih branch `main`, main file `app.py` pada Streamlit Community Cloud. Periksa data dan akses sebelum membagikan URL.

## Pembatasan
Jangan unggah dataset asli, kredensial, dokumen internal, atau konfigurasi rahasia. Struktur kolom dan aturan bisnis tetap sama dengan versi sumber; izin publikasi kode tetap diperlukan. Kalender dan hasil analisis bersifat simulasi. Pengujian browser/cloud belum dilakukan.
