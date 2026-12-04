@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Membuat Python virtual environment...
  py -m venv .venv
  if errorlevel 1 (
    echo Gagal membuat venv. Pastikan Python 3.10+ terpasang.
    pause
    exit /b 1
  )
)
echo Menginstal / memperbarui dependency...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo Gagal instal dependensi. Cek koneksi internet dan versi Python.
  pause
  exit /b 1
)
echo Menjalankan NES Dashboard...
".venv\Scripts\python.exe" -m streamlit run app.py
if errorlevel 1 pause
endlocal
