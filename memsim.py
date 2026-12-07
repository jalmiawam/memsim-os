import multiprocessing
import time


def gabungkan_blok_bebas(memori):
    """Menggabungkan blok FREE yang bersebelahan (coalescing) agar realistis."""
    if not memori:
        return []
    hasil = [dict(memori[0])]
    for blok in memori[1:]:
        terakhir = hasil[-1]
        if terakhir["proses"] is None and blok["proses"] is None:
            terakhir["ukuran"] += blok["ukuran"]
            if "(gabung)" not in terakhir["id"]:
                terakhir["id"] = f"{terakhir['id']}(gabung)"
        else:
            hasil.append(dict(blok))
    return hasil


def gambar_ascii_memori(judul, memori):
    """Menampilkan visualisasi ASCII blok memori di terminal."""
    print(f"\n--- {judul} ---")
    if not memori:
        print("(Kosong)")
        return
    garis_atas = []
    garis_isi = []
    garis_bawah = []
    for b in memori:
        label = f"P:{b['proses']}" if b["proses"] else "FREE"
        teks = f"{b['id']} | {label} | {b['ukuran']}KB"
        lebar = max(len(teks) + 2, 14)
        garis_atas.append("+" + "-" * lebar)
        garis_isi.append("|" + teks.center(lebar))
        garis_bawah.append("+" + "-" * lebar)
    print("".join(garis_atas) + "+")
    print("".join(garis_isi) + "|")
    print("".join(garis_bawah) + "+")


def pilih_indeks_blok(memori, ukuran_req, strategi):
    """Menentukan indeks blok FREE sesuai strategi First Fit, Best Fit, atau Worst Fit."""
    kandidat = [
        (idx, b["ukuran"])
        for idx, b in enumerate(memori)
        if b["proses"] is None and b["ukuran"] >= ukuran_req
    ]
    if not kandidat:
        return None

    if strategi == "First Fit":
        return kandidat[0][0]
    elif strategi == "Best Fit":
        # Pilih ukuran blok terkecil yang masih muat
        terbaik = min(kandidat, key=lambda item: (item[1], item[0]))
        return terbaik[0]
    elif strategi == "Worst Fit":
        # Pilih ukuran blok terbesar yang tersedia
        terbesar = max(kandidat, key=lambda item: (item[1], -item[0]))
        return terbesar[0]
    return None


def jalankan_skenario_algoritma(strategi, blok_awal, riwayat_kejadian, conn):
    """
    Dijalankan di Child Process.
    Memproses kejadian dinamis ('HIDUP' dan 'MATI'), menghitung fragmentasi,
    lalu mengirim hasil ke Parent Process melalui Pipe (IPC).
    """
    mulai = time.perf_counter()
    memori = [dict(b) for b in blok_awal]
    catatan = []
    internal_frag = 0
    counter_pecah = 1

    for kejadian in riwayat_kejadian:
        tipe = kejadian["tipe"]
        nama = kejadian["proses"]

        if tipe == "HIDUP":
            ukuran_req = kejadian["ukuran"]
            idx = pilih_indeks_blok(memori, ukuran_req, strategi)
            if idx is not None:
                blok = memori[idx]
                sisa = blok["ukuran"] - ukuran_req
                blok["proses"] = nama
                blok["ukuran"] = ukuran_req
                if sisa > 0:
                    memori.insert(
                        idx + 1,
                        {
                            "id": f"Sisa{counter_pecah}",
                            "proses": None,
                            "ukuran": sisa,
                        },
                    )
                    counter_pecah += 1
                catatan.append(f"[HIDUP] {nama} ({ukuran_req} KB) -> OK")
            else:
                catatan.append(f"[HIDUP] {nama} ({ukuran_req} KB) -> GAGAL (memori tidak cukup)")

        elif tipe == "MATI":
            ditemukan = False
            for b in memori:
                if b["proses"] == nama:
                    b["proses"] = None
                    ditemukan = True
            if ditemukan:
                memori = gabungkan_blok_bebas(memori)
                catatan.append(f"[MATI]  {nama} -> Dilepas (FREE)")
            else:
                catatan.append(f"[MATI]  {nama} -> Tidak aktif di memori")

    durasi_ms = (time.perf_counter() - mulai) * 1000
    blok_free = [b["ukuran"] for b in memori if b["proses"] is None]
    total_free = sum(blok_free)
    blok_terbesar_free = max(blok_free) if blok_free else 0

    # External fragmentation: total ruang bebas yang terpecah (di luar blok bebas terbesar)
    external_frag = total_free - blok_terbesar_free if len(blok_free) > 1 else 0

    paket_hasil = {
        "strategi": strategi,
        "child_pid": multiprocessing.current_process().pid,
        "memori_akhir": memori,
        "catatan": catatan,
        "internal_frag": internal_frag,
        "external_frag": external_frag,
        "total_free": total_free,
        "durasi_ms": round(durasi_ms, 4),
    }

    conn.send(paket_hasil)
    conn.close()


def minta_blok_awal():
    while True:
        mentah = input(
            "Masukkan ukuran blok memori awal (pisahkan koma, contoh 100,500,200,300): "
        ).strip()
        try:
            angka = [int(x.strip()) for x in mentah.split(",") if x.strip()]
            if not angka or any(u <= 0 for u in angka):
                print("Masukkan minimal satu angka positif (> 0).")
                continue
            return [
                {"id": f"B{i + 1}", "proses": None, "ukuran": u}
                for i, u in enumerate(angka)
            ]
        except ValueError:
            print("Format tidak valid. Contoh yang benar: 100,500,200,300")


def jalankan_simulasi_multiprocessing(blok_awal, riwayat_kejadian):
    parent_pid = multiprocessing.current_process().pid
    print(f"\n[PARENT] PID {parent_pid} menyiapkan 3 Child Process + IPC Pipe...")

    strategi_list = ["First Fit", "Best Fit", "Worst Fit"]
    pekerja = []

    for strat in strategi_list:
        parent_conn, child_conn = multiprocessing.Pipe()
        p = multiprocessing.Process(
            target=jalankan_skenario_algoritma,
            args=(strat, blok_awal, riwayat_kejadian, child_conn),
        )
        pekerja.append((p, parent_conn))
        p.start()

    hasil_semua = []
    for p, parent_conn in pekerja:
        data = parent_conn.recv()
        p.join()
        hasil_semua.append(data)

    print("\n" + "=" * 70)
    print("                  HASIL SIMULASI MEMSIM")
    print("=" * 70)
    gambar_ascii_memori("KONDISI MEMORI AWAL (SEBELUM ALOKASI)", blok_awal)

    for h in hasil_semua:
        print(f"\n>>> {h['strategi'].upper()} (Child PID: {h['child_pid']}) <<<")
        for c in h["catatan"]:
            print("  ", c)
        gambar_ascii_memori(f"KONDISI MEMORI SESUDAH ({h['strategi']})", h["memori_akhir"])
        print(
            f"Internal Frag: {h['internal_frag']} KB | "
            f"External Frag: {h['external_frag']} KB | "
            f"Total FREE: {h['total_free']} KB | "
            f"Waktu: {h['durasi_ms']} ms"
        )

    print("\n" + "=" * 70)
    print("               TABEL PERBANDINGAN PERFORMA")
    print("=" * 70)
    print(f"{'Algoritma':<12} | {'Child PID':<9} | {'Ext. Frag':<10} | {'Total FREE':<11} | {'Waktu (ms)'}")
    print("-" * 70)
    for h in hasil_semua:
        print(
            f"{h['strategi']:<12} | {h['child_pid']:<9} | "
            f"{str(h['external_frag']) + ' KB':<10} | "
            f"{str(h['total_free']) + ' KB':<11} | {h['durasi_ms']} ms"
        )
    print("=" * 70)


def main():
    print("=" * 70)
    print('         "MemSim" - MEMORY ALLOCATION SIMULATOR (WINDOWS)')
    print("=" * 70)
    blok_awal = minta_blok_awal()
    riwayat_kejadian = []

    while True:
        print("\n--- MENU UTAMA ---")
        print("1. Tambah proses baru ('HIDUP' / alokasi)")
        print("2. Hentikan proses ('MATI' / lepas memori)")
        print("3. Lihat blok awal & daftar kejadian ('HIDUP' / 'MATI')")
        print("4. Jalankan simulasi (First Fit, Best Fit, Worst Fit via Pipe)")
        print("5. Reset skenario kejadian")
        print("6. Keluar")

        pilihan = input("Pilih menu (1-6): ").strip()

        if pilihan == "1":
            nama = input("Nama proses (contoh P1): ").strip()
            if not nama:
                print("Nama proses tidak boleh kosong.")
                continue
            try:
                ukuran = int(input("Ukuran proses (KB): ").strip())
                if ukuran <= 0:
                    print("Ukuran harus lebih dari 0.")
                    continue
            except ValueError:
                print("Ukuran harus berupa angka bulat.")
                continue
            riwayat_kejadian.append({"tipe": "HIDUP", "proses": nama, "ukuran": ukuran})
            print(f"-> Tercatat: [HIDUP] {nama} ({ukuran} KB)")

        elif pilihan == "2":
            nama = input("Nama proses yang dihentikan ('MATI', contoh P1): ").strip()
            if not nama:
                print("Nama proses tidak boleh kosong.")
                continue
            riwayat_kejadian.append({"tipe": "MATI", "proses": nama})
            print(f"-> Tercatat: [MATI] {nama}")

        elif pilihan == "3":
            gambar_ascii_memori("BLOK MEMORI AWAL", blok_awal)
            print("\nDaftar Kejadian Proses:")
            if not riwayat_kejadian:
                print("  (Belum ada kejadian 'HIDUP' atau 'MATI')")
            else:
                for i, k in enumerate(riwayat_kejadian, start=1):
                    if k["tipe"] == "HIDUP":
                        print(f"  {i}. [HIDUP] {k['proses']} ({k['ukuran']} KB)")
                    else:
                        print(f"  {i}. [MATI]  {k['proses']}")

        elif pilihan == "4":
            jalankan_simulasi_multiprocessing(blok_awal, riwayat_kejadian)

        elif pilihan == "5":
            riwayat_kejadian.clear()
            print("-> Daftar kejadian 'HIDUP' / 'MATI' telah direset.")

        elif pilihan == "6":
            print("Keluar dari MemSim. Sampai jumpa!")
            break

        else:
            print("Pilihan tidak valid, silakan pilih 1 sampai 6.")


if __name__ == "__main__":
    main()