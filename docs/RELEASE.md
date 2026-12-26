# Armoury Crate for Linux v20.16.0-beta.2

**Beta untuk ASUS ROG Strix G531GD.** Proyek komunitas ini masih dalam pengembangan. Menu dan kemampuan perangkat bisa berbeda pada seri Strix, Zephyrus, dan Strix SCAR. Pemasang hanya menerima G531GD.

## Perubahan

- Beranda mendeteksi nama laptop, CPU, GPU, dan kapasitas VRAM. Kode model di Perangkat dan Aura tetap G531GD.
- Pembacaan sensor aktif kembali saat jendela yang sudah ditutup dibuka dari baki sistem atau peluncur.
- Angka dan batang bergerak bersama saat nilai sensor berubah. Indikator mode bergeser saat profil aktif berubah. Animasi berhenti saat Beranda tidak terlihat.
- Pembacaan sensor tetap sekali per detik. Jika GPU tidur, panel mempertahankan identitas terakhir tanpa membangunkannya. Data yang belum tersedia ditandai dengan tanda hubung.
- Contoh Beranda di README memakai nama lokal ROG Strix G15 dan font ROG. Paket publik memakai Selawik.

## Memasang atau memperbarui

Unduh kedua berkas dari **Assets**. Ekstrak arsip setelah checksum cocok. Jalankan pemeriksaan dari sesi KDE biasa.

```sh
sha256sum -c SHA256SUMS
tar -xzf armoury-crate-for-linux-20.16.0-beta.2.tar.gz
cd armoury-crate-for-linux-20.16.0-beta.2
sh install.sh --check
```

Jika pemeriksaan berhasil, simpan proyek Aura Creator, akhiri sesi Manual, dan keluar dari aplikasi melalui ikon baki. Jalankan `sh install.sh` tanpa sudo. Buka kembali panel dan periksa **Pengaturan → Tentang**.

[Instalasi dan dependensi](https://github.com/Irzox24/armoury-crate-for-linux/blob/v20.16.0-beta.2/README.md) · [English instructions](https://github.com/Irzox24/armoury-crate-for-linux/blob/v20.16.0-beta.2/README.en.md) · [Dukungan model lain](https://github.com/Irzox24/armoury-crate-for-linux/issues/new?template=dukungan-model.md)
