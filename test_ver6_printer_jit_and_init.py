import unittest
import tkinter as tk
from unittest.mock import MagicMock, patch
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from i18n import i18n, tr
import main


class TestPrinterJitAndInit(unittest.TestCase):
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

    def test_max_queue_transit_defaults_to_1(self):
        """Verify max_queue_transit is initialized to 1 for 1-by-1 JIT printing."""
        self.assertEqual(self.app.max_queue_transit, 1)

    def test_auto_start_printer_sends_mfd_coupon_1(self):
        """Verify auto_start_printer sends STATUS, CLR, RESET|2, and MFD of Coupon #1."""
        sent_commands = []
        def mock_send(cmd):
            sent_commands.append(cmd.strip())
            if cmd.strip() == "STATUS":
                return "STATUS|1,PLAY"
            return "OK"

        self.app.send_and_read = mock_send
        self.app.is_printing = False

        # Supply master batch data with first coupon
        self.app.raw_master_batch_data = [
            {"SKU": "NK 6172", "Coupon": "3XAHNTE9", "Material": "NK 6172  -83IA00103"},
            {"SKU": "NK 6172", "Coupon": "3X63GCJZ", "Material": "NK 6172  -83IA00104"},
        ]

        self.app.auto_start_printer()

        # Commands must include STATUS, CLR, RESET|2, and MFD of first coupon
        self.assertIn("STATUS", sent_commands)
        self.assertIn("CLR", sent_commands)
        self.assertIn("RESET|2", sent_commands)
        expected_mfd = "MFD|SKU01:NK 6172|QRC02:3XAHNTE9|MAT03:NK 6172  -83IA00103"
        self.assertIn(expected_mfd, sent_commands)

    def test_auto_start_printer_with_table_items_data_fallback(self):
        """Verify auto_start_printer works when raw_master_batch_data is empty but table_items_data exists."""
        sent_commands = []
        def mock_send(cmd):
            sent_commands.append(cmd.strip())
            return "OK"

        self.app.send_and_read = mock_send
        self.app.is_printing = False
        self.app.raw_master_batch_data = []
        self.app.table_items_data = {
            "row1": {"sku": "SKU_FALLBACK", "qr": "QR_FALLBACK_01", "mat": "MAT_FALLBACK"}
        }

        self.app.auto_start_printer()
        expected_mfd = "MFD|SKU01:SKU_FALLBACK|QRC02:QR_FALLBACK_01|MAT03:MAT_FALLBACK"
        self.assertIn(expected_mfd, sent_commands)

    def test_batch_print_jit_spooling_and_card_updates(self):
        """Verify 1-by-1 spooling: subsequent coupon is held until previous box is judged."""
        sent_commands = []
        def mock_send(cmd):
            sent_commands.append(cmd.strip())
            return "OK"

        self.app.send_and_read = mock_send
        self.app.is_simulation.set(False)  # Non-simulation = JIT 1-by-1
        self.app.max_queue_transit = 1
        self.app.total_valid_print_data = 2
        self.app.expected_total_judgments = 2

        item1 = "I001"
        item2 = "I002"
        self.app.table_items_data = {
            item1: {'no': 1, 'sku': 'SKU_1', 'qr': 'COUPON_1', 'mat': 'MAT_1'},
            item2: {'no': 2, 'sku': 'SKU_1', 'qr': 'COUPON_2', 'mat': 'MAT_2'},
        }

        # Run _worker_batch_print in a thread
        import threading
        t = threading.Thread(target=self.app._worker_batch_print, args=([item1, item2],), daemon=True)
        t.start()

        # Wait for item 1 to be queued
        for _ in range(60):
            time.sleep(0.1)
            self.root.update()
            if len(self.app.waiting_queue) == 1:
                break

        # Item 1 should have been sent to printer
        self.assertIn("MFD|SKU01:SKU_1|QRC02:COUPON_1|MAT03:MAT_1", sent_commands)
        # Item 2 should NOT have been sent yet because waiting_queue has item1 (max_queue = 1)
        self.assertNotIn("MFD|SKU01:SKU_1|QRC02:COUPON_2|MAT03:MAT_2", sent_commands)
        self.assertEqual(len(self.app.waiting_queue), 1)

        # Judge Item 1
        self.app.simulate_judge(is_ok=True, side1_val="COUPON_1", side2_val="COUPON_1")
        self.root.update()

        # Now queue freed, wait for Item 2 to be sent
        for _ in range(60):
            time.sleep(0.1)
            self.root.update()
            if any("COUPON_2" in cmd for cmd in sent_commands):
                break
        self.assertIn("MFD|SKU01:SKU_1|QRC02:COUPON_2|MAT03:MAT_2", sent_commands)

        # Before judging Item 2, complete_payload must NOT be sent yet!
        self.assertNotIn("MFD|SKU01:COMPLETE|QRC02:Semua QR Terkirim|MAT03:xxxxxxxxx", sent_commands)

        # Judge Item 2
        self.app.simulate_judge(is_ok=True, side1_val="COUPON_2", side2_val="COUPON_2")
        self.root.update()

        # Now all items judged, complete_payload should be sent
        for _ in range(60):
            time.sleep(0.1)
            self.root.update()
            if any("COMPLETE" in cmd for cmd in sent_commands):
                break
        self.assertIn("MFD|SKU01:COMPLETE|QRC02:Semua QR Terkirim|MAT03:xxxxxxxxx", sent_commands)

        t.join(timeout=2.0)


if __name__ == '__main__':
    suite = unittest.TestLoader().loadTestsFromTestCase(TestPrinterJitAndInit)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    os._exit(0 if result.wasSuccessful() else 1)
