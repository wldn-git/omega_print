import os
import time
import shutil
import tempfile
import threading
import unittest
from unittest.mock import patch, MagicMock
import tkinter as tk

from data_manager import DataManager
from main import OmegaBatchApp


class TestVer82CheckpointResumeAndReconnect(unittest.TestCase):
    """
    Unit test suite untuk ver8.2:
    1. Bug fix: Auto-Stop sesi terhenti (recover_interrupted_session) otomatis menghapus batch dari master_queue.csv.
    2. Ide 2: Popup pilihan Checkpoint saat startup -> Lanjutkan Batch memulihkan tampilan Cetak QR utuh (riwayat judgement, progress, TOTAL PASS/FAILED, next coupon) dan lanjut dari kupon sisa.
    3. Ide 2 (Printer Offline): Saat Lanjutkan Batch dan printer masih terputus -> modal blocking animasi loading muncul sampai printer online lalu auto_start_printer(start_index).
    4. Ide 1 (Mid-Batch Printer Disconnect): Saat printer terputus di tengah cetak -> auto-pause + modal blocking animasi loading -> saat printer online otomatis resync 3 buffer MFD & tutup modal tanpa abort batch.
    """

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="omega_v82_")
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
        self.app._reconnect_poll_interval = 0.05

    def tearDown(self):
        try:
            if getattr(self.app, "_printer_reconnect_modal", None) and self.app._printer_reconnect_modal.winfo_exists():
                self.app._printer_reconnect_modal.stop_event.set()
                self.app._printer_reconnect_modal.destroy()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _pump(self, duration=0.25):
        end = time.time() + duration
        while time.time() < end:
            self.root.update()
            time.sleep(0.02)

    def test_01_bugfix_interrupted_autostop_deletes_batch_from_master_queue(self):
        """Bug fix ver8.2: Auto-Stop sesi terhenti WAJIB menghapus batch dari master_queue.csv (bukan tertinggal sebagai UNUSED)"""
        self.dm.ingest_petani_api_batch({
            "batch_code": "NK212-2612-0082",
            "material_code": "30012345",
            "sku": "NK212",
            "tanggal_generate": "04-12-2026",
            "items": [{"coupon_code": f"BDR82_{i}"} for i in range(1, 5)],
        })
        self.assertEqual(len(self.dm.get_master_queue(batch="NK212-2612-0082")), 4)

        self.dm.start_batch_session(
            po="",
            batch="NK212-2612-0082",
            source_filename="Batch_NK212-2612-0082.xlsx",
            total_target=4,
            raw_coupons=[
                {"no": i, "sku": "NK212", "qr": f"BDR82_{i}", "mat": "30012345", "po": "", "batch": "NK212-2612-0082"}
                for i in range(1, 5)
            ],
            is_petani_api=True,
        )
        self.dm.append_session_record({
            "No": 1, "SKU": "NK212", "QR": "BDR82_1", "Matl Code": "30012345",
            "PO": "", "Batch": "NK212-2612-0082", "Tanggal Packing": "04-12-2026 06:00:00",
            "Status": "PASS", "Scanner 1": "BDR82_1", "Scanner 2": "BDR82_1",
        })

        res = self.dm.recover_interrupted_session()
        self.assertTrue(res["success"])
        self.assertEqual(res["total_pass"], 1)
        self.assertEqual(res["total_unused"], 3)
        # Master antrean untuk batch tersebut HARUS sudah kosong terhapus!
        self.assertEqual(len(self.dm.get_master_queue(batch="NK212-2612-0082")), 0)

    def test_02_startup_checkpoint_resume_restores_exact_print_qr_state(self):
        """Ide 2: Klik 'Lanjutkan Batch' memulihkan tampilan Cetak QR persis sebelum mati listrik & lanjut dari kupon #3"""
        self.app.is_simulation.set(True)
        raw_coupons = [
            {"no": i, "sku": "NK212", "qr": f"CPN_{i:03d}", "mat": "MAT_01", "po": "", "batch": "NK212-2612-0099"}
            for i in range(1, 6)
        ]
        self.dm.start_batch_session(
            po="",
            batch="NK212-2612-0099",
            source_filename="Batch_NK212-2612-0099.xlsx",
            total_target=5,
            raw_coupons=raw_coupons,
            is_petani_api=True,
        )
        self.dm.append_session_record({
            "No": 1, "SKU": "NK212", "QR": "CPN_001", "Matl Code": "MAT_01",
            "PO": "", "Batch": "NK212-2612-0099", "Tanggal Packing": "04-12-2026 06:01:00",
            "Status": "PASS", "Scanner 1": "CPN_001", "Scanner 2": "CPN_001",
        })
        self.dm.append_session_record({
            "No": 2, "SKU": "NK212", "QR": "CPN_002", "Matl Code": "MAT_01",
            "PO": "", "Batch": "NK212-2612-0099", "Tanggal Packing": "04-12-2026 06:01:05",
            "Status": "FAILED", "Scanner 1": "(No Read)", "Scanner 2": "(No Read)",
        })

        with patch.object(self.app, "auto_start_printer") as mock_auto_start, \
             patch.object(self.app, "start_warmup_lock"):
            self.app.check_interrupted_session_on_startup()
            choice_dlg = getattr(self.app, "_last_checkpoint_choice_dlg", None)
            self.assertIsNotNone(choice_dlg)
            self.assertTrue(choice_dlg.winfo_exists())

            # Klik tombol Lanjutkan Batch (Resume Checkpoint)
            choice_dlg.btn_resume.invoke()
            self._pump(0.15)

            # Verifikasi seluruh state Tab Cetak QR pulih 100%
            self.assertEqual(self.app.selected_batch, "NK212-2612-0099")
            self.assertTrue(self.app.current_batch_is_petani_api)
            self.assertEqual(self.app.count_ok, 1)
            self.assertEqual(self.app.count_ng, 1)
            self.assertEqual(self.app.current_judgments, 2)
            self.assertEqual(self.app.expected_total_judgments, 5)
            self.assertEqual(self.app.stat_ok.get(), "1")
            self.assertEqual(self.app.stat_ng.get(), "1")
            self.assertEqual(self.app.stat_total.get(), "5")
            self.assertEqual(len(self.app.tree.get_children()), 2)
            self.assertEqual(self.app.lbl_active_coupon_code.cget("text"), "CPN_003")
            self.assertEqual(self.app._resumed_start_index, 2)
            self.assertEqual(self.app.printer_cstatus_offset, 2)
            mock_auto_start.assert_called_once_with(start_index=2)

            # Jalankan batch resume -> pastikan hanya kupon #3, #4, #5 yang dikirim ke worker & sesi tetap simpan 2 record lama!
            captured_worker_items = []
            def _fake_worker(items):
                captured_worker_items.extend(items)
                # Simulasikan penulisan sesi seperti _worker_batch_print
                self.dm.start_batch_session(
                    po=self.app.selected_po,
                    batch=self.app.selected_batch,
                    source_filename=self.app.current_filename,
                    total_target=self.app.expected_total_judgments,
                    raw_coupons=raw_coupons,
                    start_time=self.app.batch_start_time,
                    is_petani_api=self.app.current_batch_is_petani_api,
                    existing_judged_records=list(self.app.history_records),
                )

            with patch("tkinter.messagebox.askyesno", return_value=True), \
                 patch.object(self.app, "_worker_batch_print", side_effect=_fake_worker):
                self.app.run_batch_print()
                self._pump(0.15)

            self.assertEqual(captured_worker_items, ["batch_3", "batch_4", "batch_5"])
            sess_now = self.dm.get_active_batch_session()
            self.assertEqual(len(sess_now["judged_records"]), 2)
            self.assertEqual(len(sess_now["raw_coupons"]), 5)

    def test_03_checkpoint_resume_shows_blocking_modal_while_printer_offline(self):
        """Ide 2 (Printer Offline): Saat Lanjutkan Batch & printer masih boot, modal blocking animasi loading tampil sampai online"""
        self.app.is_simulation.set(False)
        self.app.printer_connected = False
        raw_coupons = [
            {"no": i, "sku": "NK212", "qr": f"OFF_{i:03d}", "mat": "MAT_01", "po": "", "batch": "B82_OFF"}
            for i in range(1, 5)
        ]
        session = {
            "is_active": True,
            "po": "-",
            "batch": "B82_OFF",
            "source_filename": "Batch_B82_OFF.xlsx",
            "is_petani_api": False,
            "total_target": 4,
            "start_time": "2026-12-04 06:00:00",
            "raw_coupons": raw_coupons,
            "judged_records": [
                {"No": 1, "SKU": "NK212", "QR": "OFF_001", "Matl Code": "MAT_01", "Status": "PASS", "Scanner 1": "OFF_001", "Scanner 2": "OFF_001"}
            ],
        }

        probe_calls = {"n": 0}
        def _fake_check_status(ip, port):
            probe_calls["n"] += 1
            if probe_calls["n"] < 3:
                return False, "ERROR_CONN:refused"
            return True, "STATUS|1,PLAY"

        auto_started_idx = []
        with patch.object(self.app.printer, "check_status", side_effect=_fake_check_status), \
             patch.object(self.app, "auto_start_printer", side_effect=lambda start_index=0: auto_started_idx.append(start_index)), \
             patch.object(self.app, "start_warmup_lock"):
            self.app.resume_batch_from_checkpoint(session)

            # Modal blocking harus langsung muncul dengan progressbar indeterminate
            modal = getattr(self.app, "_printer_reconnect_modal", None)
            self.assertIsNotNone(modal)
            self.assertTrue(modal.winfo_exists())
            self.assertEqual(str(modal.pb.cget("mode")), "indeterminate")

            # Tunggu hingga polling ke-3 sukses, auto_start_printer(start_index=1) jalan, dan modal otomatis tertutup!
            deadline = time.time() + 10.0
            while (getattr(self.app, "_printer_reconnect_active", False) or not auto_started_idx) and time.time() < deadline:
                self.root.update()
                time.sleep(0.01)
            self._pump(0.15)

        self.assertGreaterEqual(probe_calls["n"], 3)
        self.assertEqual(auto_started_idx, [1])
        self.assertTrue(self.app.printer_connected)
        self.assertFalse(getattr(self.app, "_printer_reconnect_active", False))
        self.assertEqual(str(self.app.btn_batch_print.cget("state")), "normal")

    def test_04_mid_batch_printer_disconnect_shows_blocking_modal_and_auto_resyncs(self):
        """Ide 1: Printer putus di tengah cetak -> auto-pause + modal blocking loading -> online lagi otomatis resync 3 buffer tanpa abort"""
        self.app.is_simulation.set(False)
        self.app.printer_connected = True
        self.app.is_listening1 = True
        self.app.is_listening2 = True
        self.app.max_queue_transit = 3
        self.app.total_valid_print_data = 5
        self.app.expected_total_judgments = 5
        self.app.selected_batch = "B82_MID"
        self.app.batch_item_keys = [f"batch_{i}" for i in range(1, 6)]
        self.app.table_items_data = {
            f"batch_{i}": {"no": i, "sku": "NK212", "qr": f"MID_{i:03d}", "mat": "MAT_01", "po": "", "batch": "B82_MID"}
            for i in range(1, 6)
        }
        self.app.is_printing = True
        self.app.stop_requested = False
        self.app.pause_requested = False

        sent_cmds = []
        fail_state = {"fail_on_3": True}

        def _fake_send(cmd):
            sent_cmds.append(cmd)
            if fail_state["fail_on_3"] and "MID_003" in cmd:
                return "ERROR_CONN:timed out"
            return "OK"

        probe_calls = {"n": 0}
        def _fake_check_status(ip, port):
            probe_calls["n"] += 1
            if probe_calls["n"] < 3:
                return False, "ERROR_CONN:refused"
            # Printer sudah selesai boot -> siap terima resync!
            fail_state["fail_on_3"] = False
            return True, "STATUS|0,STOP"

        resync_called = threading.Event()
        orig_resync = OmegaBatchApp.resync_printer_buffer_sequence

        def _wrapped_resync(run_async=True):
            res = orig_resync(self.app, run_async=False)
            resync_called.set()
            return res

        self.app._mfd_retry_delay = 0.02
        with patch.object(self.app, "send_and_read", side_effect=_fake_send), \
             patch.object(self.app.printer, "check_status", side_effect=_fake_check_status), \
             patch.object(self.app, "_resync_sleep", return_value=None), \
             patch.object(self.app, "resync_printer_buffer_sequence", side_effect=_wrapped_resync):
            t = threading.Thread(target=self.app._worker_batch_print, args=(list(self.app.batch_item_keys),), daemon=True)
            t.start()

            deadline = time.time() + 45.0
            while not resync_called.is_set() and time.time() < deadline:
                self.root.update()
                time.sleep(0.01)
            # Tunggu modal tertutup
            deadline2 = time.time() + 5.0
            while getattr(self.app, "_printer_reconnect_active", False) and time.time() < deadline2:
                self.root.update()
                time.sleep(0.01)

            # Verifikasi resync 3 buffer terdepan dijalankan, modal tertutup, & batch TIDAK aborted (masih PAUSED siap RESUME!)
            self.assertTrue(resync_called.is_set(), "resync_printer_buffer_sequence harus otomatis dipanggil saat printer kembali online")
            self.assertTrue(self.app.printer_connected)
            self.assertFalse(getattr(self.app, "_printer_reconnect_active", False))
            self.assertTrue(self.app.pause_requested)
            self.assertFalse(self.app.stop_requested)
            self.assertEqual(list(self.app.waiting_queue), ["batch_1", "batch_2", "batch_3"])
            self.assertEqual(self.app._spool_idx, 3)

            # Hentikan worker dengan rapi SEBELUM keluar dari context manager patch!
            self.app.stop_requested = True
            self.app.pause_requested = False
            t.join(timeout=3.0)

    def test_05_last_coupon_3x_failed_defers_finalize_and_skips_resync(self):
        """Edge case ver8.2: 3x FAILED tepat di kupon terakhir menahan finalize_batch, tidak tawarkan resync, O5 latch lalu lanjut finalisasi setelah Admin validasi."""
        self.app.is_simulation.set(True)
        self.app.is_printing = True
        self.app.batch_completed = False
        self.app.stop_requested = False
        self.app.pause_requested = False
        self.app.expected_total_judgments = 3
        self.app.current_judgments = 0
        self.app.consecutive_ng_count = 0
        self.app.consecutive_ng_has_mismatch = False
        self.app.cascade_warning_active = False
        self.app._pending_finalize_after_cascade = False
        self.app.waiting_queue.clear()
        self.app.table_items_data.clear()

        for i in range(1, 4):
            key = f"last_{i}"
            self.app.table_items_data[key] = {
                "no": i, "sku": "NK212", "qr": f"LAST_00{i}", "mat": "MAT_01",
                "status": "WAIT", "r1": "-", "r2": "-"
            }
            self.app.waiting_queue.append(key)

        events = []
        finalize_calls = {"count": 0}
        pusher_calls = []

        def _fake_showwarning(title, msg, **kwargs):
            events.append(("showwarning", title, msg, finalize_calls["count"], self.app.cascade_warning_active))
            return "ok"

        def _fake_askyesno(title, msg, **kwargs):
            events.append(("askyesno", title, msg))
            return True

        def _fake_auth(action_name, parent=None):
            # Pastikan saat Admin masih diminta otorisasi: O5 masih latch & finalize_batch BELUM jalan!
            events.append(("auth", action_name, finalize_calls["count"], self.app.cascade_warning_active))
            return True

        def _fake_finalize():
            finalize_calls["count"] += 1
            events.append(("finalize", self.app.cascade_warning_active, self.app.consecutive_ng_count))

        with patch("main.messagebox.showwarning", side_effect=_fake_showwarning), \
             patch("main.messagebox.askyesno", side_effect=_fake_askyesno), \
             patch.object(self.app, "require_admin_authorization", side_effect=_fake_auth), \
             patch.object(self.app, "finalize_batch", side_effect=_fake_finalize), \
             patch.object(self.app, "resync_printer_buffer_sequence") as mock_resync, \
             patch.object(self.app, "schedule_box_rejection", side_effect=lambda b: pusher_calls.append(b)), \
             patch.object(self.app, "save_current_checkpoint", return_value=None), \
             patch.object(self.app, "trigger_ng_capture_update", return_value=None):
            # Kupon #1 & #2 FAILED (No Read -> pusher O0 jalan, belum 3x)
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.app.simulate_judge(False, side1_val="ERROR", side2_val="ERROR")
            self.assertEqual(pusher_calls, [1, 2])
            self.assertEqual(finalize_calls["count"], 0)

            # Kupon #3 (KUPON TERAKHIR!) FAILED dengan MISMATCH -> tepat 3x FAILED!
            self.app.simulate_judge(False, side1_val="WRONG_QR_999", side2_val="WRONG_QR_999")

            # Sesaat setelah record_qc_result (sebelum dialog 100ms muncul):
            # - Pusher TIDAK dipicu untuk kupon #3
            # - O5 latch AKTIF (cascade_warning_active=True, do_leds[5] oranye)
            # - finalize_batch DITAHAN (count == 0, batch_completed == False, _pending_finalize_after_cascade == True)
            self.assertEqual(pusher_calls, [1, 2])
            self.assertTrue(self.app.cascade_warning_active)
            self.assertTrue(self.app._pending_finalize_after_cascade)
            self.assertFalse(self.app.batch_completed)
            self.assertEqual(finalize_calls["count"], 0)
            if hasattr(self.app, "do_leds") and len(self.app.do_leds) >= 6:
                self.assertEqual(self.app.do_leds[5].cget("bg"), "#ea580c")

            # Jalankan event loop agar dialog 100ms dieksekusi & Admin validasi
            deadline = time.time() + 3.0
            while finalize_calls["count"] == 0 and time.time() < deadline:
                self.root.update()
                time.sleep(0.02)

            # Verifikasi urutan & hasil akhir:
            # 1. Tidak pernah muncul askyesno (resync), tidak pernah panggil resync_printer_buffer_sequence
            self.assertFalse(any(e[0] == "askyesno" for e in events), f"Seharusnya tidak menawarkan resync di kupon terakhir: {events}")
            mock_resync.assert_not_called()

            # 2. showwarning & auth muncul SEBELUM finalize_batch dijalankan dan saat O5 masih latch
            warn_ev = [e for e in events if e[0] == "showwarning"]
            auth_ev = [e for e in events if e[0] == "auth"]
            fin_ev = [e for e in events if e[0] == "finalize"]
            self.assertEqual(len(warn_ev), 1)
            self.assertIn("Kupon Terakhir", warn_ev[0][1])
            self.assertEqual(warn_ev[0][3], 0, "finalize_batch tidak boleh jalan sebelum warning ditutup")
            self.assertTrue(warn_ev[0][4], "O5 latch harus masih aktif saat warning tampil")
            self.assertEqual(len(auth_ev), 1)
            self.assertEqual(auth_ev[0][2], 0, "finalize_batch tidak boleh jalan sebelum Admin otorisasi")
            self.assertTrue(auth_ev[0][3], "O5 latch harus masih aktif saat Admin otorisasi")

            # 3. Setelah validasi selesai: O5 dilepas (0), batch_completed=True, finalize_batch dipanggil tepat 1x!
            self.assertEqual(len(fin_ev), 1)
            self.assertFalse(fin_ev[0][1], "O5 latch harus sudah dilepas sebelum finalize_batch berjalan")
            self.assertEqual(fin_ev[0][2], 0)
            self.assertFalse(self.app.cascade_warning_active)
            self.assertFalse(self.app._pending_finalize_after_cascade)
            self.assertTrue(self.app.batch_completed)
            if hasattr(self.app, "do_leds") and len(self.app.do_leds) >= 6:
                self.assertEqual(self.app.do_leds[5].cget("bg"), "grey")


if __name__ == "__main__":
    unittest.main(verbosity=2)
