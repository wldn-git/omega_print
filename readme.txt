========================================================================
INFORMASI RILIS PERANGKAT LUNAK
OMEGA MX - BATCH PRINTING & QC SYSTEM (Versi 9.1 Release)
========================================================================

Terima kasih telah memilih solusi otomasi industri dari PT SMARTEK SISTEM INOVASI.

1. DESKRIPSI SISTEM
Omega MX System adalah aplikasi HMI (Human Machine Interface) industri yang
dirancang khusus untuk mengelola produksi Batch Printing menggunakan
Thermal Inkjet Omega MX, terintegrasi langsung dengan Dual Scanner Keyence (QC Judgement),
API Petani App (Printer Benderang), dan sistem Modbus I/O (Pusher Rejection, Interlock, & Tower Lamp).

2. FITUR UNGGULAN DI VERSI 9.1 (UPDATE 2026)
- [NEW v9.1] Penyetaraan Interlock & Deteksi Disconnect PLC / Modbus I/O: Koneksi PLC / Modbus I/O kini memiliki perlindungan setara dengan Printer & Scanner — meliputi deteksi aktivitas polling PLC real-time pada mode Modbus TCP Server (anti 'palsu hijau' saat kabel PLC dicabut), indikator sidebar merah saat offline, popup alarm merah 'PERINGATAN: KONEKSI PERANGKAT TERPUTUS — PLC / Modbus I/O' lengkap dengan auto-PAUSE saat cetak berjalan & auto-dismiss saat pulih, serta pre-flight interlock pada tombol MULAI CETAK dan LANJUT (RESUME).
- [NEW v9.0] Upgrade Penuh API Klien Benderang v2: Autentikasi API Petani App kini menggunakan header resmi v2 (X-Client-Key & X-Client-Secret) dengan dukungan kompatibilitas mundur terhadap file config.json lama, serta penanganan khusus kode error v2 HTTP 403 CLIENT_INACTIVE (klien nonaktif) dan SCOPE_DENIED (izin cetak tidak aktif).
- [NEW v9.0] Daftar Pilih Batch 30 Hari Terakhir (POST /api/printer/qr-file): Dialog 'Tarik Data Batch (API Petani App)' kini otomatis memuat daftar batch aktif 30 hari terakhir dari server lengkap dengan kolom Kode Batch, Material, Tanggal Generate, dan Total EPG, tombol Muat Ulang Daftar, pencarian/filter cepat saat mengetik, klik-untuk-memilih, dan klik-ganda untuk langsung menarik kupon, sambil tetap mempertahankan input manual batch_code.
- [NEW v9.0] Uji Koneksi API v2 Bersih (HTTP 200 OK): Tombol 'Uji Koneksi API Petani App' di Tab Koneksi kini memverifikasi URL, kredensial X-Client-Key/X-Client-Secret, status aktif klien, dan izin scope cetak secara bersih via POST /api/printer/qr-file (HTTP 200 OK beserta jumlah batch 30 hari terakhir).
- [NEW v8.5] Interlock Scanner Saat Non-RUNNING: Nilai dari Scanner Keyence (dan watchdog sensor DI 1) kini hanya diterima untuk judgement QC saat sistem benar-benar RUNNING aktif. Saat status PAUSE, READY, STOP, ALARM, RESYNC, atau RECONNECT, monitor Tab Koneksi tetap ter-update untuk tes teknisi, namun data diabaikan dari antrean cetak dan buffer pairing dibersihkan agar senggolan sensor tidak pernah menggeser sequence maupun memicu O0/O6.
- [NEW v8.5] Sinyal Modbus PASS pada Coil O6 (00007) dengan Setting PASS Pulse (ms): Setiap kardus berstatus PASS kini langsung menembakkan pulsa ke Modbus Coil O6 (00007) seketika tanpa dipengaruhi Pusher Delay, menggunakan durasi terpisah 'PASS Pulse (ms)' (default 800 ms, tersimpan di config.json), dilengkapi tombol 'Uji PASS Signal (DO 6)' dan LED hijau [O6] di Tab Koneksi.
- [FIX v8.4] Perbaikan Layout Modal Popup Anti-Terpotong (DPI 125%/150%): Seluruh dialog modal (Otorisasi Supervisor/Admin, Tarik Data Batch API Petani App, Modal Reconnect Printer, Pilihan Checkpoint, Alarm Hardware, Ubah Password, Finalisasi, & Sinkronisasi) kini me-pack bar tombol footer sebelum konten body serta memakai auto-fit tinggi dinamis sehingga tombol aksi tidak pernah tergencet atau terpotong pada semua skala tampilan Windows.
- [NEW v8.4] Sticky Save Bar & Hardening Penyimpanan Konfigurasi: Menambahkan Sticky Save Bar 'Simpan Semua Konfigurasi' yang selalu terlihat di bagian atas Tab Koneksi lengkap dengan badge indikator live ('Ada perubahan belum disimpan' vs 'Tersimpan (HH:MM:SS)'), tombol Simpan langsung di section Dual Scanner (Scan Pairing) & Modbus I/O (Pusher Delay/Pulse), serta sanitasi & isolasi error per-field pada load/save config.json agar Scan Pairing dan Pusher Pulse tidak pernah balik ke default saat restart.
- [NEW v8.3] Ketahanan Hitungan 3x FAILED Lintas PAUSE/RESUME & Checkpoint Recovery: Counter FAILED beruntun (< 3) beserta status MISMATCH tetap dipertahankan saat operator melakukan PAUSE -> RESUME manual maupun saat melanjutkan batch pasca mati listrik (Checkpoint Resume), sehingga skenario FAILED #1 -> FAILED #2 -> PAUSE -> RESUME -> FAILED #3 tetap wajib memicu alarm 3x FAILED (Coil O5). Counter hanya direset saat ada kardus PASS, validasi popup 3x FAILED selesai, Sinkronisasi Printer / koreksi antrean, atau mulai batch baru.
- [NEW v8.3] Penanganan Rapi 3x FAILED pada Kupon Terakhir Batch: Jika 3x FAILED terjadi tepat pada kupon terakhir batch, sistem menahan Finalisasi Batch selama alarm O5 aktif dan menampilkan popup inspeksi fisik 3 kardus terakhir (tanpa menawarkan Resync/RESUME), lalu melepas O5 dan menjalankan Finalisasi Batch secara berurutan setelah otorisasi Admin.
- [NEW v8.2] Checkpoint Recovery & Resume Pasca Mati Listrik / Crash: Saat aplikasi menyala kembali setelah mati listrik atau tertutup mendadak, popup pilihan checkpoint memungkinkan operator langsung memilih 'Lanjutkan Batch (Resume Checkpoint)' untuk memulihkan tampilan halaman Cetak QR persis sebelum off (riwayat judgment TERAKHIR, TOTAL PASS/FAILED, progress %, dan kupon lanjutan #N+1) tanpa upload ulang, atau 'Tutup Batch & Jadikan UNUSED (Auto-Stop)' berotorisasi Admin.
- [NEW v8.2] Modal Blocking Auto-Reconnect Printer & Auto-Resync Buffer: Ketika printer Omega MX terputus / sedang restart di tengah batch maupun saat melanjutkan checkpoint, muncul modal popup blocking dengan animasi loading berjalan hingga printer kembali online (sekitar ~1 menit), dilanjutkan auto-resync 3 buffer MFD terdepan (STOP -> RESET|2 -> CLR -> 3 MFD) dalam posisi PAUSE siap RESUME (disertai opsi darurat Force Stop Admin).
- [FIX v8.2] Pembersihan Master Antrean pada Sesi Terhenti (Auto-Stop): Menutup sesi batch yang terhenti mendadak via Auto-Stop kini otomatis menghapus batch tersebut dari master_queue.csv secara tuntas (termasuk batch tanpa nomor PO dan PO tambahan Live Append).
- [NEW v8.1] Pemisahan Sinyal Modbus 3x FAILED Berturut-turut di Coil O5 (00006): Sinyal latch khusus 3x FAILED terpisah dari O1 (Fault) sampai popup validasi diselesaikan.
- [NEW v8.1] Penyederhanaan Konektivitas API: Menghapus panel & hook API Sistem Utama (ERP/MES) yang tidak digunakan agar fokus penuh pada integrasi API Petani App (Printer Benderang) dan Web Analytics Dashboard (Port 5022).
- [NEW v8.0] Integrasi API Petani App (Printer Benderang): Tombol oranye 'Pilih Berkas (API Petani App)' di Tab Upload untuk tarik kupon per batch (POST /api/printer/coupon), konfigurasi kredensial X-Printer-Key & X-Printer-Secret di Tab Koneksi, serta auto-sync hasil kupon (PASS/FAILED/UNUSED) ke POST /api/printer/result pada setiap penutupan batch (Selesai Normal, Force Stop, maupun Auto-Stop Crash Recovery) lengkap dengan tombol Kirim Ulang.
- [NEW v8.0] Standarisasi Status PASS / FAILED / UNUSED: Penyeragaman istilah FAILED di seluruh GUI, Excel/CSV report, Web Analytics Dashboard (Port 5022), dan API dengan migrasi otomatis riwayat lama (Total_NG / Total_FAIL -> Total_FAILED).
- [NEW v7.1] Penanganan 3x FAILED Cerdas (MISMATCH vs Non-MISMATCH): Pemisahan alur sinkronisasi buffer printer (STOP -> RESET|2 -> CLR -> 3 MFD terdepan, START saat RESUME) untuk kasus MISMATCH vs peringatan cek tinta/head untuk non-mismatch, serta tombol simulasi terpisah FAILED (NO READ) & FAILED (MISMATCH).
- [NEW v7.0] Live Batch Append (Hot Top-Up): Upload kupon baru atau REUSE UNUSED dengan nomor batch yang sama saat batch sedang berjalan otomatis ditambahkan ke antrean cetak aktif secara real-time.
- [NEW v6.9] Searchable Batch Combobox & Arsip Riwayat Invalid: Pencarian cepat nomor batch di Tab Cetak QR serta arsip read-only riwayat baris ditolak saat upload.
- [NEW v6.8] REUSE Kupon UNUSED: Kupon berstatus UNUSED dapat dipilih dan digunakan kembali ke antrean master dengan otorisasi Admin/Developer tanpa menghapus arsip laporan Excel lama.
- [CORE] Bilingual Support (Indonesia & English), Web Analytics Dashboard (Port 5022), Modbus TCP/RTU Interlock, Write-Ahead Session Journaling, dan Automatic FAILED Captures Retention (60 hari).

3. KEBUTUHAN SISTEM & INSTALASI
- OS: Windows 10 / 11 (64-bit).
- Kebutuhan Jaringan: Kabel LAN (TCP/IP) terhubung ke Printer (Port 6008) dan Scanner (Port 9004), jaringan PLC/Modbus (Port 502), serta akses HTTPS ke API Petani App (jika digunakan).
- Hak Akses: Administrator (Run as Administrator).
- Serial Number Instalasi: SMARTEK-2026-OMEGA

4. AKUN DEFAULT SISTEM
- Administrator : admin / admin123
- Operator      : operator / operator123
- Developer     : developer / smartek2026

5. DUKUNGAN TEKNIS (SUPPORT)
Developer  : WLDN & Tim Otomasi
Perusahaan : PT SMARTEK SISTEM INOVASI
Website    : http://www.smartek.co.id/

Selamat menggunakan Omega MX System V9.1!
