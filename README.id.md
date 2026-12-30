# ASUS Armoury Crate for Linux

[English](README.md) · **Bahasa Indonesia**

Panel kontrol tidak resmi untuk laptop ASUS ROG di Linux. Pantau suhu CPU dan GPU, ganti profil daya, dan kendalikan kedua kipas. Atur pencahayaan RGB pada keyboard dan enam zona light bar dengan **Aura Sync** dan **Aura Creator**.

[Unduh v20.16.0-beta.2](https://github.com/Irzox24/armoury-crate-for-linux/releases/tag/v20.16.0-beta.2) · [Instalasi](#instalasi-di-g531gd) · [Panduan](docs/GUIDE.md) · [Kontribusi](CONTRIBUTING.md)

**Beta ini hanya mendukung ROG Strix G531GD.** Antarmuka aplikasi menggunakan bahasa Indonesia. Model lain belum diuji. Tampilan, menu, dan dukungan sensor bisa berbeda antarvarian Strix, Zephyrus, dan Strix SCAR. [Usulkan model lain](https://github.com/Irzox24/armoury-crate-for-linux/issues/new?template=dukungan-model.md).

![Beranda ROG Strix G15 (G531GD) dengan sensor dan pilihan mode](docs/beranda.png)

*Contoh Beranda di G531GD. Nama “ROG Strix G15” dan font ROG diatur secara lokal. Paket publik memakai Selawik.* [Lihat ukuran penuh](docs/beranda.png)

<details>
<summary>Apakah laptop saya didukung?</summary>

Kontrol lampu, kipas, dan profil daya bergantung pada perangkat keras, BIOS, kernel Linux, serta versi `asusd`.

| Perangkat | Status rilis ini |
| --- | --- |
| ROG Strix G531GD, Core i5-9300H, GTX 1050, BIOS 309 | Konfigurasi uji pada Kali Linux Rolling, KDE Plasma Wayland dan asusd 6.3.2 |
| G531GD dengan konfigurasi berbeda | Jalankan pemeriksaan dahulu. Fungsi bergantung pada perangkat yang terdeteksi |
| Model ROG lainnya | Belum teruji. Pemasang berhenti sebelum menulis berkas. Kontribusi dukungan model baru dipersilakan |

Beranda membaca nama laptop dari BIOS. Untuk menyesuaikan nama di Beranda saja, tutup aplikasi dan tambahkan `G531GD=Nama laptop` di bagian `[displayName]` dalam `~/.config/ROG-G531GD/Control.ini`. Hapus baris itu untuk kembali ke nama otomatis.

**Menu abu-abu** menandai fungsi yang belum dikembangkan atau belum tersedia. Contohnya Wallpaper Aura, perekam Makro, Pengaturan Tampilan dan Aura AI. Sensor tanpa bacaan menampilkan `--`. Bila ada menu pada laptop Anda yang belum muncul di sini, [kirim laporan model](https://github.com/Irzox24/armoury-crate-for-linux/issues/new?template=dukungan-model.md).

</details>

<details>
<summary>Yang bisa dicoba</summary>

- **Beranda** mendeteksi nama CPU, nama GPU, dan kapasitas VRAM dari Linux. Angka dan batang bergerak halus saat sensor diperbarui. Panel juga memantau frekuensi, beban, suhu, RAM, penyimpanan, dan kecepatan kipas.
- **Mode operasi** menyediakan Linux, Senyap, Performa dan Turbo. Turbo memerlukan adaptor. Pada perangkat uji, Manual mengatur kedua kipas bersama ke otomatis atau penuh. Kurva kipas CPU dan GPU terpisah belum tersedia.
- **Pencahayaan & Aura Sync** mengatur satu zona keyboard dan enam segmen light bar. Pilih efek untuk menerapkannya langsung. Pilih **Gelap (Mati)** untuk memadamkan lampu.
- **Aura Creator** memungkinkan Anda memilih zona lampu, menyusun efek di linimasa, dan menyimpan profil. Klik **Smpn & terapkan** untuk langsung memakai profil. Tekan **Alt+Kiri** untuk kembali ke Efek Aura.
- **Profil dan baki sistem** mendukung profil skenario, pintasan KDE dan pemulihan profil Creator terakhir saat login. Pencahayaan sebelum login bergantung pada firmware.

| Efek Aura | Aura Creator |
| --- | --- |
| ![Pengaturan efek](docs/aura-sync.png) | ![Editor lapisan dan waktu](docs/aura-creator.png) |

</details>

## Instalasi di G531GD

Gunakan terminal dari sesi KDE pengguna biasa. Siapkan Python sistem, PyQt6 dengan plugin SVG, D-Bus, PyGObject, systemd pengguna, dan **asusd 6.3.2** dari proyek [asusctl](https://gitlab.com/asus-linux/asusctl). Rilis ini memakai antarmuka Aura N-KEY `0b05:1866` dari versi tersebut. Pemasang tidak mengganti driver, firmware, atau versi asusd.

1. Periksa model dan layanan.

   ```sh
   cat /sys/class/dmi/id/board_name
   systemctl is-active asusd
   ```

2. Di Kali Linux, pasang dependensi dasar yang belum ada.

   ```sh
   sudo apt install python3 python3-pyqt6 python3-dbus python3-gi libqt6svg6 desktop-file-utils
   ```

   Untuk Musik dan Imersi, pasang `pulseaudio-utils` dengan keluaran PulseAudio atau PipeWire-Pulse. Warna Adaptif memerlukan GStreamer, PipeWire, dan portal berbagi layar KDE. Manual memerlukan `pkexec`, intel_pstate dan dukungan kipas ASUS. Telemetri NVIDIA memakai `nvidia-smi`.

3. Ekstrak arsip beta dan buka folder yang berisi `install.sh`. Untuk mengambil versi yang sama dari GitHub, gunakan tag berikut.

   ```sh
   git clone --branch v20.16.0-beta.2 https://github.com/Irzox24/armoury-crate-for-linux.git
   cd armoury-crate-for-linux
   ```

4. Periksa kecocokan. Perintah pertama hanya membaca sistem. Jika berhasil, tutup sesi Manual atau editor lama dan pasang sebagai pengguna biasa.

   ```sh
   sh install.sh --check
   sh install.sh
   ```

5. Buka **ROG G531GD Control** dari menu KDE. Untuk langsung membuka editor, klik kanan peluncur dan pilih **Buka Aura Creator**.

Pemasang menaruh aplikasi di `~/.local/share/rog-g531gd`, membuat peluncur KDE dan entri login, lalu mengaktifkan `rog-g531gd-lightbar.service` untuk sesi pengguna. Layanan dapat menyinkronkan lampu saat mulai. Preferensi disimpan di `~/.config/ROG-G531GD`. Jangan jalankan pemasang dengan sudo.

<details>
<summary>Pintasan, pembaruan dan penghapusan</summary>

Untuk tombol kipas dan logo ROG, jalankan perintah berikut setelah memasang aplikasi. Jika tombol sudah digunakan, periksa konflik di KDE. Volume dan mikrofon tetap dikelola KDE.

```sh
python3 -B "$HOME/.local/share/rog-g531gd/hotkeys.py" status
python3 -B "$HOME/.local/share/rog-g531gd/hotkeys.py" install
```

Untuk memperbarui, tutup aplikasi dan jalankan kembali pemasang dari rilis baru. Untuk menghapus, tutup panel dan gunakan folder rilis yang sama. Jalankan baris pertama hanya jika sebelumnya memasang pintasan.

```sh
python3 -B "$HOME/.local/share/rog-g531gd/hotkeys.py" remove
sh install.sh --uninstall
```

Profil, konfigurasi, dan berkas lokal yang telah diubah dipertahankan. [Panduan fitur](docs/GUIDE.md) menjelaskan cara menghentikan Manual dan mengubah perilaku lampu.

</details>

## Pengembangan dan lisensi

Lihat [panduan kontribusi](CONTRIBUTING.md) untuk memetakan model baru dan menjalankan pengujian. Kode asli proyek menggunakan [GPL-3.0-only](LICENSE). Lisensi dan keterangan materi pihak ketiga tercantum di [NOTICE.md](docs/NOTICE.md).
