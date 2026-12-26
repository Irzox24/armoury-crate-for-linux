# Panduan Armoury Crate for Linux · G531GD

Menu dan fungsi berbeda menurut model laptop, BIOS, driver, dan dukungan Linux.

**Tombol abu-abu** menandai fungsi yang belum tersedia atau yang tujuannya belum bisa dipastikan dari referensi. Arahkan penunjuk ke tombol untuk melihat **Fitur belum dikembangkan**. Tombol itu tidak mengubah lampu, membuka pengaturan KDE atau membuang suntingan. Pengaturan Tampilan, Makro, Wallpaper Aura, Pustaka Fitur, Pusat Pengguna, Platform Konten, Promosi dan Pusat Pembaruan termasuk yang dinonaktifkan.

### Ikon Armoury Crate di baki sistem

KDE menampilkan ikon ROG merah bernama **Armoury Crate**. Klik ikon untuk memunculkan kembali jendela terakhir. Klik kanan lalu pilih **Tampilkan Armoury Crate** untuk kembali dari Aura Creator. Membuka peluncur lagi atau menekan tombol ROG memakai proses dan ikon yang sama.

**×** di Aura Creator kembali ke Efek Aura. **×** di Armoury Crate atau **Keluar** di menu baki menutup aplikasi dan mengakhiri sesi Manual serta pemutaran langsung. Minimalkan jendela untuk menjaga lampu tetap bergerak.

Saat profil Creator tersimpan untuk dipulihkan, KDE menjalankan panel di baki sistem lewat `~/.config/autostart/rog-g531gd-login.desktop`. Mode Manual dan berbagi layar tidak dimulai saat login. Hanya profil **yt** dengan opsi audio yang diaktifkan pengguna dapat mengikuti keluaran audio saat login.

Ikon ini terpisah dari indikator GPU milik ROG Control Center bawaan. Jika kedua aplikasi terbuka, arahkan kursor ke ikon untuk membedakannya.

### Ikon ROG

Ikon aplikasi, peluncur KDE dan baki sistem menggunakan simbol merah Fearless Eye dari [ROG Edition 20](https://rog.asus.com/us/content/rog-edition-20/). Ikon khusus akun ini disimpan di `~/.local/share/icons/hicolor`. Aksi menu **Buka ROG Control Center bawaan** memakai `rog-native` untuk memetakan PNG per proses dengan Bubblewrap. Menjalankan `/usr/bin/rog-control-center` langsung memakai ikon asli. Berkas di `/usr` tetap utuh.

### Layar dan pintasan

Tekan **F11** untuk memakai layar penuh 1920 × 1080. **F11** atau **Esc** mengembalikan jendela. Seret tepi atau sudut untuk mengubah ukuran hingga minimum 850 × 480. Bila ruangnya cukup, ukuran awal adalah 1920 × 1020. Beranda menempatkan pemantauan di bawah perangkat pada jendela tinggi. Jumlah baris di Aura Creator menyesuaikan tinggi jendela. Bilah gulir menghilang saat semua isi muat. Teks dan ikon vektor mengikuti skala layar. Ilustrasi dari gambar Windows tetap memakai resolusi sumber.

| Tombol atas | Fungsi di KDE |
|---|---|
| Volume − | Mengecilkan volume melalui KMix |
| Volume + | Membesarkan volume melalui KMix |
| Mikrofon | Mengalihkan status bisu mikrofon melalui KMix |
| Kipas | Berpindah Senyap → Performa → Turbo → Senyap. Turbo dilewati saat memakai baterai. |
| Logo ROG | Membuka panel atau memunculkan kembali jendela yang sudah berjalan |

Menu **Makro** berwarna abu-abu karena perekam makro belum tersedia. Kelima tombol fisik tetap menggunakan pemetaan yang sudah terpasang. Perintah `/usr/bin/python3 -B "$HOME/.local/share/rog-g531gd/hotkeys.py" status` memeriksa kelima pintasan tanpa membaca ketikan. Gunakan `install` untuk mendaftarkan tombol kipas dan ROG setelah aplikasi terpasang atau `remove` untuk melepas kedua pintasan. Tiga tombol audio tetap dikelola KDE. Pemetaan tombol mengikuti [driver HID ASUS](https://github.com/torvalds/linux/blob/master/drivers/hid/hid-asus.c#L1230-L1234).

### Mode Pengoperasian

**Linux** menerapkan profil otomatis asusd untuk sumber listrik saat ini. Bila pilihannya Tetap, profil aktif dipertahankan. **Senyap** memanggil Quiet, **Performa** memanggil Balanced dan **Turbo** memanggil Performance, yaitu [kebijakan termal Overboost pada driver ASUS](https://github.com/torvalds/linux/blob/master/drivers/platform/x86/asus-wmi.c#L3997-L4045). Tombol Turbo tersedia saat adaptor terpasang. Pengaturan ini tidak melakukan overclock GPU. Aplikasi memeriksa profil asusd dan nilai yang dibaca kembali dari Linux. Saat sumber listrik berganti, asusd mengatur profil sesuai konfigurasi pengguna.

Klik **Manual** atau **Edit Mode Manual**. Profil Manual hanya mengatur kedua kipas bersama. Pada tab CPU atau GPU, biarkan **Otomatis** aktif atau matikan untuk menjalankan kedua kipas pada kecepatan penuh. [Antarmuka kipas Linux](https://github.com/torvalds/linux/blob/master/drivers/platform/x86/asus-wmi.c#L2934-L3008) pada G531GD ini belum menyediakan kurva independen. Batas CPU dan Intel Turbo Boost tetap mengikuti pengaturan sistem.

- Ada tiga slot untuk adaptor dan tiga slot untuk baterai. **Simpan** mencatat pilihan. **Reset ke default** menyiapkan kipas otomatis. Keduanya tidak langsung mengubah kipas.
- **Terapkan** memulai sesi Manual dengan otorisasi Linux melalui pkexec. Ketik kata sandi hanya di dialog sistem.
- **Akhiri Manual**, keluar dari aplikasi, berganti profil daya atau berganti sumber listrik mengakhiri sesi. Proses pembantu mengembalikan kipas ke otomatis. Jangan menghentikannya secara paksa karena pemulihan bisa terlewat.
- Profil skenario lama tetap menyimpan nomor profil firmware. Profil 0 dahulu bernama Seimbang dan sekarang tampil sebagai Performa. Profil 1 dahulu bernama Performa dan sekarang tampil sebagai Turbo. Jika pernah menyimpan profil 1 untuk baterai, pilih Performa atau Senyap untuk baterai sebelum menerapkan ulang.

### Sensor

Beranda membaca nama CPU dari `/proc/cpuinfo` dan nama GPU dari data PCI. Saat GPU NVIDIA aktif, panel memakai nama dan kapasitas VRAM yang dilaporkan `nvidia-smi`. Untuk GPU lain, panel membaca kapasitas jika driver menyediakan `mem_info_vram_total`. Angka di bawah gambar laptop menunjukkan kapasitas total. Misalnya, 4096 MiB ditampilkan sebagai 4 GiB. Jika GPU tidur, panel mempertahankan data terakhir selama sesi berjalan. Jika kapasitas belum terbaca, panel menampilkan `VRAM --`.

Beranda dan Monitor Sumber Daya mengambil sampel setiap detik saat terlihat. Grafik menampung 60 sampel. Frekuensi CPU menggunakan CPU 0. Kecepatan RAM bertanda **(BIOS)** menunjukkan konfigurasi perangkat. Penyimpanan mengacu ke sistem berkas root. Tanda **--** berarti data tidak tersedia, termasuk tegangan CPU/GPU dan daya GTX 1050 yang belum dilaporkan driver di unit ini. Panel melewati permintaan NVIDIA ketika GPU tertidur.

### Gulir dan navigasi

Di aplikasi, gulir dengan roda mouse atau dua jari di touchpad. Seret garis putih di tepi kanan untuk menggeser isi secara langsung. Klik jalur di atas atau di bawahnya untuk berpindah posisi. Setelah scrollbar mendapat fokus, gunakan Home, End, Page Up, Page Down atau tombol panah. Bagian yang dapat digulir mencakup pengaturan tema, profil skenario, zona, sensor, sinkronisasi, efek, area deteksi, daftar efek Creator dan lini waktu. Pada Warna Adaptif, garis dalam mengatur isi panel warna dan garis luar mengatur seluruh halaman. Di halaman audit, gambar hasil perbandingan bersifat statis.

### Pengaturan Umum lampu

Buka **Perangkat → G531GD → Pencahayaan → Pengaturan**. Sakelar dan daftar pilihan langsung diterapkan. Klik judul **Bangun** atau tanda panah untuk membuka dan melipat rinciannya. Gulir sampai bawah atau lipat bagian ini untuk mencapai **Tidur**.

| Kontrol | Perilaku di G531GD |
|---|---|
| Boot up, Shut down | Satu sakelar untuk animasi lampu saat menyalakan dan mematikan laptop. Pengontrol 1866 memakai satu bit untuk keduanya. |
| Bangun | Sakelar utama saat laptop aktif. Mematikannya mempertahankan pilihan per sumber daya. |
| Keyboard | Mengatur satu zona keyboard, terpisah untuk baterai dan adaptor. |
| Zona Lampu Laptop | Mengatur keenam segmen light bar secara bersamaan, terpisah untuk baterai dan adaptor. Untuk pilihan warna tiap segmen gunakan Aura Creator. |
| Matikan pencahayaan setelahnya | **Never** menonaktifkan pengatur waktu. Pilihan Linux lainnya mulai dari 30 detik hingga 60 menit. Aktivitas berikutnya memulihkan zona sesuai sumber daya aktif. |
| Preferensi Mode Power | Pengatur waktu berlaku pada baterai, adaptor, atau keduanya. |
| Tidur | Mengizinkan animasi saat laptop memasuki kondisi tidur yang didukung firmware. |

Panel memakai properti LedPower milik asusd untuk mengatur Boot up, Shut down, Bangun dan Tidur. Layanan memeriksa kembali pilihan Boot up, Shut down dari `~/.config/ROG-G531GD/boot.json` saat mulai dan ketika asusd dimulai ulang. Sebelum sesi KDE aktif, lampu bergantung pada firmware laptop. Profil per sumber listrik dan waktu tanpa aktivitas disimpan di `~/.config/ROG-G531GD/lighting.json` setelah perubahan pertama. Layanan pengguna menerapkannya kembali setelah pergantian sumber listrik, login, bangun dan perubahan kecerahan, termasuk saat panel ditutup. Pengatur waktu memakai [notifikasi aktivitas Wayland](https://wayland.app/protocols/ext-idle-notify-v1) di KDE. Tidak ada pencatatan ketikan. Pengatur waktu hanya memadamkan lampu. Laptop tetap aktif.

Jika kecerahan kembali ke nol saat login, pemulihan Creator dapat memakai kecerahan yang tersimpan. Menggeser kecerahan ke nol dari panel membatalkan pemulihan. Naikkan kembali kecerahan, periksa **Bangun → Keyboard** dan **Zona Lampu Laptop** untuk sumber daya aktif, lalu pilih lagi profil di **Efek Aura**. Centang perangkat di **Sinkronkan Perangkat** dinonaktifkan. Gunakan **Atur Pencahayaan Perangkat** untuk membuka halaman lampu.

### Efek Aura

Buka **Pencahayaan & Aura Sync → Efek Aura**. **Satu klik pada ikon efek langsung mengubah lampu.** Untuk menjalankan profil tersimpan, pilih namanya di **Efek lanjutan**. Perubahan kontrol efek yang tersedia berlaku langsung. Untuk memadamkan keyboard dan keenam segmen light bar, pilih **Gelap (Mati)**. Pilih efek atau profil lain untuk menyalakannya kembali.

- **Statis**, **Bernapas**, **Berkedip**, **Siklus warna** dan **Pelangi** dapat memakai asusd. Berkedip memakai mode Pulse. Gradien, warna acak dan kecepatan 2 atau 4 dari lima posisi memerlukan panel tetap berjalan.
- **Malam berbintang** mengatur bintang per zona. **Cerdas** mengikuti persentase beban CPU dengan dua penanda ambang.
- **Musik** dan **Imersi** membaca keluaran stereo melalui `parec`. Mikrofon tidak dipakai dan suara tidak disimpan. Musik menggunakan pola Air Terjun. Imersi mengikuti perbedaan level kiri dan kanan.
- **Warna Adaptif** memerlukan pemilihan layar atau jendela di dialog izin berbagi KDE. **Sesuaikan** mengatur area pengukuran. Mode cermin membagi area menjadi enam bagian horizontal. Mode rata-rata menyamakan warna ketujuh zona. GStreamer mengolah gambar di memori dan meneruskan nilai RGB.
- **Pencahayaan Aura AI** berwarna abu-abu. Efek lokal mengikuti data referensi Windows dan dapat berbeda dari algoritme ASUS.

### Aura Creator

Buka **Pencahayaan & Aura Sync → Efek Aura → Aura Creator** atau **Perangkat → G531GD → Pencahayaan → Aura Creator**. Di menu KDE, klik kanan **ROG G531GD Control** dan pilih **Buka Aura Creator**.

**Untuk kembali ke Efek Aura**, klik **×** di Aura Creator atau tekan **Alt+←**. **Esc** juga bisa dipakai. Jika sedang layar penuh, tekan **Esc** sekali untuk keluar dari layar penuh dan sekali lagi untuk kembali. Lampu yang sedang diputar tetap berjalan.

1. **Baru** membuka draf kosong. Memilih nama profil tersimpan di kanan atas Aura Creator atau di **Efek Aura → Efek lanjutan** langsung memutar profil pada laptop. **POLICE** mengandung kilatan merah dan biru.
2. Klik keyboard atau segmen light bar pada gambar laptop. Gunakan **Ctrl+klik** atau seret kotak seleksi untuk memilih beberapa zona. Klik **Atur sbg layer**, lalu seret efek dari kiri ke baris baru.
3. Geser blok untuk mengubah waktu mulai dan tarik tepinya untuk mengatur durasi. Klik blok untuk mengatur warna, kecepatan dan arah bila didukung. Ikon mata mengatur visibilitas layer dan pensil mengubah namanya pada baris yang bisa disunting.
4. Gunakan **Ctrl+C**, **Ctrl+V** dan **Delete** pada blok. **Ctrl+Z** membatalkan perubahan dan **Ctrl+Y** mengulanginya. **Susun perangkat** menggeser gambar laptop. **Ctrl+gulir** mengubah skalanya.
5. **Putar** dan **Jeda** mengatur pratinjau di layar. Menggeser penanda waktu, menyunting draf atau meninggalkan editor tidak menghentikan profil aktif. Jeda pratinjau sebelum menyunting.
6. **Smpn & terapkan** menyimpan dan langsung memainkan profil pada keyboard dan enam zona light bar. Jika aplikasi meminta nama salinan, beri nama baru. Profil **yt** mempertahankan namanya. Menu **⋯** menyediakan **Simpan salinan**, impor dan ekspor JSON lokal G531GD. Impor proyek asli ASUS belum tersedia.

**Warna keyboard yt.** Pilih **yt** di editor, klik keyboard pada gambar laptop lalu klik kotak warna di kanan. Saat yt aktif, keyboard mengikuti pilihan sementara. **Batal** mengembalikan warna sebelumnya. **OK** menyimpan warna di laptop ini secara terpisah dari proyek. Keenam segmen light bar tetap mengikuti pola masing-masing. Warna dasar Windows adalah `#FF00FF`. Hasil fisik dapat berbeda karena karakter LED dan bahan penyebar cahaya.

**Audio yt.** Pilih **yt → ⋯ → Ikuti audio keluaran** agar lampu mengikuti level stereo selama yt berjalan, termasuk saat login KDE. Pilih **Berhenti mengikuti audio keluaran** untuk menonaktifkannya. Panel hanya membaca keluaran audio dan tidak menyimpan suara. Tanpa monitor audio, efek tetap bergerak mengikuti waktu. Salinan dengan nama lain tidak otomatis memakai audio.

**Pemulihan saat login** memakai profil terakhir yang berhasil diputar, tersimpan dalam `~/.config/ROG-G531GD/Control.ini`. Minimalkan jendela untuk membiarkannya berjalan. Keluar dari aplikasi mengakhiri pemutaran saat ini dan mempertahankan pilihan untuk login berikutnya. Memilih efek pengganti di Efek Aura atau mengatur kecerahan ke nol dari panel membatalkan pemulihan profil tersebut.

**Data referensi.** Profil yt memakai kurva dari `src/assets/windows/yt-program.json`, 16 titik sunting dan target 40 pembaruan per detik. Profil **1** dan **SaveFile** menggunakan interpolasi sampel warna. **POLICE** mempertahankan pergantian tajamnya. Panel menggunakan pemetaan `SingleZone` dan `Lightbar*` melalui `DirectAddressingRaw` pada asusd 6.3.2. Pengujian fisik G531GD mengonfirmasi satu zona keyboard dan enam zona light bar dengan urutan uji merah, jingga, hijau, sian, biru dan magenta dari kiri.

### Tampilan dan kontrol

Peluncur **ROG G531GD Control** membuka tema Edition 20. Ini panel Linux lokal dengan tampilan yang mengikuti [referensi ASUS](https://rog.asus.com/us/content/rog-edition-20/). Aplikasi Windows Armoury Crate tidak diperlukan. Tekan tombol menu di kiri atas untuk membuka atau melipat bilah samping. Klik dua kali bilah judul untuk memperbesar jendela. Gunakan Esc untuk kembali ke Home. Klik kanan peluncur lalu pilih **Panel klasik** untuk membuka versi awal. Pilihan ini berlaku untuk sesi tersebut.

- **Beranda** menampilkan data G531GD. Skala kipas 0–8.000 RPM hanya mengatur panjang bilah. Klik **Lihat Semua** lalu gambar G531GD untuk mengakses pengaturan perangkat.
- **Perangkat → G531GD** membuka Konfigurasi Sistem, Memori, Performa GPU, Pencahayaan dan Monitor Sumber Daya. Lihat rincian RAM di **Memori**. Pada monitor, centang sensor yang akan digambar. Garis kosong berarti sensor belum memiliki data.
- **Perangkat → G531GD → Pencahayaan** langsung menerapkan efek dasar, warna, kecepatan dan kecerahan. Buka **Pengaturan** untuk mengatur lampu saat boot, aktif dan tidur.
- **Perpustakaan Game** menampilkan aplikasi desktop setelah **Temukan dan Cantumkan Game** ditekan. Gunakan **Semua aplikasi** untuk memperluas pencarian. Klik **Mainkan** atau klik dua kali aplikasi untuk menjalankannya.
- **Profil Skenario** mengaitkan satu profil lokal dengan satu aplikasi. Klik **Lihat Opsi**, pilih aplikasi dan beri nama profil. Pilih mode baterai, mode adaptor dan efek Aura. **Tetap** mempertahankan pilihan aktif. **Simpan** menyimpan profil. **Terapkan & Simpan** langsung menerapkannya. Ikon profil di kanan atas membuka daftar profil tersimpan.
- **Mainkan** menerapkan profil berdasarkan sumber listrik saat itu. Sakelar **Efek Pencahayaan Dalam Game** mengatur apakah efek Aura dari profil ikut diterapkan. Perubahan bertahan sesudah aplikasi keluar atau jika peluncuran gagal.
- **Pengaturan → Umum** menyimpan halaman awal dan tema. Tema awalnya ROG 20th. **Tentang** menampilkan versi aplikasi, model dan versi BIOS. Tombol bantuan di Aura Creator menampilkan panduan di dalam aplikasi.

- Sebagian ikon dan contoh tema dirender dari bagian gambar resmi [Home laptop](https://dlcdnwebimgs.asus.com/files/media/202605/3c67630a-cb61-422c-80a7-72835a6a2c21/v2/img/ac/06-laptop-homepage.png) dan [General Settings](https://dlcdnwebimgs.asus.com/files/media/202605/3c67630a-cb61-422c-80a7-72835a6a2c21/v2/img/ac/01-general-settings.png). [Font ROG](https://dlcdnwebimgs.asus.com/files/media/202605/3c67630a-cb61-422c-80a7-72835a6a2c21/v2/fonts/ROGFonts-Regular_ES.ttf), [gambar G531](https://dlcdnwebimgs.asus.com/gain/860FD9DC-4685-44CA-938A-35158CA8ACF8/w605/h445) dan [keyboard](https://dlcdnimgs.asus.com/websites/global/products/dHG1k120juBLKLYn/img/aura/nb2.png) berasal dari ASUS. Aset berada di folder assets untuk pemakaian lokal. Grafik sensor dan tata letak digambar dengan Qt. Latar ROG 20th, ikon mode, ikon efek, logo Creator, tangkapan layar dan sampel warna berasal dari folder referensi Windows milik pengguna. Skrip lokal `import_reference.py` memakai FFmpeg saat mengukur warna sudut dan menyalin pilihan aset ke `assets/windows/`. Aset dipakai secara lokal. Tidak ada program Windows yang diperlukan.
- Dari folder sumber, jalankan `./install.sh --theme-only` untuk memperbarui antarmuka tanpa memulai ulang layanan RGB.

## Panel klasik

Klik kanan **ROG G531GD Control** di menu KDE dan pilih **Panel klasik**. Petunjuk di bagian ini hanya berlaku untuk panel klasik. Tombol **ROG Control Center ↗** membuka aplikasi asli.

- **Monitor** menampilkan penggunaan CPU, GPU dan RAM, suhu CPU dan GPU, VRAM, frekuensi CPU 0, serta RPM kedua kipas. Grafik terisi selama tab terlihat. Profil Quiet, Balanced dan Performance mengikuti dukungan firmware. Pengaturan kurva kipas manual tidak tersedia melalui asusd di unit ini.
- **Aura RGB** menyediakan pilihan efek yang dibaca dari asusd. Klik kode warna untuk membuka pemilih warna. Klik **Terapkan efek** untuk menerapkan efek ke seluruh keyboard. Kecerahan langsung berubah. Tombol **Ikuti keyboard** mengaktifkan atau menonaktifkan light bar pada sumber listrik saat ini. Klik **Sinkronkan ulang** bila light bar tidak mengikuti keyboard. Saat kecerahan nol, naikkan dahulu.
- **Daya dan layar** menyediakan batas pengisian 20 hingga 100 persen. Tombol 60%, 80% dan 100% mengisi angka sebelum Anda menekan **Simpan batas**. Pilih **Tetap** bila pergantian sumber listrik tidak perlu mengganti profil. Pengaturan suara boot dan panel overdrive langsung diterapkan.
