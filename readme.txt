========================================================================
INFORMASI RILIS PERANGKAT LUNAK
OMEGA MX - BATCH PRINTING & QC SYSTEM (Versi 8.1 Release)
========================================================================

Terima kasih telah memilih solusi otomasi industri dari PT SMARTEK SISTEM INOVASI.

1. DESKRIPSI SISTEM
Omega MX System adalah aplikasi HMI (Human Machine Interface) industri yang
dirancang khusus untuk mengelola produksi Batch Printing menggunakan
Thermal Inkjet Omega MX, terintegrasi langsung dengan Dual Scanner Keyence (QC Judgement),
API Petani App (Printer Benderang), dan sistem Modbus I/O (Pusher Rejection, Interlock, & Tower Lamp).

2. FITUR UNGGULAN DI VERSI 8.1 (UPDATE 2026)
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

Selamat menggunakan Omega MX System V8.1!
