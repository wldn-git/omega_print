# test_ver6_auto_stop_recovery.py
"""
Unit test suite untuk memverifikasi fitur Auto-Stop Crash / Power-Loss Recovery (ver6.0):
1. Write-Ahead Session Journaling di DataManager (start, append, clear, get).
2. Pemulihan sesi terhenti (recover_interrupted_session) menghitung UNUSED secara akurat dan menghasilkan file Excel.
3. Integrasi Startup Recovery di Main App (check_interrupted_session_on_startup).
4. Penutupan bersih pada batch normal dan manual STOP tidak meninggalkan file sesi.
"""

import os
import sys
import json
import time
import shutil
import unittest
from unittest.mock import MagicMock, patch

import tkinter as tk
from data_manager import DataManager

class TestVer6AutoStopRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.test_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_runtime_ver6")
        os.makedirs(cls.test_dir, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(cls.test_dir):
            try:
                shutil.rmtree(cls.test_dir)
            except Exception:
                pass

    def setUp(self):
        self.dm = DataManager(base_dir=self.test_dir)
        # Pastikan tidak ada sesi tersisa dari test sebelumnya
        self.dm.clear_batch_session()

    def tearDown(self):
        self.dm.clear_batch_session()

    def test_01_session_journaling_lifecycle(self):
        """Memastikan siklus hidup Write-Ahead Session Journaling (start, append, get, clear) bekerja atomic di disk"""
        po = "1100001149"
        batch = "21272309"
        source = "Master_Batch_09.xlsx"
        target = 5
        raw_coupons = [
            {"no": i, "sku": f"SKU_{i}", "qr": f"QR_{i}", "mat": f"MAT_{i}"}
            for i in range(1, 6)
        ]

        # 1. Start Session
        ok_start = self.dm.start_batch_session(
            po=po, batch=batch, source_filename=source,
            total_target=target, raw_coupons=raw_coupons
        )
        self.assertTrue(ok_start)
        self.assertTrue(os.path.exists(self.dm.active_session_file))

        session = self.dm.get_active_batch_session()
        self.assertIsNotNone(session)
        self.assertEqual(session["po"], po)
        self.assertEqual(session["batch"], batch)
        self.assertEqual(session["total_target"], 5)
        self.assertEqual(len(session["raw_coupons"]), 5)
        self.assertEqual(len(session["judged_records"]), 0)

        # 2. Append Judged Record Box 1 (OK)
        rec1 = {
            "No": 1, "SKU": "SKU_1", "QR": "QR_1", "Matl Code": "MAT_1",
            "Status": "OK", "Scanner 1": "QR_1", "Scanner 2": "QR_1",
            "Time Stamp": "2026-11-23 23:00:00", "Cycle": 1
        }
        ok_app1 = self.dm.append_session_record(rec1)
        self.assertTrue(ok_app1)

        # 3. Append Judged Record Box 2 (NG)
        rec2 = {
            "No": 2, "SKU": "SKU_2", "QR": "QR_2", "Matl Code": "MAT_2",
            "Status": "NG", "Scanner 1": "NOREAD", "Scanner 2": "QR_2",
            "Time Stamp": "2026-11-23 23:00:03", "Cycle": 1
        }
        ok_app2 = self.dm.append_session_record(rec2)
        self.assertTrue(ok_app2)

        # 4. Verifikasi isi di disk
        session_after = self.dm.get_active_batch_session()
        self.assertEqual(len(session_after["judged_records"]), 2)
        self.assertEqual(session_after["judged_records"][0]["Status"], "OK")
        self.assertEqual(session_after["judged_records"][1]["Status"], "NG")

        # 5. Clear Session
        ok_clear = self.dm.clear_batch_session()
        self.assertTrue(ok_clear)
        self.assertFalse(os.path.exists(self.dm.active_session_file))
        self.assertIsNone(self.dm.get_active_batch_session())

    def test_02_recover_interrupted_session_option_a_auto_stop(self):
        """Memastikan recover_interrupted_session menandai sisa kupon sebagai UNUSED dan mengekspor laporan resmi"""
        po = "1100001150"
        batch = "21272310"
        source = "Master_Batch_10.xlsx"
        target = 10
        raw_coupons = [
            {"no": i, "sku": f"SKU_{i}", "qr": f"QR_{i}", "mat": f"MAT_{i}"}
            for i in range(1, 11)
        ]

        self.dm.start_batch_session(
            po=po, batch=batch, source_filename=source,
            total_target=target, raw_coupons=raw_coupons
        )

        # Simulasikan baru 3 kardus yang selesai (2 OK, 1 NG), lalu PC mati mendadak
        self.dm.append_session_record({
            "No": 1, "SKU": "SKU_1", "QR": "QR_1", "Matl Code": "MAT_1",
            "Status": "OK", "Scanner 1": "QR_1", "Scanner 2": "QR_1",
            "Time Stamp": "2026-11-23 23:00:00", "Cycle": 1
        })
        self.dm.append_session_record({
            "No": 2, "SKU": "SKU_2", "QR": "QR_2", "Matl Code": "MAT_2",
            "Status": "NG", "Scanner 1": "MISMATCH", "Scanner 2": "MISMATCH",
            "Time Stamp": "2026-11-23 23:00:02", "Cycle": 1
        })
        self.dm.append_session_record({
            "No": 3, "SKU": "SKU_3", "QR": "QR_3", "Matl Code": "MAT_3",
            "Status": "OK", "Scanner 1": "QR_3", "Scanner 2": "QR_3",
            "Time Stamp": "2026-11-23 23:00:04", "Cycle": 1
        })

        # Saat aplikasi menyala kembali, jalankan recovery
        res = self.dm.recover_interrupted_session()

        self.assertTrue(res["success"])
        self.assertEqual(res["po"], po)
        self.assertEqual(res["batch"], batch)
        self.assertEqual(res["total_target"], 10)
        self.assertEqual(res["total_ok"], 2)
        self.assertEqual(res["total_ng"], 1)
        self.assertEqual(res["total_unused"], 7)  # 10 - 3 = 7
        self.assertEqual(res["records_count"], 10)

        # Pastikan file laporan Excel dibuat dengan suffix INTERRUPTED
        report_path = res["report_path"]
        self.assertTrue(os.path.exists(report_path))
        self.assertIn("INTERRUPTED", report_path)

        # Pastikan sesi aktif terhapus dari disk setelah recovery
        self.assertIsNone(self.dm.get_active_batch_session())

    def test_03_main_app_startup_auto_stop_recovery_flow(self):
        """Memastikan fungsi check_interrupted_session_on_startup di main.py mendeteksi dan menampilkan dialog recovery"""
        from main import OmegaBatchApp

        root = tk.Tk()
        root.withdraw()

        try:
            with patch('main.LoginDialog'), \
                 patch.object(OmegaBatchApp, 'start_api_server'), \
                 patch.object(OmegaBatchApp, 'auto_connect_hardware_on_startup'):
                app = OmegaBatchApp(root)

            # Siapkan sesi terhenti di disk
            app.data_manager.start_batch_session(
                po="1100001155", batch="21272315", source_filename="Test_Batch.xlsx",
                total_target=5, raw_coupons=[{"no": i, "sku": "S", "qr": f"Q{i}", "mat": "M"} for i in range(1, 6)]
            )
            app.data_manager.append_session_record({
                "No": 1, "SKU": "S", "QR": "Q1", "Matl Code": "M",
                "Status": "OK", "Scanner 1": "Q1", "Scanner 2": "Q1",
                "Time Stamp": "2026-11-23 23:05:00", "Cycle": 1
            })

            with patch.object(app, 'show_recovery_interrupted_dialog') as mock_dlg, \
                 patch.object(app, 'require_admin_authorization', return_value=True):
                app.check_interrupted_session_on_startup()
                choice_dlg = getattr(app, '_last_checkpoint_choice_dlg', None)
                self.assertIsNotNone(choice_dlg)
                choice_dlg.btn_autostop.invoke()
                mock_dlg.assert_called_once()
                args, _ = mock_dlg.call_args
                res = args[0]
                self.assertEqual(res["po"], "1100001155")
                self.assertEqual(res["batch"], "21272315")
                self.assertEqual(res["total_ok"], 1)
                self.assertEqual(res["total_ng"], 0)
                self.assertEqual(res["total_unused"], 4)
        finally:
            try:
                root.destroy()
            except Exception:
                pass

if __name__ == '__main__':
    suite = unittest.TestLoader().loadTestsFromTestCase(TestVer6AutoStopRecovery)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    import os
    os._exit(0 if result.wasSuccessful() else 1)
