import unittest
from unittest.mock import MagicMock, patch
import tkinter as tk
from main import OmegaBatchApp
import i18n
import unicodedata
import pandas as pd

class TestVer5UXRefinement(unittest.TestCase):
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
        self.app._warmup_remaining = 0
        self.app.cancel_warmup_lock()
        self.app.reset_print_screen()

    def test_sidebar_nav_order(self):
        """Verifikasi tab Cetak QR (main) berada di posisi teratas dan Upload File (upload) berada tepat di bawahnya"""
        order = self.app.nav_items_order
        self.assertEqual(order[0], "main", "Tab Cetak QR (main) harus berada di urutan pertama (paling atas)")
        self.assertEqual(order[1], "upload", "Tab Upload File (upload) harus berada tepat di bawah Cetak QR")

    def test_no_text_icons_in_app_ui(self):
        """Verifikasi tidak ada icon berbasis teks / emoji pada string UI main.py dan i18n.py"""
        def check_text_has_no_icons(text):
            for ch in str(text):
                cat = unicodedata.category(ch)
                if cat in ('So', 'Sk') or ord(ch) > 0x2000:
                    if ord(ch) in (0x2014, 0x2013, 0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2026, 0x2192):
                        continue
                    if ord(ch) in (0x2264, 0x2265, 0x00B0, 0x00B1, 0x00D7):
                        continue
                    self.fail(f"Ditemukan icon teks ilegal: U+{ord(ch):04X} '{ch}' dalam string: {text}")

        # Periksa tombol navigasi
        for nid, btn in self.app.nav_btns.items():
            check_text_has_no_icons(btn.cget("text"))

        # Periksa tombol filter dan aksi utama
        check_text_has_no_icons(self.app.btn_refresh_upload.cget("text"))
        check_text_has_no_icons(self.app.btn_refresh_po_batch.cget("text"))
        check_text_has_no_icons(self.app.btn_init_batch.cget("text"))
        check_text_has_no_icons(self.app.btn_filter_all.cget("text"))
        check_text_has_no_icons(self.app.btn_filter_ok.cget("text"))
        check_text_has_no_icons(self.app.btn_filter_ng.cget("text"))

        # Periksa seluruh kamus i18n (ID & EN)
        for lang_code in ("id", "en"):
            i18n.I18nManager().set_lang(lang_code)
            for key, val in i18n.TRANSLATIONS[lang_code].items():
                if isinstance(val, str):
                    check_text_has_no_icons(val)

    def test_manual_po_batch_selection_no_auto_import(self):
        """Verifikasi bahwa pemilihan PO dan Batch TIDAK melakukan auto-import sebelum inisialisasi"""
        mock_dm = MagicMock()
        mock_dm.get_available_pos.return_value = ["1100001141"]
        mock_dm.get_available_batches.return_value = ["21272301"]
        mock_dm.get_batch_summary.return_value = {
            "sku": "NK6172", "material": "MAT-01", "po": "1100001141",
            "batch": "21272301", "total": 10, "ready": 10, "ok": 0, "ng": 0, "unused": 0
        }
        old_dm = self.app.data_manager
        self.app.data_manager = mock_dm
        try:
            # 1. Populate selectors: tidak boleh auto select jika belum dipilih
            self.app.populate_po_batch_selectors()
            self.assertEqual(self.app.cb_active_po.get(), "")
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "disabled")
            self.assertIsNone(self.app.df)

            # 2. Operator memilih PO
            self.app.cb_active_po.set("1100001141")
            self.app.on_po_selected()
            self.assertEqual(list(self.app.cb_active_batch['values']), ["21272301"])
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "disabled")
            self.assertIsNone(self.app.df)

            # 3. Operator memilih Batch
            self.app.cb_active_batch.set("21272301")
            self.app.on_batch_selected()
            # Tombol Inisialisasi Batch harus aktif karena ada 10 data READY
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "normal")
            # Namun data belum diimpor ke memory produksi
            self.assertIsNone(self.app.df)
            self.assertEqual(len(self.app.active_batch_items), 0)
        finally:
            self.app.data_manager = old_dm

    @patch("main.messagebox.askyesno", return_value=True)
    def test_init_batch_flow(self, mock_ask):
        """Verifikasi inisialisasi batch dengan konfirmasi dialog dan pemuatan data READY"""
        test_df = pd.DataFrame([
            {"ID": 1, "Timestamp": "2026-11-16 10:00:00", "SourceFile": "test.xlsx", "SKU": "SKU1",
             "Coupon": "CPN1", "Material": "MAT1", "PO": "PO-100", "Batch": "B-200", "Status": "READY"},
            {"ID": 2, "Timestamp": "2026-11-16 10:00:00", "SourceFile": "test.xlsx", "SKU": "SKU1",
             "Coupon": "CPN2", "Material": "MAT1", "PO": "PO-100", "Batch": "B-200", "Status": "READY"}
        ])
        mock_dm = MagicMock()
        mock_dm.get_master_queue.return_value = test_df
        mock_dm.get_batch_summary.return_value = {
            "sku": "SKU1", "material": "MAT1", "po": "PO-100",
            "batch": "B-200", "total": 2, "ready": 2, "ok": 0, "ng": 0, "unused": 0
        }
        old_dm = self.app.data_manager
        self.app.data_manager = mock_dm
        try:
            self.app.cb_active_po.set("PO-100")
            self.app.cb_active_batch.set("B-200")
            self.app.on_batch_selected()

            # Klik inisialisasi
            self.app.on_init_batch_clicked()
            mock_ask.assert_called_once()

            # Verifikasi batch termuat
            self.assertEqual(self.app.selected_po, "PO-100")
            self.assertEqual(self.app.selected_batch, "B-200")
            self.assertEqual(len(self.app.active_batch_items), 2)
            self.assertEqual(self.app.total_valid_print_data, 2)
            # Tree harus kosong di awal (tidak memuat blank rows)
            self.assertEqual(len(self.app.tree.get_children()), 0)
            # Kartu Sedang Diproses harus menampilkan kupon pertama
            self.assertEqual(self.app.lbl_active_coupon_code.cget("text"), "CPN1")
        finally:
            self.app.data_manager = old_dm

    def test_reverse_chronological_streamed_display(self):
        """Verifikasi penyisipan kupon hasil judgement di posisi teratas (index 0) secara reverse chronological"""
        self.app.table_items_data["batch_1"] = {
            "no": 1, "sku": "SKU-A", "qr": "CPN-001", "mat": "MAT-A", "status": "MENUNGGU"
        }
        self.app.table_items_data["batch_2"] = {
            "no": 2, "sku": "SKU-A", "qr": "CPN-002", "mat": "MAT-A", "status": "MENUNGGU"
        }
        self.app.waiting_queue.append("batch_1")
        self.app.waiting_queue.append("batch_2")
        self.app.expected_total_judgments = 2

        # Item 1 selesai (OK)
        self.app.simulate_judge(is_ok=True, side1_val="CPN-001", side2_val="CPN-001")
        children = self.app.tree.get_children()
        self.assertEqual(len(children), 1)
        self.assertEqual(self.app.tree.item(children[0])['values'][0], 1)

        # Item 2 selesai (NG) -> harus masuk di paling atas (index 0)
        self.app.simulate_judge(is_ok=False, side1_val="NG", side2_val="NG")
        children = self.app.tree.get_children()
        self.assertEqual(len(children), 2)
        # Item 2 ada di index 0 (paling atas)
        self.assertEqual(self.app.tree.item(children[0])['values'][0], 2)
        self.assertEqual(self.app.tree.item(children[1])['values'][0], 1)

    def test_completion_clean_master_queue_and_reset_screen(self):
        """Verifikasi bahwa saat batch selesai, master queue dibersihkan dan layar dapat di-reset"""
        mock_dm = MagicMock()
        old_dm = self.app.data_manager
        self.app.data_manager = mock_dm
        try:
            self.app.selected_po = "PO-999"
            self.app.selected_batch = "B-888"
            self.app.count_ok = 5
            self.app.count_ng = 0
            self.app.current_judgments = 5
            self.app.expected_total_judgments = 5
            self.app.history_records = [{"No": i, "QR": f"CPN{i}", "Status": "OK"} for i in range(1, 6)]

            # Panggil reset_print_screen
            self.app.reset_print_screen()

            # Verifikasi komponen layar bersih
            self.assertEqual(len(self.app.tree.get_children()), 0)
            self.assertEqual(self.app.lbl_active_coupon_code.cget("text"), "-")
            self.assertEqual(self.app.stat_ok.get(), "0")
            self.assertEqual(self.app.stat_ng.get(), "0")
            self.assertEqual(self.app.stat_total.get(), "0")
            self.assertEqual(self.app.selected_po, "")
            self.assertEqual(self.app.selected_batch, "")
        finally:
            self.app.data_manager = old_dm

    @patch("main.messagebox.askyesno", return_value=True)
    def test_simulation_mode_runs_without_interlocks(self, mock_ask):
        """Verifikasi mode simulasi berjalan mulus tanpa terhalang interlock apapun"""
        self.app.is_simulation.set(True)
        self.assertTrue(self.app.check_is_simulation())

        # 1. Verifikasi evaluate_conveyor_permissive tidak terhalang interlock di mode simulasi
        self.app.is_printing = True
        self.app.pause_requested = False
        self.app.stop_requested = False
        self.app.interlock_alarm_active = True # Sengaja diset True
        self.assertTrue(self.app.evaluate_conveyor_permissive(), "Mode simulasi harus mengabaikan alarm interlock fisik")
        self.app.is_printing = False

        # 2. Verifikasi _process_di_signals tidak memicu alarm di mode simulasi
        di_all_off = [False] * 8
        self.app._process_di_signals(di_all_off)
        self.assertFalse(self.app.pause_requested, "Mode simulasi tidak boleh di-pause oleh sinyal DI fisik")

        # 3. Verifikasi run_batch_print di mode simulasi tidak crash dan langsung running
        self.app.batch_item_keys = ["sim_1", "sim_2"]
        self.app.table_items_data["sim_1"] = {"no": 1, "sku": "SKU", "qr": "Q1", "mat": "M1", "status": "READY"}
        self.app.table_items_data["sim_2"] = {"no": 2, "sku": "SKU", "qr": "Q2", "mat": "M1", "status": "READY"}
        self.app.total_valid_print_data = 2
        self.app.expected_total_judgments = 2

        with patch.object(self.app, "_worker_batch_print") as mock_worker:
            self.app.run_batch_print()
            self.assertTrue(self.app.is_printing)
            self.assertFalse(self.app.interlock_alarm_active)
            self.assertFalse(self.app.pause_requested)
            mock_worker.assert_called_once()
        self.app.is_printing = False

    def test_history_table_columns_total_ok_and_unused(self):
        """Verifikasi bahwa tabel riwayat produksi memiliki kolom Total OK dan Unused di posisi paling kanan"""
        cols = list(self.app.hist_tree['columns'])
        disp_cols = list(self.app.hist_tree['displaycolumns'])

        self.assertIn("total_ok", cols)
        self.assertIn("unused", cols)
        self.assertNotIn("ng_level", cols)

        # Verifikasi urutan displaycolumns: metrik ditaruh di paling kanan
        self.assertEqual(disp_cols[-3:], ["total_ok", "total_ng", "unused"])

        # Verifikasi kolom file_src memiliki stretch=True agar tabel mengisi penuh layar
        self.assertTrue(bool(self.app.hist_tree.column("file_src", "stretch")))

        # Verifikasi pemuatan baris riwayat ke tabel
        mock_df = pd.DataFrame([{
            "Waktu_Mulai": "2026-11-16 12:00:00",
            "Waktu_Selesai": "2026-11-16 12:05:00",
            "Durasi": "00:05:00",
            "Source": "PO_1_Batch_1.xlsx",
            "Total_Data": 20,
            "Total_Print": 18,
            "Total_OK": 16,
            "Total_NG": 2,
            "Total_Unused": 2,
            "Report_File": "2026/11/report.xlsx"
        }])
        mock_dm = MagicMock()
        mock_dm.get_filtered_history.return_value = mock_df
        old_dm = self.app.data_manager
        self.app.data_manager = mock_dm
        try:
            self.app.load_history_table()
            children = self.app.hist_tree.get_children()
            self.assertEqual(len(children), 1)
            row_vals = self.app.hist_tree.item(children[0])['values']
            # values: waktu_mulai, waktu_selesai, durasi, file_src, load, total_print, total_ok, total_ng, unused, file_rep
            self.assertEqual(row_vals[4], 20) # Total Data
            self.assertEqual(row_vals[5], 18) # Total Print
            self.assertEqual(row_vals[6], 16) # Total OK
            self.assertEqual(row_vals[7], 2)  # Total NG
            self.assertEqual(row_vals[8], 2)  # Unused
            self.assertEqual(row_vals[9], "2026/11/report.xlsx")
        finally:
            self.app.data_manager = old_dm

    def test_export_summary_csv_alignment(self):
        """Verifikasi bahwa file CSV mentah hasil ekspor menyelaraskan kolom Total OK dan Total Unused"""
        import tempfile
        import os
        from data_manager import DataManager

        with tempfile.TemporaryDirectory() as tmpdir:
            dm = DataManager(base_dir=tmpdir)
            target_csv = os.path.join(tmpdir, "test_summary.csv")

            # 1. Ekspor ketika log kosong
            ok = dm.export_summary_csv(target_csv)
            self.assertTrue(ok)
            df_empty = pd.read_csv(target_csv)
            self.assertIn("Total_OK", df_empty.columns)
            self.assertIn("Total_Unused", df_empty.columns)
            self.assertIn("Total_NG", df_empty.columns)
            self.assertNotIn("NG_Level", df_empty.columns)

            # 2. Ekspor dengan data produksi riwayat
            records = [
                {"No": 1, "SKU": "S1", "QR": "Q1", "Matl Code": "M1", "Status": "OK", "Scanner 1": "Q1", "Scanner 2": "Q1"},
                {"No": 2, "SKU": "S1", "QR": "Q2", "Matl Code": "M1", "Status": "NG", "Scanner 1": "NG", "Scanner 2": "NG"}
            ]
            dm.save_history_excel(
                current_filename="test.xlsx",
                total_load_data=5,
                print_cycle=1,
                history_records=records,
                batch_start_time="2026-11-16 12:00:00",
                po="1100001",
                batch="21272",
                total_unused=3
            )

            ok2 = dm.export_summary_csv(target_csv)
            self.assertTrue(ok2)
            df_filled = pd.read_csv(target_csv)
            self.assertEqual(len(df_filled), 1)
            self.assertEqual(int(df_filled.iloc[0]["Total_Data"]), 5)
            self.assertEqual(int(df_filled.iloc[0]["Total_Print"]), 2)
            self.assertEqual(int(df_filled.iloc[0]["Total_OK"]), 1)
            self.assertEqual(int(df_filled.iloc[0]["Total_NG"]), 1)
            self.assertEqual(int(df_filled.iloc[0]["Total_Unused"]), 3)
            self.assertNotIn("NG_Level", df_filled.columns)

if __name__ == "__main__":
    suite = unittest.TestLoader().loadTestsFromTestCase(TestVer5UXRefinement)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    import os
    os._exit(0 if result.wasSuccessful() else 1)
