# test_ver6_7_printer_comm_logging.py
import socket
import unittest
import tkinter as tk
from unittest.mock import MagicMock, patch

from printer_omega import OmegaPrinter, _classify_printer_reply
from main import OmegaBatchApp


class TestPrinterReplyClassifier(unittest.TestCase):
    """Unit test untuk klasifikasi balasan protokol printer Omega MX"""

    def test_01_valid_replies_classified_ok_and_retry_ok(self):
        for rep in ("COMD|OK", "MFD|OK", "STATUS|0,0", "STATUS|1,PLAY", "CSTATUS|0,239", "INKV|99.0,100.0", "BEER_OK"):
            self.assertEqual(_classify_printer_reply(rep, retried=False), "OK", f"Gagal klasifikasi OK untuk: {rep}")
            self.assertEqual(_classify_printer_reply(rep, retried=True), "RETRY_OK", f"Gagal klasifikasi RETRY_OK untuk: {rep}")

    def test_02_protocol_errors_classified_err_proto(self):
        for rep in ("COMD|ERR", "STATUS |EER ", "STATUS|EER", "MFD|ERR", "ERR", "ERROR: busy", "FAILED"):
            self.assertEqual(_classify_printer_reply(rep, retried=False), "ERR_PROTO", f"Gagal klasifikasi ERR_PROTO untuk: {rep}")
            self.assertEqual(_classify_printer_reply(rep, retried=True), "ERR_PROTO", f"Gagal klasifikasi ERR_PROTO (retry) untuk: {rep}")

    def test_03_no_reply_and_conn_error(self):
        self.assertEqual(_classify_printer_reply("SENT_NO_REPLY"), "ERR_NO_REPLY")
        self.assertEqual(_classify_printer_reply(""), "ERR_NO_REPLY")
        self.assertEqual(_classify_printer_reply(None), "ERR_NO_REPLY")
        self.assertEqual(_classify_printer_reply("ERROR_CONN:timed out"), "ERR_CONN")


class TestOmegaPrinterCommCallback(unittest.TestCase):
    """Unit test callback event TX/RX pada OmegaPrinter.send_and_read"""

    @patch.object(OmegaPrinter, '_ensure_connected')
    def test_01_emits_ok_event_on_success(self, mock_ensure):
        events = []
        printer = OmegaPrinter(on_comm_event=events.append)

        mock_sock = MagicMock()
        def recv_side_effect(size):
            if size == 4096:
                raise BlockingIOError()
            return b"COMD|OK\r\n"
        mock_sock.recv.side_effect = recv_side_effect
        mock_ensure.side_effect = lambda ip, port: setattr(printer, 'sock', mock_sock)

        reply = printer.send_and_read("192.168.100.10", 6008, "START")
        self.assertEqual(reply, "COMD|OK")
        self.assertEqual(len(events), 1)
        ev = events[0]
        self.assertEqual(ev["cmd"], "START")
        self.assertEqual(ev["reply"], "COMD|OK")
        self.assertEqual(ev["status"], "OK")
        self.assertIsNone(ev["note"])
        self.assertIsInstance(ev["elapsed_ms"], int)

    @patch('printer_omega.time.sleep')
    @patch.object(OmegaPrinter, '_ensure_connected')
    def test_02_emits_retry_ok_event_with_note(self, mock_ensure, mock_sleep):
        events = []
        printer = OmegaPrinter(on_comm_event=events.append)

        sock1 = MagicMock()
        sock1.recv.side_effect = BlockingIOError()
        sock1.sendall.side_effect = socket.error("Broken pipe")

        sock2 = MagicMock()
        sock2.recv.side_effect = lambda sz: b"" if sz == 4096 else b"CSTATUS|11,0\r\n"

        def ensure_side_effect(ip, port):
            printer.sock = sock1 if mock_sleep.call_count == 0 else sock2
        mock_ensure.side_effect = ensure_side_effect

        reply = printer.send_and_read("192.168.100.10", 6008, "CSTATUS")
        self.assertEqual(reply, "CSTATUS|11,0")
        self.assertEqual(len(events), 1)
        ev = events[0]
        self.assertEqual(ev["status"], "RETRY_OK")
        self.assertIn("Broken pipe", ev["note"])

    @patch('printer_omega.time.sleep')
    @patch.object(OmegaPrinter, '_ensure_connected')
    def test_03_emits_err_conn_event_on_double_failure(self, mock_ensure, mock_sleep):
        events = []
        printer = OmegaPrinter(on_comm_event=events.append)
        mock_ensure.side_effect = socket.timeout("timed out")

        reply = printer.send_and_read("192.168.100.10", 6008, "STOP")
        self.assertTrue(reply.startswith("ERROR_CONN:"))
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["status"], "ERR_CONN")
        self.assertIn("Percobaan 1 gagal", events[0]["note"])

    @patch.object(OmegaPrinter, '_ensure_connected')
    def test_04_callback_exception_never_breaks_send_and_read(self, mock_ensure):
        def broken_cb(ev):
            raise RuntimeError("Logger crash")

        printer = OmegaPrinter(on_comm_event=broken_cb)
        mock_sock = MagicMock()
        mock_sock.recv.side_effect = lambda sz: b"" if sz == 4096 else b"COMD|OK"
        mock_ensure.side_effect = lambda ip, port: setattr(printer, 'sock', mock_sock)

        reply = printer.send_and_read("192.168.100.10", 6008, "CLR")
        self.assertEqual(reply, "COMD|OK")


class TestAppPrinterCommLoggingOptionB(unittest.TestCase):
    """Unit test integrasi Opsi B di OmegaBatchApp._on_printer_comm_event dan send_and_read"""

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

    @classmethod
    def tearDownClass(cls):
        try:
            cls.root.destroy()
        except Exception:
            pass

    def setUp(self):
        self.app._last_polling_err_logged = {}

    def test_01_non_polling_commands_always_logged(self):
        logged = []
        with patch.object(self.app, 'log_msg', side_effect=logged.append):
            self.app._on_printer_comm_event({
                "cmd": "RESET|2", "reply": "COMD|OK", "status": "OK", "elapsed_ms": 18, "note": None
            })
            self.app._on_printer_comm_event({
                "cmd": "MFD|SKU01:A|QRC02:Q1|MAT03:M1", "reply": "MFD|OK", "status": "OK", "elapsed_ms": 24, "note": None
            })
            self.app._on_printer_comm_event({
                "cmd": "STOP", "reply": "COMD|ERR", "status": "ERR_PROTO", "elapsed_ms": 15, "note": None
            })

        self.assertEqual(len(logged), 3)
        self.assertIn('[PRINTER COMM] [OK] (18ms) TX="RESET|2" -> RX="COMD|OK"', logged[0])
        self.assertIn('[PRINTER COMM] [OK] (24ms) TX="MFD|SKU01:A|QRC02:Q1|MAT03:M1" -> RX="MFD|OK"', logged[1])
        self.assertIn('[PRINTER COMM] [ERR_PROTO] (15ms) TX="STOP" -> RX="COMD|ERR"', logged[2])

    def test_02_polling_ok_silent_but_retry_and_proto_error_logged(self):
        logged = []
        with patch.object(self.app, 'log_msg', side_effect=logged.append):
            # Polling OK harus senyap
            self.app._on_printer_comm_event({
                "cmd": "STATUS", "reply": "STATUS|1,0", "status": "OK", "elapsed_ms": 12, "note": None
            })
            self.app._on_printer_comm_event({
                "cmd": "INKV", "reply": "INKV|99.0,100.0", "status": "OK", "elapsed_ms": 19, "note": None
            })
            self.assertEqual(len(logged), 0)

            # Polling RETRY_OK harus dicatat
            self.app._on_printer_comm_event({
                "cmd": "STATUS", "reply": "STATUS|1,0", "status": "RETRY_OK", "elapsed_ms": 1030, "note": "Reconnect setelah: timed out"
            })
            # Polling ERR_PROTO harus dicatat
            self.app._on_printer_comm_event({
                "cmd": "STATUS", "reply": "STATUS |EER", "status": "ERR_PROTO", "elapsed_ms": 16, "note": None
            })

        self.assertEqual(len(logged), 2)
        self.assertIn("[RETRY_OK]", logged[0])
        self.assertIn("Reconnect setelah: timed out", logged[0])
        self.assertIn("[ERR_PROTO]", logged[1])

    def test_03_polling_err_conn_deduplicated_and_resets_on_recovery(self):
        logged = []
        with patch.object(self.app, 'log_msg', side_effect=logged.append):
            err_ev = {
                "cmd": "STATUS", "reply": "ERROR_CONN:timed out", "status": "ERR_CONN", "elapsed_ms": 4001, "note": "Percobaan 1 gagal: timed out"
            }
            # Kegagalan pertama dicatat
            self.app._on_printer_comm_event(err_ev)
            # Kegagalan identik kedua & ketiga tidak spam
            self.app._on_printer_comm_event(err_ev)
            self.app._on_printer_comm_event(err_ev)
            self.assertEqual(len(logged), 1)

            # Jika pesan error berubah, catat lagi
            err_ev2 = dict(err_ev, reply="ERROR_CONN:connection refused")
            self.app._on_printer_comm_event(err_ev2)
            self.assertEqual(len(logged), 2)

            # Pulih (OK) -> senyap dan mereset deduplikasi
            self.app._on_printer_comm_event({
                "cmd": "STATUS", "reply": "STATUS|1,0", "status": "OK", "elapsed_ms": 15, "note": None
            })
            self.assertEqual(len(logged), 2)

            # Jika putus lagi setelah pulih, wajib dicatat lagi
            self.app._on_printer_comm_event(err_ev2)
            self.assertEqual(len(logged), 3)

    def test_04_simulation_mode_logs_non_polling_and_silences_polling(self):
        logged = []
        with patch.object(self.app, 'check_is_simulation', return_value=True), \
             patch.object(self.app, 'log_msg', side_effect=logged.append):
            self.assertEqual(self.app.send_and_read("STATUS"), "STATUS|1,PLAY")
            self.assertEqual(self.app.send_and_read("INKV"), "INKV|99.72,100.0")
            self.assertEqual(len(logged), 0)

            self.assertEqual(self.app.send_and_read("START"), "OK")
            self.assertEqual(len(logged), 1)
            self.assertIn('[PRINTER COMM] [SIM] (0ms) TX="START" -> RX="OK"', logged[0])


if __name__ == '__main__':
    unittest.main()
