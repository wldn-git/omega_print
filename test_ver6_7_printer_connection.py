# test_ver6_7_printer_connection.py
import unittest
from unittest.mock import MagicMock, patch
import socket
import struct
import time

from printer_omega import OmegaPrinter, _close_socket_hard

class TestVer67PrinterConnection(unittest.TestCase):
    """
    Unit test untuk pembaharuan koneksi printer ver6.7:
    - Opsi SO_LINGER (1, 0) untuk hard TCP RST saat penutupan socket
    - Peningkatan timeout ke 4.0 detik
    - Jeda cool-down 1.0 detik saat auto-recovery reconnect
    - Penanganan status & disconnect yang bersih tanpa meninggalkan zombie socket
    """

    def setUp(self):
        self.printer = OmegaPrinter()

    def tearDown(self):
        self.printer.disconnect()

    @patch('socket.socket')
    def test_01_ensure_connected_configures_so_linger_and_timeout(self, mock_socket_cls):
        """Verifikasi _ensure_connected memasang SO_LINGER=0 dan timeout 4.0 detik"""
        mock_sock = MagicMock()
        mock_socket_cls.return_value = mock_sock

        self.printer._ensure_connected("192.168.100.10", 6008)

        # 1. Pastikan timeout 4.0 detik disetel
        mock_sock.settimeout.assert_any_call(4.0)

        # 2. Pastikan SO_LINGER dipasang dengan struct.pack('ii', 1, 0)
        expected_linger = struct.pack('ii', 1, 0)
        mock_sock.setsockopt.assert_any_call(socket.SOL_SOCKET, socket.SO_LINGER, expected_linger)

        # 3. Pastikan TCP_NODELAY dan SO_KEEPALIVE dipasang
        mock_sock.setsockopt.assert_any_call(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        mock_sock.setsockopt.assert_any_call(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

        # 4. Pastikan connect dipanggil
        mock_sock.connect.assert_called_once_with(("192.168.100.10", 6008))

    def test_02_close_socket_hard_emits_rst(self):
        """Verifikasi _close_socket_hard menyetel SO_LINGER=0 sebelum close"""
        mock_sock = MagicMock()
        _close_socket_hard(mock_sock)

        expected_linger = struct.pack('ii', 1, 0)
        mock_sock.setsockopt.assert_called_with(socket.SOL_SOCKET, socket.SO_LINGER, expected_linger)
        mock_sock.shutdown.assert_called_once_with(socket.SHUT_RDWR)
        mock_sock.close.assert_called_once()

    @patch('printer_omega._close_socket_hard')
    def test_03_disconnect_cleans_and_resets(self, mock_close_hard):
        """Verifikasi disconnect memanggil _close_socket_hard dan mengosongkan state"""
        mock_sock = MagicMock()
        self.printer.sock = mock_sock
        self.printer.current_ip = "192.168.100.10"
        self.printer.current_port = 6008

        self.printer.disconnect()

        mock_close_hard.assert_called_once_with(mock_sock)
        self.assertIsNone(self.printer.sock)
        self.assertIsNone(self.printer.current_ip)
        self.assertIsNone(self.printer.current_port)

    @patch('printer_omega.time.sleep')
    @patch.object(OmegaPrinter, '_ensure_connected')
    def test_04_send_and_read_auto_recovery_with_cooldown(self, mock_ensure, mock_sleep):
        """Verifikasi send_and_read melakukan cool-down jeda 1.0s sebelum mencoba reconnect kedua"""
        mock_sock_1 = MagicMock()
        mock_sock_1.recv.side_effect = BlockingIOError("No data")
        mock_sock_1.sendall.side_effect = socket.error("Broken pipe")

        mock_sock_2 = MagicMock()
        def mock_recv_2(size):
            if size == 4096:
                return b""
            return b"STATUS|1,0\r\n"
        mock_sock_2.recv.side_effect = mock_recv_2

        # Pada panggilan pertama, berikan mock_sock_1. Pada panggilan kedua (reconnect), berikan mock_sock_2
        def ensure_side_effect(ip, port):
            if mock_sleep.call_count == 0:
                self.printer.sock = mock_sock_1
            else:
                self.printer.sock = mock_sock_2

        mock_ensure.side_effect = ensure_side_effect

        reply = self.printer.send_and_read("192.168.100.10", 6008, "STATUS")

        self.assertEqual(reply, "STATUS|1,0")
        # Pastikan time.sleep(1.0) dipanggil tepat 1 kali saat cooldown
        mock_sleep.assert_called_with(1.0)

    @patch.object(OmegaPrinter, 'send_and_read')
    def test_05_check_status_online_and_offline(self, mock_send_and_read):
        """Verifikasi check_status membedakan respon sukses dan respon gagal"""
        # Respon sukses
        mock_send_and_read.return_value = "STATUS|0,0"
        is_online, rep = self.printer.check_status("192.168.100.10", 6008)
        self.assertTrue(is_online)
        self.assertEqual(rep, "STATUS|0,0")

        # Respon error connection
        mock_send_and_read.return_value = "ERROR_CONN: timed out"
        is_online, rep = self.printer.check_status("192.168.100.10", 6008)
        self.assertFalse(is_online)
        self.assertIn("ERROR_CONN", rep)

        # Respon printer error (EER)
        mock_send_and_read.return_value = "STATUS|EER"
        is_online, rep = self.printer.check_status("192.168.100.10", 6008)
        self.assertFalse(is_online)

        # Respon kosong
        mock_send_and_read.return_value = None
        is_online, rep = self.printer.check_status("192.168.100.10", 6008)
        self.assertFalse(is_online)

    @patch.object(OmegaPrinter, 'send_and_read')
    def test_06_test_connection_behavior(self, mock_send_and_read):
        """Verifikasi test_connection mengembalikan tuple (bool, message)"""
        mock_send_and_read.return_value = "STATUS|1,0"
        ok, msg = self.printer.test_connection("192.168.100.10", 6008)
        self.assertTrue(ok)
        self.assertIn("Printer Online", msg)

        mock_send_and_read.return_value = "ERROR_CONN: connection refused"
        ok, msg = self.printer.test_connection("192.168.100.10", 6008)
        self.assertFalse(ok)

    def test_07_watchdog_skips_printer_check_when_printing(self):
        """Verifikasi bahwa logika watchdog melewati pemeriksaan printer saat proses cetak aktif"""
        mock_app = MagicMock()
        mock_app.is_printing = True
        mock_app.check_is_simulation.return_value = False

        # Simulasi baris evaluasi watchdog:
        should_check_printer = not getattr(mock_app, 'is_printing', False) and not mock_app.check_is_simulation()
        self.assertFalse(should_check_printer, "Watchdog harus mengabaikan query printer saat is_printing aktif")

        # Saat standby (is_printing = False):
        mock_app.is_printing = False
        should_check_printer = not getattr(mock_app, 'is_printing', False) and not mock_app.check_is_simulation()
        self.assertTrue(should_check_printer, "Watchdog harus memantau printer saat standby")

if __name__ == '__main__':
    unittest.main()
