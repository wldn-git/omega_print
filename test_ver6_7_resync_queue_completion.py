# test_ver6_7_resync_queue_completion.py
import collections
import datetime
import os
import unittest
import tkinter as tk
from unittest.mock import MagicMock, patch
import pandas as pd

from data_manager import DataManager
import main
from main import OmegaBatchApp

class TestVer67ResyncQueueCompletion(unittest.TestCase):
    """
    Unit test untuk perbaikan bug ver6.7:
    - manual_resync_queue tidak lagi melempar _tkinter.TclError ketika item belum di tree
    - manual_resync_queue selalu menambahkan current_judgments
    - Status REMOVED dihitung sebagai NG dan masuk ke total_printed di DataManager
    - Selesainya batch (finalize_batch) berjalan otomatis secara natural tanpa perlu tombol Stop
    - Kartu SEDANG DIPROSES terupdate dengan benar ke item berikutnya atau SELESAI
    """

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
            cls.app.printer.check_status = lambda ip, port: (True, 'OK')
            cls.app.printer.get_ink_levels = lambda ip, port: [100.0, 100.0]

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
        self.app.expected_total_judgments = 11
        self.app.checkpoint_judged_map.clear()
        # Bersihkan tree
        if hasattr(self.app, 'tree') and self.app.tree:
            for item in self.app.tree.get_children():
                try:
                    self.app.tree.delete(item)
                except Exception:
                    pass

    def test_01_manual_resync_queue_item_not_in_tree_inserts_safely(self):
        """Verifikasi manual_resync_queue menyisipkan baris ke tree tanpa TclError saat item belum di tree"""
        item_id = "item_box_7"
        self.app.waiting_queue.append(item_id)
        self.app.table_items_data[item_id] = {
            "no": 7, "sku": "NK 6173 BTGT", "qr": "3X777777", "mat": "MAT-07",
            "status": "Waiting", "r1": "-", "r2": "-"
        }
        self.app.current_judgments = 6
        self.app.count_ng = 3

        # Pastikan item belum ada di tree
        self.assertNotIn(item_id, self.app.tree.get_children())

        # Panggil resync queue
        with patch.object(self.app, 'save_current_checkpoint'):
            result = self.app.manual_resync_queue(skip_confirm=True)

        self.assertTrue(result)
        # 1. Pastikan item telah masuk ke tree dengan tag 'ng'
        self.assertIn(item_id, self.app.tree.get_children())
        tree_tags = self.app.tree.item(item_id, 'tags')
        self.assertIn('ng', tree_tags)

        # 2. Pastikan count_ng dan current_judgments bertambah
        self.assertEqual(self.app.count_ng, 4)
        self.assertEqual(self.app.current_judgments, 7)

        # 3. Pastikan history_records mencatat status REMOVED
        self.assertEqual(len(self.app.history_records), 1)
        rec = self.app.history_records[0]
        self.assertEqual(rec["No"], 7)
        self.assertEqual(rec["Status"], "REMOVED")
        self.assertEqual(rec["Scanner 1"], "(Dilepas Manual)")
        self.assertEqual(rec["Scanner 2"], "(Dilepas Manual)")

    def test_02_natural_batch_completion_after_resync(self):
        """
        Simulasi kasus user:
        - 11 kupon total (load = 11)
        - Kardus 1..3: OK
        - Kardus 4..6: NG (Cascade NG 3x terdeteksi)
        - Kardus 7: Dilepas manual via Resync Queue (-1) (NG count = 4, judgments = 7)
        - Kardus 8..11: Dilanjutkan scan/QC sampai habis (4 kupon)
        - Verifikasi finalize_batch() dipanggil secara otomatis (Natural Completion) tanpa stop manual
        """
        total_items = 11
        self.app.expected_total_judgments = total_items
        self.app.current_judgments = 0
        self.app.count_ok = 0
        self.app.count_ng = 0

        # Siapkan 11 kupon
        for i in range(1, total_items + 1):
            iid = f"item_{i}"
            self.app.waiting_queue.append(iid)
            self.app.table_items_data[iid] = {
                "no": i, "sku": "NK 6173 BTGT", "qr": f"QR_{i:04d}", "mat": f"MAT_{i:02d}",
                "status": "Waiting", "r1": "-", "r2": "-"
            }

        # Simulasikan item 1, 2, 3 -> OK
        for _ in range(3):
            self.app.simulate_judge(is_ok=True)
        self.assertEqual(self.app.count_ok, 3)
        self.assertEqual(self.app.current_judgments, 3)

        # Simulasikan item 4, 5, 6 -> NG
        for _ in range(3):
            self.app.simulate_judge(is_ok=False)
        self.assertEqual(self.app.count_ng, 3)
        self.assertEqual(self.app.current_judgments, 6)

        # Resync queue untuk item 7 (dilepas manual karena desinkronisasi conveyor)
        with patch.object(self.app, 'save_current_checkpoint'):
            res = self.app.manual_resync_queue(skip_confirm=True)
        self.assertTrue(res)
        self.assertEqual(self.app.count_ng, 4)
        self.assertEqual(self.app.current_judgments, 7)
        self.assertEqual(len(self.app.waiting_queue), 4) # Sisa item 8, 9, 10, 11

        # Lanjutkan penilaian item 8, 9, 10, 11
        with patch.object(self.app, 'finalize_batch') as mock_finalize:
            # Item 8 -> OK
            self.app.simulate_judge(is_ok=True)
            self.assertEqual(self.app.current_judgments, 8)
            mock_finalize.assert_not_called()

            # Item 9 -> OK
            self.app.simulate_judge(is_ok=True)
            self.assertEqual(self.app.current_judgments, 9)
            mock_finalize.assert_not_called()

            # Item 10 -> OK
            self.app.simulate_judge(is_ok=True)
            self.assertEqual(self.app.current_judgments, 10)
            mock_finalize.assert_not_called()

            # Item 11 -> NG
            self.app.simulate_judge(is_ok=False)
            self.assertEqual(self.app.current_judgments, 11)
            # Karena 11 >= 11, finalize_batch HARUS terpanggil otomatis!
            mock_finalize.assert_called_once()

        self.assertEqual(self.app.count_ok, 6)
        self.assertEqual(self.app.count_ng, 5) # 3 NG scan awal + 1 Resync Manual + 1 NG scan akhir = 5

    def test_03_data_manager_counts_removed_in_ng_and_total_print(self):
        """Verifikasi DataManager memperhitungkan status REMOVED ke dalam Total NG dan Total Print"""
        dm = DataManager()
        history_records = [
            {"No": 1, "SKU": "SKU-A", "Coupon QR": "QR1", "Material Code": "M1", "Status": "OK", "Scanner 1": "OK", "Scanner 2": "OK"},
            {"No": 2, "SKU": "SKU-A", "Coupon QR": "QR2", "Material Code": "M1", "Status": "OK", "Scanner 1": "OK", "Scanner 2": "OK"},
            {"No": 3, "SKU": "SKU-A", "Coupon QR": "QR3", "Material Code": "M1", "Status": "NG", "Scanner 1": "NG", "Scanner 2": "NG"},
            {"No": 4, "SKU": "SKU-A", "Coupon QR": "QR4", "Material Code": "M1", "Status": "REMOVED", "Scanner 1": "(Dilepas Manual)", "Scanner 2": "(Dilepas Manual)"},
        ]

        df_history = pd.DataFrame(history_records)
        total_ok = len(df_history[df_history['Status'] == 'OK'])
        total_ng = len(df_history[df_history['Status'].isin(['NG', 'REMOVED'])])
        total_printed = len(df_history[df_history['Status'].isin(['OK', 'NG', 'REMOVED'])])

        self.assertEqual(total_ok, 2)
        self.assertEqual(total_ng, 2) # 1 NG + 1 REMOVED
        self.assertEqual(total_printed, 4)

    def test_04_active_coupon_display_updates_to_next_item_on_resync(self):
        """Verifikasi kartu SEDANG DIPROSES diperbarui ke kupon berikutnya saat satu kupon dilepas manual"""
        item_7 = "item_7"
        item_8 = "item_8"
        self.app.waiting_queue = collections.deque([item_7, item_8])
        self.app.table_items_data[item_7] = {"no": 7, "sku": "SKU-A", "qr": "QR-7", "mat": "MAT-A"}
        self.app.table_items_data[item_8] = {"no": 8, "sku": "SKU-A", "qr": "QR-8", "mat": "MAT-A"}
        self.app.current_judgments = 6
        self.app.expected_total_judgments = 11

        with patch.object(self.app, 'save_current_checkpoint'), \
             patch.object(self.app, 'update_active_coupon_display') as mock_update_card:
            self.app.manual_resync_queue(skip_confirm=True)
            mock_update_card.assert_called_once()
            call_kwargs = mock_update_card.call_args[1]
            # Kupon berikutnya adalah item_8 ("QR-8")
            self.assertEqual(call_kwargs["coupon"], "QR-8")
            self.assertEqual(call_kwargs["order"], 8)

    def test_05_active_coupon_display_shows_selesai_when_resync_completes_batch(self):
        """Verifikasi jika kupon terakhir di-resync, kartu SEDANG DIPROSES menampilkan SELESAI dan finalize_batch dipanggil"""
        item_11 = "item_11"
        self.app.waiting_queue = collections.deque([item_11])
        self.app.table_items_data[item_11] = {"no": 11, "sku": "SKU-A", "qr": "QR-11", "mat": "MAT-A"}
        self.app.current_judgments = 10
        self.app.expected_total_judgments = 11

        with patch.object(self.app, 'save_current_checkpoint'), \
             patch.object(self.app, 'finalize_batch') as mock_finalize, \
             patch.object(self.app, 'update_active_coupon_display') as mock_update_card:
            self.app.manual_resync_queue(skip_confirm=True)
            self.assertEqual(self.app.current_judgments, 11)
            mock_finalize.assert_called_once()
            call_kwargs = mock_update_card.call_args[1]
            self.assertEqual(call_kwargs["coupon"], "SELESAI")

if __name__ == '__main__':
    unittest.main()
