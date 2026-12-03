# test_ver6_7_excel_schema_11cols.py
import collections
import os
import re
import tempfile
import unittest
import tkinter as tk
from unittest.mock import patch
import openpyxl
import pandas as pd

from data_manager import DataManager
from main import OmegaBatchApp


EXPECTED_UPLOAD_COLS = [
    "ProductSKU", "CouponCode", "MaterialCode", "PO",
    "Batch", "Tanggal Packing", "Remark", "Tanggal Generate"
]

EXPECTED_EXPORT_COLS = [
    "ProductSKU", "CouponCode", "MaterialCode", "PO", "Batch",
    "Tanggal Packing", "Remark", "Tanggal Generate",
    "Status", "Scanner 1", "Scanner 2"
]


class TestExcelSchemaUploadAndExport(unittest.TestCase):
    """Unit test untuk format upload 8 kolom (PO & Remark nullable, Batch INTEGER) dan export 11 kolom"""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.dm = DataManager(base_dir=self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_01_generate_excel_template_has_8_standard_columns(self):
        tpl_path = os.path.join(self.tmpdir.name, "Template_Test.xlsx")
        self.assertTrue(self.dm.generate_excel_template(tpl_path))
        df = pd.read_excel(tpl_path)
        self.assertEqual(list(df.columns), EXPECTED_UPLOAD_COLS)
        # Pastikan kolom Batch bertipe integer
        self.assertTrue(pd.api.types.is_integer_dtype(df["Batch"]))

    def test_02_upload_allows_null_po_and_remark_and_enforces_integer_batch(self):
        src_path = os.path.join(self.tmpdir.name, "upload_sample.xlsx")
        rows = [
            {
                "ProductSKU": "NK6172",
                "CouponCode": "L63YCKVNGA",
                "MaterialCode": "NK6172-E243A-000006",
                "PO": None,
                "Batch": 12344321,
                "Tanggal Packing": None,
                "Remark": None,
                "Tanggal Generate": "26-11-2026"
            },
            {
                "ProductSKU": "NK6172",
                "CouponCode": "L67CZ4DL96",
                "MaterialCode": "NK6172-E243A-000002",
                "PO": "",
                "Batch": 12344321,
                "Tanggal Packing": "",
                "Remark": "Urgent Line 1",
                "Tanggal Generate": "2026-11-26 00:00:00"
            },
            {
                "ProductSKU": "NK6172",
                "CouponCode": "L6INVALID1",
                "MaterialCode": "NK6172-E243A-000003",
                "PO": "",
                "Batch": "B-NON-INT",
                "Tanggal Packing": "",
                "Remark": "",
                "Tanggal Generate": "26-11-2026"
            }
        ]
        pd.DataFrame(rows, columns=EXPECTED_UPLOAD_COLS).to_excel(src_path, index=False)

        res = self.dm.upload_and_clean_files([src_path])
        self.assertEqual(res["total_loaded"], 3)
        self.assertEqual(res["valid_count"], 2)
        self.assertEqual(res["invalid_count"], 1)
        self.assertIn("INTEGER", res["rejected_rows"][0]["Reason"])

        mq = self.dm.get_master_queue(batch="12344321")
        self.assertEqual(len(mq), 2)
        self.assertEqual(mq.iloc[0]["PO"], "")
        self.assertEqual(mq.iloc[0]["Batch"], "12344321")
        self.assertEqual(mq.iloc[0]["Remark"], "")
        self.assertEqual(mq.iloc[0]["Tanggal_Generate"], "26-11-2026")
        self.assertEqual(mq.iloc[1]["Remark"], "Urgent Line 1")
        self.assertEqual(mq.iloc[1]["Tanggal_Generate"], "26-11-2026")

    def test_03_export_excel_report_has_summary_and_11_columns_with_int_batch_and_blank_unused_packing(self):
        records = [
            {
                "ProductSKU": "NK6172",
                "CouponCode": "L63YCKVNGA",
                "MaterialCode": "NK6172-E243A-000006",
                "PO": "",
                "Batch": "12344321",
                "Tanggal Packing": "02-12-2026 06:35:10",
                "Remark": "",
                "Tanggal Generate": "26-11-2026",
                "Status": "PASS",
                "Scanner 1": "L63YCKVNGA",
                "Scanner 2": "L63YCKVNGA"
            },
            {
                "ProductSKU": "NK6172",
                "CouponCode": "L67CZ4DL96",
                "MaterialCode": "NK6172-E243A-000002",
                "PO": "",
                "Batch": "12344321",
                "Tanggal Packing": "02-12-2026 06:35:15",
                "Remark": "Sample Note",
                "Tanggal Generate": "26-11-2026",
                "Status": "FAIL",
                "Scanner 1": "NOREAD",
                "Scanner 2": "L67CZ4DL96"
            },
            {
                "ProductSKU": "NK6172",
                "CouponCode": "L6ZA2EZQG6",
                "MaterialCode": "NK6172-E243A-000005",
                "PO": "",
                "Batch": "12344321",
                "Tanggal Packing": "02-12-2026 06:35:20",  # Harus dikosongkan otomatis karena UNUSED
                "Remark": "",
                "Tanggal Generate": "26-11-2026",
                "Status": "UNUSED",
                "Scanner 1": "-",
                "Scanner 2": "-"
            }
        ]

        ok, report_path = self.dm.save_history_excel(
            current_filename="Batch_12344321.xlsx",
            total_load_data=3,
            print_cycle=1,
            history_records=records,
            batch_start_time="2026-12-02 06:35:00",
            po="",
            batch="12344321",
            total_unused=1
        )
        self.assertTrue(ok, report_path)
        self.assertIn("History_Batch_12344321_", os.path.basename(report_path))

        # 1. Cek Summary block di baris 4-5
        df_sum = pd.read_excel(report_path, skiprows=4, nrows=1)
        self.assertEqual(int(df_sum["Batch"].iloc[0]), 12344321)
        self.assertEqual(int(df_sum["Total PASS"].iloc[0]), 1)
        self.assertEqual(int(df_sum["Total FAILED"].iloc[0]), 1)
        self.assertEqual(int(df_sum["Total Unused"].iloc[0]), 1)

        # 2. Cek DATA PRODUKSI 11 kolom di baris 8+ via openpyxl (verifikasi tipe data cell sebenarnya)
        wb = openpyxl.load_workbook(report_path)
        ws = wb.active
        headers = [ws.cell(row=9, column=c).value for c in range(1, 12)]
        self.assertEqual(headers, EXPECTED_EXPORT_COLS)

        # Row 10: PASS -> Batch adalah int, PO kosong, Tanggal Packing terisi DD-MM-YYYY HH:MM:SS
        self.assertEqual(ws.cell(row=10, column=1).value, "NK6172")
        self.assertEqual(ws.cell(row=10, column=2).value, "L63YCKVNGA")
        self.assertIsNone(ws.cell(row=10, column=4).value)  # PO null/kosong
        self.assertIsInstance(ws.cell(row=10, column=5).value, int)
        self.assertEqual(ws.cell(row=10, column=5).value, 12344321)
        self.assertEqual(ws.cell(row=10, column=6).value, "02-12-2026 06:35:10")
        self.assertEqual(ws.cell(row=10, column=8).value, "26-11-2026")
        self.assertEqual(ws.cell(row=10, column=9).value, "PASS")

        # Row 11: FAILED -> Remark terisi
        self.assertEqual(ws.cell(row=11, column=7).value, "Sample Note")
        self.assertEqual(ws.cell(row=11, column=9).value, "FAILED")

        # Row 12: UNUSED -> Tanggal Packing HARUS kosong!
        self.assertIsNone(ws.cell(row=12, column=6).value)
        self.assertEqual(ws.cell(row=12, column=9).value, "UNUSED")
        wb.close()

        # 3. Cek proteksi duplikat tetap mengenali format report 11 kolom baru
        parsed = self.dm._parse_excel_for_coupons(report_path)
        self.assertEqual(len(parsed), 3)
        self.assertEqual([p["Coupon"] for p in parsed], ["L63YCKVNGA", "L67CZ4DL96", "L6ZA2EZQG6"])

        # 4. Cek CSV export 11 kolom
        csv_out = os.path.join(self.tmpdir.name, "report.csv")
        self.assertTrue(self.dm.export_batch_records_csv(records, csv_out, po="", batch="12344321"))
        df_csv = pd.read_csv(csv_out, dtype=str, keep_default_na=False)
        self.assertEqual(list(df_csv.columns), EXPECTED_EXPORT_COLS)
        self.assertEqual(df_csv.iloc[2]["Tanggal Packing"], "")


class TestNullPOBatchSelectionInGUI(unittest.TestCase):
    """Unit test GUI: memilih dan memproses batch dengan PO kosong (null) & memeriksa format Tanggal Packing"""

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

    def test_01_batch_with_null_po_enables_init_and_records_dmy_packing_timestamp(self):
        src_path = os.path.join(self.tmpdir.name, "null_po_batch.xlsx")
        pd.DataFrame([
            {
                "ProductSKU": "NK6172",
                "CouponCode": "L6TEST0001",
                "MaterialCode": "NK6172-E243A-000001",
                "PO": "",
                "Batch": 12344321,
                "Tanggal Packing": "",
                "Remark": "Catatan A",
                "Tanggal Generate": "26-11-2026"
            },
            {
                "ProductSKU": "NK6172",
                "CouponCode": "L6TEST0002",
                "MaterialCode": "NK6172-E243A-000002",
                "PO": "",
                "Batch": 12344321,
                "Tanggal Packing": "",
                "Remark": "",
                "Tanggal Generate": "26-11-2026"
            }
        ], columns=EXPECTED_UPLOAD_COLS).to_excel(src_path, index=False)

        res = self.app.data_manager.upload_and_clean_files([src_path])
        self.assertEqual(res["valid_count"], 2)

        # Populate selectors -> Batch 12344321 otomatis terpilih & tombol Init aktif meski PO kosong
        self.app.populate_po_batch_selectors()
        self.assertEqual(self.app.selected_batch, "12344321")
        self.assertEqual(self.app.selected_po, "")
        self.assertEqual(str(self.app.btn_init_batch["state"]), "normal")

        # Load batch tanpa PO
        with patch.object(self.app, 'auto_start_printer'), \
             patch.object(self.app, 'start_warmup_lock'):
            self.app.load_batch_from_master("", "12344321")

        self.assertEqual(self.app.expected_total_judgments, 2)
        self.assertEqual(self.app.current_filename, "Batch_12344321.xlsx")

        # Simulasikan 1 PASS
        self.app.waiting_queue = collections.deque(self.app.batch_item_keys)
        self.app.simulate_judge(is_ok=True)

        rec = self.app.history_records[0]
        self.assertEqual(rec["ProductSKU"], "NK6172")
        self.assertEqual(rec["CouponCode"], "L6TEST0001")
        self.assertEqual(rec["PO"], "")
        self.assertEqual(rec["Batch"], "12344321")
        self.assertEqual(rec["Remark"], "Catatan A")
        self.assertEqual(rec["Tanggal Generate"], "26-11-2026")
        self.assertEqual(rec["Status"], "PASS")
        # Format Tanggal Packing wajib DD-MM-YYYY HH:MM:SS
        self.assertRegex(rec["Tanggal Packing"], r"^\d{2}-\d{2}-\d{4} \d{2}:\d{2}:\d{2}$")

    def test_02_clear_master_queue_works_in_english_all_mode_and_batch_only_filter(self):
        """Verifikasi tombol Clear Queue menghapus seluruh antrean saat filter PO='ALL' & Batch='ALL', serta hapus per Batch"""
        src_path = os.path.join(self.tmpdir.name, "clear_queue_test.xlsx")
        pd.DataFrame([
            {
                "ProductSKU": "NK6172", "CouponCode": "CLR_Q_001", "MaterialCode": "M1",
                "PO": "1100001141", "Batch": 21272301, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "26-11-2026"
            },
            {
                "ProductSKU": "NK6172", "CouponCode": "CLR_Q_002", "MaterialCode": "M2",
                "PO": "", "Batch": 21272302, "Tanggal Packing": "", "Remark": "", "Tanggal Generate": "26-11-2026"
            }
        ], columns=EXPECTED_UPLOAD_COLS).to_excel(src_path, index=False)

        self.app.data_manager.clear_master_items()
        res = self.app.data_manager.upload_and_clean_files([src_path])
        self.assertEqual(res["valid_count"], 2)

        # 1. Hapus hanya Batch 21272302 saat Filter PO = "ALL"
        self.app.cb_upload_filter_po.set("ALL")
        self.app.cb_upload_filter_batch.set("21272302")
        with patch('main.messagebox.askyesno', return_value=True), \
             patch('main.messagebox.showinfo'):
            self.app.on_clear_master_queue()

        rem_df = self.app.data_manager.get_master_queue()
        self.assertEqual(len(rem_df), 1)
        self.assertEqual(rem_df.iloc[0]["Batch"], "21272301")

        # 2. Hapus seluruh sisa antrean saat Filter PO = "ALL" dan Filter Batch = "ALL" (mode Inggris)
        self.app.cb_upload_filter_po.set("ALL")
        self.app.cb_upload_filter_batch.set("ALL")
        with patch('main.messagebox.askyesno', return_value=True), \
             patch('main.messagebox.showinfo'):
            self.app.on_clear_master_queue()

        empty_df = self.app.data_manager.get_master_queue()
        self.assertEqual(len(empty_df), 0)


if __name__ == "__main__":
    unittest.main()
