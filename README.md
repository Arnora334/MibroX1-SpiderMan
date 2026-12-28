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

## Disclaimer

Proyek independen untuk riset non-destruktif & kustomisasi personal; tidak berafiliasi dengan Mibro, ZhenShi Information Technology, Sony Pictures, Samsung, maupun Marvel.
