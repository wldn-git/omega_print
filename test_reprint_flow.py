# test_reprint_flow.py
import os
import unittest
import tkinter as tk
from unittest.mock import patch, MagicMock
from i18n import tr
from main import OmegaBatchApp

class TestReprintFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.app = OmegaBatchApp(cls.root)
        cls.test_cache_file = os.path.join(cls.app.data_manager.data_dir, "test_ink_cache_reprint_temp.json")
        cls.app.data_manager.ink_cache_file = cls.test_cache_file
        cls.root.update()

    @classmethod
    def tearDownClass(cls):
        try:
            if hasattr(cls.app, '_refresh_timer_id') and cls.app._refresh_timer_id:
                cls.root.after_cancel(cls.app._refresh_timer_id)
        except Exception:
            pass
        try:
            if hasattr(cls, 'test_cache_file') and os.path.exists(cls.test_cache_file):
                os.remove(cls.test_cache_file)
        except Exception:
            pass
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        # Bersihkan tabel treeview
        for item in self.app.tree.get_children():
            self.app.tree.delete(item)
        self.app.waiting_queue.clear()
        self.app.ng_list.clear()
        self.app._warmup_remaining = 0
        if hasattr(self.app, 'cancel_warmup_lock'):
            self.app.cancel_warmup_lock()

    def test_01_no_reprint_prompt_when_only_ng_remains(self):
        """Verifikasi bahwa di ver5.0 fitur Reprint dihilangkan: tidak ada popup tawaran reprint jika hanya tersisa NG"""
        # Masukkan 1 item OK dan 2 item NG
        it_ok = self.app.tree.insert("", "end", values=("1", "SKU1", "QR1", "MAT1", "QC OK"), tags=('ok',))
        it_ng1 = self.app.tree.insert("", "end", values=("2", "SKU2", "QR2", "MAT2", "QC NG"), tags=('ng',))
        it_ng2 = self.app.tree.insert("", "end", values=("3", "SKU3", "QR3", "MAT3", "QC NG"), tags=('ng',))
        self.app.is_simulation.set(True)

        with patch('main.messagebox.askyesno') as mock_yesno, \
             patch('main.messagebox.showinfo') as mock_info:
            self.app.run_batch_print()
            # Tidak boleh ada askyesno tawaran reprint!
            mock_yesno.assert_not_called()
            # Tampil info bahwa tidak ada kupon ready yang tersisa
            mock_info.assert_called_once()

    def test_02_already_judged_items_counted_in_progres(self):
        """Verifikasi data yang sudah OK dihitung di progres agar tidak desync"""
        it_ok = self.app.tree.insert("", "end", values=("1", "SKU1", "QR1", "MAT1", "QC OK"), tags=('ok',))
        it_new1 = self.app.tree.insert("", "end", values=("2", "SKU2", "QR2", "MAT2", "Siap Cetak"), tags=())
        it_new2 = self.app.tree.insert("", "end", values=("3", "SKU3", "QR3", "MAT3", "Siap Cetak"), tags=())
        self.app.total_valid_print_data = 3
        self.app.is_simulation.set(True)

        with patch('main.messagebox.askyesno', return_value=True), \
             patch('threading.Thread'):
            self.app.run_batch_print()
            self.assertEqual(self.app.count_ok, 1) # Item 1 dihitung
            self.assertEqual(self.app.current_judgments, 1) # Start dari 1
            self.assertEqual(self.app.expected_total_judgments, 3)

    def test_03_data_manager_master_queue_and_cleaning(self):
        """Verifikasi DataManager upload, deduplikasi, dan pembersihan master queue"""
        test_file = os.path.join(self.app.data_manager.data_dir, "test_unit_template.xlsx")
        self.app.data_manager.generate_excel_template(test_file)
        self.assertTrue(os.path.exists(test_file))

        try:
            with patch.object(self.app.data_manager, 'get_coupons_in_last_days', return_value={}):
                # Upload pertama: harus berhasil 2 item sah
                self.app.data_manager.clear_master_items()
                res1 = self.app.data_manager.upload_and_clean_files([test_file])
                self.assertEqual(res1["total_loaded"], 2)
                self.assertEqual(res1["valid_count"], 2)
                self.assertEqual(res1["invalid_count"], 0)

                # Upload kedua: kupon yang sama harus ditolak sebagai duplikat master queue
                res2 = self.app.data_manager.upload_and_clean_files([test_file])
                self.assertEqual(res2["total_loaded"], 2)
                self.assertEqual(res2["valid_count"], 0)
                self.assertEqual(res2["invalid_count"], 2)
                self.assertIn("antrean master", res2["rejected_rows"][0]["Reason"])

            # Verifikasi query master queue
            pos = self.app.data_manager.get_available_pos()
            self.assertIn("1100001141", pos)
            batches = self.app.data_manager.get_available_batches(po="1100001141")
            self.assertIn("21272301", batches)
        finally:
            self.app.data_manager.clear_master_items()
            if os.path.exists(test_file):
                os.remove(test_file)

    def test_04_quick_table_filter_semua_ok_ng(self):
        """Verifikasi tombol filter cepat [SEMUA] [OK] [NG] menyaring baris tabel secara akurat"""
        self.app.raw_master_batch_data = [
            {"SKU": "SKU1", "Coupon": "C1", "Material": "M1", "Status": "OK", "Reader1": "C1", "Reader2": "C1"},
            {"SKU": "SKU2", "Coupon": "C2", "Material": "M2", "Status": "NG", "Reader1": "C2", "Reader2": "FAIL"},
            {"SKU": "SKU3", "Coupon": "C3", "Material": "M3", "Status": "READY", "Reader1": "", "Reader2": ""}
        ]

        # 1. Filter SEMUA
        self.app.set_table_filter("SEMUA")
        self.assertEqual(len(self.app.tree.get_children()), 3)

        # 2. Filter OK
        self.app.set_table_filter("OK")
        ok_items = self.app.tree.get_children()
        self.assertEqual(len(ok_items), 1)
        self.assertEqual(self.app.tree.set(ok_items[0], "status"), tr("st_qc_ok"))

        # 3. Filter NG
        self.app.set_table_filter("NG")
        ng_items = self.app.tree.get_children()
        self.assertEqual(len(ng_items), 1)
        self.assertEqual(self.app.tree.set(ng_items[0], "status"), tr("st_qc_ng"))

    def test_05_dynamic_retention_days_deduplication(self):
        """Verifikasi bahwa deduplikasi histori cetak mengikuti hari retensi fleksibel sesuai pilihan user di app"""
        import pandas as pd
        import datetime

        # Buat file Excel uji dengan 1 kupon
        test_file = os.path.join(self.app.data_manager.data_dir, "test_retention_dyn.xlsx")
        df_test = pd.DataFrame([{
            "ProductSKU": "SKU_RET",
            "CouponCode": "RET_TEST_COUPON_999",
            "MaterialCode": "MAT_RET",
            "PO": "PO_RET_1",
            "Batch": "BATCH_RET_1"
        }])
        df_test.to_excel(test_file, index=False)

        # Catat kupon ke index histori dengan timestamp 45 hari yang lalu
        ts_45d_ago = (datetime.datetime.now() - datetime.timedelta(days=45)).strftime('%Y-%m-%d %H:%M:%S')
        idx_file = self.app.data_manager.coupon_index_file
        os.makedirs(os.path.dirname(idx_file), exist_ok=True)
        row_hist = pd.DataFrame([{
            'Coupon': 'RET_TEST_COUPON_999',
            'Timestamp': ts_45d_ago,
            'Status': 'OK',
            'Source_File': 'old_file.xlsx',
            'Report_File': 'old_report.xlsx'
        }])
        is_empty = not os.path.exists(idx_file) or os.stat(idx_file).st_size == 0
        row_hist.to_csv(idx_file, mode='a', header=is_empty, index=False)

        try:
            self.app.data_manager.clear_master_items()

            # Kasus 1: User memilih retensi 30 hari -> Kupon 45 hari lalu TIDAK boleh dianggap duplikat (Lolos)
            res_30 = self.app.data_manager.upload_and_clean_files([test_file], retention_days=30)
            self.assertEqual(res_30["valid_count"], 1)
            self.assertEqual(res_30["invalid_count"], 0)

            # Bersihkan master queue untuk pengujian kedua
            self.app.data_manager.clear_master_items()

            # Kasus 2: User memilih retensi 365 hari -> Kupon 45 hari lalu HARUS terdeteksi sebagai DUPLIKAT (Ditolak)
            res_365 = self.app.data_manager.upload_and_clean_files([test_file], retention_days=365)
            self.assertEqual(res_365["valid_count"], 0)
            self.assertEqual(res_365["invalid_count"], 1)
            self.assertIn("365 hari terakhir", res_365["rejected_rows"][0]["Reason"])
        finally:
            self.app.data_manager.clear_master_items()
            if os.path.exists(test_file):
                os.remove(test_file)
            self.app.data_manager.remove_unprinted_coupons(['RET_TEST_COUPON_999'])

    def test_06_no_shortcut_button_on_print_tab(self):
        """Verifikasi bahwa tombol shortcut ke upload di Tab Print QR telah dihilangkan sesuai permintaan user"""
        self.assertFalse(hasattr(self.app, 'btn_go_upload'), "Tombol btn_go_upload tidak boleh ada di Tab Print QR")

if __name__ == "__main__":
    unittest.main()
