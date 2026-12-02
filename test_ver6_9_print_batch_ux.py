import unittest
from unittest.mock import MagicMock, patch
import tkinter as tk
import pandas as pd

import i18n
from main import OmegaBatchApp


class TestVer69PrintBatchUX(unittest.TestCase):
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
        i18n.i18n.set_lang("id")
        self.app.apply_language()
        self.app._warmup_remaining = 0
        self.app.cancel_warmup_lock()
        self.app.reset_print_screen()

    def _make_mock_dm(self):
        batch_to_po = {
            "21272301": ["PO-101"],
            "21272302": ["PO-101"],
            "12344321": [],
            "99001122": ["PO-202"],
            "99001199": ["PO-202"],
        }
        all_batches = list(batch_to_po.keys())

        mock_dm = MagicMock()
        mock_dm.get_available_pos.return_value = ["PO-101", "PO-202"]

        def _get_batches(po=None, status=None):
            if not po:
                return list(all_batches)
            return [b for b, pos in batch_to_po.items() if po in pos]

        mock_dm.get_available_batches.side_effect = _get_batches
        mock_dm.get_pos_for_batch.side_effect = lambda b, status=None: list(batch_to_po.get(str(b), []))

        def _get_summary(po, batch):
            if str(batch) in batch_to_po:
                return {
                    "sku": "NK6172", "material": "MAT-01", "po": po,
                    "batch": str(batch), "total": 5, "ready": 5,
                    "ok": 0, "ng": 0, "unused": 0
                }
            return {
                "sku": "-", "material": "-", "po": po,
                "batch": str(batch), "total": 0, "ready": 0,
                "ok": 0, "ng": 0, "unused": 0
            }

        mock_dm.get_batch_summary.side_effect = _get_summary

        def _get_queue(po=None, batch=None, status=None):
            if not batch or str(batch) not in batch_to_po:
                return pd.DataFrame()
            po_val = batch_to_po[str(batch)][0] if batch_to_po[str(batch)] else ""
            return pd.DataFrame([
                {
                    "ID": 1, "Timestamp": "2026-12-02 10:00:00", "SourceFile": "test.xlsx",
                    "SKU": "NK6172", "Coupon": f"CPN_{batch}_1", "Material": "MAT-01",
                    "PO": po_val, "Batch": str(batch), "Status": "READY",
                    "Remark": "", "Tanggal_Generate": "02-12-2026"
                },
                {
                    "ID": 2, "Timestamp": "2026-12-02 10:00:00", "SourceFile": "test.xlsx",
                    "SKU": "NK6172", "Coupon": f"CPN_{batch}_2", "Material": "MAT-01",
                    "PO": po_val, "Batch": str(batch), "Status": "READY",
                    "Remark": "", "Tanggal_Generate": "02-12-2026"
                },
            ])

        mock_dm.get_master_queue.side_effect = _get_queue
        return mock_dm

    @patch("main.messagebox.askyesno", return_value=False)
    def test_id_and_en_kirim_batch_terminology(self, mock_ask):
        """Verifikasi label tombol dan popup 'Kirim Batch' (ID) dan 'Initialize Batch' tetap terjaga (EN)"""
        # 1. Bahasa Indonesia
        i18n.i18n.set_lang("id")
        self.app.apply_language()
        self.assertEqual(self.app.btn_init_batch.cget("text"), "Kirim Batch")
        self.assertEqual(i18n.tr("confirm_init_batch_title"), "Konfirmasi Kirim Batch")
        self.assertNotIn("inisialisasi", i18n.tr("confirm_init_batch_title").lower())
        self.assertIn("mengirim Batch", i18n.tr("confirm_init_batch_body", batch="12344321", po="-", count=5))

        old_dm = self.app.data_manager
        self.app.data_manager = self._make_mock_dm()
        try:
            self.app.populate_po_batch_selectors()
            self.app.cb_active_batch.set("12344321")
            self.app.on_batch_selected()
            self.app.on_init_batch_clicked()
            mock_ask.assert_called_once()
            title_arg, msg_arg = mock_ask.call_args[0][0], mock_ask.call_args[0][1]
            self.assertEqual(title_arg, "Konfirmasi Kirim Batch")
            self.assertIn("mengirim Batch: 12344321", msg_arg)
        finally:
            self.app.data_manager = old_dm

        # 2. Bahasa Inggris tetap sesuai
        i18n.i18n.set_lang("en")
        self.app.apply_language()
        self.assertEqual(self.app.btn_init_batch.cget("text"), "Initialize Batch")
        self.assertEqual(i18n.tr("confirm_init_batch_title"), "Confirm Batch Initialization")
        self.assertIn("initialize and print Batch", i18n.tr("confirm_init_batch_body", batch="12344321", po="-", count=5))

    def test_batch_combobox_is_typeable_and_filters_live(self):
        """Verifikasi Nomor Batch pada halaman Print bisa diketik, memfilter daftar, autocomplete Enter, dan auto-sync PO"""
        old_dm = self.app.data_manager
        self.app.data_manager = self._make_mock_dm()
        try:
            self.assertEqual(str(self.app.cb_active_batch.cget("state")), "normal")
            self.app.populate_po_batch_selectors()
            self.assertEqual(len(self.app.cb_active_batch["values"]), 5)

            # 1. Ketik sebagian '9900' -> filter dropdown menyisakan 2 batch, tombol tetap disabled
            self.app.cb_active_batch.set("9900")
            self.app._on_batch_combo_keyrelease()
            self.assertEqual(list(self.app.cb_active_batch["values"]), ["99001122", "99001199"])
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "disabled")

            # 2. Ketik lengkap '99001122' -> langsung sync PO-202 dan aktifkan tombol Kirim Batch
            self.app.cb_active_batch.set("99001122")
            self.app._on_batch_combo_keyrelease()
            self.assertEqual(self.app.cb_active_po.get(), "PO-202")
            self.assertEqual(self.app.selected_batch, "99001122")
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "normal")

            # 3. Ketik batch yang tidak ada -> values kosong, tombol disabled, chip tampil tidak ditemukan
            self.app.cb_active_batch.set("00000000")
            self.app._on_batch_combo_keyrelease()
            self.assertEqual(list(self.app.cb_active_batch["values"]), [])
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "disabled")
            self.assertIn("00000000", self.app.lbl_batch_info_chip.cget("text"))

            # 4. Ketik sebagian unik '1234' (dari PO lain / tanpa PO) lalu tekan Enter -> autocomplete ke '12344321'
            self.app.cb_active_batch.set("1234")
            self.app._on_batch_combo_keyrelease()
            self.assertEqual(list(self.app.cb_active_batch["values"]), ["12344321"])
            self.app._on_batch_combo_commit(allow_single_autocomplete=True)
            self.assertEqual(self.app.cb_active_batch.get(), "12344321")
            self.assertEqual(self.app.cb_active_po.get(), "-")
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "normal")

            # 5. Klik dropdown saat teks sudah exact match -> memulihkan daftar agar mudah pindah batch
            self.app._on_batch_combo_postcommand()
            self.assertGreaterEqual(len(self.app.cb_active_batch["values"]), 2)
        finally:
            self.app.data_manager = old_dm

    @patch("main.messagebox.askyesno", return_value=True)
    @patch.object(OmegaBatchApp, "auto_start_printer", return_value=None)
    @patch.object(OmegaBatchApp, "start_warmup_lock", return_value=None)
    def test_kirim_batch_frozen_during_running_and_tab_switch(self, _mock_warmup, _mock_auto, mock_ask):
        """Verifikasi tombol Kirim Batch dan selektor tetap beku/disabled saat batch berjalan meski berpindah tab"""
        old_dm = self.app.data_manager
        self.app.data_manager = self._make_mock_dm()
        try:
            self.app.populate_po_batch_selectors()
            self.app.cb_active_batch.set("21272301")
            self.app.on_batch_selected()
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "normal")

            # 1. Kirim Batch -> tombol & selektor terkunci
            self.app.on_init_batch_clicked()
            self.assertEqual(mock_ask.call_count, 1)
            self.assertTrue(self.app.batch_initialized)
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "disabled")
            self.assertEqual(str(self.app.cb_active_batch.cget("state")), "disabled")
            self.assertEqual(str(self.app.cb_active_po.cget("state")), "disabled")
            self.assertEqual(str(self.app.btn_refresh_po_batch.cget("state")), "disabled")

            # 2. Masuk RUNNING mode & pindah tab bolak-balik (sebelumnya bug menghidupkan tombol lagi!)
            self.app.is_printing = True
            self.app.set_system_status("RUNNING")
            self.app.switch_nav("connectivity")
            self.app.switch_nav("main")
            self.app.populate_po_batch_selectors()

            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "disabled")
            self.assertEqual(str(self.app.cb_active_batch.cget("state")), "disabled")

            # 3. Bahkan jika dipanggil langsung saat running, tidak boleh menampilkan popup / inisiasi ulang
            self.app.on_init_batch_clicked()
            self.assertEqual(mock_ask.call_count, 1)

            # 4. Setelah batch selesai & layar di-reset -> selektor kembali aktif dan bisa diketik
            self.app.reset_print_screen()
            self.assertFalse(self.app.batch_initialized)
            self.assertFalse(self.app.is_printing)
            self.assertEqual(str(self.app.cb_active_batch.cget("state")), "normal")
            self.app.cb_active_batch.set("21272302")
            self.app._on_batch_combo_keyrelease()
            self.assertEqual(str(self.app.btn_init_batch.cget("state")), "normal")
        finally:
            self.app.data_manager = old_dm


if __name__ == "__main__":
    unittest.main()
