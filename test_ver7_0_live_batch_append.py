import os
import time
import threading
import tempfile
import unittest
from unittest.mock import patch
import tkinter as tk
import pandas as pd

import i18n
from data_manager import DataManager
from main import OmegaBatchApp


class TestVer70LiveBatchAppend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()
        with patch.object(OmegaBatchApp, "start_api_server"), \
             patch.object(OmegaBatchApp, "auto_connect_hardware_on_startup"), \
             patch.object(OmegaBatchApp, "check_interrupted_session_on_startup"), \
             patch.object(OmegaBatchApp, "_start_ink_polling_thread"), \
             patch.object(OmegaBatchApp, "_start_hardware_watchdog_thread"):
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
        self.orig_dm = self.app.data_manager
        self.app.data_manager = self.dm
        self.app.current_user = {"username": "admin", "role": "ADMIN", "full_name": "Admin"}
        i18n.i18n.set_lang("id")
        self.app.apply_language()
        self.app._warmup_remaining = 0
        self.app.cancel_warmup_lock()
        self.app.reset_print_screen()

    def tearDown(self):
        self.app.stop_requested = True
        self.app.is_printing = False
        self.app.is_spooling = False
        dlg = getattr(self.app, "_last_validation_dlg", None)
        if dlg is not None:
            try:
                dlg.destroy()
            except Exception:
                pass
            self.app._last_validation_dlg = None
        self.app.data_manager = self.orig_dm
        self.tmpdir.cleanup()

    def _write_upload_xlsx(self, filename, rows):
        fp = os.path.join(self.tmpdir.name, filename)
        df = pd.DataFrame(rows)
        df.to_excel(fp, index=False)
        return fp

    def _init_batch_1212_with_3_items(self):
        fp1 = self._write_upload_xlsx("batch_1212_part1.xlsx", [
            {"ProductSKU": "NK6172", "CouponCode": "C1212_001", "MaterialCode": "M1", "PO": "", "Batch": 1212, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": "C1212_002", "MaterialCode": "M2", "PO": "", "Batch": 1212, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": "C1212_003", "MaterialCode": "M3", "PO": "", "Batch": 1212, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
        ])
        self.dm.upload_and_clean_files([fp1])
        with patch.object(self.app, "auto_start_printer", return_value=None), \
             patch.object(self.app, "start_warmup_lock", return_value=None):
            self.app.load_batch_from_master("", "1212")

    @patch.object(OmegaBatchApp, "finalize_batch")
    def test_01_live_append_during_running_batch_no_sku_interlock_and_dynamic_spool(self, mock_finalize):
        """Verifikasi upload batch sama saat RUNNING langsung masuk live-append tanpa interlock SKU, update session & progress, dan worker kirim semua 5 MFD sebelum COMPLETE"""
        self._init_batch_1212_with_3_items()
        self.app.is_simulation.set(False)
        self.app.max_queue_transit = 3

        sent_payloads = []
        orig_send = self.app.send_and_read

        def _fake_send(cmd):
            sent_payloads.append(cmd)
            return "OK"

        self.app.send_and_read = _fake_send
        try:
            self.app.is_printing = True
            self.app.is_spooling = True
            self.app.stop_requested = False
            self.app.pause_requested = False
            self.app.set_system_status("RUNNING")

            worker = threading.Thread(
                target=self.app._worker_batch_print,
                args=(list(self.app.batch_item_keys),),
                daemon=True
            )
            worker.start()

            # Tunggu hingga 3 item awal terkirim ke printer (masuk waiting_queue)
            deadline = time.time() + 25.0
            while len(self.app.waiting_queue) < 3 and time.time() < deadline:
                self.root.update()
                time.sleep(0.05)
            self.assertEqual(len(self.app.waiting_queue), 3)

            # Judge kardus #1 (1/3)
            self.app.simulate_judge(True, side1_val="C1212_001", side2_val="C1212_001")
            self.assertEqual(self.app.current_judgments, 1)
            self.assertEqual(mock_finalize.call_count, 0)

            # Upload file tambahan: 2 kupon Batch 1212 dengan SKU BERBEDA (NK9999) + 1 kupon Batch lain (9999)
            fp2 = self._write_upload_xlsx("batch_1212_topup.xlsx", [
                {"ProductSKU": "NK9999", "CouponCode": "C1212_004", "MaterialCode": "M4", "PO": "", "Batch": 1212, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
                {"ProductSKU": "NK9999", "CouponCode": "C1212_005", "MaterialCode": "M5", "PO": "", "Batch": 1212, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
                {"ProductSKU": "NK6172", "CouponCode": "C9999_001", "MaterialCode": "M9", "PO": "", "Batch": 9999, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            ])
            summary = self.dm.upload_and_clean_files([fp2])
            live_res = self.app.try_live_append_rows(summary.get("valid_rows", []), source="UPLOAD")

            # Hanya 2 kupon Batch 1212 yang masuk live-append (meski SKU berbeda!), Batch 9999 TIDAK masuk
            self.assertEqual(live_res["appended_count"], 2)
            self.assertEqual(live_res["prev_total"], 3)
            self.assertEqual(live_res["new_total"], 5)
            self.assertEqual(self.app.expected_total_judgments, 5)
            self.assertEqual(self.app.stat_total.get(), "5")
            self.assertIn("C1212_004", live_res["appended_coupons"])
            self.assertIn("C1212_005", live_res["appended_coupons"])
            self.assertNotIn("C9999_001", live_res["appended_coupons"])

            # Verifikasi Write-Ahead Session Journal ter-update ke target 5
            sess = self.dm.get_active_batch_session()
            self.assertIsNotNone(sess)
            self.assertEqual(sess["total_target"], 5)
            self.assertEqual(len(sess["raw_coupons"]), 5)

            # Judge #2 dan #3 -> TIDAK boleh finalize di 3 karena total kini 5!
            self.app.simulate_judge(True, side1_val="C1212_002", side2_val="C1212_002")
            self.app.simulate_judge(True, side1_val="C1212_003", side2_val="C1212_003")
            self.assertEqual(mock_finalize.call_count, 0)

            # Tunggu worker otomatis kirim MFD #4 & #5 (tanpa kirim COMPLETE duluan)
            deadline = time.time() + 25.0
            while len(self.app.waiting_queue) < 2 and time.time() < deadline:
                self.root.update()
                time.sleep(0.05)
            mfd_sent = [c for c in sent_payloads if c.startswith("MFD|") and "COMPLETE" not in c]
            self.assertEqual(len(mfd_sent), 5)
            self.assertTrue(any("C1212_004" in c and "NK9999" in c for c in mfd_sent))
            self.assertTrue(any("C1212_005" in c and "NK9999" in c for c in mfd_sent))

            # Judge #4 dan #5 -> baru finalize pada 5/5!
            self.app.simulate_judge(True, side1_val="C1212_004", side2_val="C1212_004")
            self.assertEqual(mock_finalize.call_count, 0)
            self.app.simulate_judge(True, side1_val="C1212_005", side2_val="C1212_005")
            self.assertEqual(mock_finalize.call_count, 1)

            deadline_done = time.time() + 10.0
            while worker.is_alive() and time.time() < deadline_done:
                self.root.update()
                time.sleep(0.05)
            self.assertFalse(worker.is_alive())
            self.assertTrue(any("COMPLETE" in c for c in sent_payloads))
        finally:
            self.app.stop_requested = True
            worker.join(timeout=3.0)
            self.app.send_and_read = orig_send

    def test_02_validation_popup_displays_live_append_banner(self):
        """Verifikasi popup validasi menampilkan banner hijau LIVE APPEND di bahasa ID dan EN"""
        summary = {
            "total_loaded": 14,
            "valid_count": 14,
            "invalid_count": 0,
            "rejected_rows": [],
            "files_processed": 1,
            "retention_days": 14,
            "_live_append_info": {
                "appended_count": 14,
                "prev_total": 50,
                "new_total": 64,
                "batch": "1212",
                "appended_coupons": []
            }
        }
        i18n.i18n.set_lang("id")
        self.app.show_upload_validation_dialog(summary)
        dlg = self.app._last_validation_dlg
        banner_id = dlg.lbl_live_append_banner.cget("text")
        self.assertIn("+14", banner_id)
        self.assertIn("1212", banner_id)
        self.assertIn("64", banner_id)
        dlg.destroy()

        i18n.i18n.set_lang("en")
        self.app.show_upload_validation_dialog(summary)
        dlg_en = self.app._last_validation_dlg
        banner_en = dlg_en.lbl_live_append_banner.cget("text")
        self.assertIn("+14", banner_en)
        self.assertIn("1212", banner_en)
        self.assertIn("64", banner_en)
        dlg_en.destroy()
        self.app._last_validation_dlg = None

    @patch("main.messagebox.showinfo")
    @patch("main.messagebox.askyesno", return_value=True)
    def test_03_reuse_unused_automatically_live_appends_to_running_batch(self, _mock_yesno, mock_info):
        """Verifikasi REUSE UNUSED untuk Batch 1212 saat Batch 1212 sedang berjalan otomatis live-append ke batch aktif"""
        self._init_batch_1212_with_3_items()
        self.app.is_printing = True
        self.app.set_system_status("RUNNING")
        self.app._live_print_items = list(self.app.batch_item_keys)

        # Catat 2 kupon UNUSED sebelumnya di printed_coupons_index.csv
        self.dm.record_printed_coupons([
            {"CouponCode": "C1212_U01", "Status": "UNUSED"},
            {"CouponCode": "C1212_U02", "Status": "UNUSED"},
        ], "old_1212.xlsx", "history/old_1212.xlsx")

        fp_reuse = self._write_upload_xlsx("batch_1212_reuse.xlsx", [
            {"ProductSKU": "NK6172", "CouponCode": "C1212_U01", "MaterialCode": "MU1", "PO": "", "Batch": 1212, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
            {"ProductSKU": "NK6172", "CouponCode": "C1212_U02", "MaterialCode": "MU2", "PO": "", "Batch": 1212, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "02-12-2026"},
        ])
        summary = self.dm.upload_and_clean_files([fp_reuse])
        self.assertEqual(summary["invalid_count"], 2)

        self.app.show_upload_validation_dialog(summary)
        dlg = self.app._last_validation_dlg
        dlg.toggle_select_all_unused()
        ok = dlg.execute_reuse_selected()
        self.assertTrue(ok)

        # 2 kupon UNUSED yang di-REUSE harus langsung masuk ke Batch 1212 berjalan (3 -> 5)!
        self.assertEqual(self.app.expected_total_judgments, 5)
        self.assertEqual(len(self.app._live_print_items), 5)
        self.assertEqual(self.app.stat_total.get(), "5")

        # Banner popup dan pesan sukses REUSE harus memuat info live-append (+2 -> Total 5)
        banner_txt = dlg.lbl_live_append_banner.cget("text")
        self.assertIn("+2", banner_txt)
        self.assertIn("1212", banner_txt)
        self.assertIn("5", banner_txt)
        mock_info.assert_called_once()
        self.assertIn("Total 5", mock_info.call_args[0][1])

    def test_04_live_append_while_initialized_before_start_print(self):
        """Verifikasi live-append tetap berjalan jika batch sudah diinisialisasi (Kirim Batch) namun belum klik Mulai Cetak"""
        self._init_batch_1212_with_3_items()
        self.assertTrue(self.app.batch_initialized)
        self.assertFalse(self.app.is_printing)

        res = self.app.try_live_append_rows([
            {"SKU": "NK8888", "Coupon": "C1212_PRE1", "Material": "MP1", "PO": "", "Batch": "1212"},
            {"SKU": "NK8888", "Coupon": "C1212_PRE2", "Material": "MP2", "PO": "", "Batch": "1212"},
        ], source="UPLOAD")
        self.assertEqual(res["appended_count"], 2)
        self.assertEqual(res["new_total"], 5)
        self.assertEqual(len(self.app.batch_item_keys), 5)
        self.assertEqual(self.app.expected_total_judgments, 5)

    def test_05_live_append_blocked_during_finalisasi_or_completed(self):
        """Verifikasi live-append tidak menyuntikkan kupon ke batch yang sudah masuk FINALISASI atau sudah selesai"""
        self._init_batch_1212_with_3_items()
        self.app.is_printing = True
        self.app.set_system_status("FINALISASI")

        res = self.app.try_live_append_rows([
            {"SKU": "NK6172", "Coupon": "C1212_LATE1", "Material": "ML1", "PO": "", "Batch": "1212"},
        ], source="UPLOAD")
        self.assertEqual(res["appended_count"], 0)
        self.assertEqual(self.app.expected_total_judgments, 3)

        self.app.set_system_status("RUNNING")
        self.app.batch_completed = True
        res2 = self.app.try_live_append_rows([
            {"SKU": "NK6172", "Coupon": "C1212_LATE2", "Material": "ML2", "PO": "", "Batch": "1212"},
        ], source="UPLOAD")
        self.assertEqual(res2["appended_count"], 0)
        self.assertEqual(self.app.expected_total_judgments, 3)


if __name__ == "__main__":
    unittest.main()
