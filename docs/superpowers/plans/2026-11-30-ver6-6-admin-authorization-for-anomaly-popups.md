# [ver6.6] Admin Authorization for Anomaly & Alarm Popups Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Menerapkan sistem otorisasi bertingkat (Four-Eyes Principle / Supervisor Override) di mana akun Operator wajib memasukkan username dan password akun bertipe Admin atau Developer sebelum dapat mengeksekusi tombol aksi/judgement/penutupan pada 8 popup kondisi abnormal/alarm sistem.

**Architecture:** 
- Membuat modul dialog modal baru `admin_auth_dialog.py` (`prompt_admin_authorization`) dengan antarmuka flat industrial seragam (tema gelap `#1e293b`, input username/password, verifikasi via `AuthManager.authenticate`, dan validasi role `admin` atau `developer`).
- Menambahkan helper method `require_admin_authorization(action_name, parent)` pada `OmegaBatchApp` di `main.py` yang mengevaluasi `self.current_user`:
  - Jika role sudah `admin` atau `developer`: langsung diizinkan (*pass-through* tanpa dialog).
  - Jika role `operator`: menampilkan dialog otorisasi admin modal di atas window popup terkait.
- Mengintegrasikan penjagaan otorisasi ke seluruh 8 titik interaksi popup anomali/alarm:
  1. Alarm Hardware Terputus (`show_hardware_alarm_popup`: tombol Retry, Dismiss, dan Window Close 'X').
  2. Alarm Desinkronisasi Antrean (`_handle_consecutive_ng_alarm`: pilihan Yes koreksi -1 dan No abai).
  3. Dialog Pemulihan Crash Sistem (`show_recovery_interrupted_dialog`: tombol OK & Window Close 'X').
  4. Safety Interlock Emergency Stop Aktif (DI 3 warning dialog).
  5. Safety Interlock Tombol Stop Fisik PLC (DI 4 warning dialog).
  6. Interlock Koneksi Perangkat saat Mulai / Lanjut Cetak (dialog konfirmasi/warning).
  7. Card Rincian Penolakan Data Master Upload (`show_upload_validation_dialog`: tombol OK & Window Close 'X').
  8. Dialog Error Komunikasi Teknis Socket/Modbus.
- Mencatat setiap tindakan yang disetujui admin ke audit activity log: `"[AUDIT] Tindakan '{action}' pada alarm '{alarm}' diotorisasi oleh Admin: '{username}'"`.

**Tech Stack:** Python 3, Tkinter (`Toplevel`, `Entry`, `Button`, `Frame`, `Label`), `AuthManager` (`auth_manager.py`), `i18n.py`.

**Spec:** Branch `ver6.6`, Flat industrial UI, no text emojis or icons, Opsi A (semua tombol termasuk batal/tutup/X wajib otorisasi), Akun Developer memiliki hak setara/di atas Admin.

## Global Constraints
- Target branch: `ver6.6`.
- Komponen teks dan label harus mendukung multibahasa (ID dan EN) via `i18n.py`.
- Tidak menggunakan icon berbasis teks atau emoji (zero text emojis/icons).
- Dialog modal otorisasi harus berposisi tepat di tengah parent dialog dengan `grab_set()` dan keyboard bind `<Return>` untuk kemudahan operasional pabrik.
- Jika otorisasi dibatalkan atau kredensial salah, popup alarm TIDAK boleh tertutup (tetap mengunci layar operator).

## Review Focus
1. Bypass role: Akun ber-role `admin` atau `developer` tidak boleh ditanyai password saat menutup alarm.
2. Operator lock: Akun `operator` tidak boleh dapat menutup atau memvalidasi alarm tanpa kredensial admin/developer yang valid.
3. Anti-bypass tombol 'X': Mengklik tombol 'X' (window close) pada popup alarm juga harus meminta otorisasi admin; jika dibatalkan, window tidak boleh hancur (`destroy()`).
4. Rejection of operator credentials: Jika operator memasukkan username/password akun operator lain, otorisasi harus ditolak.
5. Window modality & grab cleanup: Melepaskan `grab_set()` dengan aman saat dialog otorisasi selesai agar tidak terjadi window freeze di Tkinter.

---

### Task 1: Add i18n Translation Keys for Admin Authorization

**Files:**
- Modify: `i18n.py`

**Steps:**
- [ ] Tambahkan key translasi di `i18n.py` untuk bagian Indonesia (`id`):
  - `"dlg_auth_admin_title"`: `"OTORISASI SUPERVISOR / ADMIN"`
  - `"lbl_auth_admin_prompt"`: `"Tindakan ini memerlukan persetujuan Supervisor atau Administrator. Masukkan kredensial akun Admin / Developer:"`
  - `"lbl_auth_username"`: `"Username Admin:"`
  - `"lbl_auth_password"`: `"Password Admin:"`
  - `"btn_authorize"`: `"Otorisasi"`
  - `"btn_cancel_auth"`: `"Batal"`
  - `"msg_auth_failed"`: `"Kredensial tidak valid atau akun bukan Administrator / Developer."`
  - `"msg_auth_denied_title"`: `"Otorisasi Ditolak"`
- [ ] Tambahkan key translasi padanan di `i18n.py` untuk bagian Inggris (`en`).
- [ ] Jalankan pengecekan cepat integritas dictionary `i18n.py`.

---

### Task 2: Implement Admin Authorization Dialog (`admin_auth_dialog.py`)

**Files:**
- Create: `admin_auth_dialog.py`

**Steps:**
- [ ] Buat class `AdminAuthDialog` dan helper function `prompt_admin_authorization(parent, auth_manager, action_name, title, prompt)`:
  - Membuat jendela modal `tk.Toplevel(parent)` dengan tema flat industrial (Header `#1e293b`, accent bar `#6366f1`).
  - Input field Username dan Password (masking `*`).
  - Label penjelas tindakan yang membutuhkan otorisasi (`action_name`).
  - Tombol aksi `Otorisasi` (Primary Button) dan `Batal` (Secondary Button).
  - Binding tombol `<Return>` ke fungsi verifikasi dan `<Escape>` ke pembatalan.
  - Verifikasi menggunakan `auth_manager.authenticate(username, password)`.
  - Pastikan user memiliki `role in ("admin", "developer")`.
  - Mengembalikan `(is_authorized: bool, admin_username: str)`.
- [ ] Terapkan single-focus grab handling yang bersih.

---

### Task 3: Integrate `require_admin_authorization` in `OmegaBatchApp` (`main.py`)

**Files:**
- Modify: `main.py`

**Steps:**
- [ ] Import `prompt_admin_authorization` dari `admin_auth_dialog`.
- [ ] Tambahkan method `require_admin_authorization(self, action_name="Tindakan Sistem", parent=None) -> bool`:
  - Cek `role = (self.current_user.get("role") if self.current_user else "operator").lower()`.
  - Jika `role in ("admin", "developer")`: return `True` (bypass).
  - Jika bukan (operator): panggil `prompt_admin_authorization`.
  - Jika berhasil: log audit message `[AUDIT]` dan return `True`.
  - Jika gagal: log pembatalan dan return `False`.

---

### Task 4: Guard All 8 Anomaly & Alarm Popups in `main.py`

**Files:**
- Modify: `main.py`

**Steps:**
- [ ] **Titik 1 - Hardware Alarm Popup (`show_hardware_alarm_popup`)**:
  - Bungkus `_on_retry()` dan `_on_close()` dengan `self.require_admin_authorization("Reset/Tutup Alarm Hardware", parent=win)`.
  - Intersep protocol `WM_DELETE_WINDOW` agar tidak bisa ditutup silang tanpa otorisasi.
- [ ] **Titik 2 - 3x Consecutive NG Alarm (`_handle_consecutive_ng_alarm`)**:
  - Ganti `messagebox.askyesno` langsung dengan konfirmasi yang dicegat oleh otorisasi admin sebelum mengeksekusi koreksi antrean atau pengabaian alarm.
- [ ] **Titik 3 - Crash Recovery Auto-Stop Dialog (`show_recovery_interrupted_dialog`)**:
  - Bungkus tombol `btn_ok` dan `WM_DELETE_WINDOW` dengan `require_admin_authorization("Konfirmasi Pemulihan Sesi Terhenti", parent=dlg)`.
- [ ] **Titik 4 & 5 - Safety Interlock (DI 3 Emergency Stop & DI 4 Stop Fisik)**:
  - Sebelum operator dapat menutup peringatan interlock atau me-resume saat peringatan aktif, validasi otorisasi jika diperlukan.
- [ ] **Titik 6 - Interlock Koneksi Hardware saat Mulai / Lanjut Cetak**:
  - Intersep dialog konfirmasi lanjut tanpa scanner / printer.
- [ ] **Titik 7 - Upload Master Validation Rejection Card (`show_upload_validation_dialog`)**:
  - Jika ada baris yang ditolak (`rejected_rows`), tombol penutupan dialog (`btn_ok` dan `WM_DELETE_WINDOW`) meminta otorisasi admin untuk memastikan supervisor mengetahui adanya data cacat yang ditolak.
- [ ] **Titik 8 - Error Dialog Teknis Socket & Modbus**:
  - Cegat penutupan dialog error kritis menggunakan otorisasi admin jika user adalah operator.

---

### Task 5: Comprehensive Unit Testing & Verification

**Files:**
- Create: `test_ver6_6_admin_authorization.py`

**Steps:**
- [ ] Tulis test suite `TestVer66AdminAuthorization`:
  - `test_01_admin_and_developer_bypass_authorization`: Role admin dan developer tidak ditanya password.
  - `test_02_operator_with_valid_admin_credentials_passes`: Operator memasukkan admin/admin123 berhasil.
  - `test_03_operator_with_valid_developer_credentials_passes`: Operator memasukkan developer/123456 berhasil.
  - `test_04_operator_with_operator_credentials_rejected`: Operator memasukkan akun operator ditolak.
  - `test_05_operator_cancelled_auth_blocks_action`: Pembatalan otorisasi membatalkan eksekusi aksi.
  - `test_06_hardware_alarm_dismiss_and_retry_guarded`: Tombol dismiss & retry alarm hardware terlindungi.
  - `test_07_consecutive_ng_alarm_guarded`: Alarm 3x NG terlindungi.
  - `test_08_crash_recovery_dialog_guarded`: Dialog crash recovery terlindungi.
  - `test_09_upload_rejection_dialog_guarded`: Dialog rincian penolakan upload terlindungi saat ada data cacat.
- [ ] Jalankan `python -m unittest test_ver6_6_admin_authorization.py`.
- [ ] Jalankan regression test: `python -m unittest test_ver5_ux_refinement.py` dan `python -m unittest test_ver6_5_buffer3_and_init.py`.
- [ ] Git commit seluruh perubahan pada branch `ver6.6`.
