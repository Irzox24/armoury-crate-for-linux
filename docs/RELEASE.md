# Armoury Crate for Linux v20.16.0-beta.1

**Beta publik pertama, masih dalam pengembangan.** Sudah dapat dipasang dan dicoba pada ASUS ROG Strix G531GD dengan konfigurasi yang diuji. Proyek komunitas independen.

## Lingkup pengujian

- G531GD, Core i5-9300H, GTX 1050, BIOS 309, Kali Linux, KDE Plasma Wayland, asusd 6.3.2 dan pengontrol Aura 1866.
- Panel sensor, profil daya, pengaturan kipas bersama, Aura Sync, editor pencahayaan, ikon baki sistem dan pemulihan profil saat login.
- Pengujian fisik sebelumnya mengonfirmasi satu zona keyboard dan enam segmen light bar. Tes otomatis memakai simulasi untuk perubahan perangkat.

## Sebelum memasang

Menu Armoury Crate dan kemampuan perangkat berbeda di setiap laptop. Pemasang membatasi beta ini ke G531GD. Model ROG lain masih membutuhkan pemetaan sensor, pengontrol RGB dan kipas. Fungsi belum tersedia ditampilkan abu-abu. Mode Manual hanya mendukung kedua kipas bersama, otomatis atau penuh. Pencahayaan sebelum masuk KDE bergantung pada firmware.

Unduh arsip tar.gz dan SHA256SUMS dari bagian Assets. Jalankan perintah ini dari folder unduhan.

```sh
sha256sum -c SHA256SUMS
tar -xzf rog-control-linux-20.16.0-beta.1.tar.gz
cd rog-control-linux-20.16.0-beta.1
sh install.sh --check
sh install.sh
```

Pastikan pemeriksaan berhasil sebelum memasang. Gunakan sesi KDE pengguna biasa tanpa sudo. Buka **ROG G531GD Control** dari menu aplikasi.

[Petunjuk dan dependensi](https://github.com/Irzox24/armoury-crate-for-linux/blob/v20.16.0-beta.1/README.md) · [Laporkan perbedaan model](https://github.com/Irzox24/armoury-crate-for-linux/issues/new?template=dukungan-model.md) · [Panduan kontribusi](https://github.com/Irzox24/armoury-crate-for-linux/blob/v20.16.0-beta.1/CONTRIBUTING.md)
