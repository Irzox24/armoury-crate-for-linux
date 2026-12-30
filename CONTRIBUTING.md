# Dukungan untuk model ROG lain

**Bahasa Indonesia** · [English](docs/CONTRIBUTING.en.md) · [README Bahasa Indonesia](README.id.md)

Tujuan pertama saat menambah model adalah memastikan aplikasi hanya menawarkan fitur yang benar-benar tersedia. G531GD menjadi referensi pertama. Nama menu di Armoury Crate bisa membantu identifikasi, tetapi perangkat dengan menu serupa dapat menggunakan protokol berbeda.

## Mengusulkan model

Buat [laporan dukungan model](https://github.com/Irzox24/armoury-crate-for-linux/issues/new?template=dukungan-model.md). Sertakan model, versi BIOS, kernel, desktop dan versi asusd. Perintah berikut hanya membaca informasi dasar.

```sh
cat /sys/class/dmi/id/board_name
cat /sys/class/dmi/id/bios_version
uname -r
systemctl is-active asusd
cat /sys/firmware/acpi/platform_profile_choices
```

Jika salah satu berkas tidak ada, sebutkan di laporan. Lampirkan gambar menu dari laptop Anda jika memungkinkan. Tutupi nama pengguna, alamat surel, nomor seri, UUID, lokasi berkas pribadi dan informasi akun. Hindari mengunggah arsip aplikasi Windows atau salinan konfigurasi lengkap.

## Menambahkan dukungan

1. Mulai dengan kemampuan baca saja di `src/telemetry.py` dan `src/monitor20.py`. Bila sensor tidak ada, tampilkan `--`.
2. Petakan profil daya beserta syarat adaptor di `src/operating.py`. Periksa kembali jalur baterai dan adaptor. G531GD menggunakan BAT0 dan AC0.
3. Identifikasi pengontrol dan jumlah zona sebelum menyentuh `src/aura.py`, `src/live_aura.py` atau `src/lighting20.py`. Satu zona keyboard, enam segmen light bar dan paket 1866 berlaku pada mesin acuan. Jangan kirim paket itu ke perangkat yang belum diverifikasi.
4. Pisahkan logika perangkat baru dari jalur G531GD. Implementasi `src/manual_worker.py` terbatas pada kipas ASUS yang sesuai dan memerlukan otorisasi. Jangan menghapus pemeriksaan model atau menyalin nilai PWM ke model lain.
5. Gunakan kontrol nonaktif dengan penjelasan di `src/ui20.py` dan `src/pages20.py` untuk fungsi yang belum didukung. Sertakan pengujian untuk perangkat yang tidak cocok. Ubah pemeriksaan di `packaging/installer.py` hanya setelah perangkat baru diverifikasi.

## Pengujian

Periksa kode dari akar repositori dengan Ruff 0.17.8. Ruff hanya diperlukan untuk pengembangan dan dapat dipasang di lingkungan virtual terpisah.

```sh
ruff check .
ruff format --check .
```

Jalankan dari akar repositori dengan Python sistem di lingkungan uji yang sesuai. Sebagian uji integrasi memerlukan G531GD, asusd, dan sesi KDE. Mode offscreen hanya menyembunyikan jendela. Gunakan tiruan untuk setiap operasi tulis perangkat.

```sh
python3 -B -m unittest -v tests.test_installer
QT_QPA_PLATFORM=offscreen python3 -B -m unittest discover -v
```

Pada pull request, sebutkan model, fitur yang diuji secara fisik, hasil dengan adaptor dan baterai, pengujian yang disimulasikan, serta fitur yang masih nonaktif. Untuk tampilan, periksa jendela 850 × 480 dan 1920 × 1080.
