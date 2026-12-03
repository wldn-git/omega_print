# test_ver6_7_pass_fail_terminology.py
import collections
import os
import tempfile
import unittest
import tkinter as tk
from unittest.mock import patch
import pandas as pd

import i18n
from data_manager import DataManager
from analytics_server import AnalyticsServer
from main import OmegaBatchApp


class TestPassFailTerminologyI18n(unittest.TestCase):
    """Verifikasi seluruh teks i18n (ID & EN) menggunakan istilah PASS / FAIL / UNUSED"""

    def test_01_id_and_en_labels_use_pass_fail(self):
        orig_lang = i18n.get_lang()
        try:
            for lang in ("id", "en"):
                i18n.i18n.set_lang(lang)
                self.assertEqual(i18n.tr("lbl_total_ok"), "TOTAL PASS")
                self.assertEqual(i18n.tr("lbl_total_ng"), "TOTAL FAILED")
                self.assertEqual(i18n.tr("btn_filter_ok"), "PASS")
                self.assertEqual(i18n.tr("btn_filter_ng"), "FAILED")
                self.assertEqual(i18n.tr("btn_judge_ok"), "JUDGE PASS")
                self.assertEqual(i18n.tr("btn_judge_ng"), "JUDGE FAILED")
                self.assertEqual(i18n.tr("st_qc_ok"), "QC PASS")
                self.assertEqual(i18n.tr("st_qc_ng"), "QC FAILED")
                self.assertEqual(i18n.tr("hcol_total_ok"), "Total PASS")
                self.assertEqual(i18n.tr("hcol_total_ng"), "Total FAILED")
                self.assertEqual(i18n.tr("card_last_ng"), "Last FAILED Capture")
                self.assertEqual(i18n.tr("do0_title"), "FAILED Signal")
                self.assertIn("PASS", i18n.tr("lbl_batch_stat_ok", count=5))
                self.assertIn("FAILED", i18n.tr("lbl_batch_stat_ng", count=2))
                self.assertIn("UNUSED", i18n.tr("lbl_batch_stat_unused", count=1))
        finally:
            i18n.i18n.set_lang(orig_lang)


class TestPassFailDataManagerAndReports(unittest.TestCase):
    """Verifikasi report Excel, history_summary_log.csv, ekspor CSV, dan migrasi kolom lama"""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.dm = DataManager(base_dir=self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_01_save_history_excel_uses_pass_fail_columns_and_counts_mixed_statuses(self):
        records = [
            {"Time Stamp": "2026-12-02 06:00:01", "No": 1, "SKU": "S1", "QR": "QR1", "Matl Code": "M1", "Status": "PASS", "Scanner 1": "QR1", "Scanner 2": "QR1"},
            {"Time Stamp": "2026-12-02 06:00:02", "No": 2, "SKU": "S1", "QR": "QR2", "Matl Code": "M1", "Status": "OK", "Scanner 1": "QR2", "Scanner 2": "QR2"},
            {"Time Stamp": "2026-12-02 06:00:03", "No": 3, "SKU": "S1", "QR": "QR3", "Matl Code": "M1", "Status": "FAIL", "Scanner 1": "FAIL", "Scanner 2": "FAIL"},
            {"Time Stamp": "2026-12-02 06:00:04", "No": 4, "SKU": "S1", "QR": "QR4", "Matl Code": "M1", "Status": "REMOVED", "Scanner 1": "(Dilepas Manual)", "Scanner 2": "(Dilepas Manual)"},
            {"Time Stamp": "2026-12-02 06:00:05", "No": 5, "SKU": "S1", "QR": "QR5", "Matl Code": "M1", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
        ]

        ok, path = self.dm.save_history_excel(
            "batch_test.xlsx", total_load_data=5, print_cycle=1,
            history_records=records, batch_start_time="2026-12-02 06:00:00",
            po="PO-100", batch="B-100", total_unused=1
        )
        self.assertTrue(ok, path)
        self.assertTrue(os.path.exists(path))

        # Cek ringkasan di Excel (row 4 adalah header summary)
        df_xl_sum = pd.read_excel(path, skiprows=4, nrows=1)
        self.assertIn("Total PASS", df_xl_sum.columns)
        self.assertIn("Total FAILED", df_xl_sum.columns)
        self.assertIn("Total Unused", df_xl_sum.columns)
        self.assertNotIn("Total OK", df_xl_sum.columns)
        self.assertNotIn("Total NG", df_xl_sum.columns)
        self.assertEqual(int(df_xl_sum["Total PASS"].iloc[0]), 2)
        self.assertEqual(int(df_xl_sum["Total FAILED"].iloc[0]), 2)
        self.assertEqual(int(df_xl_sum["Total Unused"].iloc[0]), 1)

        # Cek history_summary_log.csv
        df_csv = pd.read_csv(self.dm.history_log_file)
        self.assertIn("Total_PASS", df_csv.columns)
        self.assertIn("Total_FAILED", df_csv.columns)
        self.assertNotIn("Total_OK", df_csv.columns)
        self.assertNotIn("Total_NG", df_csv.columns)
        self.assertEqual(int(df_csv["Total_PASS"].iloc[0]), 2)
        self.assertEqual(int(df_csv["Total_FAILED"].iloc[0]), 2)

    def test_02_migrates_legacy_total_ok_total_ng_csv_seamlessly(self):
        legacy_df = pd.DataFrame([{
            "Waktu_Mulai": "2026-12-01 08:00:00",
            "Waktu_Selesai": "2026-12-01 08:10:00",
            "Durasi": "00:10:00",
            "Source": "legacy.xlsx",
            "PO": "PO-OLD",
            "Batch": "B-OLD",
            "Total_Data": 10,
            "Total_Print": 9,
            "Total_OK": 7,
            "Total_NG": 2,
            "Total_Unused": 1,
            "Report_File": "old.xlsx"
        }])
        legacy_df.to_csv(self.dm.history_log_file, index=False)

        df_loaded = self.dm.get_filtered_history("last_20")
        self.assertIn("Total_PASS", df_loaded.columns)
        self.assertIn("Total_FAILED", df_loaded.columns)
        self.assertEqual(int(df_loaded["Total_PASS"].iloc[0]), 7)
        self.assertEqual(int(df_loaded["Total_FAILED"].iloc[0]), 2)

        # Ekspor summary CSV harus memakai header Total_PASS & Total_FAILED
        out_csv = os.path.join(self.tmpdir.name, "summary_export.csv")
        self.assertTrue(self.dm.export_summary_csv(out_csv))
        df_exp = pd.read_csv(out_csv)
        self.assertIn("Total_PASS", df_exp.columns)
        self.assertIn("Total_FAILED", df_exp.columns)
        self.assertNotIn("Total_OK", df_exp.columns)
        self.assertEqual(int(df_exp["Total_PASS"].iloc[0]), 7)
        self.assertEqual(int(df_exp["Total_FAILED"].iloc[0]), 2)


class TestPassFailWebAnalytics(unittest.TestCase):
    """Verifikasi Web-Based Analytics UI & endpoint REST API memakai PASS/FAIL/UNUSED"""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.csv_path = os.path.join(self.tmpdir.name, "history_summary_log.csv")
        pd.DataFrame([{
            "Waktu_Mulai": "2026-12-01 10:00:00",
            "Waktu_Selesai": "2026-12-01 10:05:00",
            "Durasi": "00:05:00",
            "Source": "test_batch.xlsx",
            "PO": "PO-1",
            "Batch": "B-1",
            "Total_Data": 10,
            "Total_Print": 10,
            "Total_OK": 8,
            "Total_NG": 2,
            "Total_Unused": 0,
            "Report_File": "r.xlsx"
        }]).to_csv(self.csv_path, index=False)

        self.server = AnalyticsServer(history_log_file=self.csv_path)
        self.client = self.server.app.test_client()

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_01_web_html_uses_pass_fail_labels(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("TOTAL PASS", html)
        self.assertIn("TOTAL FAILED", html)
        self.assertIn("Total PASS", html)
        self.assertIn("Total FAILED", html)
        self.assertIn("PASS</span>", html)
        self.assertIn("FAILED</span>", html)
        self.assertNotIn("TOTAL PASSED (OK)", html)
        self.assertNotIn("TOTAL REJECTED (NG)", html)
        self.assertNotIn("Total OK", html)
        self.assertNotIn("Total NG", html)

    def test_02_api_history_and_export_csv_return_total_pass_total_fail(self):
        resp = self.client.get("/api/history")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["Total_PASS"], 8)
        self.assertEqual(data[0]["Total_FAILED"], 2)
        self.assertNotIn("Total_OK", data[0])
        self.assertNotIn("Total_NG", data[0])

        csv_resp = self.client.get("/api/v1/export-raw-csv")
        self.assertEqual(csv_resp.status_code, 200)
        csv_text = csv_resp.get_data(as_text=True)
        self.assertIn("Total_PASS,Total_FAILED,Total_Unused", csv_text)
        self.assertNotIn("Total_OK", csv_text)


class TestPassFailAppGUI(unittest.TestCase):
    """Verifikasi GUI OmegaBatchApp memakai status PASS / FAIL / UNUSED"""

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

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        self.app.history_records.clear()
        self.app.table_items_data.clear()
        self.app.waiting_queue = collections.deque()
        self.app.ng_list.clear()
        self.app.count_ok = 0
        self.app.count_ng = 0
        self.app.current_judgments = 0
        self.app.expected_total_judgments = 10
        for item in self.app.tree.get_children():
            self.app.tree.delete(item)

    def test_01_simulate_judge_records_pass_and_fail_statuses(self):
        self.app.waiting_queue = collections.deque(["i1", "i2"])
        self.app.table_items_data["i1"] = {"no": 1, "sku": "S1", "qr": "Q1", "mat": "M1"}
        self.app.table_items_data["i2"] = {"no": 2, "sku": "S1", "qr": "Q2", "mat": "M1"}

        self.app.simulate_judge(is_ok=True)
        self.app.simulate_judge(is_ok=False)

        self.assertEqual(self.app.history_records[0]["Status"], "PASS")
        self.assertEqual(self.app.history_records[0]["Scanner 1"], "PASS")
        self.assertEqual(self.app.history_records[1]["Status"], "FAILED")
        self.assertEqual(self.app.history_records[1]["Scanner 1"], "FAILED")

        # Filter PASS & FAILED
        self.app.set_table_filter("PASS")
        self.assertEqual(len(self.app.tree.get_children()), 1)
        self.app.set_table_filter("FAILED")
        self.assertEqual(len(self.app.tree.get_children()), 1)
        self.app.set_table_filter("SEMUA")
        self.assertEqual(len(self.app.tree.get_children()), 2)

        # Status API telemetry exposes count_pass & count_fail
        st = self.app.get_system_status_dict()
        self.assertEqual(st["progress"]["count_pass"], 1)
        self.assertEqual(st["progress"]["count_fail"], 1)

    def test_02_upload_status_filter_dropdown_contains_pass_fail_unused(self):
        vals = list(self.app.cb_upload_filter_status["values"])
        self.assertIn("READY", vals)
        self.assertIn("PASS", vals)
        self.assertIn("FAILED", vals)
        self.assertIn("UNUSED", vals)
        self.assertNotIn("OK", vals)
        self.assertNotIn("NG", vals)


if __name__ == "__main__":
    unittest.main()
