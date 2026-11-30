# printer_omega.py
import socket
import struct
import threading
import time

def _close_socket_hard(sock):
    """Menutup socket dengan mengirim paket TCP RST (Hard Reset) seketika via SO_LINGER=0"""
    if sock is None:
        return
    try:
        # SO_LINGER onoff=1, linger=0 -> mengirimkan RST seketika saat close(),
        # membebaskan port di server printer tanpa menunggu timeout 2 jam!
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
    except Exception:
        pass
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except Exception:
        pass
    try:
        sock.close()
    except Exception:
        pass

class OmegaPrinter:
    def __init__(self):
        self._lock = threading.Lock()
        self.sock = None
        self.current_ip = None
        self.current_port = None

    def disconnect(self):
        """Menutup koneksi socket aktif dengan aman dan membebaskan port printer seketika via RST"""
        with self._lock:
            if self.sock:
                _close_socket_hard(self.sock)
                self.sock = None
                self.current_ip = None
                self.current_port = None

    def _ensure_connected(self, ip, port):
        """Memastikan socket terhubung ke printer (Persistent Connection) dengan opsi Hard Reset & Extended Timeout"""
        port = int(port)
        if self.sock and (self.current_ip != ip or self.current_port != port):
            # Konfigurasi IP/Port berganti, reset socket lama dengan hard RST
            if self.sock:
                _close_socket_hard(self.sock)
            self.sock = None

        if self.sock is None:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                if hasattr(socket, 'SIO_KEEPALIVE_VALS'):
                    try:
                        # Windows TCP KeepAlive: aktif (1), waktu tunggu 2000ms, interval probe 1000ms
                        s.ioctl(socket.SIO_KEEPALIVE_VALS, (1, 2000, 1000))
                    except Exception:
                        pass
                try:
                    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                except Exception:
                    pass
                try:
                    # SO_LINGER onoff=1, linger=0 -> transmisi TCP RST saat penutupan socket
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
                except Exception:
                    pass

                # Timeout koneksi & komunikasi dinaikkan ke 4.0s agar toleran terhadap beban mikrokontroler printer
                s.settimeout(4.0)
                s.connect((ip, port))

                # Bersihkan greeting awal ("SERVER CONNECTED") dengan timeout singkat (0.4s) agar buffer bersih
                s.settimeout(0.4)
                try:
                    s.recv(1024)
                except Exception:
                    pass
                s.settimeout(4.0)

                self.sock = s
                self.current_ip = ip
                self.current_port = port
            except Exception:
                _close_socket_hard(s)
                raise

    def test_connection(self, ip, port):
        """Test koneksi aktual ke printer dan validasi respon STATUS (Pola ver6.7)"""
        try:
            reply = self.send_and_read(ip, port, "STATUS")
            if reply and not reply.startswith("ERROR_CONN:") and "EER" not in reply.upper():
                return True, f"Printer Online! (Respon: {reply})"
            return False, f"Printer tidak merespon perintah STATUS ({reply})"
        except Exception as e:
            return False, str(e)

    def check_status(self, ip, port):
        """
        Pengecekan status online printer menggunakan perintah STATUS (Watchdog).
        Format sukses: STATUS|0,0, STATUS|1,0, atau COMD|... (printer merespons, socket TCP aktif).
        Format gagal: STATUS |EER atau timeout / connection error (ERROR_CONN:...).
        Mengembalikan tuple: (is_online: bool, reply: str)
        """
        try:
            reply = self.send_and_read(ip, port, "STATUS")
            if not reply:
                return False, "NO_REPLY"
            if reply.startswith("ERROR_CONN:"):
                return False, reply
            if "EER" in reply.upper():
                return False, reply
            # Jika printer merespons string apa pun (STATUS|..., COMD|ERR, COMD|OK),
            # ini membuktikan bahwa perangkat keras dan kabel fisik TCP 100% terhubung & aktif!
            return True, reply
        except Exception as e:
            return False, str(e)

    def _flush_input(self):
        """Menguras buffer sisa respons terdahulu agar tidak tertukar dengan perintah baru"""
        if not self.sock:
            return
        try:
            self.sock.setblocking(False)
            # Batasi pembacaan maksimal 20 siklus untuk mencegah loop tak berhingga
            for _ in range(20):
                data = self.sock.recv(4096)
                if not data:
                    break
        except Exception:
            pass
        finally:
            if self.sock:
                self.sock.setblocking(True)
                self.sock.settimeout(4.0)

    def send_and_read(self, ip, port, message):
        """Kirim perintah ke Omega menggunakan persistent socket dengan auto-recovery/reconnect & cooldown (ver6.7)"""
        with self._lock:
            # Upaya pertama menggunakan socket yang sudah ada
            try:
                self._ensure_connected(ip, port)
                self._flush_input()
                self.sock.sendall(message.encode('utf-8'))
                reply = self.sock.recv(1024).decode('utf-8', errors='ignore').strip()
                if reply:
                    return reply
                # Jika recv kosong, socket telah ditutup oleh server
                raise socket.error("Remote printer menutup koneksi (recv kosong).")
            except Exception:
                # Upaya kedua: Reconnect otomatis dengan Hard RST & Cool-down period 1.0 detik
                try:
                    if self.sock:
                        _close_socket_hard(self.sock)
                    self.sock = None

                    # Beri jeda napas 1.0 detik agar firmware printer selesai membebaskan socket lama
                    time.sleep(1.0)

                    self._ensure_connected(ip, port)
                    self._flush_input()
                    self.sock.sendall(message.encode('utf-8'))
                    reply = self.sock.recv(1024).decode('utf-8', errors='ignore').strip()
                    return reply if reply else "SENT_NO_REPLY"
                except Exception as e2:
                    if self.sock:
                        _close_socket_hard(self.sock)
                    self.sock = None
                    return f"ERROR_CONN:{e2}"

    def get_current_print_count(self, ip, port):
        """Ambil angka current printout (CSTATUS)"""
        reply = self.send_and_read(ip, port, "CSTATUS")
        if reply and "CSTATUS|" in reply:
            try:
                data_part = reply.split("|")[1]          
                parts = [p.strip() for p in data_part.split(",") if p.strip()]
                # Format: CSTATUS|0,239 (di mana 239 adalah total cetak fisik) atau CSTATUS|239,0
                if len(parts) >= 2 and parts[1].isdigit() and int(parts[0]) == 0 and int(parts[1]) > 0:
                    return int(parts[1])
                return int(parts[0])
            except Exception:
                pass
        return -1

    def get_ink_levels(self, ip, port):
        """
        Mengambil level persentase tinta seluruh cartridge aktif melalui perintah INKV.
        Mengembalikan list data cartridge atau list kosong jika gagal / offline.
        """
        reply = self.send_and_read(ip, port, "INKV")
        if reply and not reply.startswith("ERROR_CONN:"):
            return parse_ink_response(reply)
        return []


def parse_ink_response(reply):
    """
    Mem-parsing jawaban perintah INKV dari printer Omega.
    Contoh balasan:
    - "INKV|99.0,99.0,99.0,-1\r\n"
    - "INKVINKV|99.72,100.0"
    - "INKV|100.0,-1"
    Nilai -1 menunjukkan tidak ada cartridge terpasang pada slot tersebut.
    Mengembalikan list dict:
    [
        {"cartridge": 1, "level": 99.0, "status": "ok"},
        {"cartridge": 2, "level": 99.0, "status": "ok"},
        {"cartridge": 3, "level": 99.0, "status": "ok"}
    ]
    Status:
    - "ok": > 30%
    - "warning": 15% - 30%
    - "critical": < 15%
    """
    if not reply or not isinstance(reply, str):
        return []
    if "|" not in reply:
        return []

    try:
        data_part = reply.split("|", 1)[1].strip()
        tokens = [t.strip() for t in data_part.split(",") if t.strip()]
        result = []
        for tok in tokens:
            try:
                val = float(tok)
                # Level persentase tinta yang valid WAJIB berada di rentang 0.0% s/d 100.0%
                # Nilai -1 menandakan slot kosong, sedangkan nilai > 100 (misalnya 20261109175040)
                # adalah metadata timestamp RTC printer / UID chip cartridge, BUKAN persentase level!
                if 0.0 <= val <= 100.0:
                    status = "ok"
                    if val < 15.0:
                        status = "critical"
                    elif val <= 30.0:
                        status = "warning"
                    result.append({
                        "cartridge": len(result) + 1,
                        "level": round(val, 2),
                        "status": status
                    })
            except ValueError:
                continue
        return result
    except Exception:
        return []
