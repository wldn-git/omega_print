========================================================================
INFORMASI RILIS PERANGKAT LUNAK
OMEGA MX - BATCH PRINTING & QC SYSTEM (Versi 6.8 Release)
========================================================================

Terima kasih telah memilih solusi otomasi industri dari PT SMARTEK SISTEM INOVASI.

1. DESKRIPSI SISTEM
Omega MX System adalah aplikasi HMI (Human Machine Interface) industri yang
dirancang khusus untuk mengelola produksi Batch Printing menggunakan
Thermal Inkjet Omega MX, terintegrasi langsung dengan Dual Scanner Keyence (QC Judgement),
dan sistem Modbus I/O (Pusher Rejection, Interlock, & Tower Lamp).

2. FITUR UNGGULAN DI VERSI 6.8 (UPDATE 2026)
- [NEW v6.8] REUSE Kupon UNUSED: Kupon berstatus UNUSED yang terdeteksi saat upload dapat dipilih (termasuk tombol Select All UNUSED) dan digunakan kembali ke antrean master dengan otorisasi Admin/Developer tanpa menghapus arsip laporan Excel lama.
- [NEW v6.7] Standarisasi Terminologi PASS / FAIL / UNUSED: Penyeragaman istilah QC di seluruh GUI, Web Analytics Dashboard (Port 5022), Report Excel, CSV, dan API dengan migrasi otomatis data historis lama.
- [NEW v6.7] Format Excel 8 Kolom Upload & 11 Kolom Export: Mendukung PO & Remark opsional (nullable), Batch bertipe INTEGER, Tanggal Generate, serta pengisian otomatis Tanggal Packing per kardus (DD-MM-YYYY HH:MM:SS, kosong untuk UNUSED).
- [NEW v6.7] Koneksi Printer Praktis & Stabil + Logging TX/RX: Penggunaan TCP Hard RST (SO_LINGER=0), timeout 4.0s, cool-down reconnect 1.0s, serta pencatatan komunikasi TX/RX printer di Activity Logs.
- [NEW v6.6] Otorisasi Supervisor/Admin (Four-Eyes Principle): Seluruh popup anomali, alarm hardware, 3x FAIL, dan validasi data memerlukan otorisasi akun Admin atau Developer saat dioperasikan Operator.
- [NEW v6.5] Buffer-3 Conveyor Sync & Auto-Start Printer: Sinkronisasi antrean transit 3 kardus, Write-Ahead Session Journaling, dan Auto-Stop Recovery saat mati listrik.
- [CORE] Bilingual Support (Indonesia & English), Web Analytics Dashboard (Port 5022), Modbus TCP/RTU Interlock, dan Automatic FAIL Captures Retention (60 hari).

3. KEBUTUHAN SISTEM & INSTALASI
- OS: Windows 10 / 11 (64-bit).
- Kebutuhan Jaringan: Kabel LAN (TCP/IP) terhubung ke Printer (Port 6008) dan Scanner (Port 9004), serta jaringan PLC/Modbus (Port 502).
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

Selamat menggunakan Omega MX System V6.8!
