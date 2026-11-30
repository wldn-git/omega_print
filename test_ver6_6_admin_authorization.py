# test_ver6_6_admin_authorization.py
import os
import unittest
import tkinter as tk
from unittest.mock import MagicMock, patch

from auth_manager import AuthManager
from admin_auth_dialog import AdminAuthDialog, prompt_admin_authorization
import main
from main import OmegaBatchApp

class TestVer66AdminAuthorization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()
        with patch('main.LoginDialog'), \
             patch.object(OmegaBatchApp, 'start_api_server'), \
             patch.object(OmegaBatchApp, 'auto_connect_hardware_on_startup'), \
             patch.object(OmegaBatchApp, 'check_interrupted_session_on_startup'), \
             patch.object(OmegaBatchApp, '_start_ink_polling_thread'), \
             patch.object(OmegaBatchApp, '_start_hardware_watchdog_thread'):
            cls.app = OmegaBatchApp(cls.root)
            cls.app.printer.check_status = lambda ip, port: (True, 'OK')
            cls.app.printer.get_ink_levels = lambda ip, port: [100.0, 100.0]

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        self.app.current_user = {"username": "operator", "role": "operator", "name": "Operator Produksi"}
        self.app.history_records.clear()

    def tearDown(self):
        # Bersihkan dialog alarm yang tersisa
        if hasattr(self.app, '_active_alarm_dialogs'):
            for dev, win in list(self.app._active_alarm_dialogs.items()):
                try:
                    win.grab_release()
                    win.destroy()
                except Exception:
                    pass
            self.app._active_alarm_dialogs.clear()

    def test_01_admin_role_bypasses_authorization(self):
        """Verifikasi bahwa akun role 'admin' langsung lolos tanpa popup otorisasi (bypass)"""
        self.app.current_user = {"username": "admin", "role": "admin", "name": "Administrator"}
        with patch('main.prompt_admin_authorization') as mock_prompt:
            allowed = self.app.require_admin_authorization("Tutup Alarm Test", parent=self.root)
            self.assertTrue(allowed)
            mock_prompt.assert_not_called()

    def test_02_developer_role_bypasses_authorization(self):
        """Verifikasi bahwa akun role 'developer' langsung lolos tanpa popup otorisasi (bypass)"""
        self.app.current_user = {"username": "developer", "role": "developer", "name": "System Engineer"}
        with patch('main.prompt_admin_authorization') as mock_prompt:
            allowed = self.app.require_admin_authorization("Tutup Alarm Test", parent=self.root)
            self.assertTrue(allowed)
            mock_prompt.assert_not_called()

    def test_03_operator_with_valid_admin_credentials_passes(self):
        """Verifikasi bahwa akun operator meminta otorisasi dan lolos jika kredensial admin valid"""
        self.app.current_user = {"username": "operator", "role": "operator", "name": "Operator Produksi"}
        with patch('main.prompt_admin_authorization', return_value=(True, "admin")) as mock_prompt:
            allowed = self.app.require_admin_authorization("Tutup Alarm Test", parent=self.root)
            self.assertTrue(allowed)
            mock_prompt.assert_called_once()

    def test_04_operator_with_valid_developer_credentials_passes(self):
        """Verifikasi bahwa akun operator meminta otorisasi dan lolos jika kredensial developer valid"""
        self.app.current_user = {"username": "operator", "role": "operator", "name": "Operator Produksi"}
        with patch('main.prompt_admin_authorization', return_value=(True, "developer")) as mock_prompt:
            allowed = self.app.require_admin_authorization("Koreksi Antrean", parent=self.root)
            self.assertTrue(allowed)
            mock_prompt.assert_called_once()

    def test_05_operator_cancelled_authorization_blocked(self):
        """Verifikasi bahwa jika operator membatalkan otorisasi, tindakan ditolak (returns False)"""
        self.app.current_user = {"username": "operator", "role": "operator", "name": "Operator Produksi"}
        with patch('main.prompt_admin_authorization', return_value=(False, "")) as mock_prompt:
            allowed = self.app.require_admin_authorization("Tutup Alarm", parent=self.root)
            self.assertFalse(allowed)
            mock_prompt.assert_called_once()

    def test_06_admin_auth_dialog_rejects_operator_credentials(self):
        """Verifikasi bahwa dialog otorisasi menolak jika yang dimasukkan adalah akun bertipe operator"""
        am = self.app.auth_manager
        
        # Test unit langsung pada logika submit dialog
        with patch.object(AdminAuthDialog, '_create_dialog'):
            dlg = AdminAuthDialog(self.root, am, action_name="Test")
            dlg.var_user = MagicMock()
            dlg.var_pass = MagicMock()
            dlg.lbl_err = MagicMock()
            dlg.ent_user = MagicMock()
            dlg.ent_pass = MagicMock()
            dlg.dialog = MagicMock()

            # 1. Kredensial operator
            dlg.var_user.get.return_value = "operator"
            dlg.var_pass.get.return_value = "operator123"
            dlg._on_submit()
            self.assertEqual(dlg.result, (False, ""))
            dlg.lbl_err.config.assert_called()

            # 2. Kredensial salah
            dlg.var_user.get.return_value = "admin"
            dlg.var_pass.get.return_value = "wrong_password"
            dlg._on_submit()
            self.assertEqual(dlg.result, (False, ""))
            dlg.lbl_err.config.assert_called()

            # 3. Kredensial admin benar
            dlg.var_user.get.return_value = "admin"
            dlg.var_pass.get.return_value = "admin123"
            dlg._on_submit()
            self.assertEqual(dlg.result, (True, "admin"))

            # 4. Kredensial developer benar
            dlg.var_user.get.return_value = "developer"
            dlg.var_pass.get.return_value = "123456"
            dlg._on_submit()
            self.assertEqual(dlg.result, (True, "developer"))

    def test_07_hardware_alarm_guarded_against_unauthorized_dismiss(self):
        """Verifikasi popup alarm hardware tidak dapat di-dismiss atau di-retry tanpa otorisasi admin"""
        self.app.current_user = {"username": "operator", "role": "operator"}
        self.app.show_hardware_alarm_popup("printer")
        self.root.update()

        win = self.app._active_alarm_dialogs.get("printer")
        self.assertIsNotNone(win)
        self.assertTrue(win.winfo_exists())

        # Operator mencoba klik Dismiss, tetapi membatalkan otorisasi admin
        with patch.object(self.app, 'require_admin_authorization', return_value=False):
            win.btn_close.invoke()
            self.root.update()
            # Dialog HARUS TETAP ADA (tidak boleh tertutup!)
            self.assertIn("printer", self.app._active_alarm_dialogs)
            self.assertTrue(win.winfo_exists())

        # Operator memasukkan kredensial admin valid (otorisasi sukses)
        with patch.object(self.app, 'require_admin_authorization', return_value=True):
            win.btn_close.invoke()
            self.root.update()
            # Sekarang dialog harus tertutup bersih
            self.assertNotIn("printer", self.app._active_alarm_dialogs)

    def test_08_upload_rejection_dialog_guarded_when_invalid_rows_exist(self):
        """Verifikasi dialog ringkasan upload meminta otorisasi admin saat ditutup jika terdapat baris ditolak"""
        self.app.current_user = {"username": "operator", "role": "operator"}
        dummy_summary = {
            "files_processed": 1,
            "total_loaded": 10,
            "valid_count": 8,
            "invalid_count": 2,
            "rejected_rows": [{"Row": 2, "File": "f.xlsx", "Coupon": "C1", "Reason": "Duplikat", "History_Status": "NG"}]
        }
        self.app.show_upload_validation_dialog(dummy_summary)
        dlg = getattr(self.app, "_last_validation_dlg", None)
        self.assertIsNotNone(dlg)

        try:
            # 1. Operator mencoba tutup tanpa otorisasi -> dialog tetap ada
            with patch.object(self.app, 'require_admin_authorization', return_value=False) as mock_auth:
                dlg.btn_ok.invoke()
                self.root.update()
                mock_auth.assert_called()
                self.assertTrue(dlg.winfo_exists(), "Dialog tidak boleh tertutup jika otorisasi ditolak!")

            # 2. Operator memasukkan otorisasi admin berhasil -> dialog tertutup
            with patch.object(self.app, 'require_admin_authorization', return_value=True) as mock_auth:
                dlg.btn_ok.invoke()
                self.root.update()
                mock_auth.assert_called()

        finally:
            try:
                dlg.destroy()
            except Exception:
                pass

    def test_09_recovery_dialog_guarded_against_operator_dismiss(self):
        """Verifikasi dialog recovery crash tidak dapat ditutup operator tanpa persetujuan supervisor"""
        self.app.current_user = {"username": "operator", "role": "operator"}
        dummy_res = {
            "po": "PO-100", "batch": "B-100", "total": 10,
            "total_ok": 5, "total_ng": 2, "total_unused": 3,
            "report_path": "C:/dummy/test.xlsx"
        }
        self.app.show_recovery_interrupted_dialog(dummy_res)
        dlg = getattr(self.app, "_last_recovery_dlg", None)
        self.assertIsNotNone(dlg)

        try:
            # 1. Operator mencoba tutup dengan otorisasi dibatalkan -> dialog tetap terbuka
            with patch.object(self.app, 'require_admin_authorization', return_value=False) as mock_auth:
                dlg.btn_close.invoke()
                self.root.update()
                mock_auth.assert_called()
                self.assertTrue(dlg.winfo_exists())

            # 2. Otorisasi disetujui -> dialog tertutup
            with patch.object(self.app, 'require_admin_authorization', return_value=True) as mock_auth:
                dlg.btn_close.invoke()
                self.root.update()
                mock_auth.assert_called()
        finally:
            try:
                dlg.destroy()
            except Exception:
                pass

if __name__ == "__main__":
    unittest.main()
