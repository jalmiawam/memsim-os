import time
import tkinter as tk
from tkinter import ttk, messagebox
import multiprocessing as mp


# --- CONTOH LOGIKA SIMULASI FALLBACK (GANTI DENGAN FUNGSI DARI memsim.py JIKA SUDAH ADA) ---
def _alokasi_sederhana(blok_awal, kejadian, mode):
    """
    Menghasilkan peta blok, internal_frag, external_frag, total_free, status_ok.
    Blok direpresentasikan sebagai dict: {"nama": str, "pemilik": str, "ukuran": int, "status": "FREE"|"USED"}
    """
    blok = [
        {"nama": f"B{i+1}", "pemilik": "FREE", "ukuran": u, "status": "FREE"}
        for i, u in enumerate(blok_awal)
    ]
    semua_ok = True

    def gabung_free(daftar):
        hasil = []
        for b in daftar:
            if (
                hasil
                and hasil[-1]["status"] == "FREE"
                and b["status"] == "FREE"
            ):
                hasil[-1]["ukuran"] += b["ukuran"]
                if "(gabung)" not in hasil[-1]["nama"]:
                    hasil[-1]["nama"] = f"{hasil[-1]['nama']}(gabung)"
                hasil[-1]["pemilik"] = "FREE"
            else:
                hasil.append(dict(b))
        return hasil

    idx_sisa = 1
    for ev in kejadian:
        jenis = ev["jenis"]
        if jenis == "HIDUP":
            nama_p = ev["proses"]
            butuh = ev["ukuran"]
            kandidat = [
                (i, b) for i, b in enumerate(blok)
                if b["status"] == "FREE" and b["ukuran"] >= butuh
            ]
            if not kandidat:
                semua_ok = False
                continue

            if mode == "First Fit":
                idx_pilih, _ = kandidat[0]
            elif mode == "Best Fit":
                idx_pilih, _ = min(kandidat, key=lambda item: item[1]["ukuran"] - butuh)
            else:  # Worst Fit
                idx_pilih, _ = max(kandidat, key=lambda item: item[1]["ukuran"])

            target = blok[idx_pilih]
            sisa_uk = target["ukuran"] - butuh
            blok_baru = [{
                "nama": target["nama"],
                "pemilik": f"P:{nama_p}",
                "ukuran": butuh,
                "status": "USED",
            }]
            if sisa_uk > 0:
                blok_baru.append({
                    "nama": f"Sisa{idx_sisa}",
                    "pemilik": "FREE",
                    "ukuran": sisa_uk,
                    "status": "FREE",
                })
                idx_sisa += 1

            blok = blok[:idx_pilih] + blok_baru + blok[idx_pilih + 1:]

        elif jenis == "MATI":
            target_pemilik = f"P:{ev['proses']}"
            for b in blok:
                if b["status"] == "USED" and b["pemilik"] == target_pemilik:
                    b["status"] = "FREE"
                    b["pemilik"] = "FREE"
            blok = gabung_free(blok)

    blok = gabung_free(blok)
    total_free = sum(b["ukuran"] for b in blok if b["status"] == "FREE")
    # Estimasi external frag: total FREE jika ada >1 lubang bebas, atau 0 jika tidak ada kebutuhan tertahan
    lubang_free = [b["ukuran"] for b in blok if b["status"] == "FREE"]
    ext_frag = sum(lubang_free) - max(lubang_free) if len(lubang_free) > 1 else 0
    int_frag = 0  # Partisi dinamis (splitting) sesuai ukuran proses

    return {
        "blok": blok,
        "int_frag": int_frag,
        "ext_frag": ext_frag,
        "total_free": total_free,
        "status_ok": "Semua OK" if semua_ok else "Ada Gagal",
    }


def _worker_algoritma(mode, blok_awal, kejadian, conn):
    mulai = time.perf_counter()
    hasil = _alokasi_sederhana(blok_awal, kejadian, mode)
    durasi_ms = (time.perf_counter() - mulai) * 1000
    hasil["algoritma"] = mode
    hasil["pid"] = mp.current_process().pid
    hasil["waktu_ms"] = round(durasi_ms, 4)
    conn.send(hasil)
    conn.close()


class MemSimGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("MemSim Monitor - Simulasi Alokasi Memori (Windows GUI)")
        self.root.geometry("980x700")

        self.blok_awal = [150, 350, 200, 600, 250]
        self.kejadian = []
        self.hasil_simulasi = {}

        self._bangun_ui()
        self._refresh_info_awal()

    def _bangun_ui(self):
        # 1. PANEL INPUT PROSES & SKENARIO
        frame_top = ttk.LabelFrame(self.root, text="1. Input Blok & Kejadian Proses", padding=10)
        frame_top.pack(fill="x", padx=10, pady=(10, 5))

        # Baris Blok Awal
        ttk.Label(frame_top, text="Blok Awal (KB):").grid(row=0, column=0, sticky="w")
        self.entry_blok = ttk.Entry(frame_top, width=28)
        self.entry_blok.insert(0, "150,350,200,600,250")
        self.entry_blok.grid(row=0, column=1, padx=5)
        ttk.Button(frame_top, text="Set Blok Awal", command=self.set_blok_awal).grid(row=0, column=2, padx=5)

        self.lbl_info_blok = ttk.Label(frame_top, text="")
        self.lbl_info_blok.grid(row=0, column=3, columnspan=4, sticky="w", padx=10)

        # Baris Proses HIDUP
        ttk.Label(frame_top, text="Nama Proses:").grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.entry_nama = ttk.Entry(frame_top, width=12)
        self.entry_nama.grid(row=1, column=1, sticky="w", padx=5, pady=(8, 0))

        ttk.Label(frame_top, text="Ukuran (KB):").grid(row=1, column=2, sticky="e", pady=(8, 0))
        self.entry_ukuran = ttk.Entry(frame_top, width=10)
        self.entry_ukuran.grid(row=1, column=3, padx=5, pady=(8, 0))

        ttk.Button(frame_top, text="+ Tambah Proses (HIDUP)", command=self.tambah_proses).grid(
            row=1, column=4, padx=5, pady=(8, 0)
        )

        # Baris Proses MATI & Tombol Jalankan
        ttk.Label(frame_top, text="Hentikan Proses (MATI):").grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.combo_mati = ttk.Combobox(frame_top, width=10, state="readonly")
        self.combo_mati.grid(row=2, column=1, sticky="w", padx=5, pady=(8, 0))
        ttk.Button(frame_top, text="Hentikan (MATI)", command=self.hentikan_proses).grid(
            row=2, column=2, padx=5, pady=(8, 0)
        )

        ttk.Button(frame_top, text="▶ Jalankan Simulasi (Pipe)", command=self.jalankan_simulasi).grid(
            row=2, column=4, padx=5, pady=(8, 0)
        )
        ttk.Button(frame_top, text="Reset Skenario", command=self.reset_skenario).grid(
            row=2, column=5, padx=5, pady=(8, 0)
        )

        # Daftar Kejadian
        frame_ev = ttk.LabelFrame(self.root, text="Daftar Kejadian Tercatat", padding=6)
        frame_ev.pack(fill="x", padx=10, pady=5)
        self.listbox_ev = tk.Listbox(frame_ev, height=3)
        self.listbox_ev.pack(fill="x")

        # 2. VISUALISASI BLOK MEMORI
        frame_vis = ttk.LabelFrame(self.root, text="2. Visualisasi Blok Memori", padding=10)
        frame_vis.pack(fill="x", padx=10, pady=5)

        self.lbl_algoritma_aktif = ttk.Label(
            frame_vis, text="Belum ada simulasi dijalankan (klik 'Jalankan Simulasi (Pipe)')", font=("Segoe UI", 10, "bold")
        )
        self.lbl_algoritma_aktif.pack(anchor="w", pady=(0, 5))

        self.canvas = tk.Canvas(frame_vis, height=110, bg="#f8fafc", highlightthickness=1, highlightbackground="#cbd5e1")
        self.canvas.pack(fill="x")
        self.canvas.bind("<Configure>", lambda _e: self._gambar_blok())

        self.lbl_metrik = ttk.Label(frame_vis, text="Internal Frag: - | External Frag: - | Total FREE: - | Waktu: -")
        self.lbl_metrik.pack(anchor="w", pady=(6, 0))

        # 3. TABEL PERBANDINGAN
        frame_tbl = ttk.LabelFrame(self.root, text="3. Tabel Perbandingan Algoritma (Klik baris untuk lihat blok)", padding=10)
        frame_tbl.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        kolom = ("algoritma", "pid", "int_frag", "ext_frag", "total_free", "waktu", "status")
        self.tree = ttk.Treeview(frame_tbl, columns=kolom, show="headings", height=5)
        judul = {
            "algoritma": "Algoritma",
            "pid": "Child PID",
            "int_frag": "Internal Frag",
            "ext_frag": "External Frag",
            "total_free": "Total FREE",
            "waktu": "Waktu (ms)",
            "status": "Status",
        }
        for k, teks in judul.items():
            self.tree.heading(k, text=teks)
            self.tree.column(k, width=120, anchor="center")
        self.tree.column("algoritma", width=130, anchor="w")

        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._saat_baris_dipilih)

    def _refresh_info_awal(self):
        total_awal = sum(self.blok_awal)
        self.lbl_info_blok.config(text=f"Total Blok Awal: {total_awal} KB ({len(self.blok_awal)} blok)")
        self._gambar_blok()

    def set_blok_awal(self):
        teks = self.entry_blok.get().strip()
        try:
            angka = [int(x.strip()) for x in teks.split(",") if x.strip()]
            if not angka or any(u <= 0 for u in angka):
                raise ValueError
        except ValueError:
            messagebox.showerror("Input Tidak Valid", "Masukkan ukuran blok positif dipisah koma, contoh: 150,350,200,600,250")
            return

        self.blok_awal = angka
        self.hasil_simulasi.clear()
        self._refresh_info_awal()

    def tambah_proses(self):
        nama = self.entry_nama.get().strip()
        uk_teks = self.entry_ukuran.get().strip()
        if not nama:
            messagebox.showwarning("Nama Kosong", "Masukkan nama proses, misalnya P1.")
            return
        try:
            ukuran = int(uk_teks)
            if ukuran <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Ukuran Tidak Valid", "Masukkan ukuran proses berupa angka positif (KB).")
            return

        self.kejadian.append({"jenis": "HIDUP", "proses": nama, "ukuran": ukuran})
        self.listbox_ev.insert(tk.END, f"[HIDUP] {nama} ({ukuran} KB)")
        self.entry_nama.delete(0, tk.END)
        self.entry_ukuran.delete(0, tk.END)
        self._update_combo_mati()

    def hentikan_proses(self):
        nama = self.combo_mati.get().strip()
        if not nama:
            messagebox.showwarning("Pilih Proses", "Pilih nama proses aktif yang ingin dihentikan (MATI).")
            return
        self.kejadian.append({"jenis": "MATI", "proses": nama})
        self.listbox_ev.insert(tk.END, f"[MATI] {nama} -> Dilepas (FREE)")
        self._update_combo_mati()

    def _update_combo_mati(self):
        aktif = []
        for ev in self.kejadian:
            if ev["jenis"] == "HIDUP" and ev["proses"] not in aktif:
                aktif.append(ev["proses"])
            elif ev["jenis"] == "MATI" and ev["proses"] in aktif:
                aktif.remove(ev["proses"])
        self.combo_mati["values"] = aktif
        if aktif:
            self.combo_mati.set(aktif[-1])
        else:
            self.combo_mati.set("")

    def reset_skenario(self):
        self.kejadian.clear()
        self.hasil_simulasi.clear()
        self.listbox_ev.delete(0, tk.END)
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._update_combo_mati()
        self.lbl_algoritma_aktif.config(text="Skenario direset. Silakan masukkan kejadian baru.")
        self.lbl_metrik.config(text="Internal Frag: - | External Frag: - | Total FREE: - | Waktu: -")
        self._gambar_blok()

    def jalankan_simulasi(self):
        if not self.blok_awal:
            messagebox.showwarning("Blok Kosong", "Atur blok memori awal terlebih dahulu.")
            return

        algoritma_list = ["First Fit", "Best Fit", "Worst Fit"]
        proses_anak = []
        pipa_terima = {}

        for mode in algoritma_list:
            parent_conn, child_conn = mp.Pipe()
            p = mp.Process(
                target=_worker_algoritma,
                args=(mode, list(self.blok_awal), list(self.kejadian), child_conn),
            )
            p.start()
            child_conn.close()
            proses_anak.append(p)
            pipa_terima[mode] = parent_conn

        self.hasil_simulasi.clear()
        for mode in algoritma_list:
            data = pipa_terima[mode].recv()
            pipa_terima[mode].close()
            self.hasil_simulasi[mode] = data

        for p in proses_anak:
            p.join()

        # Isi ulang tabel perbandingan
        for item in self.tree.get_children():
            self.tree.delete(item)

        for mode in algoritma_list:
            d = self.hasil_simulasi[mode]
            self.tree.insert(
                "",
                tk.END,
                iid=mode,
                values=(
                    d["algoritma"],
                    d["pid"],
                    f"{d['int_frag']} KB",
                    f"{d['ext_frag']} KB",
                    f"{d['total_free']} KB",
                    f"{d['waktu_ms']} ms",
                    d["status_ok"],
                ),
            )

        # Tampilkan algoritma pertama sebagai tampilan awal peta blok
        self.tree.selection_set("First Fit")
        self._tampilkan_detail_algoritma("First Fit")

    def _saat_baris_dipilih(self, _event):
        pilih = self.tree.selection()
        if pilih:
            self._tampilkan_detail_algoritma(pilih[0])

    def _tampilkan_detail_algoritma(self, mode):
        d = self.hasil_simulasi.get(mode)
        if not d:
            return
        self.lbl_algoritma_aktif.config(text=f"Kondisi Memori Sesudah ({mode}) — Child PID: {d['pid']}")
        self.lbl_metrik.config(
            text=(
                f"Internal Frag: {d['int_frag']} KB  |  "
                f"External Frag: {d['ext_frag']} KB  |  "
                f"Total FREE: {d['total_free']} KB  |  "
                f"Waktu: {d['waktu_ms']} ms"
            )
        )
        self._gambar_blok(d["blok"])

    def _gambar_blok(self, daftar_blok=None):
        self.canvas.delete("all")
        lebar_canvas = max(self.canvas.winfo_width(), 400)
        tinggi_canvas = max(self.canvas.winfo_height(), 100)

        if daftar_blok is None:
            daftar_blok = [
                {"nama": f"B{i+1}", "pemilik": "FREE", "ukuran": u, "status": "FREE"}
                for i, u in enumerate(self.blok_awal)
            ]

        total_uk = sum(b["ukuran"] for b in daftar_blok) or 1
        margin_x = 12
        lebar_tersedia = max(lebar_canvas - 2 * margin_x, 100)

        x_curr = margin_x
        for b in daftar_blok:
            proporsi = (b["ukuran"] / total_uk) * lebar_tersedia
            w = max(proporsi, 64)
            if x_curr + w > lebar_canvas - margin_x:
                w = max(lebar_canvas - margin_x - x_curr, 40)

            if b["status"] == "USED":
                warna_isi = "#dbeafe"
                warna_garis = "#1d4ed8"
            elif "(gabung)" in b["nama"]:
                warna_isi = "#fef3c7"
                warna_garis = "#b45309"
            else:
                warna_isi = "#dcfce7"
                warna_garis = "#15803d"

            self.canvas.create_rectangle(
                x_curr, 16, x_curr + w, tinggi_canvas - 16,
                fill=warna_isi, outline=warna_garis, width=2
            )
            label_atas = f"{b['nama']} | {b['pemilik']}"
            label_bawah = f"{b['ukuran']} KB"
            self.canvas.create_text(
                x_curr + w / 2, 38, text=label_atas, font=("Segoe UI", 8, "bold"), fill="#0f172a"
            )
            self.canvas.create_text(
                x_curr + w / 2, 62, text=label_bawah, font=("Segoe UI", 9), fill="#1e293b"
            )
            x_curr += w


if __name__ == "__main__":
    mp.freeze_support()
    root = tk.Tk()
    app = MemSimGUI(root)
    root.mainloop()