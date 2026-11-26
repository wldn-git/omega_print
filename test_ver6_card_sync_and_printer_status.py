import unittest
import tkinter as tk
from unittest.mock import MagicMock, patch
import os
import sys

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from i18n import i18n, tr
import main


class TestCardSyncAndPrinterStatus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        with patch('main.LoginDialog'), \
             patch.object(main.OmegaBatchApp, 'start_api_server'), \
             patch.object(main.OmegaBatchApp, 'auto_connect_hardware_on_startup'), \
             patch.object(main.OmegaBatchApp, 'check_interrupted_session_on_startup'):
            self.app = main.OmegaBatchApp(self.root)

    def test_printer_status_label_exists_and_matches_scanners(self):
        """Verify lbl_status_printer exists on connectivity tab with proper styling and text."""
        self.assertTrue(hasattr(self.app, 'lbl_status_printer'), "lbl_status_printer should be defined on app")
        self.assertIsInstance(self.app.lbl_status_printer, tk.Label)
        
        # When simulation is off and printer is not connected, label should be Disconnected / red
        self.app.is_simulation.set(False)
        self.app.printer_connected = False
        self.app.update_hardware_indicators()
        self.assertEqual(self.app.lbl_status_printer.cget("text"), tr("lbl_disconnected"))
        self.assertEqual(self.app.lbl_status_printer.cget("fg"), "#dc2626")

        # When connected (aktual), label should be Connected / green
        self.app.printer_connected = True
        self.app.update_hardware_indicators()
        self.assertEqual(self.app.lbl_status_printer.cget("text"), tr("lbl_connected"))
        self.assertEqual(self.app.lbl_status_printer.cget("fg"), "#1e7e34")

        # When in simulation mode, label should be Connected / green
        self.app.printer_connected = False
        self.app.is_simulation.set(True)
        self.app.update_hardware_indicators()
        self.assertEqual(self.app.lbl_status_printer.cget("text"), tr("lbl_connected"))
        self.assertEqual(self.app.lbl_status_printer.cget("fg"), "#1e7e34")

    def test_printer_status_label_language_switch(self):
        """Verify lbl_status_printer updates text when language is switched."""
        self.app.is_simulation.set(False)
        self.app.printer_connected = False
        i18n.set_lang("id", persist=False)
        self.app.apply_language()
        self.assertEqual(self.app.lbl_status_printer.cget("text"), "Terputus")

        i18n.set_lang("en", persist=False)
        self.app.apply_language()
        self.assertEqual(self.app.lbl_status_printer.cget("text"), "Disconnected")

        # Set to connected
        self.app.printer_connected = True
        self.app.apply_language()
        self.assertEqual(self.app.lbl_status_printer.cget("text"), "Connected")

        i18n.set_lang("id", persist=False)
        self.app.apply_language()
        self.assertEqual(self.app.lbl_status_printer.cget("text"), "Terhubung")

    def test_simulate_judge_advances_card_and_resets_readers(self):
        """Verify simulate_judge advances card strictly to waiting_queue[0] and resets readers to '-'."""
        item1 = "I001"
        item2 = "I002"
        self.app.table_items_data = {
            item1: {'no': 1, 'sku': 'SKU_A', 'qr': 'COUPON_1', 'mat': 'MAT_01'},
            item2: {'no': 2, 'sku': 'SKU_A', 'qr': 'COUPON_2', 'mat': 'MAT_02'},
        }
        self.app.waiting_queue = [item1, item2]
        self.app.expected_total_judgments = 2
        self.app.current_judgments = 0

        # Initial card set to item 1
        self.app.update_active_coupon_display(
            coupon="COUPON_1", order=1, total=2, batch="BATCH_X",
            sku="SKU_A", material="MAT_01", status="SEDANG CETAK", r1="-", r2="-"
        )
        self.assertEqual(self.app.lbl_active_coupon_code.cget("text"), "COUPON_1")

        # Judge Item 1
        self.app.simulate_judge(is_ok=True, side1_val="COUPON_1", side2_val="COUPON_1")

        # Item 1 popped, waiting_queue[0] is Item 2
        self.assertEqual(len(self.app.waiting_queue), 1)
        self.assertEqual(self.app.waiting_queue[0], item2)

        # Card advances to COUPON_2 with readers reset to '-'
        self.assertEqual(self.app.lbl_active_coupon_code.cget("text"), "COUPON_2")
        self.assertIn("Urut #2", self.app.lbl_active_coupon_sub.cget("text"))
        self.assertEqual(self.app.lbl_live_r1.cget("text"), "Reader 1: -")
        self.assertEqual(self.app.lbl_live_r2.cget("text"), "Reader 2: -")

        # Judge Item 2 (last item)
        self.app.simulate_judge(is_ok=True, side1_val="COUPON_2", side2_val="COUPON_2")
        self.assertEqual(len(self.app.waiting_queue), 0)
        self.assertEqual(self.app.lbl_active_coupon_code.cget("text"), "SELESAI")


if __name__ == '__main__':
    suite = unittest.TestLoader().loadTestsFromTestCase(TestCardSyncAndPrinterStatus)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    os._exit(0 if result.wasSuccessful() else 1)
