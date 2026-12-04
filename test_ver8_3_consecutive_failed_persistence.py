import shutil
import tempfile
import time
import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk

from data_manager import DataManager
from main import OmegaBatchApp


class TestVer83ConsecutiveFailedPersistence(unittest.TestCase):
    """
    Unit test suite untuk ver8.3:
    1. FAILED #1 -> FAILED #2 -> PAUSE -> RESUME -> FAILED #3 tetap memicu 3x FAILED (O5) & mempertahankan flag MISMATCH.
    2. FAILED #1 -> FAILED #2 -> PAUSE -> RESUME -> PASS mereset counter kembali ke 0.
    3. Resume Checkpoint pasca mati listrik memulihkan ekor FAILED beruntun (1 atau 2) + flag MISMATCH, dan run_batch_print mempertahankannya sehingga FAILED berikutnya memicu 3x FAILED.
    4. Sinkronisasi Printer (resync_printer_buffer_sequence) tetap mereset counter ke 0.
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="omega_v83_")
        self.dm = DataManager(base_dir=self.temp_dir)
        self.root = tk.Tk()
        self.root.withdraw()
        with patch("main.LoginDialog"), \
             patch.object(OmegaBatchApp, "start_api_server", return_value=None), \
             patch.object(OmegaBatchApp, "auto_connect_hardware_on_startup", return_value=None), \
             patch.object(OmegaBatchApp, "check_interrupted_session_on_startup", return_value=None), \
             patch.object(OmegaBatchApp, "_start_ink_polling_thread", return_value=None), \
             patch.object(OmegaBatchApp, "_start_hardware_watchdog_thread", return_value=None):
            self.app = OmegaBatchApp(self.root)
        self.app.data_manager = self.dm
        self.app.is_simulation.set(True)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _seed_running_boxes(self, count=5):
        self.app.is_printing = True
        self.app.batch_completed = False
        self.app.stop_requested = False
        self.app.pause_requested = False
        self.app.expected_total_judgments = count
        self.app.current_judgments = 0
        self.app.consecutive_ng_count = 0
        self.app.consecutive_ng_has_mismatch = False
        self.app.cascade_warning_active = False
        self.app._pending_finalize_after_cascade = False
        self.app.waiting_queue.clear()
        self.app.table_items_data.clear()
        for i in range(1, count + 1):
            key = f"b83_{i}"
            self.app.table_items_data[key] = {
                "no": i, "sku": "NK212", "qr": f"V83_00{i}", "mat": "MAT_01",
                "status": "WAIT", "r1": "-", "r2": "-"
            }
            self.app.waiting_queue.append(key)

    def test_01_pause_resume_preserves_2x_failed_streak_and_triggers_3x_failed_o5(self):
        """FAILED #1 (MISMATCH) -> FAILED #2 (ERROR) -> PAUSE -> RESUME -> FAILED #3 wajib memicu 3x FAILED (O5) dengan has_mismatch=True."""
        self._seed_running_boxes(5)
        self.app.modbus_role.set("Server (Opsi B: PLC TCPMDR/W)")
        self.app.modbus_mode.set("TCP")
        self.app.modbus.server_set_coil = MagicMock()

        with patch.object(self.app, "schedule_box_rejection"), \
             patch.object(self.app, "save_current_checkpoint"), \
             patch.object(self.app, "trigger_ng_capture_update"), \
             patch.object(self.app, "_warn_cascade_ng") as mock_warn:
            # 1. FAILED #1 dengan MISMATCH
            self.app.simulate_judge(False, side1_val="SALAH_QR_99", side2_val="SALAH_QR_99")
            self.assertEqual(self.app.consecutive_ng_count, 1)
            self.assertTrue(self.app.consecutive_ng_has_mismatch)

            # 2. FAILED #2 tanpa mismatch (ERROR)
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.assertEqual(self.app.consecutive_ng_count, 2)
            self.assertTrue(self.app.consecutive_ng_has_mismatch)
            mock_warn.assert_not_called()

            # 3. Operator klik PAUSE lalu RESUME
            self.app.toggle_pause_batch()
            self.assertTrue(self.app.pause_requested)
            self.assertEqual(self.app.consecutive_ng_count, 2)

            self.app.toggle_pause_batch()
            self.assertFalse(self.app.pause_requested)
            # Counter & mismatch flag HARUS tetap 2 & True!
            self.assertEqual(self.app.consecutive_ng_count, 2)
            self.assertTrue(self.app.consecutive_ng_has_mismatch)

            # 4. FAILED #3 setelah RESUME -> WAJIB memicu 3x FAILED dengan has_mismatch=True!
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.assertEqual(self.app.consecutive_ng_count, 3)
            mock_warn.assert_called_once_with(has_mismatch=True)

    def test_02_pause_resume_then_pass_resets_counter_to_zero(self):
        """FAILED #1 -> FAILED #2 -> PAUSE -> RESUME -> PASS mereset counter kembali ke 0 (tidak memicu 3x FAILED)."""
        self._seed_running_boxes(5)
        with patch.object(self.app, "schedule_box_rejection"), \
             patch.object(self.app, "save_current_checkpoint"), \
             patch.object(self.app, "trigger_ng_capture_update"), \
             patch.object(self.app, "_warn_cascade_ng") as mock_warn:
            self.app.simulate_judge(False, side1_val="SALAH_QR", side2_val="SALAH_QR")
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.app.toggle_pause_batch()
            self.app.toggle_pause_batch()
            self.assertEqual(self.app.consecutive_ng_count, 2)

            # Kardus ke-3 ternyata PASS setelah operator perbaiki saat pause
            self.app.simulate_judge(True, side1_val="V83_003", side2_val="V83_003")
            self.assertEqual(self.app.consecutive_ng_count, 0)
            self.assertFalse(self.app.consecutive_ng_has_mismatch)
            mock_warn.assert_not_called()

    def test_03_checkpoint_resume_restores_trailing_2x_failed_and_triggers_3x_on_next_fail(self):
        """Mati listrik setelah PASS #1, FAILED #2 (MISMATCH), FAILED #3 -> Resume Checkpoint memulihkan counter=2 & has_mismatch=True."""
        raw_coupons = [
            {"SKU": "NK212", "Coupon": f"CHK83_{i}", "Material": "MAT_01", "PO": "", "Batch": "B83_CHK", "Remark": "", "Tanggal_Generate": "04-12-2026"}
            for i in range(1, 6)
        ]
        judged_records = [
            {"Cycle": 1, "Time Stamp": "2026-12-04 08:00:01", "No": 1, "SKU": "NK212", "QR": "CHK83_1", "CouponCode": "CHK83_1", "Matl Code": "MAT_01", "PO": "", "Batch": "B83_CHK", "Status": "PASS", "Scanner 1": "CHK83_1", "Scanner 2": "CHK83_1"},
            {"Cycle": 1, "Time Stamp": "2026-12-04 08:00:02", "No": 2, "SKU": "NK212", "QR": "CHK83_2", "CouponCode": "CHK83_2", "Matl Code": "MAT_01", "PO": "", "Batch": "B83_CHK", "Status": "FAILED", "Scanner 1": "WRONG_QR_X", "Scanner 2": "WRONG_QR_X"},
            {"Cycle": 1, "Time Stamp": "2026-12-04 08:00:03", "No": 3, "SKU": "NK212", "QR": "CHK83_3", "CouponCode": "CHK83_3", "Matl Code": "MAT_01", "PO": "", "Batch": "B83_CHK", "Status": "FAILED", "Scanner 1": "ERROR", "Scanner 2": "ERROR"},
        ]
        session = {
            "po": "",
            "batch": "B83_CHK",
            "start_time": "2026-12-04 08:00:00",
            "is_petani_api": False,
            "raw_coupons": raw_coupons,
            "judged_records": judged_records,
        }

        with patch.object(self.app, "auto_start_printer", return_value=None):
            self.app.resume_batch_from_checkpoint(session)

        self.assertEqual(self.app.consecutive_ng_count, 2)
        self.assertTrue(self.app.consecutive_ng_has_mismatch)
        self.assertEqual(self.app._resumed_start_index, 3)

        # Mulai cetak sisa kupon (#4 & #5): run_batch_print TIDAK boleh me-reset counter=2!
        with patch("main.messagebox.askyesno", return_value=True), \
             patch.object(self.app, "_worker_batch_print", return_value=None), \
             patch.object(self.app, "save_current_checkpoint"), \
             patch.object(self.app, "schedule_box_rejection"), \
             patch.object(self.app, "trigger_ng_capture_update"), \
             patch.object(self.app, "_warn_cascade_ng") as mock_warn:
            self.app.run_batch_print()
            self.assertEqual(self.app.consecutive_ng_count, 2)
            self.assertTrue(self.app.consecutive_ng_has_mismatch)

            # Simulasikan kupon #4 masuk antrean dan FAILED -> langsung 3x FAILED dengan has_mismatch=True!
            self.app.waiting_queue.append("batch_4")
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.assertEqual(self.app.consecutive_ng_count, 3)
            mock_warn.assert_called_once_with(has_mismatch=True)

    def test_04_resync_printer_still_resets_counter_to_zero(self):
        """Sinkronisasi printer (resync_printer_buffer_sequence) tetap mereset consecutive_ng_count ke 0."""
        self._seed_running_boxes(5)
        self.app.consecutive_ng_count = 2
        self.app.consecutive_ng_has_mismatch = True
        self.app.batch_item_keys = [f"b83_{i}" for i in range(1, 6)]
        self.app._live_print_items = list(self.app.batch_item_keys)
        self.app._spool_idx = 3

        with patch.object(self.app, "send_and_read", return_value="OK"), \
             patch.object(self.app, "_resync_sleep", return_value=None):
            self.app.resync_printer_buffer_sequence(run_async=False)

        self.assertEqual(self.app.consecutive_ng_count, 0)
        self.assertFalse(self.app.consecutive_ng_has_mismatch)


if __name__ == "__main__":
    unittest.main(verbosity=2)
