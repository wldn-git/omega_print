import unittest
import tkinter as tk
from unittest.mock import MagicMock, patch
import os
import sys
import time

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from i18n import i18n, tr
import main


class TestVer65Buffer3AndInit(unittest.TestCase):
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
             patch.object(main.OmegaBatchApp, 'check_interrupted_session_on_startup'), \
             patch.object(main.OmegaBatchApp, '_start_ink_polling_thread'), \
             patch.object(main.OmegaBatchApp, '_start_hardware_watchdog_thread'):
            self.app = main.OmegaBatchApp(self.root)
            self.app.printer.check_status = lambda ip, port: (True, 'OK')
            self.app.printer.get_ink_levels = lambda ip, port: [100.0, 100.0]

    def test_max_queue_transit_defaults_to_3(self):
        """Verify max_queue_transit is initialized to 3 for buffer-3 printing."""
        self.assertEqual(self.app.max_queue_transit, 3)

    def test_init_sequence_order_reset_clr_mfd_status(self):
        """Verify initialization sequence strictly follows: 1. RESET|2, 2. CLR, 3. MFD, 4. STATUS and no \r\n"""
        sent_commands = []
        raw_commands = []
        def mock_send(cmd):
            raw_commands.append(cmd)
            sent_commands.append(cmd.strip())
            if cmd.strip() == "STATUS":
                return "STATUS|1,PLAY"
            return "OK"

        self.app.send_and_read = mock_send
        self.app.is_printing = False

        self.app.raw_master_batch_data = [
            {"SKU": "NK 6172", "Coupon": "3XAHNTE9", "Material": "NK 6172  -83IA00103"},
            {"SKU": "NK 6172", "Coupon": "3X63GCJZ", "Material": "NK 6172  -83IA00104"},
        ]

        self.app.auto_start_printer()

        # Check sequence order
        expected_mfd = "MFD|SKU01:NK 6172|QRC02:3XAHNTE9|MAT03:NK 6172  -83IA00103"
        self.assertEqual(len(sent_commands), 4)
        self.assertEqual(sent_commands[0], "RESET|2")
        self.assertEqual(sent_commands[1], "CLR")
        self.assertEqual(sent_commands[2], expected_mfd)
        self.assertEqual(sent_commands[3], "STATUS")

        # Verify no trailing \r\n
        for cmd in raw_commands:
            self.assertFalse(cmd.endswith("\r\n"), f"Command '{cmd}' should not end with \\r\\n")
            self.assertFalse(cmd.endswith("\n"), f"Command '{cmd}' should not end with \\n")

    def test_start_print_sends_no_commands_to_printer(self):
        """Verify start print does NOT send CLR, RESET|2, or START commands to printer."""
        sent_commands = []
        def mock_send(cmd):
            sent_commands.append(cmd.strip())
            return "OK"

        self.app.send_and_read = mock_send
        self.app.is_simulation.set(False)
        self.app.max_queue_transit = 3
        self.app.total_valid_print_data = 1
        self.app.expected_total_judgments = 1

        item1 = "I001"
        self.app.table_items_data = {
            item1: {'no': 1, 'sku': 'SKU_1', 'qr': 'COUPON_1', 'mat': 'MAT_1'},
        }

        # Run _worker_batch_print
        import threading
        t = threading.Thread(target=self.app._worker_batch_print, args=([item1],), daemon=True)
        t.start()

        for _ in range(40):
            time.sleep(0.1)
            self.root.update()
            if len(self.app.waiting_queue) >= 1:
                break

        # Commands sent should ONLY be MFD for item 1, absolutely NO CLR, RESET|2, or START
        self.assertNotIn("CLR", sent_commands)
        self.assertNotIn("RESET|2", sent_commands)
        self.assertNotIn("START", sent_commands)
        self.assertIn("MFD|SKU01:SKU_1|QRC02:COUPON_1|MAT03:MAT_1", sent_commands)

        # Judge Item 1 to finish cleanly
        self.app.simulate_judge(is_ok=True, side1_val="COUPON_1", side2_val="COUPON_1")
        self.root.update()
        t.join(timeout=2.0)

    def test_buffer_3_spooling_holds_4th_item(self):
        """Verify buffer 3 holds up to 3 items in waiting_queue and blocks the 4th until Box 1 is judged."""
        sent_commands = []
        def mock_send(cmd):
            sent_commands.append(cmd.strip())
            return "OK"

        self.app.printer.check_status = lambda ip, port: (True, 'OK')
        self.app.send_and_read = mock_send
        self.app.is_simulation.set(False)
        self.app.max_queue_transit = 3
        self.app.total_valid_print_data = 4
        self.app.expected_total_judgments = 4

        items = ["I001", "I002", "I003", "I004"]
        self.app.table_items_data = {
            "I001": {'no': 1, 'sku': 'SKU_1', 'qr': 'COUPON_1', 'mat': 'MAT_1'},
            "I002": {'no': 2, 'sku': 'SKU_1', 'qr': 'COUPON_2', 'mat': 'MAT_2'},
            "I003": {'no': 3, 'sku': 'SKU_1', 'qr': 'COUPON_3', 'mat': 'MAT_3'},
            "I004": {'no': 4, 'sku': 'SKU_1', 'qr': 'COUPON_4', 'mat': 'MAT_4'},
        }

        import threading
        t = threading.Thread(target=self.app._worker_batch_print, args=(items,), daemon=True)
        t.start()

        # Wait until 3 items are sent into buffer
        for _ in range(150):
            time.sleep(0.1)
            self.root.update()
            if len(self.app.waiting_queue) == 3:
                break

        self.assertEqual(len(self.app.waiting_queue), 3)
        self.assertIn("MFD|SKU01:SKU_1|QRC02:COUPON_1|MAT03:MAT_1", sent_commands)
        self.assertIn("MFD|SKU01:SKU_1|QRC02:COUPON_2|MAT03:MAT_2", sent_commands)
        self.assertIn("MFD|SKU01:SKU_1|QRC02:COUPON_3|MAT03:MAT_3", sent_commands)
        # Item 4 must NOT be sent yet because max_queue is 3
        self.assertNotIn("MFD|SKU01:SKU_1|QRC02:COUPON_4|MAT03:MAT_4", sent_commands)

        # Judge Box 1
        self.app.simulate_judge(is_ok=True, side1_val="COUPON_1", side2_val="COUPON_1")
        self.root.update()

        # Now Item 4 should be sent
        for _ in range(80):
            time.sleep(0.1)
            self.root.update()
            if any("COUPON_4" in c for c in sent_commands):
                break

        self.assertIn("MFD|SKU01:SKU_1|QRC02:COUPON_4|MAT03:MAT_4", sent_commands)

        # Cleanly judge remaining boxes
        with patch.object(self.app, 'finalize_batch'):
            self.app.simulate_judge(is_ok=True, side1_val="COUPON_2", side2_val="COUPON_2")
            self.app.simulate_judge(is_ok=True, side1_val="COUPON_3", side2_val="COUPON_3")
            self.app.simulate_judge(is_ok=True, side1_val="COUPON_4", side2_val="COUPON_4")
        self.root.update()
        t.join(timeout=2.0)

    def test_preloaded_coupon_not_duplicated_on_start(self):
        """Verify Kupon #1 preloaded at inisiasi is NOT sent again at start print (no duplicate trigger)."""
        sent_commands = []
        def mock_send(cmd):
            sent_commands.append(cmd.strip())
            if cmd.strip() == "STATUS":
                return "STATUS|1,PLAY"
            return "OK"

        self.app.printer.check_status = lambda ip, port: (True, 'OK')
        self.app.send_and_read = mock_send
        self.app.is_simulation.set(False)
        self.app.max_queue_transit = 3
        self.app.total_valid_print_data = 3
        self.app.expected_total_judgments = 3

        items = ["I001", "I002", "I003"]
        self.app.table_items_data = {
            "I001": {'no': 1, 'sku': 'NK 6172', 'qr': '3XAHNTE9', 'mat': 'MAT_01'},
            "I002": {'no': 2, 'sku': 'NK 6172', 'qr': '3X63GCJZ', 'mat': 'MAT_02'},
            "I003": {'no': 3, 'sku': 'NK 6172', 'qr': '3XJHJ6AZ', 'mat': 'MAT_03'},
        }
        self.app.raw_master_batch_data = [
            {"SKU": "NK 6172", "Coupon": "3XAHNTE9", "Material": "MAT_01"},
            {"SKU": "NK 6172", "Coupon": "3X63GCJZ", "Material": "MAT_02"},
            {"SKU": "NK 6172", "Coupon": "3XJHJ6AZ", "Material": "MAT_03"},
        ]

        # 1. Tahap Inisiasi: auto_start_printer sends CLR, RESET|2, MFD Kupon 1, STATUS
        self.app.auto_start_printer()
        self.assertEqual(self.app.preloaded_coupon_qr, "3XAHNTE9")
        mfd_coupon_1 = "MFD|SKU01:NK 6172|QRC02:3XAHNTE9|MAT03:MAT_01"
        self.assertEqual(sent_commands.count(mfd_coupon_1), 1)

        # 2. Tahap Start Print: _worker_batch_print starts
        import threading
        t = threading.Thread(target=self.app._worker_batch_print, args=(items,), daemon=True)
        t.start()

        # Wait until waiting_queue reaches 3 items
        for _ in range(150):
            time.sleep(0.1)
            self.root.update()
            if len(self.app.waiting_queue) == 3:
                break

        # Verification:
        # - Waiting queue has all 3 items (I001, I002, I003)
        self.assertEqual(len(self.app.waiting_queue), 3)
        self.assertEqual(list(self.app.waiting_queue), ["I001", "I002", "I003"])

        # - MFD Kupon 1 was sent EXACTLY ONCE throughout the entire session (at Inisiasi only)!
        self.assertEqual(sent_commands.count(mfd_coupon_1), 1, "Kupon 1 must NOT be sent again at start print!")

        # - MFD Kupon 2 and Kupon 3 were sent to fill the 3 buffers
        self.assertIn("MFD|SKU01:NK 6172|QRC02:3X63GCJZ|MAT03:MAT_02", sent_commands)
        self.assertIn("MFD|SKU01:NK 6172|QRC02:3XJHJ6AZ|MAT03:MAT_03", sent_commands)

        # Clean up
        with patch.object(self.app, 'finalize_batch'):
            self.app.simulate_judge(is_ok=True, side1_val="3XAHNTE9", side2_val="3XAHNTE9")
            self.app.simulate_judge(is_ok=True, side1_val="3X63GCJZ", side2_val="3X63GCJZ")
            self.app.simulate_judge(is_ok=True, side1_val="3XJHJ6AZ", side2_val="3XJHJ6AZ")
        self.root.update()
        t.join(timeout=2.0)

    def test_stop_batch_cleanup_sequence(self):
        """Verify stop batch cleans printer memory with sequence: STOP -> (5s delay) -> RESET|2 -> CLR without newline."""
        sent_commands = []
        raw_commands = []
        sleep_calls = []
        original_sleep = time.sleep

        def mock_send(cmd):
            raw_commands.append(cmd)
            sent_commands.append(cmd.strip())
            return "OK"

        def mock_sleep(secs):
            sleep_calls.append(secs)
            original_sleep(0.01)

        self.app.send_and_read = mock_send
        self.app.is_printing = True

        with patch('main.time.sleep', side_effect=mock_sleep), \
             patch('time.sleep', side_effect=mock_sleep), \
             patch.object(self.app, 'generate_history_excel'), \
             patch.object(self.app, '_restore_print_buttons'), \
             patch('tkinter.messagebox.askyesno', return_value=True):
            self.app.stop_batch_print()

            # Wait briefly for daemon thread _do_stop_and_purge while patch is active
            for _ in range(30):
                original_sleep(0.05)
                if len(sent_commands) >= 3:
                    break

        self.assertEqual(sent_commands, ["STOP", "RESET|2", "CLR"])
        self.assertIn(5.0, sleep_calls, "Delay between STOP and RESET|2 must be 5.0 seconds")
        for cmd in raw_commands:
            self.assertFalse(cmd.endswith("\r\n"))
            self.assertFalse(cmd.endswith("\n"))

    def test_natural_batch_completion_stops_printer(self):
        """Verify natural batch completion (finalize_batch) executes: CSTATUS -> (2s) -> STOP -> (5s) -> RESET|2 -> (1s) -> CLR -> check_completion."""
        sent_commands = []
        raw_commands = []
        sleep_calls = []
        original_sleep = time.sleep

        def mock_send(cmd):
            raw_commands.append(cmd)
            sent_commands.append(cmd.strip())
            if cmd.strip() == "CSTATUS":
                return "CSTATUS|5"
            return "OK"

        def mock_sleep(secs):
            sleep_calls.append(secs)
            original_sleep(0.01)

        self.app.send_and_read = mock_send
        self.app.is_printing = True
        self.app.batch_completed = False
        self.app.expected_total_judgments = 5
        self.app.waiting_queue.clear()
        self.app._completion_handling_active = False

        with patch('main.time.sleep', side_effect=mock_sleep), \
             patch('time.sleep', side_effect=mock_sleep), \
             patch.object(self.app, 'generate_history_excel'), \
             patch.object(self.app, '_restore_print_buttons'):
            self.app.finalize_batch()

            # Wait briefly for daemon thread _worker_finalize while patch is active
            for _ in range(160):
                original_sleep(0.05)
                self.root.update()
                self.app.process_pending_gui_callbacks()
                if len(sent_commands) >= 4 and self.app.batch_completed and not self.app.is_printing:
                    break
            self.root.update()
            self.app.process_pending_gui_callbacks()

        self.assertEqual(sent_commands, ["CSTATUS", "STOP", "RESET|2", "CLR"])
        self.assertIn(1.0, sleep_calls, "Delay before CSTATUS must be 1.0s")
        self.assertIn(2.0, sleep_calls, "Delay between CSTATUS and STOP must be 2.0s")
        self.assertIn(5.0, sleep_calls, "Delay between STOP and RESET|2 must be 5.0s")
        self.assertFalse(self.app.is_printing)
        self.assertTrue(self.app.batch_completed)
        self.assertEqual(self.app.active_sys_status, "READY")
        self.assertIsNone(getattr(self.app, '_dlg_finalizing', None), "Modal finalisasi harus otomatis tertutup saat selesai")
        for cmd in raw_commands:
            self.assertFalse(cmd.endswith("\r\n"))
            self.assertFalse(cmd.endswith("\n"))


if __name__ == '__main__':
    suite = unittest.TestLoader().loadTestsFromTestCase(TestVer65Buffer3AndInit)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    os._exit(0 if result.wasSuccessful() else 1)
