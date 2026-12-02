import os
import tempfile
import datetime
import unittest
import tkinter as tk
import pandas as pd

import i18n
from data_manager import DataManager
from main import OmegaBatchApp


class TestVer69RejectedUploadHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()
        cls.app = OmegaBatchApp(cls.root)
        cls.app._warmup_remaining = 0
        cls.app.cancel_warmup_lock()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.dm = DataManager(base_dir=self.tmpdir.name)
        self.dm.set_history_retention_days(14)
        self.orig_dm = self.app.data_manager
        self.app.data_manager = self.dm
        self.app.current_user = {"username": "operator", "role": "OPERATOR", "full_name": "Operator"}
        i18n.i18n.set_lang("id")
        self.app.apply_language()

    def tearDown(self):
        for attr in ("_last_validation_dlg", "_last_rejected_history_dlg"):
            dlg = getattr(self.app, attr, None)
            if dlg is not None:
                try:
                    dlg.destroy()
                except Exception:
                    pass
                setattr(self.app, attr, None)
        self.app.data_manager = self.orig_dm
        self.tmpdir.cleanup()

    def _sample_summary(self):
        return {
            "total_loaded": 5,
            "valid_count": 2,
            "invalid_count": 3,
            "files_processed": 1,
            "retention_days": 14,
            "_source_files": ["C:/uploads/Batch_12344321.xlsx"],
            "rejected_rows": [
                {
                    "Row": 2, "File": "Batch_12344321.xlsx", "SKU": "NK6172",
                    "Coupon": "CPN_PASS_01", "Material": "MAT-1", "PO": "PO-1", "Batch": "12344321",
                    "History_Status": "PASS", "Reusable": False,
                    "Reason": "Kupon duplikat riwayat produksi [Status: PASS] (tgl 2026-12-02 - 14 hari terakhir)"
                },
                {
                    "Row": 3, "File": "Batch_12344321.xlsx", "SKU": "NK6172",
                    "Coupon": "CPN_FAIL_01", "Material": "MAT-2", "PO": "PO-1", "Batch": "12344321",
                    "History_Status": "FAIL", "Reusable": False,
                    "Reason": "Kupon duplikat riwayat produksi [Status: FAIL] (tgl 2026-12-02 - 14 hari terakhir)"
                },
                {
                    "Row": 4, "File": "Batch_12344321.xlsx", "SKU": "NK6172",
                    "Coupon": "CPN_UNUSED_01", "Material": "MAT-3", "PO": "PO-1", "Batch": "12344321",
                    "History_Status": "UNUSED", "Reusable": True,
                    "Reason": "Kupon duplikat riwayat produksi [Status: UNUSED] (tgl 2026-12-02 - 14 hari terakhir)"
                },
            ],
        }

    def test_auto_archive_on_invalid_upload_and_retention_cleanup(self):
        """Verifikasi auto-archive saat popup validasi dibuka dan pembersihan otomatis sesuai data retention period"""
        summary = self._sample_summary()
        self.app.show_upload_validation_dialog(summary)
        dlg = self.app._last_validation_dlg
        self.assertIsNotNone(dlg.archived_history_id)
        dlg.destroy()
        self.app._last_validation_dlg = None

        # 1. Arsip otomatis langsung tersedia tanpa user sempat klik Download Rejected CSV
        sessions = self.dm.get_rejected_upload_history()
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["User"], "operator")
        self.assertEqual(sessions[0]["Source_Files"], "Batch_12344321.xlsx")
        self.assertEqual(sessions[0]["Invalid"], "3")
        self.assertTrue(os.path.isfile(sessions[0]["CSV_Path"]))

        rows = self.dm.load_rejected_upload_rows(sessions[0]["CSV_Path"])
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]["Coupon"], "CPN_FAIL_01")

        # 2. Tambahkan arsip lama (20 hari lalu) ketika retensi = 14 hari -> harus otomatis terhapus
        old_ts = (datetime.datetime.now() - datetime.timedelta(days=20)).strftime("%Y-%m-%d %H:%M:%S")
        old_summary = {
            "total_loaded": 1, "valid_count": 0, "invalid_count": 1,
            "rejected_rows": [{
                "Row": 2, "File": "Old_File.xlsx", "SKU": "NK6172",
                "Coupon": "CPN_OLD_99", "Material": "MAT-9", "PO": "", "Batch": "99999",
                "History_Status": "FAIL", "Reason": "Duplikat lama"
            }]
        }
        old_entry = self.dm.save_rejected_upload_history(old_summary, username="admin", timestamp=old_ts)
        self.assertIsNotNone(old_entry)
        old_csv_path = old_entry["CSV_Path"]
        self.assertTrue(os.path.isfile(old_csv_path))

        # Pemanggilan get_rejected_upload_history() otomatis menjalankan cleanup sesuai retention_days (14)
        remaining = self.dm.get_rejected_upload_history()
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["Source_Files"], "Batch_12344321.xlsx")
        self.assertFalse(os.path.exists(old_csv_path))

    def test_opsi_a_dialog_readonly_search_and_download_csv(self):
        """Verifikasi tombol Opsi A, dialog Read-Only, pencarian Kode Kupon, dan Download Ulang CSV"""
        # 1. Cek tombol Opsi A bilingual (ID & EN)
        self.assertTrue(hasattr(self.app, "btn_rejected_history"))
        self.assertEqual(self.app.btn_rejected_history.cget("text"), "Riwayat Invalid")
        i18n.i18n.set_lang("en")
        self.app.apply_language()
        self.assertEqual(self.app.btn_rejected_history.cget("text"), "Rejected History")
        i18n.i18n.set_lang("id")
        self.app.apply_language()

        # 2. Simpan 2 sesi arsip berbeda
        self.dm.save_rejected_upload_history(self._sample_summary(), username="operator")
        other_summary = {
            "total_loaded": 2, "valid_count": 1, "invalid_count": 1,
            "rejected_rows": [{
                "Row": 5, "File": "File_Lain.xlsx", "SKU": "NK9999",
                "Coupon": "CPN_OTHER_77", "Material": "MAT-7", "PO": "", "Batch": "55555",
                "History_Status": "PASS", "Reason": "Sudah PASS sebelumnya"
            }]
        }
        self.dm.save_rejected_upload_history(other_summary, username="admin")

        # 3. Buka dialog Riwayat Invalid (Opsi A - Read Only)
        self.app.open_rejected_history_dialog()
        dlg = self.app._last_rejected_history_dlg
        self.assertIsNotNone(dlg)

        # Pastikan Read-Only: TIDAK ada tombol/atribut REUSE, kolom detail hanya 5 (tanpa kolom Select)
        self.assertFalse(hasattr(dlg, "btn_reuse_unused"))
        self.assertEqual(len(dlg.tree_detail["columns"]), 5)
        self.assertEqual(len(dlg.tree_sessions.get_children()), 2)

        # 3b. Pastikan kotak Cari File / Kupon berupa combobox editable berisi daftar nama file riwayat
        self.assertEqual(str(dlg.entry_search.cget("state")), "normal")
        file_options = list(dlg.entry_search["values"])
        self.assertIn("Batch_12344321.xlsx", file_options)
        self.assertIn("File_Lain.xlsx", file_options)

        # Ketik sebagian nama file 'File_L' -> daftar dropdown tersaring ke 'File_Lain.xlsx'
        dlg.search_var.set("File_L")
        dlg.on_search_keyrelease()
        self.assertEqual(list(dlg.entry_search["values"]), ["File_Lain.xlsx"])

        # Pilih 'File_Lain.xlsx' -> langsung memfilter sesi ke 1 sesi tersebut, lalu postcommand pulihkan daftar penuh
        dlg.search_var.set("File_Lain.xlsx")
        dlg.load_sessions()
        self.assertEqual(len(dlg.tree_sessions.get_children()), 1)
        dlg.on_search_postcommand()
        self.assertEqual(len(list(dlg.entry_search["values"])), 2)

        # 4. Cari berdasarkan kode kupon 'CPN_FAIL_01' -> hanya 1 sesi tampil & baris cocok tampil
        dlg.search_var.set("CPN_FAIL_01")
        dlg.load_sessions()
        self.assertEqual(len(dlg.tree_sessions.get_children()), 1)
        det_items = dlg.tree_detail.get_children()
        self.assertEqual(len(det_items), 1)
        self.assertEqual(dlg.tree_detail.item(det_items[0])["values"][2], "CPN_FAIL_01")

        # 5. Download Rejected CSV ulang dari dialog riwayat
        export_fp = os.path.join(self.tmpdir.name, "re_exported_rejected.csv")
        ok = dlg.export_selected_csv(target_path=export_fp)
        self.assertTrue(ok)
        self.assertTrue(os.path.isfile(export_fp))
        df_exp = pd.read_csv(export_fp, dtype=str, keep_default_na=False)
        self.assertEqual(len(df_exp), 3)
        self.assertIn("CPN_FAIL_01", df_exp["Coupon"].tolist())
        self.assertNotIn("Reusable", df_exp.columns)

    def test_reuse_updates_archived_rejected_history(self):
        """Verifikasi jika kupon UNUSED di-REUSE sebelum popup ditutup, arsip riwayat otomatis tersinkronisasi"""
        summary = self._sample_summary()
        archived = self.dm.save_rejected_upload_history(summary, username="admin")
        self.assertIsNotNone(archived)
        hist_id = archived["ID"]

        # Simulasikan 1 kupon UNUSED di-REUSE -> tersisa 2 baris invalid (PASS & FAIL)
        remaining_rows = [r for r in summary["rejected_rows"] if r["History_Status"] != "UNUSED"]
        updated = self.dm.update_rejected_upload_history_after_reuse(
            hist_id, remaining_rows, valid_count=3, reused_delta=1
        )
        self.assertTrue(updated)

        sessions = self.dm.get_rejected_upload_history()
        self.assertEqual(len(sessions), 1)
        self.assertEqual(sessions[0]["Valid"], "3")
        self.assertEqual(sessions[0]["Invalid"], "2")
        self.assertEqual(sessions[0]["Reused"], "1")

        rows_after = self.dm.load_rejected_upload_rows(sessions[0]["CSV_Path"])
        self.assertEqual(len(rows_after), 2)
        self.assertNotIn("CPN_UNUSED_01", [r["Coupon"] for r in rows_after])


if __name__ == "__main__":
    unittest.main()
