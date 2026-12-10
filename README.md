# MemSim — Memory Allocation Simulator

Simulasi alokasi memori dinamis menggunakan algoritma **First Fit**, **Best Fit**, dan **Worst Fit**, lengkap dengan pencatatan kejadian proses (`HIDUP` / `MATI`), perhitungan fragmentasi, serta komunikasi antarproses menggunakan `multiprocessing` (`spawn`) dan `Pipe` di Windows.

## Lingkungan & Kebutuhan
- OS: Windows
- Bahasa: Python 3

## Cara Menjalankan
Buka Command Prompt (CMD) lalu jalankan:

```cmd
cd /d D:\py\memsim
py memsim.py

## Antarmuka Grafis (`memsim_gui.py`)

Selain mode baris perintah pada `memsim.py`, proyek ini menyediakan antarmuka grafis **`memsim_gui.py`** untuk mempermudah pengamatan alokasi memori secara visual di Windows.

### Fungsi & Fitur Utama
- **Visualisasi Blok Memori:** Menampilkan perubahan status blok memori secara visual saat proses dialokasikan maupun didealokasikan.
- **Kontrol Input Proses:** Memudahkan pengujian skenario proses dan perbandingan algoritma alokasi (**First Fit**, **Best Fit**, dan **Worst Fit**) secara interaktif.
- **Pemantauan Fragmentasi:** Membantu melihat dampak alokasi terhadap **fragmentasi internal** dan **fragmentasi eksternal** tanpa harus membaca keluaran teks panjang di terminal.
- **Kompatibilitas Windows:** Dijalankan menggunakan Python di Windows dengan tetap mempertahankan alur eksekusi modul yang aman (termasuk mekanisme `multiprocessing` seperti `spawn` / `Pipe` bila dipicu dalam skenario paralel).

### Cara Menjalankan GUI
Buka Command Prompt (CMD) di direktori repository, lalu jalankan perintah berikut:

```cmd
cd /d D:\memsim-os
py memsim_gui.py
