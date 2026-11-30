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
        """Verifikasi bahwa pemilihan PO dan Batch saling berhubungan (auto-select) tanpa auto-import data produksi"""
        mock_dm = MagicMock()
        mock_dm.get_available_pos.return_value = ["1100001141", "1100001142"]
        mock_dm.get_available_batches.side_effect = lambda po=None, status=None: ["21272301"] if po == "1100001141" else (["21272302"] if po == "1100001142" else ["21272301", "21272302"])
        mock_dm.get_pos_for_batch.side_effect = lambda batch, status=None: ["1100001141"] if batch == "21272301" else ["1100001142"]
        mock_dm.get_batch_summary.return_value = {
            "sku": "NK6172", "material": "MAT-01", "po": "1100001141",
            "batch": "21272301", "total": 10, "ready": 10, "ok": 0, "ng": 0, "unused": 0
        }
        old_dm = self.app.data_manager
        self.app.data_manager = mock_dm
        try:
            # 1. Populate selectors
            self.app.populate_po_batch_selectors()
            self.assertEqual(list(self.app.cb_active_po['values']), ["1100001141", "1100001142"])
            self.assertEqual(list(self.app.cb_active_batch['values']), ["21272301", "21272302"])
            self.assertIsNone(self.app.df)

            # 2. Operator memilih PO -> karena ada 1 batch untuk PO tersebut, batch otomatis terpilih
            self.app.cb_active_po.set("1100001141")
            self.app.on_po_selected()
            self.assertEqual(self.app.cb_active_batch.get(), "21272301")
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "normal")
            self.assertIsNone(self.app.df)

            # 3. Operator memilih Batch langsung -> PO yang berelasi otomatis terpilih
            self.app.cb_active_batch.set("21272302")
            self.app.on_batch_selected()
            self.assertEqual(self.app.cb_active_po.get(), "1100001142")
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
        mock_dm.get_pos_for_batch.return_value = ["PO-100"]
        mock_dm.get_available_batches.return_value = ["B-200"]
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
        """Verifikasi tabel riwayat produksi memiliki kolom Total OK, Unused, dan LAPORAN berdampingan rapi"""
        cols = list(self.app.hist_tree['columns'])
        disp_cols = list(self.app.hist_tree['displaycolumns'])

        self.assertIn("total_ok", cols)
        self.assertIn("unused", cols)
        self.assertIn("laporan", cols)
        self.assertNotIn("ng_level", cols)

        # Verifikasi urutan displaycolumns: metrik dan laporan berada berdampingan
        self.assertEqual(disp_cols[-4:], ["total_ok", "total_ng", "unused", "laporan"])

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
            # values: waktu_mulai, waktu_selesai, durasi, file_src, load, total_print, total_ok, total_ng, unused, laporan, file_rep
            self.assertEqual(row_vals[4], 20) # Total Data
            self.assertEqual(row_vals[5], 18) # Total Print
            self.assertEqual(row_vals[6], 16) # Total OK
            self.assertEqual(row_vals[7], 2)  # Total NG
            self.assertEqual(row_vals[8], 2)  # Unused
            self.assertIn("CSV", str(row_vals[9])) # Kolom Laporan
            self.assertIn("XLSX", str(row_vals[9]))
            self.assertEqual(row_vals[10], "2026/11/report.xlsx")
        finally:
            self.app.data_manager = old_dm

    def test_laporan_column_actions_csv_and_xlsx(self):
        """Verifikasi aksi klik tombol CSV dan XLSX pada kolom LAPORAN baris riwayat"""
        item_id = self.app.hist_tree.insert("", tk.END, values=(
            "2026-11-16 12:00:00", "2026-11-16 12:05:00", "00:05:00",
            "PO_1_Batch_1.xlsx", 20, 18, 16, 2, 2, "[ CSV ]   [ XLSX ]", "2026/11/report.xlsx"
        ))

        # 1. Uji klik aksi CSV
        with patch.object(self.app, "export_single_history_csv") as mock_csv:
            with patch.object(self.app.hist_tree, "identify_region", return_value="cell"), \
                 patch.object(self.app.hist_tree, "identify_column", return_value="#10"), \
                 patch.object(self.app.hist_tree, "identify_row", return_value=item_id), \
                 patch.object(self.app.hist_tree, "bbox", return_value=(800, 10, 140, 20)):
                mock_event = MagicMock()
                mock_event.x = 830 # Sisi kiri (< 800 + 70) -> Tombol CSV
                mock_event.y = 15
                self.app.on_hist_tree_click(mock_event)
                mock_csv.assert_called_once_with(item_id)

        # 2. Uji klik aksi XLSX
        with patch.object(self.app, "open_single_history_excel") as mock_xlsx:
            with patch.object(self.app.hist_tree, "identify_region", return_value="cell"), \
                 patch.object(self.app.hist_tree, "identify_column", return_value="#10"), \
                 patch.object(self.app.hist_tree, "identify_row", return_value=item_id), \
                 patch.object(self.app.hist_tree, "bbox", return_value=(800, 10, 140, 20)):
                mock_event = MagicMock()
                mock_event.x = 900 # Sisi kanan (>= 800 + 70) -> Tombol XLSX
                mock_event.y = 15
                self.app.on_hist_tree_click(mock_event)
                mock_xlsx.assert_called_once_with(item_id)

        # 3. Uji hover kursor hand2
        with patch.object(self.app.hist_tree, "identify_region", return_value="cell"), \
             patch.object(self.app.hist_tree, "identify_column", return_value="#10"):
            mock_event = MagicMock()
            mock_event.x = 850
            mock_event.y = 15
            self.app.on_hist_tree_motion(mock_event)
            self.assertEqual(str(self.app.hist_tree.cget("cursor")), "hand2")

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

    def test_flexible_upload_validation_dialog(self):
        """Verifikasi dialog ringkasan validasi upload fleksibel, resizable, kolom lebar, dan detail alasan interaktif"""
        dummy_summary = {
            "files_processed": 2,
            "total_loaded": 29,
            "valid_count": 15,
            "invalid_count": 14,
            "retention_days": 14,
            "rejected_rows": [
                {
                    "Row": 2,
                    "File": "NK 6200 Test Codes 20 batch.xlsx",
                    "Coupon": "3XAHNTE9",
                    "Reason": "Kupon sudah pernah dipakai di riwayat produksi (14 hari terakhir - tgl 2026-11-09)"
                },
                {
                    "Row": 14,
                    "File": "NK 6200 Test Codes 20 batch.xlsx",
                    "Coupon": "3XNFCFA7",
                    "Reason": "Kupon ganda di dalam berkas"
                }
            ]
        }

        self.app.show_upload_validation_dialog(dummy_summary)
        dlg = getattr(self.app, "_last_validation_dlg", None)
        self.assertIsNotNone(dlg, "Dialog validasi upload harus berhasil dibuat")

        try:
            # 1. Verifikasi resizable
            self.assertEqual(dlg.resizable(), (True, True), "Dialog harus resizable secara horizontal & vertikal")

            # 2. Verifikasi Treeview kolom dan lebar
            tree = getattr(dlg, "tree_rej", None)
            self.assertIsNotNone(tree, "Treeview baris ditolak harus tersedia")
            col_reason = tree.column("reason")
            self.assertTrue(col_reason.get("stretch"), "Kolom Rejection Reason harus stretch=True agar fleksibel")
            self.assertGreaterEqual(int(col_reason.get("width", 0)), 400, "Kolom Rejection Reason harus cukup lebar")
            self.assertGreaterEqual(int(tree.column("file").get("width", 0)), 200, "Kolom Berkas harus cukup lebar")

            # 3. Verifikasi baris pertama otomatis terpilih dan detail ditampilkan utuh
            self.assertIn("3XAHNTE9", dlg.lbl_detail_meta.cget("text"))
            self.assertEqual(
                dlg.lbl_detail_val.cget("text"),
                "Kupon sudah pernah dipakai di riwayat produksi (14 hari terakhir - tgl 2026-11-09)"
            )

            # 4. Verifikasi klik/pilih baris kedua memperbarui card keterangan
            children = tree.get_children()
            self.assertEqual(len(children), 2)
            tree.selection_set(children[1])
            tree.event_generate("<<TreeviewSelect>>")
            dlg.update_idletasks()

            self.assertIn("3XNFCFA7", dlg.lbl_detail_meta.cget("text"))
            self.assertEqual(dlg.lbl_detail_val.cget("text"), "Kupon ganda di dalam berkas")

        finally:
            dlg.destroy()

    @patch("main.messagebox.askyesno", return_value=True)
    def test_stop_batch_calculates_unused_accurately_and_shows_completion_popup(self, mock_ask):
        """Verifikasi saat STOP diklik: konfirmasi menghitung sisa UNUSED secara akurat (bukan 0), data tersimpan ke history, dan popup selesai interaktif tampil dengan metrik OK/NG/UNUSED"""
        mock_dm = MagicMock()
        mock_dm.save_history_excel.return_value = (True, "C:/dummy/history.xlsx")
        old_dm = self.app.data_manager
        self.app.data_manager = mock_dm

        try:
            # 1. Setup kondisi produksi: 9 produk dimuat, 3 selesai (OK=3, NG=0), tersisa 6
            self.app.selected_po = "1100001143"
            self.app.selected_batch = "21272303"
            self.app.total_valid_print_data = 9
            self.app.total_load_data = 9
            self.app.expected_total_judgments = 9
            self.app.count_ok = 3
            self.app.count_ng = 0
            self.app.current_judgments = 3
            self.app.is_printing = True
            self.app.stop_requested = False
            self.app.raw_master_batch_data = [
                {"SKU": "NK6172", "Coupon": f"CPN_{i}", "Material": "MAT"} for i in range(1, 10)
            ]
            self.app.history_records = [
                {"No": i, "SKU": "NK6172", "Coupon QR": f"CPN_{i}", "Material Code": "MAT", "Status": "OK"}
                for i in range(1, 4)
            ]

            # 2. Panggil stop_batch_print
            self.app.stop_batch_print(skip_confirm=False)

            # 3. Verifikasi popup konfirmasi askyesno menampilkan 6 item (bukan 0 item)
            mock_ask.assert_called_once()
            confirm_msg = mock_ask.call_args[0][1]
            self.assertIn("6", confirm_msg, "Notifikasi STOP harus menghitung 6 item tersisa, bukan 0!")
            self.assertNotIn("(0 items)", confirm_msg.lower())
            self.assertNotIn("(0 item)", confirm_msg.lower())

            # 4. Verifikasi aksi backend: tandai unused & kupon tidak dihapus agar kena proteksi duplikasi
            mock_dm.mark_batch_unused.assert_called_once_with("1100001143", "21272303")
            mock_dm.remove_unprinted_coupons.assert_not_called()

            # 5. Verifikasi save_history_excel dipanggil dengan total_unused=6 dan memuat seluruh baris (OK + UNUSED)
            import time
            for _ in range(30):
                self.app.process_pending_gui_callbacks()
                if getattr(self.app, "_last_completion_dlg", None):
                    break
                time.sleep(0.1)
                self.root.update()

            mock_dm.save_history_excel.assert_called_once()
            call_kwargs = mock_dm.save_history_excel.call_args[1]
            self.assertEqual(call_kwargs.get("total_unused"), 6)
            records_arg = mock_dm.save_history_excel.call_args[0][3]
            self.assertEqual(len(records_arg), 9, "Records harus memuat 9 kupon (3 OK + 6 UNUSED)")
            self.assertEqual(records_arg[0]["Status"], "OK")
            self.assertEqual(records_arg[3]["Status"], "UNUSED")
            self.assertEqual(records_arg[8]["Status"], "UNUSED")
            self.assertEqual(records_arg[3]["QR"], "CPN_4")
            self.assertEqual(records_arg[8]["QR"], "CPN_9")

            # 6. Verifikasi show_completion_interactive_dialog muncul dengan metrik lengkap
            dlg = getattr(self.app, "_last_completion_dlg", None)
            self.assertIsNotNone(dlg, "Popup penyelesaian/penutupan batch harus tampil saat di-STOP")

            # Verifikasi dialog memiliki referensi/nilai metrik
            dlg.update_idletasks()
            self.assertTrue(dlg.winfo_exists())

            # Tutup dialog via tombol OK / close
            dlg.destroy()
            self.app.reset_print_screen()
            self.assertEqual(self.app.stat_ok.get(), "0")
            self.assertFalse(self.app.is_printing)

        finally:
            self.app.data_manager = old_dm

    def test_unused_coupons_included_in_excel_and_trigger_duplicate_rejection(self):
        """Verifikasi bahwa kupon UNUSED masuk ke sheet DATA PRODUKSI Excel, file CSV, dan memicu penolakan duplikat saat diupload ulang"""
        import tempfile
        import os
        from data_manager import DataManager

        with tempfile.TemporaryDirectory() as tmpdir:
            dm = DataManager(base_dir=tmpdir)

            # Buat records batch: 2 OK dan 3 UNUSED
            records = [
                {"No": 1, "SKU": "NK6172", "QR": "CPN_OK_1", "Matl Code": "MAT-01", "Status": "OK", "Scanner 1": "OK", "Scanner 2": "OK"},
                {"No": 2, "SKU": "NK6172", "QR": "CPN_OK_2", "Matl Code": "MAT-01", "Status": "OK", "Scanner 1": "OK", "Scanner 2": "OK"},
                {"No": 3, "SKU": "NK6172", "QR": "CPN_UN_3", "Matl Code": "MAT-01", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
                {"No": 4, "SKU": "NK6172", "QR": "CPN_UN_4", "Matl Code": "MAT-01", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
                {"No": 5, "SKU": "NK6172", "QR": "CPN_UN_5", "Matl Code": "MAT-01", "Status": "UNUSED", "Scanner 1": "-", "Scanner 2": "-"},
            ]

            success, report_path = dm.save_history_excel(
                current_filename="PO_1100_Batch_212.xlsx",
                total_load_data=5,
                print_cycle=1,
                history_records=records,
                batch_start_time="2026-11-16 10:00:00",
                po="1100",
                batch="212",
                total_unused=3
            )
            self.assertTrue(success, f"Gagal menyimpan report Excel: {report_path}")
            self.assertTrue(os.path.exists(report_path), "File Excel riwayat harus terbentuk")

            # 1. Verifikasi sheet DATA PRODUKSI di Excel memuat seluruh 5 baris (termasuk UNUSED)
            df_excel = pd.read_excel(report_path, skiprows=8)
            self.assertEqual(len(df_excel), 5, "Sheet DATA PRODUKSI harus memuat seluruh 5 produk")
            self.assertEqual(list(df_excel["Status"]), ["OK", "OK", "UNUSED", "UNUSED", "UNUSED"])
            self.assertEqual(list(df_excel["QR"]), ["CPN_OK_1", "CPN_OK_2", "CPN_UN_3", "CPN_UN_4", "CPN_UN_5"])

            # 2. Verifikasi export CSV laporan memuat seluruh 5 baris
            target_csv = os.path.join(tmpdir, "exported_batch.csv")
            rel_report = os.path.relpath(report_path, dm.history_dir)
            ok_csv = dm.export_history_batch_csv(rel_report, target_csv)
            self.assertTrue(ok_csv)
            df_csv = pd.read_csv(target_csv)
            self.assertEqual(len(df_csv), 5)
            self.assertEqual(list(df_csv["Status"]), ["OK", "OK", "UNUSED", "UNUSED", "UNUSED"])

            # 3. Verifikasi validasi duplikat: upload file master baru yang memuat kupon UNUSED (CPN_UN_4)
            # Kupon UNUSED harus ditolak sebagai duplikat riwayat produksi sama seperti OK dan NG!
            reupload_data = pd.DataFrame([
                {"SKU": "NK6172", "Coupon": "CPN_UN_4", "Material": "MAT-01", "PO": "PO-NEW", "Batch": "B-NEW"},
                {"SKU": "NK6172", "Coupon": "CPN_FRESH_99", "Material": "MAT-01", "PO": "PO-NEW", "Batch": "B-NEW"}
            ])
            reupload_file = os.path.join(tmpdir, "new_upload.xlsx")
            reupload_data.to_excel(reupload_file, index=False)

            summary = dm.upload_and_clean_files([reupload_file], retention_days=14)
            self.assertEqual(summary["total_loaded"], 2)
            self.assertEqual(summary["valid_count"], 1)
            self.assertEqual(summary["invalid_count"], 1)

            rejected = summary["rejected_rows"]
            self.assertEqual(len(rejected), 1)
            self.assertEqual(rejected[0]["Coupon"], "CPN_UN_4")
            self.assertIn("riwayat produksi", rejected[0]["Reason"].lower(), "Kupon UNUSED harus kena duplikat riwayat produksi")

    def test_detailed_duplicate_rejection_reasons_row_and_date(self):
        """Verifikasi bahwa alasan penolakan kupon ganda/duplikat merinci baris (untuk intra-file) dan tanggal (untuk riwayat produksi)"""
        import tempfile
        import os
        import datetime
        from data_manager import DataManager

        with tempfile.TemporaryDirectory() as tmpdir:
            dm = DataManager(data_dir=tmpdir)
            today_str = datetime.datetime.now().strftime('%Y-%m-%d')

            # 1. Daftarkan 1 kupon ke riwayat produksi dengan timestamp hari ini
            dm.record_printed_coupons([{"Coupon": "CPN_HIST_01", "Status": "OK"}], "old_source.xlsx", "old_report.xlsx")

            # 2. Buat file upload dengan:
            # - Baris 2: CPN_NEW_01 (sah)
            # - Baris 3: CPN_NEW_02 (sah)
            # - Baris 4: CPN_NEW_01 (ganda dalam file -> duplikat baris #2)
            # - Baris 5: CPN_HIST_01 (duplikat riwayat produksi -> tanggal hari ini)
            test_df = pd.DataFrame([
                {"SKU": "NK6172", "Coupon": "CPN_NEW_01", "Material": "MAT-01", "PO": "PO-100", "Batch": "B-100"},
                {"SKU": "NK6172", "Coupon": "CPN_NEW_02", "Material": "MAT-01", "PO": "PO-100", "Batch": "B-100"},
                {"SKU": "NK6172", "Coupon": "CPN_NEW_01", "Material": "MAT-01", "PO": "PO-100", "Batch": "B-100"},
                {"SKU": "NK6172", "Coupon": "CPN_HIST_01", "Material": "MAT-01", "PO": "PO-100", "Batch": "B-100"},
            ])
            test_file = os.path.join(tmpdir, "test_file_det.xlsx")
            test_df.to_excel(test_file, index=False)

            summary = dm.upload_and_clean_files([test_file], retention_days=14)
            self.assertEqual(summary["total_loaded"], 4)
            self.assertEqual(summary["valid_count"], 2)
            self.assertEqual(summary["invalid_count"], 2)

            rej_rows = summary["rejected_rows"]
            # Baris 4 (CPN_NEW_01) harus menyebutkan duplikat baris #2
            self.assertEqual(rej_rows[0]["Row"], "4")
            self.assertEqual(rej_rows[0]["Coupon"], "CPN_NEW_01")
            self.assertIn("baris #2", rej_rows[0]["Reason"])
            self.assertIn("Kupon ganda di dalam berkas", rej_rows[0]["Reason"])

            # Baris 5 (CPN_HIST_01) harus menyebutkan tanggal riwayat
            self.assertEqual(rej_rows[1]["Row"], "5")
            self.assertEqual(rej_rows[1]["Coupon"], "CPN_HIST_01")
            self.assertIn(f"tgl {today_str}", rej_rows[1]["Reason"])
            self.assertIn("riwayat produksi", rej_rows[1]["Reason"])

            # 3. Pengujian antrean master: buat berkas kedua yang memuat kupon yang sudah ada di antrean master
            test_df2 = pd.DataFrame([
                {"SKU": "NK6172", "Coupon": "CPN_NEW_02", "Material": "MAT-01", "PO": "PO-101", "Batch": "B-101"},
            ])
            test_file2 = os.path.join(tmpdir, "test_file2_det.xlsx")
            test_df2.to_excel(test_file2, index=False)

            # Kupon CPN_NEW_02 sudah masuk master queue dari upload sebelumnya
            summary2 = dm.upload_and_clean_files([test_file2], retention_days=14)
            self.assertEqual(summary2["invalid_count"], 1)
            rej2 = summary2["rejected_rows"][0]
            self.assertIn("antrean master", rej2["Reason"])
            self.assertIn("batch 'B-100'", rej2["Reason"])

    def test_tab_upload_counter_chip_only_total_data(self):
        """Verifikasi bahwa status counter di Tab Upload hanya menampilkan Total Data (tanpa status READY, OK, NG, UNUSED)"""
        chip_txt = self.app.lbl_upload_stat_chip.cget("text")
        self.assertTrue(chip_txt.startswith("Total Data:"), f"Counter chip harus diawali 'Total Data:', didapat: {chip_txt}")
        self.assertNotIn("READY:", chip_txt, "Counter chip tidak boleh memuat status READY")
        self.assertNotIn("OK:", chip_txt, "Counter chip tidak boleh memuat status OK")
        self.assertNotIn("NG:", chip_txt, "Counter chip tidak boleh memuat status NG")
        self.assertNotIn("UNUSED:", chip_txt, "Counter chip tidak boleh memuat status UNUSED")

    def test_tab_history_no_bottom_buttons_and_colored_ok_ng(self):
        """Verifikasi bahwa tombol export raw csv dan open selected report di bawah tab history telah dihilangkan, serta angka OK hijau dan NG merah"""
        # 1. Verifikasi tombol di bawah tab history sudah tidak ada
        self.assertFalse(hasattr(self.app, 'btn_export_history_csv'), "btn_export_history_csv tidak boleh ada di bawah tab history")
        self.assertFalse(hasattr(self.app, 'btn_open_excel_hist'), "btn_open_excel_hist tidak boleh ada di bawah tab history")

        # 2. Muat 1 baris riwayat data uji
        mock_df = pd.DataFrame([{
            "Waktu_Mulai": "2026-11-16 14:00:00",
            "Waktu_Selesai": "2026-11-16 14:05:00",
            "Durasi": "00:05:00",
            "Source": "PO_99_Batch_99.xlsx",
            "Total_Data": 10,
            "Total_Print": 10,
            "Total_OK": 8,
            "Total_NG": 2,
            "Total_Unused": 0,
            "Report_File": "2026/11/rep.xlsx"
        }])
        mock_dm = MagicMock()
        mock_dm.get_filtered_history.return_value = mock_df
        old_dm = self.app.data_manager
        self.app.data_manager = mock_dm
        self.app.root.deiconify()
        try:
            self.app.switch_nav("history")
            self.app.load_history_table()
            self.app.root.update()
            self.app._update_hist_tree_overlays()

            # Verifikasi overlay label warna dibuat
            overlays = getattr(self.app, '_hist_overlays', [])
            self.assertGreaterEqual(len(overlays), 2, "Harus ada overlay label untuk kolom Total OK dan Total NG")
            
            # Cek label OK (warna hijau #16a34a)
            lbl_ok = overlays[0]
            self.assertEqual(lbl_ok.cget("text"), "8")
            self.assertEqual(lbl_ok.cget("fg"), "#16a34a")

            # Cek label NG (warna merah #dc2626)
            lbl_ng = overlays[1]
            self.assertEqual(lbl_ng.cget("text"), "2")
            self.assertEqual(lbl_ng.cget("fg"), "#dc2626")
        finally:
            self.app.root.withdraw()
            self.app.data_manager = old_dm

    def test_tab_master_settings_no_export_coupon_button(self):
        """Verifikasi bahwa tombol export master coupon (.csv) di tab master setting telah dihilangkan"""
        self.assertFalse(hasattr(self.app, 'btn_export_all_coupons'), "btn_export_all_coupons tidak boleh ada di Tab Master Settings")

    def test_unified_minimal_notification_dialog(self):
        """Verifikasi sistem dialog notifikasi terpadu & minimalis (ver5.0): header gelap, tanpa icon teks, flat industrial"""
        from main import show_minimal_modal_dialog

        # Jadwalkan penutupan otomatis dialog setelah 100ms untuk pengujian headless
        def _auto_close():
            for w in self.app.root.winfo_children():
                if isinstance(w, tk.Toplevel) and "UJI" in w.title().upper():
                    w.destroy()
        self.app.root.after(100, _auto_close)

        res = show_minimal_modal_dialog("Konfirmasi Uji", "Apakah pengujian dialog minimalis berhasil?", dialog_type="askyesno", parent=self.app.root)
        self.assertIsNotNone(res)

    def test_ng_captures_60_day_cleanup(self):
        """Verifikasi pembersihan otomatis file tangkapan gambar NG yang berusia lebih dari 60 hari"""
        import tempfile
        import os
        import time
        from ng_image_manager import NGImageManager

        with tempfile.TemporaryDirectory() as tmp_dir:
            mgr = NGImageManager(fallback_dir=tmp_dir)
            
            # Buat file gambar lama (65 hari yang lalu)
            old_file = os.path.join(tmp_dir, "ng_old_box1.jpg")
            with open(old_file, "wb") as f:
                f.write(b"old image data")
            past_time = time.time() - (65 * 86400)
            os.utime(old_file, (past_time, past_time))

            # Buat file gambar baru (5 hari yang lalu)
            new_file = os.path.join(tmp_dir, "ng_new_box2.jpg")
            with open(new_file, "wb") as f:
                f.write(b"new image data")
            recent_time = time.time() - (5 * 86400)
            os.utime(new_file, (recent_time, recent_time))

            # Jalankan pembersihan retensi 60 hari
            deleted = mgr.cleanup_old_captures(max_age_days=60)
            self.assertEqual(deleted, 1, "Harus menghapus tepat 1 file lama (>60 hari)")
            self.assertFalse(os.path.exists(old_file), "File berusia 65 hari harus dihapus")
            self.assertTrue(os.path.exists(new_file), "File baru berusia 5 hari harus tetap ada")

    def test_bilingual_ui_switching_ver5(self):
        """Verifikasi adaptasi dwibahasa (Bilingual UI) ver5.0 pada Tab Upload, Cetak QR, dan status filter"""
        # Uji Bahasa Indonesia
        self.app.apply_language("id")
        self.assertIn("antrean master", self.app.lbl_upload_sub.cget("text").lower())
        self.assertIn("SEMUA", list(self.app.cb_upload_filter_status['values']))
        self.assertEqual(self.app.btn_filter_all.cget("text"), "SEMUA")
        self.assertEqual(self.app.lbl_proc_title.cget("text"), "SEDANG DIPROSES")
        self.assertEqual(self.app.lbl_table_terakhir.cget("text"), "TERAKHIR (PRODUK SELESAI)")

        # Uji Bahasa Inggris
        self.app.apply_language("en")
        self.assertIn("master queue", self.app.lbl_upload_sub.cget("text").lower())
        self.assertIn("ALL", list(self.app.cb_upload_filter_status['values']))
        self.assertEqual(self.app.btn_filter_all.cget("text"), "ALL")
        self.assertEqual(self.app.lbl_proc_title.cget("text"), "CURRENTLY PROCESSING")
        self.assertEqual(self.app.lbl_table_terakhir.cget("text"), "RECENT (FINISHED PRODUCTS)")

        # Kembalikan ke Bahasa Indonesia
        self.app.apply_language("id")

    def test_web_analytics_multiline_trend_and_sizing(self):
        """Verifikasi Web Analytics: Daily Production Trend multiline (Total Data, OK, NG, Unused) & perbesaran card"""
        from analytics_server import AnalyticsServer
        server = AnalyticsServer()
        html = server.get_html_template()

        # Verifikasi 4 seri multiline dengan warna yang sesuai
        self.assertIn("labelTotalData", html, "Label Total Data harus ada di i18n web analytics")
        self.assertIn("labelTotalOk", html, "Label Total OK harus ada di i18n web analytics")
        self.assertIn("labelTotalNg", html, "Label Total NG harus ada di i18n web analytics")
        self.assertIn("labelTotalUnused", html, "Label Total Unused harus ada di i18n web analytics")

        # Warna: Biru (#2563eb), Hijau (#16a34a), Merah (#dc2626), Abu-abu (#94a3b8)
        self.assertIn("#2563eb", html, "Total Data harus berwarna biru (#2563eb)")
        self.assertIn("#16a34a", html, "Total OK harus berwarna hijau (#16a34a)")
        self.assertIn("#dc2626", html, "Total NG harus berwarna merah (#dc2626)")
        self.assertIn("#94a3b8", html, "Total Unused harus berwarna abu-abu (#94a3b8)")

        # Verifikasi perbesaran ukuran card trend
        self.assertIn("grid-template-columns: 2.2fr 1fr", html, "Grid harus memperbesar proporsi kartu tren harian")
        self.assertIn("min-height: 250px", html, "Tinggi canvas grafik harus diperbesar minimal 250px")

    def test_batch_status_running_until_all_qc_judged(self):
        """Verifikasi bahwa status sistem tetap RUNNING dan tombol PAUSE/STOP tetap aktif meskipun pengiriman ke printer tuntas, hingga seluruh kupon selesai divalidasi QC atau STOP"""
        self.app.is_simulation.set(True)
        # 1. Simulasikan batch aktif dengan 5 kupon
        self.app.is_printing = True
        self.app.stop_requested = False
        self.app.pause_requested = False
        self.app.batch_completed = False
        self.app.expected_total_judgments = 5
        self.app.current_judgments = 2 # Baru 2 kardus yang ter-scan
        from collections import deque
        self.app.waiting_queue = deque(["item3", "item4", "item5"]) # 3 kardus masih di conveyor

        # Panggil _restore_print_buttons seolah-olah worker socket printer baru selesai kirim buffer
        self.app._restore_print_buttons()
        self.app.root.update_idletasks()

        # Sistem harus TETAP RUNNING, tombol START tetap DISABLED, STOP & PAUSE tetap NORMAL
        self.assertEqual(self.app.active_sys_status, "RUNNING", "Status sistem harus tetap RUNNING selama masih ada kardus di antrean conveyor QC")
        self.assertEqual(str(self.app.btn_batch_print.cget("state")), "disabled", "Tombol Mulai Cetak harus tetap disabled")
        self.assertEqual(str(self.app.btn_stop_print.cget("state")), "normal", "Tombol STOP harus tetap aktif untuk kontrol operator")
        self.assertEqual(str(self.app.btn_pause_print.cget("state")), "normal", "Tombol PAUSE harus tetap aktif untuk kontrol operator")

        # 2. Simulasikan jeda (PAUSE) saat kardus masih di conveyor
        self.app.toggle_pause_batch()
        self.assertEqual(self.app.active_sys_status, "PAUSED", "Status sistem harus PAUSED saat dijeda")
        self.assertEqual(self.app.btn_pause_print.cget("text"), i18n.tr("btn_resume"), "Tombol harus berubah menjadi RESUME")

        # Lanjutkan (RESUME)
        self.app.toggle_pause_batch()
        self.assertEqual(self.app.active_sys_status, "RUNNING", "Status sistem harus kembali ke RUNNING setelah resume")

        # 3. Simulasikan seluruh kupon tuntas di-scan
        self.app.waiting_queue.clear()
        self.app.current_judgments = 5
        self.app.batch_completed = True
        with patch.object(self.app, 'generate_history_excel'):
            self.app.check_completion()
            self.app.root.update_idletasks()

        # Sekarang batch tuntas: is_printing False, status READY
        self.assertFalse(self.app.is_printing, "is_printing harus False setelah batch tuntas")
        self.assertEqual(self.app.active_sys_status, "READY", "Status sistem harus kembali ke READY setelah batch tuntas")
        self.assertEqual(str(self.app.btn_stop_print.cget("state")), "disabled", "Tombol STOP harus disabled setelah batch tuntas")
        self.assertEqual(str(self.app.btn_pause_print.cget("state")), "disabled", "Tombol PAUSE harus disabled setelah batch tuntas")

    def test_rejection_history_status_ok_ng_unused(self):
        """Verifikasi bahwa rincian penolakan data master mencantumkan status riwayat OK, NG, atau UNUSED secara akurat"""
        import tempfile
        import os
        from data_manager import DataManager

        with tempfile.TemporaryDirectory() as tmpdir:
            dm = DataManager(data_dir=tmpdir)

            # 1. Daftarkan kupon masa lalu ke index dengan status OK, NG, dan UNUSED
            past_records = [
                {"Coupon": "CPN_HST_OK", "Status": "OK"},
                {"Coupon": "CPN_HST_NG", "Status": "NG"},
                {"Coupon": "CPN_HST_UN", "Status": "UNUSED"},
            ]
            dm.record_printed_coupons(past_records, "old_source.xlsx", "old_report.xlsx")

            # 2. Buat file upload dengan kupon di atas + 1 kupon baru + 1 kupon duplikat berkas
            test_df = pd.DataFrame([
                {"SKU": "SKU1", "Coupon": "CPN_HST_OK", "Material": "MAT1", "PO": "PO-1", "Batch": "B-1"},
                {"SKU": "SKU1", "Coupon": "CPN_HST_NG", "Material": "MAT1", "PO": "PO-1", "Batch": "B-1"},
                {"SKU": "SKU1", "Coupon": "CPN_HST_UN", "Material": "MAT1", "PO": "PO-1", "Batch": "B-1"},
                {"SKU": "SKU1", "Coupon": "CPN_FRESH_99", "Material": "MAT1", "PO": "PO-1", "Batch": "B-1"},
                {"SKU": "SKU1", "Coupon": "CPN_FRESH_99", "Material": "MAT1", "PO": "PO-1", "Batch": "B-1"},
            ])
            upload_fp = os.path.join(tmpdir, "test_upload_status.xlsx")
            test_df.to_excel(upload_fp, index=False)

            summary = dm.upload_and_clean_files([upload_fp], retention_days=14)
            self.assertEqual(summary["total_loaded"], 5)
            self.assertEqual(summary["valid_count"], 1)
            self.assertEqual(summary["invalid_count"], 4)

            rej_rows = summary["rejected_rows"]
            # Baris 2: CPN_HST_OK -> History_Status OK
            self.assertEqual(rej_rows[0]["Coupon"], "CPN_HST_OK")
            self.assertEqual(rej_rows[0]["History_Status"], "OK")
            self.assertIn("Status: OK", rej_rows[0]["Reason"])

            # Baris 3: CPN_HST_NG -> History_Status NG
            self.assertEqual(rej_rows[1]["Coupon"], "CPN_HST_NG")
            self.assertEqual(rej_rows[1]["History_Status"], "NG")
            self.assertIn("Status: NG", rej_rows[1]["Reason"])

            # Baris 4: CPN_HST_UN -> History_Status UNUSED
            self.assertEqual(rej_rows[2]["Coupon"], "CPN_HST_UN")
            self.assertEqual(rej_rows[2]["History_Status"], "UNUSED")
            self.assertIn("Status: UNUSED", rej_rows[2]["Reason"])

            # Baris 6: CPN_FRESH_99 (intra-file duplicate) -> History_Status -
            self.assertEqual(rej_rows[3]["Coupon"], "CPN_FRESH_99")
            self.assertEqual(rej_rows[3]["History_Status"], "-")

            # 3. Verifikasi tampilan Treeview dan Panel Rincian di Dialog
            self.app.show_upload_validation_dialog(summary)
            dlg = getattr(self.app, "_last_validation_dlg", None)
            self.assertIsNotNone(dlg)

            try:
                tree = getattr(dlg, "tree_rej", None)
                self.assertIsNotNone(tree)
                self.assertIn("hist_status", tree["columns"])

                children = tree.get_children()
                self.assertEqual(len(children), 4)

                # Cek baris pertama (OK)
                vals_0 = tree.item(children[0])["values"]
                self.assertEqual(vals_0[2], "CPN_HST_OK")
                self.assertEqual(vals_0[3], "OK")
                self.assertIn("hist_ok", tree.item(children[0])["tags"])

                # Cek baris kedua (NG)
                vals_1 = tree.item(children[1])["values"]
                self.assertEqual(vals_1[2], "CPN_HST_NG")
                self.assertEqual(vals_1[3], "NG")
                self.assertIn("hist_ng", tree.item(children[1])["tags"])

                # Cek baris ketiga (UNUSED)
                vals_2 = tree.item(children[2])["values"]
                self.assertEqual(vals_2[2], "CPN_HST_UN")
                self.assertEqual(vals_2[3], "UNUSED")
                self.assertIn("hist_unused", tree.item(children[2])["tags"])

                # Cek baris keempat (Intra-file duplicate -> '-')
                vals_3 = tree.item(children[3])["values"]
                self.assertEqual(vals_3[2], "CPN_FRESH_99")
                self.assertEqual(vals_3[3], "-")

                # Klik baris kedua (NG) -> periksa meta info di card detail
                tree.selection_set(children[1])
                tree.event_generate("<<TreeviewSelect>>")
                dlg.update_idletasks()
                self.assertIn("CPN_HST_NG", dlg.lbl_detail_meta.cget("text"))
                self.assertIn("NG", dlg.lbl_detail_meta.cget("text"))

            finally:
                dlg.destroy()

if __name__ == "__main__":
    suite = unittest.TestLoader().loadTestsFromTestCase(TestVer5UXRefinement)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    import os
    os._exit(0 if result.wasSuccessful() else 1)
