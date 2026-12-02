# test_ver6_8_reuse_unused_coupons.py
import os
import tempfile
import unittest
import tkinter as tk
from unittest.mock import patch
import pandas as pd

from data_manager import DataManager
from main import OmegaBatchApp


UPLOAD_COLS = [
    "ProductSKU", "CouponCode", "MaterialCode", "PO",
    "Batch", "Tanggal Packing", "Remark", "Tanggal Generate"
]


class TestVer68ReuseUnusedDataManager(unittest.TestCase):
    """Unit test DataManager untuk fitur REUSE khusus kupon UNUSED (ver6.8)"""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.dm = DataManager(base_dir=self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_01_reuse_only_unused_removes_index_keeps_excel_archive_and_inserts_ready(self):
        # 1. Simpan 1 riwayat produksi berisi 1 PASS, 1 FAIL, dan 3 UNUSED
        hist_records = [
            {"ProductSKU": "NK6172", "CouponCode": "CPN_PASS_1", "MaterialCode": "M1", "PO": "", "Batch": "21272301", "Tanggal Packing": "02-12-2026 07:00:01", "Remark": "", "Tanggal Generate": "26-11-2026", "Status": "PASS", "Scanner 1": "CPN_PASS_1", "Scanner 2": "CPN_PASS_1"},
            {"ProductSKU": "NK6172", "CouponCode": "CPN_FAIL_1", "MaterialCode": "M2", "PO": "", "Batch": "21272301", "Tanggal Packing": "02-12-2026 07:00:02", "Remark": "", "Tanggal Generate": "26-11-2026", "Status": "FAIL", "Scanner 1": "FAIL", "Scanner 2": "FAIL"},
            {"ProductSKU": "NK6172", "CouponCode": "CPN_UN_1",   "MaterialCode": "M3", "PO": "", "Batch": "21272301", "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "26-11-2026", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
            {"ProductSKU": "NK6172", "CouponCode": "CPN_UN_2",   "MaterialCode": "M4", "PO": "", "Batch": "21272301", "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "26-11-2026", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
            {"ProductSKU": "NK6172", "CouponCode": "CPN_UN_3",   "MaterialCode": "M5", "PO": "", "Batch": "21272301", "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "26-11-2026", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
        ]
        ok, xl_path = self.dm.save_history_excel(
            "Batch_21272301.xlsx", total_load_data=5, print_cycle=1,
            history_records=hist_records, batch_start_time="2026-12-02 07:00:00",
            po="", batch="21272301", total_unused=3
        )
        self.assertTrue(ok)
        xl_size_before = os.path.getsize(xl_path)

        # 2. Upload ulang file Excel baru yang berisi kelima kupon tersebut di batch baru 21272399
        up_file = os.path.join(self.tmpdir.name, "reupload.xlsx")
        pd.DataFrame([
            {"ProductSKU": "NK6172", "CouponCode": "CPN_PASS_1", "MaterialCode": "M1", "PO": "", "Batch": 21272399, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": "CPN_FAIL_1", "MaterialCode": "M2", "PO": "", "Batch": 21272399, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": "CPN_UN_1",   "MaterialCode": "M3", "PO": "", "Batch": 21272399, "Tanggal Packing": "", "Remark": "Reused A", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": "CPN_UN_2",   "MaterialCode": "M4", "PO": "", "Batch": 21272399, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": "CPN_UN_3",   "MaterialCode": "M5", "PO": "", "Batch": 21272399, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
        ], columns=UPLOAD_COLS).to_excel(up_file, index=False)

        summary = self.dm.upload_and_clean_files([up_file])
        self.assertEqual(summary["valid_count"], 0)
        self.assertEqual(summary["invalid_count"], 5)

        reusable_rows = [r for r in summary["rejected_rows"] if r.get("Reusable")]
        non_reusable_rows = [r for r in summary["rejected_rows"] if not r.get("Reusable")]
        self.assertEqual(len(reusable_rows), 3)
        self.assertEqual(len(non_reusable_rows), 2)

        # 3. Coba panggil reuse_unused_coupons dengan SELURUH 5 baris (termasuk PASS & FAIL)
        #    PASS & FAIL wajib ditolak mutlak; hanya 3 UNUSED yang lolos!
        res = self.dm.reuse_unused_coupons(summary["rejected_rows"])
        self.assertEqual(res["reused_count"], 3)
        self.assertEqual(res["skipped_count"], 2)
        self.assertEqual(set(res["reused_coupons"]), {"CPN_UN_1", "CPN_UN_2", "CPN_UN_3"})

        # 4. Pastikan printed_coupons_index.csv sudah bersih dari 3 UNUSED, tetapi PASS & FAIL tetap terkunci
        idx_df = pd.read_csv(self.dm.coupon_index_file, dtype=str, keep_default_na=False)
        remaining_coupons = set(idx_df["Coupon"].tolist())
        self.assertIn("CPN_PASS_1", remaining_coupons)
        self.assertIn("CPN_FAIL_1", remaining_coupons)
        self.assertNotIn("CPN_UN_1", remaining_coupons)
        self.assertNotIn("CPN_UN_2", remaining_coupons)
        self.assertNotIn("CPN_UN_3", remaining_coupons)

        # 5. Pastikan arsip Excel laporan batch lama 100% utuh untuk jejak audit
        self.assertTrue(os.path.exists(xl_path))
        self.assertEqual(os.path.getsize(xl_path), xl_size_before)

        # 6. Pastikan 3 kupon UNUSED langsung masuk master_queue.csv sebagai READY dengan metadata lengkap
        mq = self.dm.get_master_queue(batch="21272399")
        self.assertEqual(len(mq), 3)
        self.assertTrue((mq["Status"] == "READY").all())
        row_u1 = mq[mq["Coupon"] == "CPN_UN_1"].iloc[0]
        self.assertEqual(row_u1["Remark"], "Reused A")
        self.assertEqual(row_u1["Tanggal_Generate"], "02-12-2026")

    def test_02_reuse_replaces_stale_unused_row_in_master_queue_without_duplication(self):
        # Masukkan 1 baris UNUSED langsung di master_queue.csv
        up1 = os.path.join(self.tmpdir.name, "mq1.xlsx")
        pd.DataFrame([
            {"ProductSKU": "NK6172", "CouponCode": "MQ_UN_01", "MaterialCode": "M1", "PO": "", "Batch": 1111, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "26-11-2026"}
        ], columns=UPLOAD_COLS).to_excel(up1, index=False)
        self.dm.upload_and_clean_files([up1])
        self.dm.mark_batch_unused("", "1111")

        # Upload ulang kupon sama di batch baru 2222 -> terdeteksi UNUSED di master_queue dan Reusable=True
        up2 = os.path.join(self.tmpdir.name, "mq2.xlsx")
        pd.DataFrame([
            {"ProductSKU": "NK6172", "CouponCode": "MQ_UN_01", "MaterialCode": "M1", "PO": "", "Batch": 2222, "Tanggal Packing": "", "Remark": "Batch Baru", "Tanggal Generate": "02-12-2026"}
        ], columns=UPLOAD_COLS).to_excel(up2, index=False)
        summary = self.dm.upload_and_clean_files([up2])
        self.assertEqual(summary["invalid_count"], 1)
        self.assertTrue(summary["rejected_rows"][0]["Reusable"])

        res = self.dm.reuse_unused_coupons(summary["rejected_rows"])
        self.assertEqual(res["reused_count"], 1)

        mq_all = self.dm.get_master_queue()
        self.assertEqual(len(mq_all), 1)
        self.assertEqual(mq_all.iloc[0]["Batch"], "2222")
        self.assertEqual(mq_all.iloc[0]["Status"], "READY")


class TestVer68ReuseUnusedGUIAndAuth(unittest.TestCase):
    """Unit test GUI Master Data Validation Summary + Select All UNUSED + Otorisasi Admin/Developer"""

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.root = tk.Tk()
        cls.root.withdraw()
        with patch('main.LoginDialog'), \
             patch.object(OmegaBatchApp, 'start_api_server'), \
             patch.object(OmegaBatchApp, 'auto_connect_hardware_on_startup'), \
             patch.object(OmegaBatchApp, 'check_interrupted_session_on_startup'), \
             patch.object(OmegaBatchApp, '_start_ink_polling_thread'), \
             patch.object(OmegaBatchApp, '_start_hardware_watchdog_thread'):
            cls.app = OmegaBatchApp(cls.root)
            cls.app.data_manager = DataManager(base_dir=cls.tmpdir.name)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass
        cls.tmpdir.cleanup()

    def _close_open_dialogs(self):
        for w in list(self.root.winfo_children()):
            if isinstance(w, tk.Toplevel):
                try:
                    w.grab_release()
                    w.destroy()
                except Exception:
                    pass

    def tearDown(self):
        self._close_open_dialogs()

    def _seed_history_and_get_validation_summary(self, suffix=""):
        dm = self.app.data_manager
        dm.clear_master_items()
        records = [
            {"ProductSKU": "NK6172", "CouponCode": f"PASS_{suffix}_1", "MaterialCode": "M1", "PO": "", "Batch": "30001", "Tanggal Packing": "02-12-2026 07:10:00", "Remark": "", "Tanggal Generate": "26-11-2026", "Status": "PASS", "Scanner 1": "PASS", "Scanner 2": "PASS"},
            {"ProductSKU": "NK6172", "CouponCode": f"UN_{suffix}_1",   "MaterialCode": "M2", "PO": "", "Batch": "30001", "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "26-11-2026", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
            {"ProductSKU": "NK6172", "CouponCode": f"UN_{suffix}_2",   "MaterialCode": "M3", "PO": "", "Batch": "30001", "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "26-11-2026", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
        ]
        dm.save_history_excel(
            f"Batch_30001_{suffix}.xlsx", total_load_data=3, print_cycle=1,
            history_records=records, batch_start_time="2026-12-02 07:10:00",
            po="", batch="30001", total_unused=2
        )
        up_fp = os.path.join(self.tmpdir.name, f"reup_{suffix}.xlsx")
        pd.DataFrame([
            {"ProductSKU": "NK6172", "CouponCode": f"PASS_{suffix}_1", "MaterialCode": "M1", "PO": "", "Batch": 30002, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": f"UN_{suffix}_1",   "MaterialCode": "M2", "PO": "", "Batch": 30002, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": f"UN_{suffix}_2",   "MaterialCode": "M3", "PO": "", "Batch": 30002, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
        ], columns=UPLOAD_COLS).to_excel(up_fp, index=False)
        return dm.upload_and_clean_files([up_fp])

    def _find_validation_dialog(self):
        for w in self.root.winfo_children():
            if isinstance(w, tk.Toplevel) and hasattr(w, "tree_rej"):
                return w
        return None

    def test_01_operator_requires_admin_auth_and_select_all_skips_pass_rows(self):
        self.app.current_user = {"username": "operator", "role": "operator", "name": "Operator"}
        summary = self._seed_history_and_get_validation_summary("op")
        self.app.show_upload_validation_dialog(summary)
        dlg = self._find_validation_dialog()
        self.assertIsNotNone(dlg)

        # Pastikan hanya 2 UNUSED yang bisa dipilih (PASS terkunci '-')
        self.assertEqual(len(dlg.reusable_iids), 2)
        children = dlg.tree_rej.get_children()
        self.assertEqual(len(children), 3)
        pass_iid = children[0]
        self.assertEqual(dlg.tree_rej.set(pass_iid, "select"), "-")
        self.assertFalse(dlg.toggle_iid_reuse(pass_iid))

        # Klik Select All UNUSED -> tepat 2 baris tercentang
        dlg.toggle_select_all_unused()
        self.assertEqual(len(dlg.selected_reuse_iids), 2)
        self.assertEqual(str(dlg.btn_reuse_unused["state"]), "normal")

        # 1) Operator klik REUSE -> Yes -> tetapi otorisasi Admin dibatalkan -> TIDAK ada perubahan
        with patch('main.messagebox.askyesno', return_value=True), \
             patch('main.prompt_admin_authorization', return_value=(False, None)):
            ok_reuse = dlg.execute_reuse_selected()
        self.assertFalse(ok_reuse)
        self.assertEqual(dlg.lbl_valid_num.cget("text"), "0")
        self.assertEqual(dlg.lbl_invalid_num.cget("text"), "3")

        # 2) Operator klik REUSE -> Yes -> Admin/Developer memberi otorisasi -> 2 UNUSED masuk master_queue
        with patch('main.messagebox.askyesno', return_value=True), \
             patch('main.prompt_admin_authorization', return_value=(True, "admin")), \
             patch('main.messagebox.showinfo'):
            ok_reuse = dlg.execute_reuse_selected()

        self.assertTrue(ok_reuse)
        self.assertEqual(dlg.lbl_valid_num.cget("text"), "2")
        self.assertEqual(dlg.lbl_invalid_num.cget("text"), "1")
        # Sisa di tabel rejected hanya 1 baris PASS
        self.assertEqual(len(dlg.tree_rej.get_children()), 1)
        self.assertEqual(dlg.tree_rej.set(dlg.tree_rej.get_children()[0], "hist_status"), "PASS")

        mq = self.app.data_manager.get_master_queue(batch="30002")
        self.assertEqual(len(mq), 2)

    def test_02_admin_and_developer_bypass_password_prompt_on_reuse(self):
        for role_info in (
            {"username": "admin", "role": "admin", "name": "Admin"},
            {"username": "developer", "role": "developer", "name": "Developer"},
        ):
            self._close_open_dialogs()
            self.app.current_user = role_info
            summary = self._seed_history_and_get_validation_summary(role_info["role"])
            self.app.show_upload_validation_dialog(summary)
            dlg = self._find_validation_dialog()
            self.assertIsNotNone(dlg)

            dlg.toggle_select_all_unused()
            with patch('main.messagebox.askyesno', return_value=True), \
                 patch('main.prompt_admin_authorization') as mock_prompt, \
                 patch('main.messagebox.showinfo'):
                ok_reuse = dlg.execute_reuse_selected()

            self.assertTrue(ok_reuse)
            mock_prompt.assert_not_called()
            self.assertEqual(dlg.lbl_valid_num.cget("text"), "2")
            self.assertEqual(dlg.lbl_invalid_num.cget("text"), "1")


if __name__ == "__main__":
    unittest.main()
