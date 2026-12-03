# i18n.py
"""
Modul Internasionalisasi (i18n) Dwibahasa (Bahasa Indonesia & English)
untuk Omega MX Batch Printing & Dual-QC System v2.0.
Mendukung pergantian bahasa secara real-time (on-the-fly) di GUI Tkinter, Dialog, dan Web Analytics.
"""

import os
import sys
import json

TRANSLATIONS = {
    "id": {
        # --- App & Header ---
        "app_title_base": "Omega MX - Sistem Cetak Batch & QC Ganda (v2.0 API Ready)",
        "app_title_admin": "Omega MX - Sistem Cetak Batch & QC [ADMINISTRATOR - {name}]",
        "app_title_operator": "Omega MX - Sistem Cetak Batch & QC [OPERATOR - {name}]",
        "header_subtitle": " | Sistem Cetak Batch & QC Ganda (v2.0)",
        "status_ready": "SIAP",
        "status_running": "BERJALAN",
        "status_paused": "DIJEDA",
        "status_stopped": "BERHENTI",
        "status_alarm": "BAHAYA / ALARM",
        "status_finalizing": "FINALISASI",
        "badge_admin": "ADMIN: {name}",
        "badge_operator": "OPERATOR: {name}",
        "badge_developer": "DEVELOPER: {name}",
        "app_title_developer": "Omega MX - Batch Print & QC System [DEVELOPER - {name}]",
        "badge_developer": "DEVELOPER: {name}",
        "app_title_developer": "Omega MX - Sistem Cetak Batch & QC [DEVELOPER - {name}]",
        "btn_change_pass": "Ganti Sandi",
        "btn_switch_user": "Ganti Akun",
        "footer_system_ready": "Sistem Siap",
        "footer_user": "Pengguna: {name} ({role})",

        # --- Sidebar Navigation & Hardware ---
        "nav_upload": "Upload File",
        "nav_main": "Cetak QR",
        "nav_history": "Riwayat Cetak",
        "nav_conn": "Koneksi",
        "nav_logs": "Log Aktivitas",
        "nav_master": "Pengaturan Master",
        "hw_status_header": "STATUS PERANGKAT",
        "hw_printer": "Printer Omega",
        "hw_scanner_a": "Scanner Sisi A",
        "hw_scanner_b": "Scanner Sisi B",
        "hw_modbus": "Modbus I/O",
        "hw_api": "API Petani App",

        # --- Tab Upload File (Data Master) ---
        "lbl_upload_title": "MANAJEMEN DATA MASTER & ANTREAN UPLOAD",
        "lbl_upload_sub": "Unggah berkas Excel/CSV untuk antrean master, otomatis deduplikasi, dan validasi sebelum cetak.",
        "btn_select_files": "Pilih Berkas (Excel / CSV)",
        "btn_upload_petani_api": "Pilih Berkas (API Petani App)",
        "btn_choose_folder": "Cari di Folder",
        "btn_download_template": "Unduh Template Excel",
        "btn_rejected_history": "Riwayat Invalid",
        "btn_clear_master": "Bersihkan Antrean",
        "lbl_filter_po": "Filter PO:",
        "lbl_filter_batch": "Filter Batch:",
        "lbl_filter_status": "Status:",
        "col_upload_id": "ID",
        "col_upload_time": "Waktu Upload",
        "col_upload_file": "Berkas Sumber",
        "col_upload_sku": "Product SKU",
        "col_upload_coupon": "Coupon Code",
        "col_upload_mat": "Material Code",
        "col_upload_po": "PO",
        "col_upload_batch": "Batch",
        "col_upload_status": "Status",
        "dlg_upload_summary_title": "Ringkasan Validasi Data Master",
        "card_total_loaded": "DIMUAT",
        "card_valid_count": "SAH",
        "card_invalid_count": "TIDAK SAH",
        "btn_export_rejected_csv": "Unduh CSV Ditolak",
        "msg_upload_success": "Data yang sah berhasil dimasukkan ke antrean master cetak.",
        "col_rejected_row": "Baris",
        "col_rejected_file": "Berkas",
        "col_rejected_hist_status": "Status Riwayat",
        "col_rejected_reason": "Penyebab Ditolak",
        "lbl_rejection_list_title": "Daftar Baris Tidak Sah (Ditolak):",
        "lbl_rejection_detail_title": "Rincian Alasan Penolakan:",
        "lbl_rejection_detail_prompt": "Pilih salah satu baris di atas untuk melihat rincian alasan penolakan secara lengkap.",
        "col_rejected_select": "Pilih",
        "btn_select_all_unused": "Pilih Semua UNUSED ({count})",
        "btn_deselect_all_unused": "Batal Pilih UNUSED ({count})",
        "btn_reuse_unused": "REUSE UNUSED ({count})",
        "confirm_reuse_title": "Konfirmasi REUSE Kupon UNUSED",
        "confirm_reuse_body": "Anda akan menggunakan ulang (REUSE) {count} kupon berstatus UNUSED ke antrean master cetak.\n\nKunci riwayat duplikasi UNUSED untuk kupon terpilih akan dilepas (arsip laporan Excel lama tetap utuh).\n\nApakah kupon ini benar-benar ingin di-REUSE?",
        "msg_reuse_success_title": "REUSE Berhasil",
        "msg_reuse_success_body": "{count} kupon UNUSED berhasil di-REUSE dan dimasukkan ke antrean master cetak (READY).",
        "msg_live_append_banner": "LIVE APPEND: +{count} kupon otomatis ditambahkan ke Batch {batch} yang sedang berjalan -> Total {total}",
        "msg_reuse_live_append_suffix": "\n\n+{count} kupon otomatis ditambahkan ke Batch {batch} yang sedang berjalan -> Total {total}.",
        "dlg_rejected_history_title": "Riwayat Upload Data Invalid",
        "dlg_rejected_history_sub": "Arsip otomatis baris invalid hasil upload (Retensi: {days} Hari | Mode Baca Saja)",
        "lbl_rej_search": "Cari File / Kupon:",
        "btn_rej_search": "Cari",
        "btn_rej_clear_search": "Reset",
        "lbl_rej_sessions": "Daftar Sesi Upload dengan Data Invalid:",
        "lbl_rej_details_tbl": "Detail Baris Ditolak pada Sesi Terpilih:",
        "col_rej_hist_time": "Waktu Upload",
        "col_rej_hist_user": "Pengguna",
        "col_rej_hist_files": "Berkas Sumber",
        "col_rej_hist_loaded": "Dimuat",
        "col_rej_hist_valid": "Sah",
        "col_rej_hist_invalid": "Invalid",
        "col_rej_hist_reused": "Reused",
        "msg_rej_hist_empty": "Belum ada riwayat upload invalid dalam periode retensi ({days} hari).",
        "msg_rej_hist_all_reused": "Seluruh kupon invalid pada sesi ini sudah di-REUSE.",
        "btn_close": "Tutup",
        "dlg_petani_api_title": "Tarik Data Batch (API Petani App)",
        "dlg_petani_api_sub": "Ambil daftar kupon menunggu cetak dari server Petani NK berdasarkan kode batch.",
        "lbl_petani_batch_code": "Kode Batch (batch_code):",
        "btn_petani_fetch": "Ambil Data Batch",
        "btn_petani_fetching": "Mengambil Data...",
        "btn_retry_petani_sync": "Kirim Ulang API Petani App",
        "conn_petani_api_group": "Integrasi API Petani App (Printer Benderang)",
        "lbl_petani_base_url": "Base URL Petani App:",
        "lbl_petani_key": "X-Printer-Key:",
        "lbl_petani_secret": "X-Printer-Secret:",
        "btn_test_petani_api": "Uji Koneksi API Petani App",

        # --- Tab 1: Operasi Cetak (Main / Cetak QR) ---
        "lbl_select_batch_po": "PILIH BATCH & PO PRODUKSI",
        "lbl_po_selector": "Nomor PO:",
        "lbl_batch_selector": "Nomor Batch:",
        "lbl_batch_stat_ready": "Antrean Siap: {count}",
        "lbl_batch_stat_ok": "Total PASS: {count}",
        "lbl_batch_stat_ng": "Total FAILED: {count}",
        "lbl_batch_stat_unused": "Total UNUSED: {count}",
        "btn_filter_all": "SEMUA",
        "btn_filter_ok": "PASS",
        "btn_filter_ng": "FAILED",
        "btn_refresh": "Segarkan",
        "btn_init_batch": "Kirim Batch",
        "btn_download_report": "Unduh Laporan",
        "btn_load_new_batch": "Muat Batch Baru",
        "confirm_init_batch_title": "Konfirmasi Kirim Batch",
        "confirm_init_batch_body": "Apakah Anda yakin akan mengirim Batch: {batch} (PO: {po}) dengan total {count} kupon siap cetak?",
        "lbl_batch_ready_count": "Ditemukan {count} data siap cetak (SKU: {sku})",
        "lbl_batch_not_found": "Batch '{batch}' tidak ditemukan",
        "lbl_prompt_select_batch": "Silakan pilih PO dan Batch terlebih dahulu",
        "msg_batch_completed_interactive_title": "PRODUKSI SELESAI",
        "msg_batch_completed_interactive_body": "Seluruh {total} produk pada Batch: {batch} (PO: {po}) sudah selesai diproses.\n\nTotal PASS: {ok}\nTotal FAILED: {ng}\n\nLaporan telah disimpan ke direktori history. Silakan unduh laporan atau muat batch berikutnya.",
        "msg_recovery_dialog_title": "PEMULIHAN SISTEM (AUTO-STOP)",
        "msg_recovery_desc": "Terdeteksi sesi produksi sebelumnya terhenti mendadak (Mati Listrik/Crash). Sistem telah melakukan AUTO-STOP otomatis sesuai prosedur keselamatan:",
        "msg_recovery_saved": "Laporan Excel resmi telah disimpan di folder Riwayat dan batch telah ditutup dengan aman.",
        "col_hist_time": "Waktu",
        "status_waiting": "MENUNGGU",
        "status_printing": "SEDANG CETAK",
        "st_unused": "UNUSED",
        "confirm_stop_batch_title": "Hentikan & Tutup Batch",
        "confirm_stop_batch_body": "Apakah Anda yakin ingin MENGHENTIKAN dan MENUTUP batch ini?\n\nSisa kupon yang belum tercetak ({count} item) akan ditandai sebagai 'UNUSED' dan laporan batch akan disimpan.",
        "msg_batch_completed_title": "PRODUKSI SELESAI",
        "msg_batch_completed_body": "Seluruh kupon pada PO: {po} | Batch: {batch} telah selesai diproses.\n\nTotal PASS: {ok}\nTotal FAILED: {ng}\n\nLaporan tersimpan di: {path}",
        "no_ready_coupons_title": "Tidak Ada Antrean Siap Cetak",
        "no_ready_coupons_body": "Tidak ditemukan kupon berstatus 'READY' pada PO: {po} | Batch: {batch}.\nSilakan pilih PO/Batch lain atau muat berkas data baru.",

        # --- Tab 1: Operasi Cetak (Main) ---
        "lbl_data_source": "Sumber Data",
        "btn_select_file": "Pilih Berkas",
        "btn_fetch_api": "Tarik API",
        "lbl_no_file": "Belum ada data dipilih",
        "btn_apply": "Terapkan",
        "btn_web_analytics": "Analisis Web",
        "col_no": "No.",
        "col_sku": "Product SKU",
        "col_qr": "Coupon QR",
        "col_matl": "Material Code",
        "col_status": "Status",
        "lbl_batch_progress": "Progres Batch",
        "gauge_progress": "PROGRES",
        "gauge_boxes_done": "Kardus Selesai",
        "gauge_remaining": "Sisa: {rem}",
        "lbl_total_ok": "TOTAL PASS",
        "lbl_total_ng": "TOTAL FAILED",
        "lbl_conveyor_queue": "Antrean Konveyor",
        "lbl_in_transit": "In Transit: {count} Box",
        "conv_head_print": "Head Print",
        "conv_dual_scanner": "Dual Scanner",
        "conv_pusher": "Pusher (DO0)",
        "btn_start_batch": "MULAI CETAK (BATCH)",
        "btn_pause": "JEDA",
        "btn_resume": "LANJUT",
        "btn_stop": "BERHENTI",
        "stop_confirm_title": "Konfirmasi Pembatalan Batch (STOP)",
        "stop_confirm_running_msg": (
            "PERINGATAN PEMBATALAN PRODUKSI!\n\n"
            "Tombol STOP berfungsi untuk MEMBATALKAN seluruh proses antrean data "
            "(misalnya jika Anda ingin memuat data Excel baru atau membatalkan produksi).\n"
            "Memori hardware printer dan antrean konveyor akan dibersihkan total.\n\n"
            "Jika hanya ingin BERHENTI SEMENTARA (misal: cek kardus/konveyor), "
            "silakan gunakan tombol PAUSE agar antrean data tidak terhapus!\n\n"
            "Apakah Anda yakin ingin MENGHENTIKAN & MEMBATALKAN batch ini?"
        ),
        "stop_confirm_ready_has_data": (
            "Sistem saat ini dalam posisi Siap Cetak (READY).\n\n"
            "Tombol STOP berfungsi untuk membatalkan proses data. Apakah Anda yakin ingin "
            "mengosongkan antrean data yang sudah dimuat ({filename}) agar dapat memuat file Excel baru?\n\n"
            "Catatan: Jika saat proses cetak berjalan Anda hanya ingin berhenti sementara, gunakan tombol PAUSE."
        ),
        "stop_info_ready_empty": (
            "Sistem dalam posisi Siap Cetak (READY) dan antrean tabel masih kosong.\n\n"
            "Tombol STOP digunakan untuk membatalkan seluruh proses data (misal: ingin memuat file Excel baru).\n\n"
            "Catatan: Jika saat proses cetak berjalan Anda ingin berhenti sementara, silakan gunakan tombol PAUSE agar data tidak terhapus."
        ),
        "btn_sim_tools": "Alat Simulasi & Antrean (Developer)",
        "chk_sim_mode": "Mode Simulasi (Tanpa Hardware)",
        "chk_auto_judge": "Auto-Scan QC (Lolos Otomatis)",
        "btn_resync_queue": "Koreksi Antrean (-1)",
        "btn_judge_ok": "JUDGE PASS",
        "btn_judge_ng": "JUDGE FAILED",
        "btn_judge_ng_noread": "FAILED (NO READ)",
        "btn_judge_ng_mismatch": "FAILED (MISMATCH)",
        "card_last_ng": "Last FAILED Capture",
        "ng_no_capture": "Belum ada rekaman FAILED",
        "ng_box_info": "Kardus #{no} ({side})",
        "ng_click_zoom": "Klik gambar untuk melihat resolusi penuh",
        "card_ink_level": "Ink Cartridge Level",
        "lbl_cartridge": "Cartridge",
        "ink_waiting": "Menunggu data printer...",
        "ink_offline": "Printer Terputus",
        "ink_critical": "Tinta Menipis!",
        "ink_updated": "Diperbarui: {time}",

        # --- Alarm Hardware Disconnect (v3.0) ---
        "alarm_hw_title": "PERINGATAN: KONEKSI PERANGKAT TERPUTUS",
        "alarm_hw_subtitle": "Sinyal Koneksi Perangkat Hilang",
        "alarm_hw_desc": "Koneksi jaringan ke perangkat terputus tiba-tiba. Periksa kabel LAN, switch ethernet, dan pastikan daya perangkat aktif.",
        "alarm_hw_detected_at": "Terdeteksi pada: {time}",
        "btn_retry_connect": "Coba Hubungkan Ulang",
        "btn_dismiss_alarm": "Tutup / Abaikan",
        "dev_name_printer": "Printer Omega MX ({ip}:{port})",
        "dev_name_scanner1": "Scanner Keyence Sisi A ({ip}:{port})",
        "dev_name_scanner2": "Scanner Keyence Sisi B ({ip}:{port})",

        # --- File Loading, Checkpoint & Validation Popups ---
        "chk_detected_title": "Checkpoint Produksi Terdeteksi",
        "chk_detected_msg": (
            "Ditemukan sesi produksi yang belum selesai untuk file:\n{filename}\n\n"
            "Progres terakhir: {judged} dari {total} kardus telah selesai diinspeksi.\n"
            "Waktu mulai sesi: {time}\n\n"
            "Apakah Anda ingin MELANJUTKAN (RESUME) dari posisi terakhir?\n\n"
            "- [YES] = Lanjutkan (Data kardus sebelumnya dipulihkan, cetak dilanjutkan mulai sisa kardus)\n"
            "- [NO]  = Reset / Mulai Baru dari awal (Batalkan checkpoint sebelumnya)"
        ),
        "chk_log_resumed": "[CHECKPOINT] Melanjutkan batch: {judged} kardus telah selesai di sesi sebelumnya.",
        "chk_log_cancelled": "[CHECKPOINT] Checkpoint lama dibatalkan oleh operator. Memulai batch dari awal.",
        "load_success_title": "Load Data Sukses",
        "load_scanner_prompt": "Data ({total} baris) berhasil dimuat.\nHubungkan Scanner Keyence (Dual Scanner) sekarang?",
        "load_error_title": "Gagal Memuat Berkas",
        "load_error_msg": "Terjadi kesalahan saat memuat berkas:\n{err}",
        "wo_load_success_title": "Load API Sukses",
        "wo_load_scanner_prompt": "Work Order {wo_id} ({total} item) siap diproduksi.\nHubungkan Scanner Keyence (Dual Scanner) sekarang?",
        "wo_load_error_title": "Gagal Memuat Work Order",
        "wo_load_error_msg": "Error memproses data API:\n{err}",
        "dup_warn_title": "Peringatan Duplikasi Kupon",
        "dup_warn_header": "Ditemukan {total} data kupon duplikat!\n",
        "dup_warn_days": "- {count} kupon pernah dicetak dalam {days} hari terakhir.\n",
        "dup_warn_file": "- {count} kupon duplikat di dalam file ini sendiri.\n",
        "dup_warn_footer": "\nData duplikat telah ditandai (warna merah muda) dan otomatis DILEWATI (tidak dicetak).\nSiap dicetak: {valid} dari {total} baris.",
        "dup_log_done": "[VALIDASI] Selesai: {total} duplikat dilewati ({dup_days} dari {days} hari terakhir, {dup_file} internal file). Siap dicetak: {valid} data.",
        "dup_log_all_unique": "[VALIDASI] Selesai: Semua {total} kupon unik & valid (tidak ada duplikasi dalam {days} hari terakhir).",

        # --- Warm-Up Lock & Machine Initialization ---
        "status_initializing": "MENYIAPKAN ({sec}s)",
        "btn_warming_up": "MENYIAPKAN MESIN ({sec}s)...",
        "log_warmup_start": "-> [WARM-UP] Menstabilkan komunikasi printer & hardware ({sec} detik)... Mohon tunggu.",
        "log_warmup_done": "-> [READY] Printer dan hardware telah stabil. Sistem siap cetak!",
        "warmup_active_title": "Mesin Sedang Menyiapkan Diri",
        "warmup_active_msg": "Printer dan komunikasi hardware sedang distabilkan (tersisa {sec} detik).\nMohon tunggu hingga status menjadi SIAP (READY) sebelum memulai cetak.",

        # --- Table Row Statuses ---
        "st_err_empty_qr": "Error: QR Kosong",
        "st_qc_ok_restored": "QC PASS (Dipulihkan)",
        "st_removed_restored": "Dilepas (Dipulihkan)",
        "st_qc_ng_restored": "QC FAILED (Dipulihkan)",
        "st_dup_days": "Duplikat {days}H ({date})",
        "st_dup_file": "Duplikat File (No.{row})",
        "st_ready_print": "Siap Cetak",
        "st_in_queue": "Antrean Cetak",
        "st_qc_ok": "QC PASS",
        "st_qc_ng": "QC FAILED",
        "st_removed_manual": "Dilepas Manual",

        # --- Tab 2: Riwayat Cetak (History) ---
        "hist_title": "Daftar Riwayat Cetak Batch",
        "hist_filter_frame": " Filter Tampilan Data ",
        "hist_last_20": "20 Data Terakhir",
        "hist_by_date": "Berdasarkan Tanggal:",
        "hist_date_to": " s/d ",
        "btn_show": "Tampilkan",
        "btn_export_raw_csv": "EKSPOR DATA MENTAH CSV",
        "btn_open_excel": "BUKA BERKAS EXCEL TERPILIH",
        "hcol_start": "Waktu Mulai",
        "hcol_end": "Waktu Selesai",
        "hcol_duration": "Durasi Waktu",
        "hcol_source": "Sumber Data",
        "hcol_total_data": "Total Data",
        "hcol_total_print": "Total Cetak",
        "hcol_total_ok": "Total PASS",
        "hcol_total_ng": "Total FAILED",
        "hcol_unused": "Unused",
        "hcol_report": "Laporan",
        "hcol_ng_level": "Unused",

        # --- Tab 3: Koneksi (Connectivity) ---
        "conn_printer_group": " Konfigurasi Printer Omega MX (TCP/IP) ",
        "btn_test_conn": "Uji Koneksi",
        "btn_save_cfg": "Simpan Konfigurasi",
        "conn_scanner_group": " Konfigurasi Dual Scanner Keyence SR (TCP/IP) ",
        "conn_s1_box": " Scanner 1 (Sisi A - Depan) ",
        "conn_s2_box": " Scanner 2 (Sisi B - Belakang) ",
        "btn_connect_s": "Hubungkan S{id}",
        "btn_disconnect_s": "Putuskan S{id}",
        "lbl_connected": "Terhubung",
        "lbl_disconnected": "Terputus",
        "lbl_scan_result": "Hasil Scan:",
        "lbl_waiting_data": "- Menunggu Data -",
        "btn_connect_both": "Hubungkan Kedua Scanner",
        "btn_disconnect_all": "Putus Semua",
        "lbl_pairing_timeout": "Timeout Pairing (ms):",
        "lbl_scanner_info": "Info: Sisi A & Sisi B wajib COCOK. Jika 1 sisi timeout/beda -> REJECT.",
        "conn_modbus_group": " Sistem Modbus I/O (DI/DO) ",
        "btn_test_modbus_tcp": "Uji Modbus TCP",
        "btn_test_modbus_rtu": "Uji Modbus RTU",
        "btn_start_io": "Mulai Monitor I/O",
        "btn_stop_io": "Hentikan Monitor",
        "btn_test_pusher": "Uji FAILED Signal (DO 0)",
        "btn_test_alarm": "Uji Fault Signal (DO 1)",
        "lbl_pusher_delay": "Tunda Pusher (ms):",
        "lbl_pusher_pulse": "Durasi Dorong (ms):",
        "conn_io_map_group": " Pemetaan Alamat & Deskripsi Sinyal I/O Modbus ",
        "lbl_io_input_hdr": "INPUT (DI / Sensor Fisik Mesin ke PC):",
        "lbl_io_output_hdr": "OUTPUT (DO / Aktuator & Alarm dari PC):",
        "di0_title": "Print Head Sensor",
        "di0_desc": "Deteksi box di area printer",
        "di1_title": "Scanner Sensor",
        "di1_desc": "Deteksi box di area scanner",
        "di2_title": "Pusher Sensor",
        "di2_desc": "Deteksi box yang reject",
        "di3_title": "Emergency",
        "di3_desc": "Deteksi signal dari emergency button (1=E-Stop, 0=Normal/Release)",
        "di4_title": "Stop Signal",
        "di4_desc": "Tombol stop fisik panel (1=Stop Ditekan/Pause, 0=Standby)",
        "di5_title": "Bypass / Manual Mode",
        "di5_desc": "Selector switch (1=Bypass Interlock PC, 0=Auto)",
        "do0_title": "FAILED Signal",
        "do0_desc": "Aktif saat box FAILED (memicu rejector pendorong)",
        "do1_title": "Fault Signal",
        "do1_desc": "Aktif saat disconnect hardware, E-Stop/Interlock, atau Modbus error",
        "do2_title": "Pause Signal",
        "do2_desc": "Aktif saat sistem pause (operator klik pause / interlock error)",
        "do3_title": "Good Signal",
        "do3_desc": "Aktif saat sistem normal dan qc kardus PASS",
        "do4_title": "Heartbeat Server/PC",
        "do4_desc": "Pulsa pengawas hidup PC ke PLC (Berkedip 0<->1 tiap 500ms)",
        "do5_title": "3x FAILED Signal",
        "do5_desc": "Aktif (latch) saat 3x FAILED berturut-turut sampai validasi popup selesai",
        "conn_api_group": " Integrasi API Sistem Utama (ERP / MES / Core Server) ",
        "chk_api_enable": "Aktifkan Integrasi API Sistem Utama",
        "lbl_api_untested": "Belum Diuji",
        "lbl_api_connecting": "Menghubungkan...",
        "lbl_api_connected": "Terhubung ({ms:.0f} ms)",
        "lbl_api_failed": "Terputus / Gagal",
        "lbl_api_proto_info": "Protokol: REST JSON Dua Arah (Client Pull/Push & Server Lokal Port 5022)",
        "lbl_api_base_url": "Base URL API:",
        "lbl_api_timeout": "Timeout (detik):",
        "lbl_api_key": "API Key / Token:",
        "btn_show_key": "Tampilkan",
        "btn_hide_key": "Sembunyikan",
        "lbl_ep_wo": "Endpoint Tarik WO:",
        "lbl_ep_batch": "Endpoint Kirim Hasil:",
        "lbl_ep_box": "Endpoint QC Box:",
        "chk_auto_sync_batch": "Kirim otomatis ringkasan produksi ke Sistem Utama saat batch selesai",
        "chk_auto_sync_box": "Kirim hasil QC real-time per kardus",
        "btn_test_api": "Uji Koneksi API",
        "btn_save_api": "Simpan Konfigurasi API",
        "btn_fetch_wo_now": "Tarik Work Order Sekarang",
        "btn_api_spec": "Spesifikasi Payload API",

        # --- Tab 5: Pengaturan Master (Master Settings) ---
        "master_title": "PENGATURAN MASTER SISTEM",
        "master_subtitle": "Pengaturan Bahasa, Hak Akses Pengguna & Masa Simpan Riwayat Data",
        "master_lang_group": " Pengaturan Bahasa Antarmuka (Language) ",
        "master_lang_lbl": "Pilih Bahasa Sistem / Select System Language:",
        "master_users_group": " Manajemen Akun Pengguna & Hak Akses ",
        "btn_add_user": "Tambah Pengguna Baru",
        "btn_edit_user": "Ubah Pengguna Terpilih",
        "btn_del_user": "Hapus Pengguna",
        "btn_refresh_users": "Segarkan Data",
        "ucol_username": "ID Pengguna",
        "ucol_name": "Nama Lengkap",
        "ucol_role": "Peran (Role)",
        "ucol_pages": "Hak Akses Halaman",
        "ucol_features": "Hak Akses Fitur",
        "pname_upload": "Upload File",
        "pname_main": "Operasi",
        "pname_history": "Riwayat",
        "pname_conn": "Koneksi",
        "pname_logs": "Log",
        "pname_master": "Master",
        "fname_export_csv": "Ekspor CSV",
        "fname_fetch_api": "Tarik API",
        "fname_simulation_mode": "Simulasi",
        "fname_manage_users": "Kelola Akun",
        "master_ret_group": " Pengaturan Masa Simpan Riwayat (Retensi Data & Overwrite History) ",
        "master_ret_desc": "Batas waktu usia (dalam hari) untuk pengecekan otomatis kupon duplikat dan pembersihan file catatan riwayat lama.\nKupon yang sama dalam rentang hari ini akan dicegah agar tidak tercetak dua kali demi menjaga integritas produksi.",
        "lbl_retention_days": "Masa Simpan Riwayat (Hari):",
        "lbl_quick_presets": "Pilihan Cepat:",
        "btn_save_retention": "Simpan Masa Simpan",
        "lbl_maint_actions": "Tindakan Pemeliharaan Riwayat:",
        "btn_clean_logs": "Bersihkan Catatan Log Tua Sekarang",
        "btn_export_master_coupons": "Ekspor Master Kupon (.csv)",

        # --- Login Dialog & Change Password ---
        "dlg_auth_admin_title": "OTORISASI SUPERVISOR / ADMIN",
        "lbl_auth_admin_prompt": "Tindakan ini memerlukan persetujuan Supervisor atau Administrator. Masukkan kredensial akun Admin / Developer:",
        "lbl_auth_username": "Username Admin:",
        "lbl_auth_password": "Password Admin:",
        "btn_authorize": "Otorisasi",
        "btn_cancel_auth": "Batal",
        "msg_auth_failed": "Kredensial tidak valid atau akun bukan tipe Administrator / Developer.",
        "msg_auth_denied_title": "Otorisasi Ditolak",
        "login_win_title": "Omega MX - Login Akses Pengguna",
        "login_hdr_switch": "Ganti Akun Pengguna",
        "login_hdr_initial": "Silakan Masuk ke Sistem",
        "login_lbl_user": "ID Pengguna:",
        "login_lbl_pass": "Kata Sandi:",
        "login_chk_show": "Tampilkan Kata Sandi",
        "login_btn_submit": "MASUK",
        "login_btn_cancel": "Batal",
        "login_btn_exit": "Keluar dari Aplikasi",
        "login_security_hint": "Sistem Terproteksi | Hubungi Supervisor untuk Hak Akses",
        "login_err_empty_user": "ID Pengguna tidak boleh kosong.",
        "login_err_empty_pass": "Kata sandi tidak boleh kosong.",
        "chg_win_title": "Ubah Kata Sandi - Omega MX",
        "chg_hdr": "Ganti Kata Sandi Akun",
        "chg_lbl_account": "Pilih Akun:",
        "chg_lbl_old": "Kata Sandi Lama:",
        "chg_lbl_new": "Kata Sandi Baru:",
        "chg_lbl_conf": "Ulangi Kata Sandi:",
        "chg_btn_save": "Simpan Kata Sandi Baru",
        "chg_err_mismatch": "Konfirmasi kata sandi baru tidak cocok.",
        "chg_err_min_len": "Kata sandi baru minimal 6 karakter.",

        # --- User Management Dialog ---
        "um_title_edit": "Ubah Pengguna: {username}",
        "um_title_add": "Tambah Pengguna Baru",
        "um_hdr_edit": "Formulir Ubah Data Pengguna",
        "um_hdr_add": "Formulir Registrasi Pengguna Baru",
        "um_sub": "Tentukan identitas login, peran otorisasi, dan hak akses halaman/fitur.",
        "um_grp_identity": " Identitas Akun Pengguna ",
        "um_lbl_uname": "ID Pengguna (Username):",
        "um_lbl_perm": "(Permanen)",
        "um_lbl_fullname": "Nama Lengkap Pengguna:",
        "um_lbl_role": "Peran Pengguna (Role):",
        "um_role_op": "Operator Produksi",
        "um_role_adm": "Administrator",
        "um_lbl_pwd_new": "Kata Sandi Baru:",
        "um_lbl_pwd": "Kata Sandi (Password):",
        "um_lbl_pwd_hint": "(Kosongkan bila tidak diubah)",
        "um_lbl_pwd_conf": "Ulangi Kata Sandi:",
        "um_grp_pages": " Hak Akses Halaman Sistem (Navigasi) ",
        "um_page_upload": "Upload File (Manajemen Antrean Master & Validasi Berkas)",
        "um_page_main": "Cetak QR (Kontrol Cetak & Pemantauan Batch Produksi)",
        "um_page_history": "Riwayat Cetak (Tabel Laporan & Rekapitulasi Produksi)",
        "um_page_conn": "Koneksi (Pengaturan Printer, Scanner, Modbus, dan API)",
        "um_page_logs": "Log Aktivitas (Catatan Jejak Operasional & Keamanan Sistem)",
        "um_page_master": "Pengaturan Master (Kelola Akun Pengguna & Masa Simpan Riwayat)",
        "um_grp_feats": " Hak Akses Fitur & Otoritas Operasional ",
        "um_feat_csv": "Ekspor Data Mentah CSV (Unduh Arsip Ringkasan & Kupon)",
        "um_feat_api": "Tarik Data Work Order via API Sistem Utama",
        "um_feat_sim": "Beralih ke Mode Simulasi (Pengujian Tanpa Alat Fisik)",
        "um_feat_users": "Kelola Akun Pengguna & Ubah Batas Retensi Riwayat",
        "um_btn_cancel": "Batal",
        "um_btn_save": "Simpan Pengguna",

        # --- Fetch API Work Order Dialog ---
        "wo_win_title": "Tarik Work Order dari Sistem Utama (ERP / MES)",
        "wo_hdr_title": "Integrasi API Sistem Utama - Pemilihan Work Order (SPK)",
        "fetch_target_server": "Target Server: {url}",
        "wo_lbl_preparing": "Menyiapkan koneksi...",
        "wo_btn_refresh": "Ambil Ulang Data API",
        "wo_col_id": "No. Work Order / SPK",
        "wo_col_sku": "Kode SKU",
        "wo_col_name": "Nama Produk / Deskripsi",
        "wo_col_batch": "No. Batch",
        "wo_col_qty": "Target (Box)",
        "wo_col_status": "Status",
        "wo_col_prio": "Prioritas",
        "wo_grp_detail": " Detail Work Order Terpilih ",
        "wo_lbl_select_hint": "Pilih salah satu baris Work Order di atas untuk melihat detail item dan memuat ke mesin.",
        "wo_btn_cfg": "Konfigurasi API",
        "wo_btn_excel": "Gunakan Berkas Excel (Cadangan)",
        "wo_btn_cancel": "Batal",
        "wo_btn_load": "Muat Work Order ke Antrean Produksi",
        "wo_lbl_connecting": "Menghubungi Sistem Utama via REST API...",
        "wo_lbl_found": "Ditemukan {count} Work Order aktif dari Sistem Utama.",
        "wo_lbl_empty": "Sistem Utama tidak memiliki data Work Order aktif saat ini.",
        "stat_rem": "{valid} (Sisa: {rem})",
        "stat_skip": "{valid} ({skip} Skip)",
        "lbl_modbus_ip": "Modbus IP:",
        "lbl_port": "Port:",
        "lbl_serial_settings": " Pengaturan Serial (RTU) ",
        "lbl_serial_mode": " Mode ",
        "spec_win_title": "Spesifikasi Kontrak REST API Sistem Utama (v2.0)",
        "spec_header_title": "Dokumentasi & Spesifikasi Integrasi API (Bi-directional)",
        "spec_header_sub": "Format JSON Inbound & Outbound untuk komunikasi antara Omega MX dan ERP / MES Pabrik",
        "btn_copy_spec": "Salin Spesifikasi ke Clipboard",
        "btn_close": "Tutup",
        "msg_copied": "Tersalin",
        "msg_copied_detail": "Spesifikasi kontrak API berhasil disalin ke clipboard!",
        "master_lang_desc": "Pilih bahasa tampilan untuk seluruh antarmuka aplikasi (HMI, Dialog, dan Web Analytics).",
        "btn_lang_id": "Bahasa Indonesia (IND)",
        "btn_lang_en": "English (ENG)",
    },
    "en": {
        # --- App & Header ---
        "app_title_base": "Omega MX - Batch Printing & Dual-QC System (v2.0 API Ready)",
        "app_title_admin": "Omega MX - Batch Printing & QC System [ADMINISTRATOR - {name}]",
        "app_title_operator": "Omega MX - Batch Printing & QC System [OPERATOR - {name}]",
        "header_subtitle": " | Batch Printing & Dual-QC System (v2.0)",
        "status_ready": "READY",
        "status_running": "RUNNING",
        "status_paused": "PAUSED",
        "status_stopped": "STOPPED",
        "status_alarm": "DANGER / ALARM",
        "status_finalizing": "FINALIZING",
        "badge_admin": "ADMIN: {name}",
        "badge_operator": "OPERATOR: {name}",
        "btn_change_pass": "Change Password",
        "btn_switch_user": "Switch User",
        "footer_system_ready": "System Ready",
        "footer_user": "User: {name} ({role})",

        # --- Sidebar Navigation & Hardware ---
        "nav_upload": "File Upload",
        "nav_main": "Print QR",
        "nav_history": "Print History",
        "nav_conn": "Connectivity",
        "nav_logs": "Activity Logs",
        "nav_master": "Master Settings",
        "hw_status_header": "HARDWARE STATUS",
        "hw_printer": "Omega Printer",
        "hw_scanner_a": "Scanner Side A",
        "hw_scanner_b": "Scanner Side B",
        "hw_modbus": "Modbus I/O",
        "hw_api": "Petani App API",

        # --- Tab Upload File (Data Master) ---
        "lbl_upload_title": "MASTER DATA & UPLOAD QUEUE MANAGEMENT",
        "lbl_upload_sub": "Upload Excel/CSV files for master queue, automatic deduplication, and pre-print validation.",
        "btn_select_files": "Select Files (Excel / CSV)",
        "btn_upload_petani_api": "Select File (Petani App API)",
        "btn_choose_folder": "Browse Folder",
        "btn_download_template": "Download Excel Template",
        "btn_rejected_history": "Rejected History",
        "btn_clear_master": "Clear Queue",
        "lbl_filter_po": "Filter PO:",
        "lbl_filter_batch": "Filter Batch:",
        "lbl_filter_status": "Status:",
        "col_upload_id": "ID",
        "col_upload_time": "Upload Time",
        "col_upload_file": "Source File",
        "col_upload_sku": "Product SKU",
        "col_upload_coupon": "Coupon Code",
        "col_upload_mat": "Material Code",
        "col_upload_po": "PO",
        "col_upload_batch": "Batch",
        "col_upload_status": "Status",
        "dlg_upload_summary_title": "Master Data Validation Summary",
        "card_total_loaded": "LOADED",
        "card_valid_count": "VALID",
        "card_invalid_count": "INVALID",
        "btn_export_rejected_csv": "Download Rejected CSV",
        "msg_upload_success": "Valid data successfully added to master print queue.",
        "col_rejected_row": "Row",
        "col_rejected_file": "File",
        "col_rejected_hist_status": "History Status",
        "col_rejected_reason": "Rejection Reason",
        "lbl_rejection_list_title": "Rejected Invalid Rows:",
        "lbl_rejection_detail_title": "Rejection Reason Details:",
        "lbl_rejection_detail_prompt": "Select a row above to view the complete rejection reason details.",
        "col_rejected_select": "Select",
        "btn_select_all_unused": "Select All UNUSED ({count})",
        "btn_deselect_all_unused": "Deselect All UNUSED ({count})",
        "btn_reuse_unused": "REUSE UNUSED ({count})",
        "confirm_reuse_title": "Confirm REUSE UNUSED Coupons",
        "confirm_reuse_body": "You are about to REUSE {count} UNUSED coupon(s) into the master print queue.\n\nThe UNUSED duplicate history lock for the selected coupons will be removed (previous Excel report archives remain intact).\n\nAre you sure you want to REUSE these coupons?",
        "msg_reuse_success_title": "REUSE Successful",
        "msg_reuse_success_body": "{count} UNUSED coupon(s) were successfully REUSED and added to the master print queue (READY).",
        "msg_live_append_banner": "LIVE APPEND: +{count} coupon(s) automatically appended to running Batch {batch} -> Total {total}",
        "msg_reuse_live_append_suffix": "\n\n+{count} coupon(s) automatically appended to running Batch {batch} -> Total {total}.",
        "dlg_rejected_history_title": "Invalid Upload History",
        "dlg_rejected_history_sub": "Automatic archive of rejected upload rows (Retention: {days} Days | Read-Only)",
        "lbl_rej_search": "Search File / Coupon:",
        "btn_rej_search": "Search",
        "btn_rej_clear_search": "Reset",
        "lbl_rej_sessions": "Upload Sessions with Invalid Rows:",
        "lbl_rej_details_tbl": "Rejected Rows Detail for Selected Session:",
        "col_rej_hist_time": "Upload Time",
        "col_rej_hist_user": "User",
        "col_rej_hist_files": "Source Files",
        "col_rej_hist_loaded": "Loaded",
        "col_rej_hist_valid": "Valid",
        "col_rej_hist_invalid": "Invalid",
        "col_rej_hist_reused": "Reused",
        "msg_rej_hist_empty": "No invalid upload history within the retention period ({days} days).",
        "msg_rej_hist_all_reused": "All invalid coupons in this session have been reused.",
        "btn_close": "Close",
        "dlg_petani_api_title": "Fetch Batch Data (Petani App API)",
        "dlg_petani_api_sub": "Fetch waiting coupons from Petani NK server by batch code.",
        "lbl_petani_batch_code": "Batch Code (batch_code):",
        "btn_petani_fetch": "Fetch Batch Data",
        "btn_petani_fetching": "Fetching Data...",
        "btn_retry_petani_sync": "Retry Petani App API",
        "conn_petani_api_group": "Petani App API Integration (Printer Benderang)",
        "lbl_petani_base_url": "Petani App Base URL:",
        "lbl_petani_key": "X-Printer-Key:",
        "lbl_petani_secret": "X-Printer-Secret:",
        "btn_test_petani_api": "Test Petani App API",

        # --- Tab 1: Operasi Cetak (Main / Print QR) ---
        "lbl_select_batch_po": "SELECT PRODUCTION BATCH & PO",
        "lbl_po_selector": "PO Number:",
        "lbl_batch_selector": "Batch Number:",
        "lbl_batch_stat_ready": "Ready in Queue: {count}",
        "lbl_batch_stat_ok": "Total PASS: {count}",
        "lbl_batch_stat_ng": "Total FAILED: {count}",
        "lbl_batch_stat_unused": "Total UNUSED: {count}",
        "btn_filter_all": "ALL",
        "btn_filter_ok": "PASS",
        "btn_filter_ng": "FAILED",
        "btn_refresh": "Refresh",
        "btn_init_batch": "Initialize Batch",
        "btn_download_report": "Download Report",
        "btn_load_new_batch": "Load New Batch",
        "confirm_init_batch_title": "Confirm Batch Initialization",
        "confirm_init_batch_body": "Are you sure you want to initialize and print Batch: {batch} (PO: {po}) with {count} ready coupons?",
        "lbl_batch_ready_count": "Found {count} ready coupons (SKU: {sku})",
        "lbl_batch_not_found": "Batch '{batch}' not found",
        "lbl_prompt_select_batch": "Please select PO and Batch first",
        "msg_batch_completed_interactive_title": "PRODUCTION COMPLETED",
        "msg_batch_completed_interactive_body": "All {total} coupons for Batch: {batch} (PO: {po}) have been processed.\n\nTotal PASS: {ok}\nTotal FAILED: {ng}\n\nReport saved to history. Please download report or load next batch.",
        "msg_recovery_dialog_title": "SYSTEM RECOVERY (AUTO-STOP)",
        "msg_recovery_desc": "An interrupted production session was detected (Power Loss/Crash). The system has performed an automatic AUTO-STOP according to safety procedures:",
        "msg_recovery_saved": "The official Excel report has been saved to the History folder and the batch has been safely closed.",
        "col_hist_time": "Time",
        "status_waiting": "WAITING",
        "status_printing": "PRINTING",
        "st_unused": "UNUSED",
        "confirm_stop_batch_title": "Stop & Close Batch",
        "confirm_stop_batch_body": "Are you sure you want to STOP and CLOSE this batch?\n\nRemaining unprinted coupons ({count} items) will be marked as 'UNUSED' and the batch report will be saved.",
        "msg_batch_completed_title": "PRODUCTION COMPLETED",
        "msg_batch_completed_body": "All coupons for PO: {po} | Batch: {batch} have been processed.\n\nTotal PASS: {ok}\nTotal FAILED: {ng}\n\nReport saved to: {path}",
        "no_ready_coupons_title": "No Ready Coupons in Queue",
        "no_ready_coupons_body": "No 'READY' coupons found for PO: {po} | Batch: {batch}.\nPlease select another PO/Batch or load new data files.",

        # --- Tab 1: Operasi Cetak (Main) ---
        "lbl_data_source": "Data Source",
        "btn_select_file": "Select File",
        "btn_fetch_api": "Fetch API",
        "lbl_no_file": "No data selected",
        "btn_apply": "Apply",
        "btn_web_analytics": "Web Analytics",
        "col_no": "No.",
        "col_sku": "Product SKU",
        "col_qr": "Coupon QR",
        "col_matl": "Material Code",
        "col_status": "Status",
        "lbl_batch_progress": "Batch Progress",
        "gauge_progress": "PROGRESS",
        "gauge_boxes_done": "Boxes Completed",
        "gauge_remaining": "Left: {rem}",
        "lbl_total_ok": "TOTAL PASS",
        "lbl_total_ng": "TOTAL FAILED",
        "lbl_conveyor_queue": "Conveyor Queue",
        "lbl_in_transit": "In Transit: {count} Box",
        "conv_head_print": "Print Head",
        "conv_dual_scanner": "Dual Scanner",
        "conv_pusher": "Pusher (DO0)",
        "btn_start_batch": "START BATCH PRINT",
        "btn_pause": "PAUSE",
        "btn_resume": "RESUME",
        "btn_stop": "STOP",
        "stop_confirm_title": "Batch Cancellation Confirmation (STOP)",
        "stop_confirm_running_msg": (
            "BATCH CANCELLATION WARNING!\n\n"
            "The STOP button is used to CANCEL the entire data queue process "
            "(e.g. to load a new Excel file or abort production).\n"
            "Printer hardware memory and conveyor queue will be completely cleared.\n\n"
            "If you only want to PAUSE TEMPORARILY (e.g. inspect boxes/conveyor), "
            "please use the PAUSE button so queue data is not lost!\n\n"
            "Are you sure you want to STOP & CANCEL this batch?"
        ),
        "stop_confirm_ready_has_data": (
            "System is currently in READY status.\n\n"
            "The STOP button cancels loaded data. Are you sure you want to "
            "clear the loaded data ({filename}) so you can load a new Excel file?\n\n"
            "Note: During active printing, please use the PAUSE button if you only want to stop temporarily."
        ),
        "stop_info_ready_empty": (
            "System is in READY status and the table is empty.\n\n"
            "The STOP button is used to cancel the entire data process (e.g. to load a new Excel file).\n\n"
            "Note: If you want to temporarily stop during active printing, please use the PAUSE button so data is retained."
        ),
        "btn_sim_tools": "Simulation & Queue Tools (Developer)",
        "chk_sim_mode": "Simulation Mode (No Hardware)",
        "chk_auto_judge": "Auto-Scan QC (Auto Pass)",
        "btn_resync_queue": "Resync Queue (-1)",
        "btn_judge_ok": "JUDGE PASS",
        "btn_judge_ng": "JUDGE FAILED",
        "btn_judge_ng_noread": "FAILED (NO READ)",
        "btn_judge_ng_mismatch": "FAILED (MISMATCH)",
        "card_last_ng": "Last FAILED Capture",
        "ng_no_capture": "No FAILED capture yet",
        "ng_box_info": "Box #{no} ({side})",
        "ng_click_zoom": "Click image to open full resolution",
        "card_ink_level": "Ink Cartridge Level",
        "lbl_cartridge": "Cartridge",
        "ink_waiting": "Waiting for printer data...",
        "ink_offline": "Printer Offline",
        "ink_critical": "Low Ink Warning!",
        "ink_updated": "Updated: {time}",

        # --- Alarm Hardware Disconnect (v3.0) ---
        "alarm_hw_title": "WARNING: HARDWARE DISCONNECTED",
        "alarm_hw_subtitle": "Hardware Connection Signal Lost",
        "alarm_hw_desc": "Network connection to device was lost unexpectedly. Check LAN cable, network switch, and ensure device power is ON.",
        "alarm_hw_detected_at": "Detected at: {time}",
        "btn_retry_connect": "Retry Connection",
        "btn_dismiss_alarm": "Dismiss",
        "dev_name_printer": "Omega MX Printer ({ip}:{port})",
        "dev_name_scanner1": "Keyence Scanner Side A ({ip}:{port})",
        "dev_name_scanner2": "Keyence Scanner Side B ({ip}:{port})",

        # --- File Loading, Checkpoint & Validation Popups ---
        "chk_detected_title": "Production Checkpoint Detected",
        "chk_detected_msg": (
            "An unfinished production session was found for file:\n{filename}\n\n"
            "Last progress: {judged} of {total} boxes have been inspected.\n"
            "Session start time: {time}\n\n"
            "Do you want to RESUME from the last position?\n\n"
            "- [YES] = Resume (Previous box records restored, print resumes for remaining boxes)\n"
            "- [NO]  = Reset / Start Fresh (Discard previous checkpoint)"
        ),
        "chk_log_resumed": "[CHECKPOINT] Resuming batch: {judged} boxes completed in previous session.",
        "chk_log_cancelled": "[CHECKPOINT] Previous checkpoint discarded by operator. Starting batch fresh.",
        "load_success_title": "Data Loaded Successfully",
        "load_scanner_prompt": "Data ({total} rows) loaded successfully.\nConnect Keyence Dual Scanners now?",
        "load_error_title": "Failed to Load File",
        "load_error_msg": "An error occurred while loading file:\n{err}",
        "wo_load_success_title": "API Load Successful",
        "wo_load_scanner_prompt": "Work Order {wo_id} ({total} items) ready for production.\nConnect Keyence Dual Scanners now?",
        "wo_load_error_title": "Failed to Load Work Order",
        "wo_load_error_msg": "Error processing API data:\n{err}",
        "dup_warn_title": "Coupon Duplication Warning",
        "dup_warn_header": "Found {total} duplicate coupon data!\n",
        "dup_warn_days": "- {count} coupons were printed in the last {days} days.\n",
        "dup_warn_file": "- {count} duplicate coupons within this file itself.\n",
        "dup_warn_footer": "\nDuplicate data has been marked (pink) and will be SKIPPED automatically.\nReady to print: {valid} of {total} rows.",
        "dup_log_done": "[VALIDATION] Finished: {total} duplicates skipped ({dup_days} from last {days} days, {dup_file} internal file). Ready to print: {valid} data.",
        "dup_log_all_unique": "[VALIDATION] Finished: All {total} coupons unique & valid (no duplicates in the last {days} days).",

        # --- Warm-Up Lock & Machine Initialization ---
        "status_initializing": "INITIALIZING ({sec}s)",
        "btn_warming_up": "PREPARING MACHINE ({sec}s)...",
        "log_warmup_start": "-> [WARM-UP] Stabilizing printer & hardware communication ({sec} seconds)... Please wait.",
        "log_warmup_done": "-> [READY] Printer and hardware are stable. System ready to print!",
        "warmup_active_title": "Machine Still Initializing",
        "warmup_active_msg": "Printer and hardware communication are being stabilized ({sec} seconds remaining).\nPlease wait until status is READY before starting print.",

        # --- Table Row Statuses ---
        "st_err_empty_qr": "Error: Empty QR",
        "st_qc_ok_restored": "QC PASS (Restored)",
        "st_removed_restored": "Removed (Restored)",
        "st_qc_ng_restored": "QC FAILED (Restored)",
        "st_dup_days": "Duplicate {days}D ({date})",
        "st_dup_file": "File Duplicate (No.{row})",
        "st_ready_print": "Ready to Print",
        "st_in_queue": "In Print Queue",
        "st_qc_ok": "QC PASS",
        "st_qc_ng": "QC FAILED",
        "st_removed_manual": "Manually Removed",

        # --- Tab 2: Riwayat Cetak (History) ---
        "hist_title": "Batch Printing History List",
        "hist_filter_frame": " Data View Filter ",
        "hist_last_20": "Last 20 Records",
        "hist_by_date": "By Date Range:",
        "hist_date_to": " to ",
        "btn_show": "Filter",
        "btn_export_raw_csv": "EXPORT RAW DATA CSV",
        "btn_open_excel": "OPEN SELECTED EXCEL REPORT",
        "hcol_start": "Start Time",
        "hcol_end": "End Time",
        "hcol_duration": "Duration",
        "hcol_source": "Data Source",
        "hcol_total_data": "Total Data",
        "hcol_total_print": "Total Printed",
        "hcol_total_ok": "Total PASS",
        "hcol_total_ng": "Total FAILED",
        "hcol_unused": "Unused",
        "hcol_report": "Report",
        "hcol_ng_level": "Unused",

        # --- Tab 3: Koneksi (Connectivity) ---
        "conn_printer_group": " Omega MX Printer Configuration (TCP/IP) ",
        "btn_test_conn": "Test Connection",
        "btn_save_cfg": "Save Configuration",
        "conn_scanner_group": " Dual Keyence SR Scanner Configuration (TCP/IP) ",
        "conn_s1_box": " Scanner 1 (Side A - Front) ",
        "conn_s2_box": " Scanner 2 (Side B - Rear) ",
        "btn_connect_s": "Connect S{id}",
        "btn_disconnect_s": "Disconnect S{id}",
        "lbl_connected": "Connected",
        "lbl_disconnected": "Disconnected",
        "lbl_scan_result": "Scan Result:",
        "lbl_waiting_data": "- Waiting for Data -",
        "btn_connect_both": "Connect Both Scanners",
        "btn_disconnect_all": "Disconnect All",
        "lbl_pairing_timeout": "Pairing Timeout (ms):",
        "lbl_scanner_info": "Info: Side A & Side B must MATCH. If 1 side times out/differs -> REJECT.",
        "conn_modbus_group": " Modbus I/O System (DI/DO) ",
        "btn_test_modbus_tcp": "Test Modbus TCP",
        "btn_test_modbus_rtu": "Test Modbus RTU",
        "btn_start_io": "Start I/O Monitor",
        "btn_stop_io": "Stop Monitor",
        "btn_test_pusher": "Test FAILED Signal (DO 0)",
        "btn_test_alarm": "Test Fault Signal (DO 1)",
        "lbl_pusher_delay": "Pusher Delay (ms):",
        "lbl_pusher_pulse": "Push Pulse (ms):",
        "conn_io_map_group": " Modbus I/O Address Mapping & Signal Description ",
        "lbl_io_input_hdr": "INPUTS (DI / Physical Machine Sensors to PC):",
        "lbl_io_output_hdr": "OUTPUTS (DO / Actuators & Alarms from PC):",
        "di0_title": "Print Head Sensor",
        "di0_desc": "Detects box at printer area",
        "di1_title": "Scanner Sensor",
        "di1_desc": "Detects box at scanner area",
        "di2_title": "Pusher Sensor",
        "di2_desc": "Detects rejected box at rejector cylinder",
        "di3_title": "Emergency",
        "di3_desc": "Emergency stop button signal (1=E-Stop, 0=Normal/Release)",
        "di4_title": "Stop Signal",
        "di4_desc": "Physical panel stop button (1=Stop Pressed/Pause, 0=Standby)",
        "di5_title": "Bypass / Manual Mode",
        "di5_desc": "Panel selector switch (1=Bypass PC Interlock, 0=Auto)",
        "do0_title": "FAILED Signal",
        "do0_desc": "Active when box is FAILED (triggers pusher rejector)",
        "do1_title": "Fault Signal",
        "do1_desc": "Active on hardware disconnect, E-Stop/Interlock, or Modbus error",
        "do2_title": "Pause Signal",
        "do2_desc": "Active when system paused (operator pause or interlock error)",
        "do3_title": "Good Signal",
        "do3_desc": "Active when system normal and box QC PASS",
        "do4_title": "Heartbeat Server/PC",
        "do4_desc": "PC life-bit watchdog pulse to PLC (Toggles 0<->1 every 500ms)",
        "do5_title": "3x FAILED Signal",
        "do5_desc": "Latches ON on 3x consecutive FAILED until popup validation completes",
        "conn_api_group": " Core System API Integration (ERP / MES / Core Server) ",
        "chk_api_enable": "Enable Core System API Integration",
        "lbl_api_untested": "Not Tested",
        "lbl_api_connecting": "Connecting...",
        "lbl_api_connected": "Connected ({ms:.0f} ms)",
        "lbl_api_failed": "Disconnected / Failed",
        "lbl_api_proto_info": "Protocol: Bi-directional REST JSON (Client Pull/Push & Local Server Port 5022)",
        "lbl_api_base_url": "API Base URL:",
        "lbl_api_timeout": "Timeout (sec):",
        "lbl_api_key": "API Key / Token:",
        "btn_show_key": "Show",
        "btn_hide_key": "Hide",
        "lbl_ep_wo": "Pull WO Endpoint:",
        "lbl_ep_batch": "Submit Batch Endpoint:",
        "lbl_ep_box": "QC Box Endpoint:",
        "chk_auto_sync_batch": "Auto-send production summary to Core System on batch completion",
        "chk_auto_sync_box": "Push real-time QC result per box",
        "btn_test_api": "Test API Connection",
        "btn_save_api": "Save API Config",
        "btn_fetch_wo_now": "Fetch Work Order Now",
        "btn_api_spec": "API Payload Specification",

        # --- Tab 5: Pengaturan Master (Master Settings) ---
        "master_title": "SYSTEM MASTER SETTINGS",
        "master_subtitle": "Interface Language, User Permissions & History Retention Settings",
        "master_lang_group": " Interface Language Settings (Bahasa) ",
        "master_lang_lbl": "Select System Language / Pilih Bahasa Sistem:",
        "master_users_group": " User Account & Permission Management ",
        "btn_add_user": "Add New User",
        "btn_edit_user": "Edit Selected User",
        "btn_del_user": "Delete User",
        "btn_refresh_users": "Refresh Data",
        "ucol_username": "User ID",
        "ucol_name": "Full Name",
        "ucol_role": "Role",
        "ucol_pages": "Page Permissions",
        "ucol_features": "Feature Permissions",
        "pname_upload": "Upload File",
        "pname_main": "Operations",
        "pname_history": "History",
        "pname_conn": "Connectivity",
        "pname_logs": "Logs",
        "pname_master": "Master",
        "fname_export_csv": "Export CSV",
        "fname_fetch_api": "Fetch API",
        "fname_simulation_mode": "Simulation",
        "fname_manage_users": "Manage Users",
        "master_ret_group": " History Retention Settings (Duplicate Check & Log Cleanup) ",
        "master_ret_desc": "Retention period (in days) for automatic duplicate coupon checking and old log file cleanup.\nIdentical coupons within this period will be blocked from re-printing to ensure production integrity.",
        "lbl_retention_days": "Retention Period (Days):",
        "lbl_quick_presets": "Quick Presets:",
        "btn_save_retention": "Save Retention",
        "lbl_maint_actions": "History Maintenance Actions:",
        "btn_clean_logs": "Clean Up Old Log Files Now",
        "btn_export_master_coupons": "Export Master Coupons (.csv)",

        # --- Login Dialog & Change Password ---
        "dlg_auth_admin_title": "SUPERVISOR / ADMIN AUTHORIZATION",
        "lbl_auth_admin_prompt": "This action requires approval from a Supervisor or Administrator. Enter Admin / Developer credentials:",
        "lbl_auth_username": "Admin Username:",
        "lbl_auth_password": "Admin Password:",
        "btn_authorize": "Authorize",
        "btn_cancel_auth": "Cancel",
        "msg_auth_failed": "Invalid credentials or user is not an Administrator / Developer.",
        "msg_auth_denied_title": "Authorization Denied",
        "login_win_title": "Omega MX - User Access Login",
        "login_hdr_switch": "Switch User Account",
        "login_hdr_initial": "Sign In to System",
        "login_lbl_user": "User ID:",
        "login_lbl_pass": "Password:",
        "login_chk_show": "Show Password",
        "login_btn_submit": "SIGN IN",
        "login_btn_cancel": "Cancel",
        "login_btn_exit": "Exit Application",
        "login_security_hint": "Protected System | Contact Supervisor for Access Rights",
        "login_err_empty_user": "User ID cannot be empty.",
        "login_err_empty_pass": "Password cannot be empty.",
        "chg_win_title": "Change Password - Omega MX",
        "chg_hdr": "Change Account Password",
        "chg_lbl_account": "Select Account:",
        "chg_lbl_old": "Current Password:",
        "chg_lbl_new": "New Password:",
        "chg_lbl_conf": "Confirm Password:",
        "chg_btn_save": "Save New Password",
        "chg_err_mismatch": "New password confirmation does not match.",
        "chg_err_min_len": "New password must be at least 6 characters.",

        # --- User Management Dialog ---
        "um_title_edit": "Edit User: {username}",
        "um_title_add": "Add New User",
        "um_hdr_edit": "Edit User Account Form",
        "um_hdr_add": "New User Registration Form",
        "um_sub": "Specify login identity, authorization role, and page/feature access rights.",
        "um_grp_identity": " User Account Identity ",
        "um_lbl_uname": "User ID (Username):",
        "um_lbl_perm": "(Permanent)",
        "um_lbl_fullname": "Full Name:",
        "um_lbl_role": "User Role:",
        "um_role_op": "Production Operator",
        "um_role_adm": "Administrator",
        "um_lbl_pwd_new": "New Password:",
        "um_lbl_pwd": "Password:",
        "um_lbl_pwd_hint": "(Leave blank to keep unchanged)",
        "um_lbl_pwd_conf": "Confirm Password:",
        "um_grp_pages": " System Page Access Rights (Navigation) ",
        "um_page_upload": "File Upload (Master Queue Management & Validation)",
        "um_page_main": "Print QR (Print Control & Batch Production Monitoring)",
        "um_page_history": "Print History (Production Report & Summary Table)",
        "um_page_conn": "Connectivity (Printer, Scanner, Modbus, and API Settings)",
        "um_page_logs": "Activity Logs (Operational Trail & System Security Logs)",
        "um_page_master": "Master Settings (Manage User Accounts & History Retention)",
        "um_grp_feats": " Feature Access & Operational Authorities ",
        "um_feat_csv": "Export Raw Data CSV (Download Summary & Coupon Archives)",
        "um_feat_api": "Fetch Work Order Data via Core System API",
        "um_feat_sim": "Switch to Simulation Mode (Testing Without Physical Hardware)",
        "um_feat_users": "Manage User Accounts & Modify History Retention Limit",
        "um_btn_cancel": "Cancel",
        "um_btn_save": "Save User",

        # --- Fetch API Work Order Dialog ---
        "wo_win_title": "Fetch Work Orders from Core System (ERP / MES)",
        "wo_hdr_title": "Core System API Integration - Work Order Selection",
        "fetch_target_server": "Target Server: {url}",
        "wo_lbl_preparing": "Preparing connection...",
        "wo_btn_refresh": "Refresh API Data",
        "wo_col_id": "Work Order No.",
        "wo_col_sku": "SKU Code",
        "wo_col_name": "Product Name / Description",
        "wo_col_batch": "Batch No.",
        "wo_col_qty": "Target (Boxes)",
        "wo_col_status": "Status",
        "wo_col_prio": "Priority",
        "wo_grp_detail": " Selected Work Order Details ",
        "wo_lbl_select_hint": "Select a Work Order row above to view item details and load into machine.",
        "wo_btn_cfg": "API Settings",
        "wo_btn_excel": "Use Excel File (Fallback)",
        "wo_btn_cancel": "Cancel",
        "wo_btn_load": "Load Work Order to Production Queue",
        "wo_lbl_connecting": "Contacting Core System via REST API...",
        "wo_lbl_found": "Found {count} active Work Order(s) from Core System.",
        "wo_lbl_empty": "Core System has no active Work Orders at this time.",
        "stat_rem": "{valid} (Left: {rem})",
        "stat_skip": "{valid} ({skip} Skip)",
        "lbl_modbus_ip": "Modbus IP:",
        "lbl_port": "Port:",
        "lbl_serial_settings": " Serial Settings (RTU) ",
        "lbl_serial_mode": " Mode ",
        "spec_win_title": "Core System REST API Contract Specification (v2.0)",
        "spec_header_title": "Bi-directional API Integration Documentation & Specification",
        "spec_header_sub": "Inbound & Outbound JSON Format for communication between Omega MX and Factory ERP / MES",
        "btn_copy_spec": "Copy Specification to Clipboard",
        "btn_close": "Close",
        "msg_copied": "Copied",
        "msg_copied_detail": "API contract specification copied to clipboard!",
        "master_lang_desc": "Select the display language for the entire application interface (HMI, Dialogs, and Web Analytics).",
        "btn_lang_id": "Bahasa Indonesia (IND)",
        "btn_lang_en": "English (ENG)",
    }
}


class I18nManager:
    """Singleton pengelola bahasa aplikasi (ID / EN) dengan penyimpanan otomatis di config.json"""
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(I18nManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        if getattr(sys, 'frozen', False):
            base_dir = os.path.dirname(os.path.abspath(sys.executable))
        else:
            base_dir = os.path.dirname(os.path.abspath(__file__))
        self.config_file = os.path.join(base_dir, "data", "config.json")
        self.lang = self._load_lang_from_config()
        self._listeners = []

    def _load_lang_from_config(self) -> str:
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                lang = str(cfg.get("language", "id")).strip().lower()
                if lang in ("id", "en"):
                    return lang
        except Exception:
            pass
        return "id"

    def save_lang_to_config(self, lang: str):
        try:
            os.makedirs(os.path.dirname(self.config_file), exist_ok=True)
            cfg = {}
            if os.path.exists(self.config_file):
                with open(self.config_file, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            cfg["language"] = lang
            temp_file = self.config_file + ".tmp"
            with open(temp_file, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=4)
            os.replace(temp_file, self.config_file)
        except Exception as e:
            print(f"Error saving language to config.json: {e}")

    def get_lang(self) -> str:
        return self.lang

    def set_lang(self, lang: str, persist: bool = True):
        lang = str(lang).strip().lower()
        if lang not in ("id", "en"):
            lang = "id"
        self.lang = lang
        if persist:
            self.save_lang_to_config(lang)
        for cb in list(self._listeners):
            try:
                cb(self.lang)
            except Exception as e:
                print(f"Error in i18n listener: {e}")

    def toggle_lang(self) -> str:
        new_lang = "en" if self.lang == "id" else "id"
        self.set_lang(new_lang)
        return new_lang

    def add_listener(self, callback):
        if callback not in self._listeners:
            self._listeners.append(callback)

    def remove_listener(self, callback):
        if callback in self._listeners:
            self._listeners.remove(callback)

    def t(self, key: str, **kwargs) -> str:
        lang_dict = TRANSLATIONS.get(self.lang, TRANSLATIONS["id"])
        text = lang_dict.get(key)
        if text is None:
            text = TRANSLATIONS["id"].get(key, key)
        if kwargs:
            try:
                return text.format(**kwargs)
            except Exception:
                return text
        return text


# Global helper instance & function
i18n = I18nManager()

def tr(key: str, **kwargs) -> str:
    return i18n.t(key, **kwargs)

def get_lang() -> str:
    return i18n.get_lang()

