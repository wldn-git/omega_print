import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch
import tkinter as tk

from admin_auth_dialog import AdminAuthDialog
from auth_manager import AuthManager
from data_manager import DataManager
import i18n
from main import OmegaBatchApp


class TestVer84ModalLayoutAndConfigSave(unittest.TestCase):
    """
    Unit test suite untuk ver8.4:
    1. AdminAuthDialog footer buttons utuh (>= 24px) & di dalam batas jendela, termasuk saat muncul pesan error.
    2. Dialog Tarik Data Batch (API Petani App) footer buttons (Batal & Ambil Data Batch) utuh & tidak terpotong.
    3. Sticky Save Bar di Tab Koneksi + tombol Simpan di Scanner & Modbus + badge live dirty/saved state.
    4. Hardening save_hardware_config: field Slave ID kosong (TclError di IntVar) tidak menggagalkan penyimpanan Scan Pairing & Pusher Pulse.
    5. Hardening load_hardware_config: 1 field rusak di config.json tidak membatalkan pemuatan Scan Pairing, Pusher Delay, & Pusher Pulse.
    6. Kunci i18n v8.4 tersedia lengkap (ID & EN) dan bebas emoji/ikon.
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="omega_v84_")
        self.dm = DataManager(base_dir=self.temp_dir)
        self.root = tk.Tk()
        self.root.withdraw()
        with patch("main.LoginDialog"), \
             patch.object(OmegaBatchApp, "start_api_server", return_value=None), \
             patch.object(OmegaBatchApp, "auto_connect_hardware_on_startup", return_value=None), \
             patch.object(OmegaBatchApp, "check_interrupted_session_on_startup", return_value=None), \
             patch.object(OmegaBatchApp, "_start_ink_polling_thread", return_value=None), \
             patch.object(OmegaBatchApp, "_start_hardware_watchdog_thread", return_value=None):
            self.app = OmegaBatchApp(self.root)
        self.app.data_manager = self.dm
        self.app.is_simulation.set(True)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_01_admin_auth_dialog_footer_buttons_unclipped(self):
        """Verifikasi dialog Otorisasi Supervisor/Admin tidak memotong tombol footer (termasuk saat error muncul)."""
        am = AuthManager(data_dir=os.path.join(self.temp_dir, "data"))
        captured = {}
        self.root.deiconify()
        self.root.update()

        def _inspect_and_close(win_self):
            win_self.update()
            slaves = list(win_self.pack_slaves())
            dlg_h = win_self.winfo_height()
            ok_h = dlg_ref["obj"].btn_ok.winfo_height()
            cancel_h = dlg_ref["obj"].btn_cancel.winfo_height()
            ok_bottom = dlg_ref["obj"].f_btn.winfo_y() + dlg_ref["obj"].btn_ok.winfo_y() + ok_h

            # Picu pesan error (password kosong) & pastikan tombol tetap lega setelah _fit_geometry()
            dlg_ref["obj"]._on_submit()
            win_self.update()
            err_dlg_h = win_self.winfo_height()
            err_ok_h = dlg_ref["obj"].btn_ok.winfo_height()
            err_ok_bottom = dlg_ref["obj"].f_btn.winfo_y() + dlg_ref["obj"].btn_ok.winfo_y() + err_ok_h

            captured.update({
                "footer_before_body": slaves.index(dlg_ref["obj"].f_btn) < len(slaves) - 1,
                "dlg_h": dlg_h, "ok_h": ok_h, "cancel_h": cancel_h, "ok_bottom": ok_bottom,
                "err_dlg_h": err_dlg_h, "err_ok_h": err_ok_h, "err_ok_bottom": err_ok_bottom,
            })
            dlg_ref["obj"]._on_cancel()

        dlg_ref = {}
        orig_init = AdminAuthDialog.__init__

        def _capture_init(self_dlg, *args, **kwargs):
            dlg_ref["obj"] = self_dlg
            return orig_init(self_dlg, *args, **kwargs)

        try:
            with patch.object(AdminAuthDialog, "__init__", _capture_init), \
                 patch.object(tk.Toplevel, "wait_window", _inspect_and_close):
                AdminAuthDialog(self.root, am, action_name="Tutup / Abaikan Alarm Hardware")
        finally:
            self.root.withdraw()

        self.assertTrue(captured["footer_before_body"], "Footer tombol wajib di-pack SEBELUM f_body")
        self.assertGreaterEqual(captured["ok_h"], 24, f"Tombol Otorisasi terpotong: {captured}")
        self.assertGreaterEqual(captured["cancel_h"], 24, f"Tombol Batal terpotong: {captured}")
        self.assertLessEqual(captured["ok_bottom"], captured["dlg_h"], f"Footer keluar batas dialog: {captured}")
        self.assertGreaterEqual(captured["err_ok_h"], 24, f"Tombol Otorisasi terpotong setelah error: {captured}")
        self.assertLessEqual(captured["err_ok_bottom"], captured["err_dlg_h"], f"Footer keluar batas setelah error: {captured}")

    def test_02_petani_batch_dialog_footer_buttons_unclipped(self):
        """Verifikasi dialog Tarik Data Batch (API Petani App) menampilkan tombol Batal & Ambil Data Batch secara utuh."""
        self.root.deiconify()
        self.root.update()
        before = set(self.root.winfo_children())
        self.app.open_petani_api_batch_dialog()
        after = [w for w in self.root.winfo_children() if w not in before and isinstance(w, tk.Toplevel)]
        self.assertEqual(len(after), 1)
        dlg = after[0]
        try:
            dlg.update()
            slaves = list(dlg.pack_slaves())
            self.assertLess(slaves.index(dlg.f_btns), len(slaves) - 1, "Footer tombol dialog API Petani wajib di-pack SEBELUM f_body")
            dlg_h = dlg.winfo_height()
            fetch_h = dlg.btn_fetch.winfo_height()
            cancel_h = dlg.btn_cancel.winfo_height()
            fetch_bottom = dlg.f_btns.winfo_y() + dlg.btn_fetch.winfo_y() + fetch_h
            self.assertGreaterEqual(fetch_h, 24, f"Tombol Ambil Data Batch terpotong: h={fetch_h}")
            self.assertGreaterEqual(cancel_h, 24, f"Tombol Batal terpotong: h={cancel_h}")
            self.assertLessEqual(fetch_bottom, dlg_h, f"Footer dialog API Petani keluar batas: {fetch_bottom} > {dlg_h}")
        finally:
            try:
                dlg.grab_release()
                dlg.destroy()
            except Exception:
                pass
            self.root.withdraw()

    def test_03_sticky_save_bar_and_live_dirty_state_badge(self):
        """Verifikasi Sticky Save Bar, tombol Simpan di Scanner & Modbus, serta badge live dirty/saved state."""
        self.assertTrue(hasattr(self.app, "btn_save_all_cfg"))
        self.assertTrue(hasattr(self.app, "btn_save_scanner_cfg"))
        self.assertTrue(hasattr(self.app, "btn_save_modbus_cfg"))
        self.assertTrue(hasattr(self.app, "lbl_cfg_save_state"))

        # Awal bersih (tidak dirty)
        self.app._config_dirty = False
        self.app._update_config_save_badge()
        self.assertEqual(self.app.lbl_cfg_save_state.cget("fg"), "#15803d")

        # Edit Scan Pairing & Pusher Pulse -> badge langsung kuning ("Ada perubahan belum disimpan")
        self.app.dual_scan_timeout_var.set("3500")
        self.app.pusher_pulse_var.set("450")
        self.assertTrue(self.app._config_dirty)
        self.assertEqual(self.app.lbl_cfg_save_state.cget("fg"), "#b45309")

        # Simpan konfigurasi -> badge balik hijau ("Tersimpan (HH:MM:SS)") & nilai tertulis ke config.json
        with patch("main.messagebox.showinfo"):
            ok = self.app.save_hardware_config(show_msg=True)
        self.assertTrue(ok)
        self.assertFalse(self.app._config_dirty)
        self.assertEqual(self.app.lbl_cfg_save_state.cget("fg"), "#15803d")

        saved_cfg = self.dm.load_config()
        self.assertEqual(saved_cfg.get("dual_scan_timeout"), "3500")
        self.assertEqual(saved_cfg.get("pusher_pulse"), "450")

    def test_04_empty_slave_id_does_not_abort_saving_pairing_and_pusher_pulse(self):
        """Regresi bug close/save: ketika Entry Slave ID kosong (IntVar -> TclError), Scan Pairing & Pusher Pulse TETAP tersimpan."""
        self.app.dual_scan_timeout_var.set("4200")
        self.app.pusher_delay_var.set("120")
        self.app.pusher_pulse_var.set("600")
        # Simulasikan Entry Slave ID kosong (raw Tk set "" pada IntVar)
        self.root.tk.call("set", str(self.app.slave_id), "")

        ok = self.app.save_hardware_config(show_msg=False)
        self.assertTrue(ok)

        saved_cfg = self.dm.load_config()
        self.assertEqual(saved_cfg.get("dual_scan_timeout"), "4200")
        self.assertEqual(saved_cfg.get("pusher_delay"), "120")
        self.assertEqual(saved_cfg.get("pusher_pulse"), "600")
        self.assertEqual(saved_cfg.get("slave_id"), 1)

    def test_05_corrupt_config_field_does_not_revert_pairing_and_pusher_pulse_to_default(self):
        """Hardening load_hardware_config: 1 field rusak (misal slave_id='INVALID') tidak menggagalkan pemuatan field lain."""
        with open(self.dm.config_file, "w", encoding="utf-8") as f:
            json.dump({
                "slave_id": "INVALID_NUM",
                "dual_scan_timeout": "3750",
                "pusher_delay": "250",
                "pusher_pulse": "400",
                "petani_base_url": "https://staging.petani-nk.com",
            }, f)

        self.app.load_hardware_config()
        self.assertEqual(self.app.dual_scan_timeout_var.get(), "3750")
        self.assertEqual(self.app.pusher_delay_var.get(), "250")
        self.assertEqual(self.app.pusher_pulse_var.get(), "400")
        self.assertEqual(self.app.petani_base_url.get(), "https://staging.petani-nk.com")
        self.assertEqual(self.app.slave_id.get(), 1)
        self.assertFalse(self.app._config_dirty)

    def test_06_i18n_v84_keys_complete_and_no_text_icons(self):
        """Pastikan kunci i18n baru v8.4 lengkap (ID & EN) dan bersih dari emoji/text icon."""
        keys = [
            "btn_save_all_cfg",
            "cfg_status_saved",
            "cfg_status_saved_at",
            "cfg_status_unsaved",
            "cfg_sticky_hint",
        ]
        for lang in ("id", "en"):
            for k in keys:
                self.assertIn(k, i18n.TRANSLATIONS[lang])
                val = i18n.TRANSLATIONS[lang][k]
                bad = [c for c in val if ord(c) > 0x2000 and c not in "\u2014\u2013\u2022\u2018\u2019\u201c\u201d\u2026"]
                self.assertEqual(bad, [], f"Karakter ikon ditemukan pada {lang}.{k}: {bad}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
