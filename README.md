# MibroX1-SpiderMan — Spidey Tracker (*Brand New Day*)

Custom animated watchface (`360×360`) bertema **Spidey Tracker** (*Spider-Man: Brand New Day* — antarmuka radar taktis NYC buatan Ned Leeds) untuk **Mibro Watch X1 (`XPAW005`, firmware `v1.13`)**.

<p align="center">
  <img src="assets/spidey_tracker_anim_preview.gif" alt="Spidey Tracker Animated Preview (360x360)" width="260" />
  &nbsp;&nbsp;&nbsp;
  <img src="assets/spidey_tracker_mockup_360x360.png" alt="Spidey Tracker Static Preview (360x360)" width="260" />
</p>

## Fitur Utama (Desain Radar-First)

- **Hero Radar Melingkar 360° NYC (`116×116`, `0xFD` 12 Frame):** Sapuan radar cyan berputar penuh 360° di atas siluet Pulau Manhattan & Central Park, dengan target penguncian merah *Spider-Tracer* yang memancar setiap kali disapu radar.
- **Sayap Telemetri Kiri & Kanan:** Modul *chamfered* `BPM` (`0x10`) di kiri dan `WEB-PWR %` + **tabung Web-Fluid vertikal 11-level (`0x0B`)** di kanan radar.
- **Pita Waktu *Spider-Visor* Asimetris:** Jam-menit besar (`HH:MM`) bergaya geometris putih di kiri, dipisah garis miring merah dari tumpukan **detik real-time (`0x1B`)** dan **hari (`0x06`)** di sisi kanan.
- **Strip Bawah & Emblem *Brand New Day*:** Bar tunggal `DT` (`MM/DD`) & `STP` (`0x0E`) di atas emblem laba-laba berkaki panjang khas *Brand New Day* serta bezel kompas dua warna Merah-Biru.

## Menjalankan & Membangun `.bin`

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Jalankan unit test
$env:PYTHONPATH="scripts"
pytest scripts -v

# Bangun versi animasi & statis
python scripts/build_spidey_tracker_dial.py --out-dir output
python scripts/build_spidey_tracker_dial.py --static --out-dir output
```

## Cara Memasang ke Mibro Watch X1 (`v1.13`)

> [!IMPORTANT]
> Gunakan **alur sinkronisasi resmi aplikasi Mibro Fit** (jangan mengirim perintah `BLE Write` mentah langsung ke jam). Selalu backup file dial asli terlebih dahulu.

1. **Siapkan Slot Cache di Aplikasi Mibro Fit:**
   - Hubungkan Mibro Watch X1 ke aplikasi **Mibro Fit**, buka **Toko Jam**, lalu unduh & pasang 1 watchface mana saja (misalnya slot `1058_2_dial.bin`) agar tercatat di `/sdcard/Android/data/com.xiaoxun.xunoversea.mibrofit/files/DCIM/dial/`.
2. **Backup File Asli & Ganti dengan File Kustom via ADB:**
   ```powershell
   # Backup dial asli terlebih dahulu
   adb pull /sdcard/Android/data/com.xiaoxun.xunoversea.mibrofit/files/DCIM/dial/1058_2_dial.bin ./backup_1058_2_dial.bin

   # Salin ke /data/local/tmp lalu timpa in-place agar izin file aplikasi (u0_a124) tetap utuh
   adb push output/spidey_tracker_anim_2_dial.bin /data/local/tmp/spidey_tracker_anim_2_dial.bin
   adb shell "cp /data/local/tmp/spidey_tracker_anim_2_dial.bin /sdcard/Android/data/com.xiaoxun.xunoversea.mibrofit/files/DCIM/dial/1058_2_dial.bin"
   ```
3. **Sinkronkan ke Jam:**
   - Tekan-tahan layar jam 2 detik untuk pindah sebentar ke dial bawaan pabrik.
   - Di **Mibro Fit → Toko Jam**, buka kembali dial slot tersebut dan ketuk **Pasang / Sinkronkan** hingga `100%`.
4. **Prosedur Pemulihan (*Recovery*):**
   - **Instan di jam:** Tekan-tahan layar Mibro Watch X1 selama 2 detik lalu pilih watchface bawaan pabrik.
   - **Kembalikan cache HP:** `adb push ./backup_1058_2_dial.bin /data/local/tmp/` lalu `cp` kembali ke `DCIM/dial/1058_2_dial.bin`.

## Kompatibilitas Smartwatch Bulat Merek Lain

- **File `.bin` tidak otomatis kompatibel dengan merek lain** meskipun sama-sama berbentuk bulat. Struktur biner di repo ini dirancang khusus untuk platform **OnMicro `HS6621` (`360×360`, `<4B4H2I`, `RGB565` LE + `8-bit indexed`)**.
- **Cara cek kecocokan platform sejenis (`[HYPOTHESIS]`):** Jika jam merek lain kebetulan memakai chipset/SDK `HS6621` (`360×360`) dengan format `*_2_dial.bin`, uji dulu sampel dial resminya memakai `python scripts/parse_dial.py <sample.bin> --out-dir output/check`.
- **Untuk merek berbeda (Wear OS, Amazfit/Zepp, Huawei, dll.):** Gunakan **aset visual PNG/GIF** yang dihasilkan skrip (`output/*.png`, `output/*.gif`, atau ekstrak sprite dari `parse_dial.py`), lalu rakit ulang di *watchface studio* resmi masing-masing merek.

## Disclaimer

Proyek independen untuk riset non-destruktif & kustomisasi personal; tidak berafiliasi dengan Mibro, ZhenShi Information Technology, Sony Pictures, Samsung, maupun Marvel.
