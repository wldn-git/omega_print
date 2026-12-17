
import os
import time
import socket
import threading
import datetime
import queue
import sys
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from collections import deque

# Library Pihak Ketiga (Hanya yang dipakai oleh UI)
from PIL import ImageTk, Image # ImageDraw & ImageFont sudah dihapus
from tkcalendar import DateEntry 
# pandas, qrcode, dan serial SUDAH DIHAPUS TOTAL dari sini!

# --- IMPORT MODUL CUSTOM KAMU ---
from analytics_server import AnalyticsServer 
from label_renderer import LabelRenderer
from printer_omega import OmegaPrinter
from modbus_io import ModbusController
from data_manager import DataManager
from auth_manager import AuthManager
from login_dialog import LoginDialog, ChangePasswordDialog
from user_management_dialog import UserManagementDialog
from api_manager import APIManager
from ng_image_manager import NGImageManager
from admin_auth_dialog import prompt_admin_authorization, AdminAuthDialog
from i18n import i18n, tr
# --------------------------------

def resource_path(relative_path):
    """ Mendapatkan path absolut ke resource, berfungsi untuk dev dan PyInstaller """
    candidates = []
    if hasattr(sys, '_MEIPASS'):
        candidates.append(os.path.join(sys._MEIPASS, relative_path))
    if getattr(sys, 'frozen', False):
        candidates.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), relative_path))
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path))
    candidates.append(os.path.join(os.path.abspath("."), relative_path))

    for c in candidates:
        if os.path.exists(c):
            return c
    return candidates[0]

# ==============================================================================
# SISTEM NOTIFIKASI MODAL TERPADU & MINIMALIS (ver5.0)
# ==============================================================================
def show_minimal_modal_dialog(title, message, dialog_type="info", parent=None, require_admin=False):
    """
    Menampilkan dialog notifikasi modal yang seragam, flat industrial, dan minimalis (ver5.0/ver6.6).
    Mendukung info, warning, error, askyesno, askokcancel, askquestion.
    Tanpa icon teks / emoji (zero text-based icons).
    """
    target_parent = parent
    if target_parent is None:
        target_parent = getattr(tk, '_default_root', None)
    if target_parent is not None and hasattr(target_parent, 'root'):
        target_parent = target_parent.root

    if target_parent is None or not isinstance(target_parent, (tk.Tk, tk.Toplevel)):
        if dialog_type in ("askyesno", "askokcancel"):
            return True
        if dialog_type == "askquestion":
            return "yes"
        return "ok"

    try:
        if not target_parent.winfo_exists():
            if dialog_type in ("askyesno", "askokcancel"):
                return True
            if dialog_type == "askquestion":
                return "yes"
            return "ok"
    except Exception:
        if dialog_type in ("askyesno", "askokcancel"):
            return True
        if dialog_type == "askquestion":
            return "yes"
        return "ok"

    dlg = tk.Toplevel(target_parent)
    dlg.title(str(title or "NOTIFIKASI"))
    dlg.resizable(False, False)
    dlg.configure(bg="#ffffff")
    dlg.transient(target_parent)

    res = [False if dialog_type in ("askyesno", "askokcancel") else ("no" if dialog_type == "askquestion" else "ok")]

    accent_bar_color = {
        "info": "#3b82f6",
        "warning": "#f59e0b",
        "error": "#ef4444",
        "askyesno": "#6366f1",
        "askokcancel": "#6366f1",
        "askquestion": "#6366f1"
    }.get(dialog_type, "#3b82f6")

    # Garis aksen 3px di bagian teratas
    bar_accent = tk.Frame(dlg, bg=accent_bar_color, height=3)
    bar_accent.pack(fill=tk.X, side=tk.TOP)

    # Header Bar Gelap Minimalis (#1e293b) seragam dengan tema utama app
    f_hdr = tk.Frame(dlg, bg="#1e293b", padx=16, pady=10)
    f_hdr.pack(fill=tk.X, side=tk.TOP)

    hdr_title = str(title or "NOTIFIKASI").upper()
    lbl_title = tk.Label(
        f_hdr, text=hdr_title,
        font=("Segoe UI", 10, "bold"), fg="#f8fafc", bg="#1e293b"
    )
    lbl_title.pack(anchor="w")

    # Body Frame
    f_body = tk.Frame(dlg, bg="#ffffff", padx=20, pady=16)
    f_body.pack(fill=tk.BOTH, expand=True)

    lbl_msg = tk.Label(
        f_body, text=str(message or ""),
        font=("Segoe UI", 9), fg="#334155", bg="#ffffff",
        justify="left", wraplength=420
    )
    lbl_msg.pack(anchor="w", fill=tk.BOTH, expand=True)

    # Bottom Button Bar
    f_btn = tk.Frame(dlg, bg="#f8fafc", padx=16, pady=10, highlightthickness=1, highlightbackground="#e2e8f0")
    f_btn.pack(fill=tk.X, side=tk.BOTTOM)

    is_en = (i18n.get_lang() == "en")

    def _close(val):
        if dialog_type == "error" or require_admin:
            app = getattr(target_parent, '_omega_app', getattr(getattr(tk, '_default_root', None), '_omega_app', None))
            if app and hasattr(app, 'require_admin_authorization'):
                act_name = f"Tutup Pesan Kesalahan: {title}" if dialog_type == "error" else f"Konfirmasi Dialog: {title}"
                if not app.require_admin_authorization(act_name, parent=dlg):
                    return
        res[0] = val
        try:
            dlg.destroy()
        except Exception:
            pass

    if dialog_type in ("askyesno", "askquestion"):
        lbl_yes = "Yes" if is_en else "Ya"
        lbl_no = "No" if is_en else "Tidak"

        # Deteksi aksi berbahaya/destruktif (STOP, Hapus, Delete, Keluar)
        is_danger = any(k in str(message).upper() or k in str(title).upper() for k in ("STOP", "HAPUS", "DELETE", "KELUAR"))

        val_yes = "yes" if dialog_type == "askquestion" else True
        val_no = "no" if dialog_type == "askquestion" else False

        btn_cancel = tk.Button(
            f_btn, text=lbl_no, font=("Segoe UI", 9),
            fg="#475569", bg="#ffffff", activebackground="#f1f5f9", activeforeground="#0f172a",
            relief="flat", highlightthickness=1, highlightbackground="#cbd5e1",
            padx=14, pady=4, cursor="hand2",
            command=lambda: _close(val_no)
        )
        btn_cancel.pack(side=tk.RIGHT, padx=(6, 0))

        pri_bg = "#dc2626" if is_danger else "#2563eb"
        pri_active = "#b91c1c" if is_danger else "#1d4ed8"

        btn_ok = tk.Button(
            f_btn, text=lbl_yes, font=("Segoe UI", 9, "bold"),
            fg="#ffffff", bg=pri_bg, activebackground=pri_active, activeforeground="#ffffff",
            relief="flat", padx=16, pady=4, cursor="hand2",
            command=lambda: _close(val_yes)
        )
        btn_ok.pack(side=tk.RIGHT)
        btn_ok.focus_set()
        dlg.bind("<Return>", lambda e: _close(val_yes))
        dlg.bind("<Escape>", lambda e: _close(val_no))

    elif dialog_type == "askokcancel":
        lbl_ok = "OK"
        lbl_cancel = "Cancel" if is_en else "Batal"

        btn_cancel = tk.Button(
            f_btn, text=lbl_cancel, font=("Segoe UI", 9),
            fg="#475569", bg="#ffffff", activebackground="#f1f5f9",
            relief="flat", highlightthickness=1, highlightbackground="#cbd5e1",
            padx=14, pady=4, cursor="hand2",
            command=lambda: _close(False)
        )
        btn_cancel.pack(side=tk.RIGHT, padx=(6, 0))

        btn_ok = tk.Button(
            f_btn, text=lbl_ok, font=("Segoe UI", 9, "bold"),
            fg="#ffffff", bg="#2563eb", activebackground="#1d4ed8", activeforeground="#ffffff",
            relief="flat", padx=16, pady=4, cursor="hand2",
            command=lambda: _close(True)
        )
        btn_ok.pack(side=tk.RIGHT)
        btn_ok.focus_set()
        dlg.bind("<Return>", lambda e: _close(True))
        dlg.bind("<Escape>", lambda e: _close(False))

    else:
        # info, warning, error -> Single OK button
        pri_bg = "#ef4444" if dialog_type == "error" else ("#f59e0b" if dialog_type == "warning" else "#2563eb")
        btn_ok = tk.Button(
            f_btn, text="OK", font=("Segoe UI", 9, "bold"),
            fg="#ffffff", bg=pri_bg, activebackground="#1e293b", activeforeground="#ffffff",
            relief="flat", padx=20, pady=4, cursor="hand2",
            command=lambda: _close("ok")
        )
        btn_ok.pack(side=tk.RIGHT)
        btn_ok.focus_set()
        dlg.bind("<Return>", lambda e: _close("ok"))
        dlg.bind("<Escape>", lambda e: _close("ok"))

    val_close = val_no if dialog_type in ("askyesno", "askquestion") else (False if dialog_type == "askokcancel" else "ok")
    dlg.protocol("WM_DELETE_WINDOW", lambda: _close(val_close))

    try:
        dlg.update_idletasks()
        w = max(380, min(560, dlg.winfo_reqwidth()))
        h = dlg.winfo_reqheight()
        if target_parent and target_parent.winfo_exists() and target_parent.winfo_ismapped():
            px = target_parent.winfo_rootx()
            py = target_parent.winfo_rooty()
            pw = target_parent.winfo_width()
            ph = target_parent.winfo_height()
            x = px + max(0, (pw - w) // 2)
            y = py + max(0, (ph - h) // 2)
        else:
            sw = dlg.winfo_screenwidth()
            sh = dlg.winfo_screenheight()
            x = max(0, (sw - w) // 2)
            y = max(0, (sh - h) // 2)
        dlg.geometry(f"{w}x{h}+{x}+{y}")
    except Exception:
        pass

    try:
        dlg.grab_set()
    except Exception:
        pass

    dlg.wait_window()
    return res[0]

def _unified_showinfo(title=None, message=None, **options):
    return show_minimal_modal_dialog(title, message, dialog_type="info", parent=options.get("parent"))

def _unified_showwarning(title=None, message=None, **options):
    return show_minimal_modal_dialog(title, message, dialog_type="warning", parent=options.get("parent"))

def _unified_showerror(title=None, message=None, **options):
    return show_minimal_modal_dialog(title, message, dialog_type="error", parent=options.get("parent"))

def _unified_askyesno(title=None, message=None, **options):
    return show_minimal_modal_dialog(title, message, dialog_type="askyesno", parent=options.get("parent"))

def _unified_askokcancel(title=None, message=None, **options):
    return show_minimal_modal_dialog(title, message, dialog_type="askokcancel", parent=options.get("parent"))

def _unified_askquestion(title=None, message=None, **options):
    return show_minimal_modal_dialog(title, message, dialog_type="askquestion", parent=options.get("parent"))

messagebox.showinfo = _unified_showinfo
messagebox.showwarning = _unified_showwarning
messagebox.showerror = _unified_showerror
messagebox.askyesno = _unified_askyesno
messagebox.askokcancel = _unified_askokcancel
messagebox.askquestion = _unified_askquestion

class NotebookCompat:
    """Wrapper kompatibilitas agar pemanggilan self.notebook tetap berfungsi mulus dengan sidebar kustom"""
    def __init__(self, app):
        self.app = app

    def tab(self, tab_frame, state="normal"):
        nav_id = self.app.tab_to_nav.get(tab_frame)
        if nav_id:
            hidden = getattr(self.app, '_hidden_navs', set())
            if state == "hidden":
                hidden.add(nav_id)
            else:
                hidden.discard(nav_id)
            self.app._repack_nav_buttons(hidden)

    def select(self, tab_frame=None):
        if tab_frame is None:
            return str(getattr(self.app, 'active_tab', ''))
        nav_id = self.app.tab_to_nav.get(tab_frame)
        if nav_id:
            self.app.switch_nav(nav_id)

class OmegaBatchApp:
    def __init__(self, root):
        self.renderer = LabelRenderer() # <--- TAMBAHAN BARU (Inisiasi Sang Seniman)
        self._last_polling_err_logged = {}
        self.printer = OmegaPrinter(on_comm_event=self._on_printer_comm_event) # <--- TAMBAHAN BARU (Inisiasi Sang Eksekutor)
        self.modbus = ModbusController()
        self.data_manager = DataManager()
        self.auth_manager = AuthManager()
        self.api_manager = APIManager() # <--- Integrasi API Sistem Utama (v2.0)
        self.ng_image_manager = NGImageManager(
            on_image_received=self._on_ftp_image_received
        )
        self.current_ng_image_path = None
        self.current_ng_photo = None
        # Start smart FTP service in background
        def _bg_ftp_init():
            time.sleep(1.2)
            ok, msg = self.ng_image_manager.start_ftp_service(port=21)
            self.log_msg(f"[FTP SERVICE] {msg}")
        threading.Thread(target=_bg_ftp_init, daemon=True).start()
        self.current_user = None
        # Muat cache level tinta terakhir yang tersimpan di disk
        self.current_ink_levels, self.ink_last_updated = self.data_manager.load_last_ink_levels()
        self.ink_is_online = False
        self.printer_connected = False
        self._start_ink_polling_thread()
        self._start_hardware_watchdog_thread()
        # --- FIX IKON TASKBAR (AppUserModelID) ---
        try:
            from ctypes import windll
            # ID ini bebas, formatnya: Perusahaan.Produk.Subproduk.Versi
            myappid = 'PT_SMARTEK.OmegaMX.System.v.2.0' 
            windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
        except Exception as e:
            print(f"Gagal mengatur AppUserModelID: {e}")
            
        self.root = root
        try:
            self.root._omega_app = self
        except Exception:
            pass
        # Sembunyikan window utama sejak milidetik pertama agar tidak berkedip saat inisialisasi widget (mis. DateEntry)
        self.root.withdraw()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.title("Omega MX - Batch Printing & Dual-QC System (v2.0 API Ready)")
        
        # ... kode iconbitmap yang sudah ada ...
        try:
            self.root.iconbitmap(resource_path("assets/omega_icon.ico"))
        except: pass
        
        # --- TAMBAHKAN KODE IKON DI SINI ---
        try:
            # Menggunakan resource_path agar file .ico ditemukan saat jadi .exe
            icon_path = resource_path("assets/omega_icon.ico")
            self.root.iconbitmap(icon_path)
        except Exception as e:
            print(f"Gagal memuat ikon jendela: {e}")
        
        # --- Window Setup ---
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        
        # Ukuran jendela responsif agar footer & logo tidak terpotong oleh taskbar Windows
        app_width = min(1250, screen_width - 20)
        app_height = min(710, screen_height - 65)
        x_pos = max(0, int((screen_width - app_width) / 2))
        y_pos = max(0, int((screen_height - 65 - app_height) / 2))
        self.root.geometry(f"{app_width}x{app_height}+{x_pos}+{y_pos}")
        
        # --- Konfigurasi Tema Modern Flat Industrial (Ringan & Responsif Lintas OS) ---
        self.root.configure(bg="#f1f5f9")
        self.setup_styles()
        
        # Bersihkan log tua & gambar NG tua (>60 hari) saat aplikasi jalan
        self.data_manager.cleanup_old_logs()
        if hasattr(self, 'ng_image_manager') and self.ng_image_manager:
            threading.Thread(target=lambda: self.ng_image_manager.cleanup_old_captures(60), daemon=True).start()
        
        # Ambil path dari Data Manager agar fungsi text log & web analytics di main.py tetap jalan
        self.history_dir = self.data_manager.history_dir
        self.log_dir = self.data_manager.log_dir
        self.history_log_file = self.data_manager.history_log_file
        
        # --- Core Variables ---
        self.df = None
        self.preview_img = None
        self.is_simulation = tk.BooleanVar(value=False) 
        self.auto_judge_sim = tk.BooleanVar(value=False) 
        self.history_filter = tk.StringVar(value="last_20") # Default Filter GUI
        self.retention_days_var = tk.StringVar(value=str(self.data_manager.get_history_retention_days()))
        self.current_filename = ""
        self.total_load_data = 0
        self.batch_start_time = ""
        
        # --- Core Variables statistik ---
        self.stat_total = tk.StringVar(value="0")
        self.stat_ok = tk.StringVar(value="0")
        self.stat_ng = tk.StringVar(value="0")
        self.stat_progress = tk.StringVar(value="0 %")
        
        # Variabel counter internal
        self.count_ok = 0
        self.count_ng = 0
        
        # --- Queue & Tracking Variables ---
        self.waiting_queue = deque() 
        self.ng_list = []            
        self.is_printing = False    
        self.batch_initialized = False
        self.batch_completed = False 
        self._completion_handling_active = False
        self._batch_append_lock = threading.Lock()
        self._live_print_items = []
        self._live_appended_pos = set()
        self._active_batch_sku = "-"
        self._active_batch_mat = "-"
        self.history_records = []
        self.print_cycle = 1 
        self.consecutive_ng_count = 0
        self.consecutive_ng_has_mismatch = False
        self.cascade_warning_active = False 
        self._pending_finalize_after_cascade = False
        self.is_resyncing_printer = False
        self.printer_cstatus_offset = 0
        self._spool_idx = 0
        self.current_judgments = 0
        self.expected_total_judgments = 0
        self.pause_requested = False
        self.max_queue_transit = 3  # Konsep buffer 3 printer: menampung hingga 3 kardus in-transit
        self.preloaded_coupon_qr = None  # Kupon #1 yang sudah terkirim ke printer saat inisiasi
        self.printer_connected = False
        self.modbus_connected = False
        self.active_tab = None
        self.active_nav = None
        self._hidden_navs = set() 
        
        # --- Master Queue & Filter Variables (ver5.0) ---
        self.selected_po = ""
        self.selected_batch = ""
        self._all_available_batches = []
        self._available_batches_for_print = []
        self.active_table_filter = "SEMUA"
        self.raw_master_batch_data = [] 
        self._pending_gui_callbacks = [] 
        self._gui_callback_queue = queue.Queue()
        self._poll_gui_callback_queue() 
        
        # --- Hardware Connection Variables ---
        self.conn_mode = tk.StringVar(value="TCP")
        self.ip_addr = tk.StringVar(value="192.168.1.100") 
        self.ip_port = tk.StringVar(value="6007")
        self.com_port = tk.StringVar()
        self.baudrate = tk.StringVar(value="9600")
        
        # --- Dual Keyence Scanners (TCP/IP) ---
        self.scanner1_ip = tk.StringVar(value="192.168.1.99") 
        self.scanner1_port = tk.StringVar(value="9004")
        self.scanner1_socket = None
        self.is_listening1 = False
        self.last_scan_result1 = tk.StringVar(value="- Menunggu Data -")
        
        self.scanner2_ip = tk.StringVar(value="192.168.1.98") 
        self.scanner2_port = tk.StringVar(value="9004")
        self.scanner2_socket = None
        self.is_listening2 = False
        self.last_scan_result2 = tk.StringVar(value="- Menunggu Data -")
        
        # Buffer hasil scan per box untuk verifikasi 2 sisi (Sisi A & B)
        self.current_box_scans = {"side1": None, "side2": None}
        self.dual_scan_timeout_var = tk.StringVar(value="2000") # Default 2.0 detik
        self._dual_scan_timer_id = None

        # Hardware Disconnect Alarm & Auto-Reconnect Tracking (v3.0)
        self._active_alarm_dialogs = {}
        self._manual_disconnect_s1 = False
        self._manual_disconnect_s2 = False
        self._scanner1_auto_reconnect_enabled = False
        self._scanner2_auto_reconnect_enabled = False
        self._manual_disconnect_printer = False

        # Variabel Penolakan Pneumatik & Timing Rejector (Solusi 4)
        self.ng_boxes_waiting_reject = deque()
        self.last_scanner_sensor_state = False
        self.last_sensor_fall_time = 0
        self.interlock_alarm_active = False
        self.pusher_delay_var = tk.StringVar(value="2000") # Default 2000 ms (tunda tempuh 50cm ke pusher 80cm)
        self.pusher_pulse_var = tk.StringVar(value="500")  # Default 500 ms durasi pulsa dorong solenoid DO 0
        self.pass_pulse_var = tk.StringVar(value="800")    # Default 800 ms durasi pulsa sinyal PASS (DO 6 / O6) tanpa delay (ver8.5)

        # Variabel Checkpoint & Recovery Batch (Solusi 5)
        self.resumed_checkpoint = None
        self.checkpoint_judged_map = {}

        # Penyimpanan data baris asli sebagai teks murni (mencegah Treeview merusak leading zeroes seperti '00123')
        self.table_items_data = {}
        self.modbus_fail_count = 0
        self.modbus_alarm_active = False
        self._modbus_ever_connected = False
        self._manual_disconnect_modbus = False
        self._modbus_server_plc_timeout = 5.0
        self._interlock_caused_by_modbus_disconnect = False
        self._last_heartbeat_time = 0
        self._heartbeat_state = False
        self._last_conveyor_permissive = None
        self._conveyor_permissive_start_time = 0
        self._conveyor_feedback_alarm_active = False
        self.panel_bypass_mode = False
        self.last_stop_btn_state = False
        
        # Kompatibilitas Legacy
        self.scanner_ip = self.scanner1_ip 
        self.scanner_port = self.scanner1_port
        self.scanner_socket = None
        self.is_listening = False
        self.last_scan_result = self.last_scan_result1
                
        # Modbus Specific Variables TCP & Server Role (Opsi B)
        self.modbus_role = tk.StringVar(value="Server (Opsi B: PLC TCPMDR/W)")
        self.modbus_ip = tk.StringVar(value="127.0.0.1")
        self.modbus_port = tk.StringVar(value="502")
        # Modbus Specific Variables Serial Settings 
        self.modbus_com = tk.StringVar(value="COM1")
        self.modbus_baud = tk.StringVar(value="9600")
        self.modbus_databits = tk.StringVar(value="8")
        self.modbus_parity = tk.StringVar(value="Even")
        self.modbus_stopbits = tk.StringVar(value="1")
        self.modbus_serial_mode = tk.StringVar(value="RTU") # RTU atau ASCII
        self.slave_id = tk.IntVar(value=1)
        self._loading_config_flag = False
        self._config_dirty = False
        self._last_config_saved_at = None
        self._config_trace_bound = False
                
        self.is_io_running = False # Flag monitoring

        self.current_work_order_id = ""
        self.active_sys_status = "READY"

        # --- API Petani App (Printer Benderang) Variables (ver8.1) ---
        self.petani_base_url = tk.StringVar(value="https://petani-nk.com")
        self.petani_printer_key = tk.StringVar(value="")
        self.petani_printer_secret = tk.StringVar(value="")
        self.petani_timeout = tk.StringVar(value="10")
        self.petani_api_status_text = tk.StringVar(value="Belum Diuji")
        self.current_batch_is_petani_api = False
        
        # --- Layout Coordinates ---
        self.coords = {
            "qr":   {"x": tk.StringVar(value="450"),   "y": tk.StringVar(value="3"),   "w": tk.StringVar(value="271"), "h": tk.StringVar(value="271")},
            "txt_kupon": {"x": tk.StringVar(value="60"), "y": tk.StringVar(value="165"), "w": tk.StringVar(value="22"), "h": tk.StringVar(value="0")},
            "sku":  {"x": tk.StringVar(value="200"), "y": tk.StringVar(value="120"),  "w": tk.StringVar(value="36"),  "h": tk.StringVar(value="0")},
            "matl": {"x": tk.StringVar(value="40"), "y": tk.StringVar(value="215"), "w": tk.StringVar(value="22"),  "h": tk.StringVar(value="0")},
            "syn":  {"x": tk.StringVar(value="310"), "y": tk.StringVar(value="40"),  "w": tk.StringVar(value="170"), "h": tk.StringVar(value="42")},
            "ben":  {"x": tk.StringVar(value="40"), "y": tk.StringVar(value="40"), "w": tk.StringVar(value="220"),  "h": tk.StringVar(value="50")},
            "nk":  {"x": tk.StringVar(value="40"), "y": tk.StringVar(value="90"), "w": tk.StringVar(value="140"),  "h": tk.StringVar(value="75")},
        }
        self.sel_qr, self.sel_sku, self.sel_matl = tk.StringVar(), tk.StringVar(), tk.StringVar()

        # Muat konfigurasi tersimpan dari data/config.json (S3)
        self.load_hardware_config()

        self.setup_ui()
        i18n.add_listener(self.apply_language)
        self.apply_language()
        self.log_msg("Aplikasi Omega MX Designer & QC System dimulai (v2.0 API Ready).")

        # Memulai Embedded REST API & Analytics Server (Port 5022) di background thread
        self.start_api_server()

        # Sembunyikan window utama dan tampilkan Login Dialog di awal
        self.root.withdraw()
        LoginDialog(self.root, self.auth_manager, on_login_success=self.on_initial_login_success, is_switch_user=False)

    # ==========================================
    # 1. USER INTERFACE (UI) SETUP & STYLING
    # ==========================================
    def setup_styles(self):
        """Membangun tema Tkinter modern flat industrial yang bersih, ringan, dan konsisten lintas OS"""
        self.style = ttk.Style()
        try:
            if "clam" in self.style.theme_names():
                self.style.theme_use("clam")
            elif "vista" in self.style.theme_names():
                self.style.theme_use("vista")
        except Exception:
            pass

        # Base Typography & Surface
        self.style.configure(".", font=("Segoe UI", 9), background="#ffffff", foreground="#1e293b")
        self.style.configure("TFrame", background="#ffffff")
        self.style.configure("Surface.TFrame", background="#f1f5f9")
        self.style.configure("TLabel", background="#ffffff", foreground="#1e293b", font=("Segoe UI", 9))
        self.style.configure("Surface.TLabel", background="#f1f5f9", foreground="#1e293b", font=("Segoe UI", 9))
        self.style.configure("TSeparator", background="#cbd5e1")

        # Card Group (LabelFrame) - Flat White Card dengan Border Halus
        self.style.configure(
            "TLabelframe",
            background="#ffffff",
            bordercolor="#cbd5e1",
            lightcolor="#ffffff",
            darkcolor="#ffffff",
            relief="solid",
            borderwidth=1
        )
        self.style.configure(
            "TLabelframe.Label",
            background="#ffffff",
            foreground="#0f172a",
            font=("Segoe UI", 9, "bold"),
            padding=(6, 2)
        )

        # Buttons - Tactile Modern dengan Border Tegas & Hover State
        self.style.configure(
            "TButton",
            font=("Segoe UI", 9, "bold"),
            background="#e2e8f0",
            foreground="#0f172a",
            bordercolor="#94a3b8",
            lightcolor="#f8fafc",
            darkcolor="#cbd5e1",
            relief="solid",
            borderwidth=1,
            focusthickness=0,
            padding=(12, 5)
        )
        self.style.map(
            "TButton",
            background=[("pressed", "#cbd5e1"), ("active", "#dbeafe"), ("disabled", "#f1f5f9")],
            foreground=[("active", "#1d4ed8"), ("disabled", "#94a3b8")],
            bordercolor=[("active", "#60a5fa"), ("disabled", "#e2e8f0")]
        )

        # Toolbar Button (Pilih Berkas / Segarkan)
        self.style.configure(
            "Toolbar.TButton",
            font=("Segoe UI", 8, "bold"),
            background="#e2e8f0",
            foreground="#0f172a",
            bordercolor="#94a3b8",
            lightcolor="#f8fafc",
            darkcolor="#cbd5e1",
            relief="solid",
            borderwidth=1,
            focusthickness=0,
            padding=(9, 4)
        )
        self.style.map(
            "Toolbar.TButton",
            background=[("pressed", "#cbd5e1"), ("active", "#cbd5e1"), ("disabled", "#f1f5f9")],
            foreground=[("active", "#0f172a"), ("disabled", "#94a3b8")],
            bordercolor=[("active", "#64748b"), ("disabled", "#cbd5e1")]
        )

        # Primary Action Button (Tarik API)
        self.style.configure(
            "Primary.TButton",
            font=("Segoe UI", 8, "bold"),
            background="#2563eb",
            foreground="#ffffff",
            bordercolor="#1d4ed8",
            lightcolor="#3b82f6",
            darkcolor="#1e40af",
            relief="solid",
            borderwidth=1,
            focusthickness=0,
            padding=(9, 4)
        )
        self.style.map(
            "Primary.TButton",
            background=[("pressed", "#1e40af"), ("active", "#1d4ed8"), ("disabled", "#e2e8f0")],
            foreground=[("active", "#ffffff"), ("disabled", "#94a3b8")],
            bordercolor=[("active", "#1e3a8a"), ("disabled", "#cbd5e1")]
        )

        # Accent Button (Web Analytics)
        self.style.configure(
            "Accent.TButton",
            font=("Segoe UI", 9, "bold"),
            background="#eff6ff",
            foreground="#1d4ed8",
            bordercolor="#60a5fa",
            lightcolor="#ffffff",
            darkcolor="#bfdbfe",
            relief="solid",
            borderwidth=1,
            focusthickness=0,
            padding=(10, 6)
        )
        self.style.map(
            "Accent.TButton",
            background=[("pressed", "#bfdbfe"), ("active", "#dbeafe"), ("disabled", "#f1f5f9")],
            foreground=[("active", "#1e40af"), ("disabled", "#94a3b8")],
            bordercolor=[("active", "#2563eb"), ("disabled", "#cbd5e1")]
        )

        # Inputs: Entry, Spinbox, Combobox
        for w_style in ("TEntry", "TSpinbox"):
            self.style.configure(
                w_style,
                fieldbackground="#ffffff",
                background="#ffffff",
                foreground="#1e293b",
                bordercolor="#cbd5e1",
                lightcolor="#ffffff",
                darkcolor="#ffffff",
                insertcolor="#1e293b",
                padding=(6, 4)
            )
            self.style.map(
                w_style,
                fieldbackground=[("readonly", "#f8fafc"), ("disabled", "#f1f5f9")],
                foreground=[("disabled", "#94a3b8")],
                bordercolor=[("focus", "#2563eb")]
            )

        self.style.configure(
            "TCombobox",
            fieldbackground="#ffffff",
            background="#f8fafc",
            foreground="#1e293b",
            arrowcolor="#475569",
            bordercolor="#cbd5e1",
            lightcolor="#ffffff",
            darkcolor="#ffffff",
            padding=(6, 3)
        )
        self.style.map(
            "TCombobox",
            fieldbackground=[("readonly", "#ffffff"), ("disabled", "#f1f5f9")],
            selectbackground=[("readonly", "#ffffff")],
            selectforeground=[("readonly", "#1e293b")],
            background=[("active", "#e2e8f0")],
            bordercolor=[("focus", "#2563eb")]
        )

        # Checkbutton & Radiobutton
        for chk_style in ("TCheckbutton", "TRadiobutton"):
            self.style.configure(
                chk_style,
                background="#ffffff",
                foreground="#1e293b",
                font=("Segoe UI", 9),
                indicatorbackground="#ffffff",
                focusthickness=0
            )
            self.style.map(
                chk_style,
                background=[("active", "#ffffff"), ("disabled", "#ffffff")],
                foreground=[("disabled", "#94a3b8")],
                indicatorcolor=[("selected", "#2563eb")]
            )

        # Data Tables (Treeview) - Baris Lega, Header Flat Bersih
        self.style.configure(
            "Treeview",
            font=("Segoe UI", 9),
            rowheight=28,
            background="#ffffff",
            fieldbackground="#ffffff",
            foreground="#1e293b",
            bordercolor="#e2e8f0",
            lightcolor="#ffffff",
            darkcolor="#ffffff",
            borderwidth=0,
            relief="flat"
        )
        self.style.map(
            "Treeview",
            background=[("selected", "#dbeafe")],
            foreground=[("selected", "#1e3a8a")]
        )
        self.style.configure(
            "Treeview.Heading",
            font=("Segoe UI", 9, "bold"),
            background="#f8fafc",
            foreground="#334155",
            bordercolor="#e2e8f0",
            lightcolor="#f8fafc",
            darkcolor="#f8fafc",
            relief="flat",
            padding=(8, 7)
        )
        self.style.map(
            "Treeview.Heading",
            background=[("active", "#f1f5f9")],
            foreground=[("active", "#0f172a")]
        )

        # Scrollbar Minimalis
        self.style.configure(
            "Vertical.TScrollbar",
            background="#cbd5e1",
            troughcolor="#f8fafc",
            bordercolor="#f8fafc",
            lightcolor="#cbd5e1",
            darkcolor="#cbd5e1",
            arrowcolor="#64748b",
            relief="flat",
            gripcount=0
        )
        self.style.map(
            "Vertical.TScrollbar",
            background=[("active", "#94a3b8"), ("pressed", "#64748b")]
        )

    def _bind_hover(self, widget, normal_bg, hover_bg, normal_fg=None, hover_fg=None):
        """Helper menambahkan efek transisi warna saat kursor hover pada tombol tk.Button"""
        def _on_enter(e):
            if str(widget.cget("state")) != "disabled":
                widget.config(bg=hover_bg)
                if hover_fg:
                    widget.config(fg=hover_fg)
        def _on_leave(e):
            if str(widget.cget("state")) != "disabled":
                widget.config(bg=normal_bg)
                if normal_fg:
                    widget.config(fg=normal_fg)
        widget.bind("<Enter>", _on_enter)
        widget.bind("<Leave>", _on_leave)

    def setup_ui(self):
        # --- FOOTER / STATUS BAR (Dipack lebih dulu di BOTTOM agar selalu terlihat dan tidak terdorong) ---
        footer_border = tk.Frame(self.root, bg="#e2e8f0", height=1)
        footer_border.pack(side=tk.BOTTOM, fill=tk.X)
        footer_frame = tk.Frame(self.root, bg="#ffffff", padx=12, pady=5)
        footer_frame.pack(side=tk.BOTTOM, fill=tk.X)

        # 1. Muat Logo Smartek di sebelah KIRI (Bottom-Left)
        try:
            logo_path = resource_path("assets/smartek_text.png")
            img_open = Image.open(logo_path)
            aspect_ratio = img_open.width / img_open.height
            new_height = 20
            new_width = int(new_height * aspect_ratio)
            img_resized = img_open.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            self.footer_logo = ImageTk.PhotoImage(img_resized)
            logo_label = tk.Label(footer_frame, image=self.footer_logo, bg="#ffffff")
            logo_label.pack(side=tk.LEFT, padx=(0, 10)) 
        except Exception as e:
            print(f"Gagal memuat logo footer: {e}")

        # 2. Tampilkan Label Versi di sebelah logo Smartek (Kiri Bawah)
        tk.Label(
            footer_frame,
            text="(c) 2026 SMARTEK SOFTWARE  |  Developed by WLDN  |  Version 2.0 API Ready",
            font=("Segoe UI", 8),
            fg="#64748b",
            bg="#ffffff"
        ).pack(side=tk.LEFT)

        # 3. Status Sistem & User Aktif di sebelah Kanan Bawah
        self.lbl_footer_user = tk.Label(footer_frame, text="User: -", font=("Segoe UI", 8, "bold"), fg="#334155", bg="#ffffff")
        self.lbl_footer_user.pack(side=tk.RIGHT, padx=(12, 4))

        self.lbl_footer_ready = tk.Label(footer_frame, text=tr("footer_system_ready"), font=("Segoe UI", 8, "bold"), fg="#16a34a", bg="#ffffff")
        self.lbl_footer_ready.pack(side=tk.RIGHT, padx=6)

        # --- TOP HEADER BAR (Dark Slate #0f172a) ---
        self.top_bar = tk.Frame(self.root, bg="#0f172a", height=46)
        self.top_bar.pack(side=tk.TOP, fill=tk.X)

        # Subtle bottom divider
        divider_top = tk.Frame(self.root, bg="#1e293b", height=1)
        divider_top.pack(side=tk.TOP, fill=tk.X)

        # Brand on left
        brand_frame = tk.Frame(self.top_bar, bg="#0f172a")
        brand_frame.pack(side=tk.LEFT, padx=16, pady=7)
        tk.Label(brand_frame, text="Ω OMEGA MX", font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#0f172a").pack(side=tk.LEFT)
        self.lbl_header_sub = tk.Label(brand_frame, text=tr("header_subtitle"), font=("Segoe UI", 9), fg="#94a3b8", bg="#0f172a")
        self.lbl_header_sub.pack(side=tk.LEFT, padx=(4, 0))

        # Live System Status Pill in Center
        self.lbl_system_status_pill = tk.Label(
            self.top_bar, text=tr("status_ready"), font=("Segoe UI", 9, "bold"),
            fg="#34d399", bg="#064e3b", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#059669", padx=16, pady=3
        )
        self.lbl_system_status_pill.pack(side=tk.LEFT, expand=True)

        # User Profile & Action buttons on Right
        user_frame = tk.Frame(self.top_bar, bg="#0f172a")
        user_frame.pack(side=tk.RIGHT, padx=14, pady=6)

        # Language Switcher Pill (IND | ENG)
        lang_bar = tk.Frame(user_frame, bg="#1e293b", highlightthickness=1, highlightbackground="#334155")
        lang_bar.pack(side=tk.LEFT, padx=(0, 8))
        self.btn_top_lang_id = tk.Button(
            lang_bar, text="IND", font=("Segoe UI", 7, "bold"), relief="flat", bd=0, padx=8, pady=3,
            cursor="hand2", command=lambda: i18n.set_lang("id")
        )
        self.btn_top_lang_id.pack(side=tk.LEFT)
        self.btn_top_lang_en = tk.Button(
            lang_bar, text="ENG", font=("Segoe UI", 7, "bold"), relief="flat", bd=0, padx=8, pady=3,
            cursor="hand2", command=lambda: i18n.set_lang("en")
        )
        self.btn_top_lang_en.pack(side=tk.LEFT)

        self.lbl_user_badge = tk.Label(
            user_frame, text="OPERATOR", font=("Segoe UI", 8, "bold"), fg="#ffffff", bg="#1e73be",
            relief="flat", bd=0, padx=10, pady=4
        )
        self.lbl_user_badge.pack(side=tk.LEFT, padx=4)

        self.btn_chg_pass = tk.Button(
            user_frame, text=tr("btn_change_pass"), font=("Segoe UI", 8, "bold"),
            bg="#1e293b", fg="#e2e8f0", activebackground="#334155", activeforeground="#ffffff",
            relief="flat", bd=0, highlightthickness=1, highlightbackground="#334155",
            padx=10, pady=3, cursor="hand2", command=self.open_change_password
        )
        self.btn_chg_pass.pack(side=tk.LEFT, padx=4)
        self._bind_hover(self.btn_chg_pass, "#1e293b", "#334155", "#e2e8f0", "#ffffff")

        self.btn_logout = tk.Button(
            user_frame, text=tr("btn_switch_user"), font=("Segoe UI", 8, "bold"),
            bg="#be123c", fg="#ffffff", activebackground="#e11d48", activeforeground="#ffffff",
            relief="flat", bd=0, padx=11, pady=4, cursor="hand2", command=self.request_switch_user
        )
        self.btn_logout.pack(side=tk.LEFT, padx=(4, 0))
        self._bind_hover(self.btn_logout, "#be123c", "#e11d48")

        # --- BODY CONTAINER (SIDEBAR KIRI + KONTEN UTAMA) ---
        self.body_frame = tk.Frame(self.root, bg="#f1f5f9")
        self.body_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # 1. Sidebar Kiri (Navigasi & Hardware Indicators)
        self.sidebar_frame = tk.Frame(self.body_frame, bg="#1e293b", width=178)
        self.sidebar_frame.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar_frame.pack_propagate(False)

        # 2. Kontainer Konten (Stack Frame dengan Grid)
        self.content_container = tk.Frame(self.body_frame, bg="#f1f5f9")
        self.content_container.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.content_container.rowconfigure(0, weight=1)
        self.content_container.columnconfigure(0, weight=1)

        # 6 Tab Halaman (ver5.0)
        self.tab_upload = tk.Frame(self.content_container, bg="#f1f5f9", padx=12, pady=10)
        self.tab_main = tk.Frame(self.content_container, bg="#f1f5f9")
        self.tab_history = tk.Frame(self.content_container, bg="#f1f5f9", padx=12, pady=10)
        self.tab_connectivity = tk.Frame(self.content_container, bg="#f1f5f9", padx=12, pady=10)
        self.tab_logs = tk.Frame(self.content_container, bg="#f1f5f9", padx=12, pady=10)
        self.tab_master = tk.Frame(self.content_container, bg="#f1f5f9", padx=12, pady=10)

        for tab in (self.tab_upload, self.tab_main, self.tab_history, self.tab_connectivity, self.tab_logs, self.tab_master):
            tab.grid(row=0, column=0, sticky="nsew")

        # Inisialisasi Navigasi Sidebar (Cetak QR di atas, Upload File tepat di bawahnya)
        self.nav_items_order = ["main", "upload", "history", "conn", "logs", "master"]
        self.nav_tab_map = {
            "main": self.tab_main,
            "upload": self.tab_upload,
            "history": self.tab_history,
            "conn": self.tab_connectivity,
            "logs": self.tab_logs,
            "master": self.tab_master
        }
        self.tab_to_nav = {v: k for k, v in self.nav_tab_map.items()}
        self.nav_btns = {}

        nav_labels = [
            ("main", tr("nav_main")),
            ("upload", tr("nav_upload")),
            ("history", tr("nav_history")),
            ("conn", tr("nav_conn")),
            ("logs", tr("nav_logs")),
            ("master", tr("nav_master"))
        ]

        self.f_nav_list = tk.Frame(self.sidebar_frame, bg="#1e293b", padx=8)
        self.f_nav_list.pack(side=tk.TOP, fill=tk.X, pady=(10, 0))

        for nid, title in nav_labels:
            btn = tk.Label(self.f_nav_list, text=title, font=("Segoe UI", 9),
                           fg="#94a3b8", bg="#1e293b", anchor="w", padx=12, pady=9, cursor="hand2")
            btn.bind("<Button-1>", lambda e, n=nid: self.switch_nav(n))
            btn.bind("<Enter>", lambda e, n=nid: self._on_nav_hover(n, True))
            btn.bind("<Leave>", lambda e, n=nid: self._on_nav_hover(n, False))
            self.nav_btns[nid] = btn

        self._repack_nav_buttons()

        # Panel Status Hardware di Bagian Bawah Sidebar
        f_hw = tk.Frame(self.sidebar_frame, bg="#0f172a", padx=12, pady=12)
        f_hw.pack(side=tk.BOTTOM, fill=tk.X)
        self.lbl_hw_hdr = tk.Label(f_hw, text=tr("hw_status_header"), font=("Segoe UI", 7, "bold"), fg="#64748b", bg="#0f172a")
        self.lbl_hw_hdr.pack(anchor="w", pady=(0, 6))

        # Hardware indicator rows (Grafis Canvas Murni, Bebas Karakter/Icon Teks)
        r_p = tk.Frame(f_hw, bg="#0f172a"); r_p.pack(fill=tk.X, pady=2)
        self.canvas_hw_p = tk.Canvas(r_p, width=9, height=9, bg="#0f172a", highlightthickness=0)
        self.canvas_hw_p.pack(side=tk.LEFT, padx=(0, 6))
        self.dot_hw_printer = self.canvas_hw_p.create_oval(1, 1, 8, 8, fill="#64748b", outline="")
        self.lbl_hw_txt_p = tk.Label(r_p, text=tr("hw_printer"), font=("Segoe UI", 8), fg="#cbd5e1", bg="#0f172a")
        self.lbl_hw_txt_p.pack(side=tk.LEFT)

        r_s1 = tk.Frame(f_hw, bg="#0f172a"); r_s1.pack(fill=tk.X, pady=2)
        self.canvas_hw_s1 = tk.Canvas(r_s1, width=9, height=9, bg="#0f172a", highlightthickness=0)
        self.canvas_hw_s1.pack(side=tk.LEFT, padx=(0, 6))
        self.dot_hw_scanner1 = self.canvas_hw_s1.create_oval(1, 1, 8, 8, fill="#ef4444", outline="")
        self.lbl_hw_txt_s1 = tk.Label(r_s1, text=tr("hw_scanner_a"), font=("Segoe UI", 8), fg="#cbd5e1", bg="#0f172a")
        self.lbl_hw_txt_s1.pack(side=tk.LEFT)

        r_s2 = tk.Frame(f_hw, bg="#0f172a"); r_s2.pack(fill=tk.X, pady=2)
        self.canvas_hw_s2 = tk.Canvas(r_s2, width=9, height=9, bg="#0f172a", highlightthickness=0)
        self.canvas_hw_s2.pack(side=tk.LEFT, padx=(0, 6))
        self.dot_hw_scanner2 = self.canvas_hw_s2.create_oval(1, 1, 8, 8, fill="#ef4444", outline="")
        self.lbl_hw_txt_s2 = tk.Label(r_s2, text=tr("hw_scanner_b"), font=("Segoe UI", 8), fg="#cbd5e1", bg="#0f172a")
        self.lbl_hw_txt_s2.pack(side=tk.LEFT)

        r_m = tk.Frame(f_hw, bg="#0f172a"); r_m.pack(fill=tk.X, pady=2)
        self.canvas_hw_m = tk.Canvas(r_m, width=9, height=9, bg="#0f172a", highlightthickness=0)
        self.canvas_hw_m.pack(side=tk.LEFT, padx=(0, 6))
        self.dot_hw_modbus = self.canvas_hw_m.create_oval(1, 1, 8, 8, fill="#64748b", outline="")
        self.lbl_hw_txt_m = tk.Label(r_m, text=tr("hw_modbus"), font=("Segoe UI", 8), fg="#cbd5e1", bg="#0f172a")
        self.lbl_hw_txt_m.pack(side=tk.LEFT)

        r_api = tk.Frame(f_hw, bg="#0f172a"); r_api.pack(fill=tk.X, pady=2)
        self.canvas_hw_api = tk.Canvas(r_api, width=9, height=9, bg="#0f172a", highlightthickness=0)
        self.canvas_hw_api.pack(side=tk.LEFT, padx=(0, 6))
        self.dot_hw_api = self.canvas_hw_api.create_oval(1, 1, 8, 8, fill="#10b981", outline="")
        self.lbl_hw_txt_api = tk.Label(r_api, text=tr("hw_api"), font=("Segoe UI", 8), fg="#cbd5e1", bg="#0f172a")
        self.lbl_hw_txt_api.pack(side=tk.LEFT)

        tk.Label(f_hw, text="v2.0 API Ready", font=("Segoe UI", 7), fg="#475569", bg="#0f172a").pack(anchor="w", pady=(6, 0))

        # Objek Kompatibilitas Notebook
        self.notebook = NotebookCompat(self)
        self.switch_nav("main")

        self.build_logs_tab()
        self.build_upload_tab()
        self.build_main_tab()
        self.build_history_tab()
        self.build_connectivity_tab()
        self.build_master_tab()
        self.populate_upload_filter_combos()
        self.populate_po_batch_selectors()
        self.load_hardware_config()
        self.update_hardware_indicators()
        self._schedule_hardware_ui_refresh()

    def switch_nav(self, nav_id):
        """Beralih tab halaman melalui klik tombol navigasi sidebar"""
        if nav_id not in self.nav_tab_map:
            return
        self.active_nav = nav_id
        target_tab = self.nav_tab_map[nav_id]
        target_tab.tkraise()
        self.active_tab = target_tab

        for nid, btn in self.nav_btns.items():
            if nid == nav_id:
                btn.config(bg="#2563eb", fg="#ffffff", font=("Segoe UI", 9, "bold"))
            else:
                btn.config(bg="#1e293b", fg="#94a3b8", font=("Segoe UI", 9, "normal"))

        if nav_id == "upload":
            self.refresh_upload_table()
        elif nav_id == "main":
            self.populate_po_batch_selectors()
        elif nav_id == "history":
            self.load_history_table()
        elif nav_id == "master":
            self.load_users_table()
            self.load_retention_setting_ui()

    def _on_nav_hover(self, nav_id, is_enter):
        """Efek hover kursor pada navigasi sidebar"""
        btn = self.nav_btns.get(nav_id)
        if not btn:
            return
        if nav_id == getattr(self, 'active_nav', None):
            return
        if is_enter:
            btn.config(bg="#334155", fg="#f8fafc")
        else:
            btn.config(bg="#1e293b", fg="#94a3b8")

    def _repack_nav_buttons(self, hidden_keys=None):
        """Menyusun ulang tombol navigasi sesuai hak akses peran"""
        if hidden_keys is None:
            hidden_keys = getattr(self, '_hidden_navs', set())
        else:
            self._hidden_navs = hidden_keys

        for nid in self.nav_items_order:
            btn = self.nav_btns.get(nid)
            if btn:
                if nid in hidden_keys:
                    btn.pack_forget()
                else:
                    btn.pack(fill=tk.X, pady=2)

    def set_system_status(self, status):
        """Update indikator pill status sistem di bagian tengah top bar secara thread-safe"""
        self.active_sys_status = status.upper()
        def _apply():
            if not hasattr(self, 'lbl_system_status_pill'):
                return
            s = status.upper()
            if s in ("RUNNING", "BERJALAN"):
                self.lbl_system_status_pill.config(text=tr("status_running"), fg="#34d399", bg="#064e3b", highlightbackground="#059669")
            elif s in ("PAUSED", "DIJEDA"):
                self.lbl_system_status_pill.config(text=tr("status_paused"), fg="#fbbf24", bg="#78350f", highlightbackground="#d97706")
            elif s in ("STOPPED", "BERHENTI"):
                self.lbl_system_status_pill.config(text=tr("status_stopped"), fg="#cbd5e1", bg="#334155", highlightbackground="#475569")
            elif s in ("FINALIZING", "FINALISASI"):
                self.lbl_system_status_pill.config(text=tr("status_finalizing"), fg="#93c5fd", bg="#1e3a8a", highlightbackground="#3b82f6")
            elif s in ("ALARM", "BAHAYA"):
                self.lbl_system_status_pill.config(text=tr("status_alarm"), fg="#fca5a5", bg="#7f1d1d", highlightbackground="#dc2626")
            elif s.startswith("INITIALIZING") or s.startswith("MENYIAPKAN") or "WARMUP" in s:
                self.lbl_system_status_pill.config(text=status, fg="#fde047", bg="#78350f", highlightbackground="#f59e0b")
            else:
                self.lbl_system_status_pill.config(text=tr("status_ready"), fg="#34d399", bg="#064e3b", highlightbackground="#059669")
        if threading.current_thread() is threading.main_thread():
            _apply()
        else:
            self.schedule_gui_callback(_apply)

    def _poll_gui_callback_queue(self):
        """Memproses callback GUI dari thread lain secara periodik di main thread."""
        self.process_pending_gui_callbacks()
        try:
            self.root.after(30, self._poll_gui_callback_queue)
        except Exception:
            pass

    def schedule_gui_callback(self, callback):
        """Menjadwalkan eksekusi fungsi GUI di main thread secara thread-safe menggunakan queue."""
        if threading.current_thread() is threading.main_thread():
            callback()
        else:
            if not hasattr(self, '_gui_callback_queue'):
                self._gui_callback_queue = queue.Queue()
            self._gui_callback_queue.put(callback)

    def process_pending_gui_callbacks(self):
        """Mengeksekusi antrean callback GUI saat event loop Tkinter aktif atau dipanggil di unit test."""
        if hasattr(self, '_gui_callback_queue') and self._gui_callback_queue:
            while not self._gui_callback_queue.empty():
                try:
                    cb = self._gui_callback_queue.get_nowait()
                    cb()
                except Exception:
                    pass
        if hasattr(self, '_pending_gui_callbacks') and self._pending_gui_callbacks:
            cbs = list(self._pending_gui_callbacks)
            self._pending_gui_callbacks.clear()
            for cb in cbs:
                try:
                    cb()
                except Exception:
                    pass

    def update_hardware_indicators(self):
        """Update live status dot hardware & API di sidebar secara thread-safe"""
        def _upd():
            # Scanner 1
            if hasattr(self, 'canvas_hw_s1'):
                col1 = "#10b981" if getattr(self, 'is_listening1', False) else "#ef4444"
                self.canvas_hw_s1.itemconfig(self.dot_hw_scanner1, fill=col1)
            elif hasattr(self, 'lbl_hw_scanner1'):
                col1 = "#10b981" if getattr(self, 'is_listening1', False) else "#ef4444"
                self.lbl_hw_scanner1.config(fg=col1)
            # Scanner 2
            if hasattr(self, 'canvas_hw_s2'):
                col2 = "#10b981" if getattr(self, 'is_listening2', False) else "#ef4444"
                self.canvas_hw_s2.itemconfig(self.dot_hw_scanner2, fill=col2)
            elif hasattr(self, 'lbl_hw_scanner2'):
                col2 = "#10b981" if getattr(self, 'is_listening2', False) else "#ef4444"
                self.lbl_hw_scanner2.config(fg=col2)
            # Printer
            is_sim = self.check_is_simulation()
            is_conn = getattr(self, 'printer_connected', False)
            if is_conn:
                col_p = "#10b981"  # Hijau (Aktual Terhubung)
            elif is_sim:
                col_p = "#10b981"  # Hijau (Mode Simulasi Aktif)
            else:
                col_p = "#ef4444"  # Merah (Terputus / Kabel Terlepas)

            if hasattr(self, 'canvas_hw_p'):
                self.canvas_hw_p.itemconfig(self.dot_hw_printer, fill=col_p)
            elif hasattr(self, 'lbl_hw_printer'):
                self.lbl_hw_printer.config(fg=col_p)

            if hasattr(self, 'lbl_status_printer'):
                printer_active = bool(is_conn or is_sim)
                self.lbl_status_printer.config(
                    text=tr("lbl_connected") if printer_active else tr("lbl_disconnected"),
                    fg="#1e7e34" if printer_active else "#dc2626"
                )
            # Modbus / PLC (ver9.1: merah saat offline agar konsisten dengan Printer & Scanner)
            mb_online = bool(getattr(self, 'modbus_connected', False) or is_sim)
            col_m = "#10b981" if mb_online else "#ef4444"
            if hasattr(self, 'canvas_hw_m'):
                self.canvas_hw_m.itemconfig(self.dot_hw_modbus, fill=col_m)
            elif hasattr(self, 'lbl_hw_modbus'):
                self.lbl_hw_modbus.config(fg=col_m)
            # API Petani App (Printer Benderang)
            has_petani_creds = bool(
                hasattr(self, 'petani_printer_key') and self.petani_printer_key.get().strip()
                and hasattr(self, 'petani_printer_secret') and self.petani_printer_secret.get().strip()
            )
            if getattr(self.api_manager, 'is_connected', False):
                col_api = "#10b981"
            elif has_petani_creds:
                col_api = "#f59e0b"
            else:
                col_api = "#64748b"
            if hasattr(self, 'canvas_hw_api'):
                self.canvas_hw_api.itemconfig(self.dot_hw_api, fill=col_api)
            elif hasattr(self, 'lbl_hw_api'):
                self.lbl_hw_api.config(fg=col_api)
        if threading.current_thread() is threading.main_thread():
            _upd()
        else:
            try:
                self.root.after(0, _upd)
            except Exception:
                pass

    def _auto_fit_and_center_dialog(self, dlg, min_w: int, min_h: int, parent=None):
        """Sesuaikan tinggi dialog secara otomatis terhadap DPI scaling Windows agar tombol footer tidak terpotong (ver8.4)."""
        try:
            dlg.update_idletasks()
            req_w = dlg.winfo_reqwidth()
            req_h = dlg.winfo_reqheight()
            final_w = max(int(min_w), req_w + 8)
            final_h = max(int(min_h), req_h + 14)
            sw = dlg.winfo_screenwidth()
            sh = dlg.winfo_screenheight()
            final_w = min(final_w, max(320, sw - 40))
            final_h = min(final_h, max(220, sh - 60))
            ref = parent if (parent is not None and parent.winfo_exists()) else self.root
            if ref and ref.winfo_exists() and ref.winfo_width() > 100 and ref.winfo_height() > 100:
                x = max(0, ref.winfo_rootx() + (ref.winfo_width() - final_w) // 2)
                y = max(0, ref.winfo_rooty() + (ref.winfo_height() - final_h) // 2)
            else:
                x = max(0, (sw - final_w) // 2)
                y = max(0, (sh - final_h) // 2)
            x = min(x, max(0, sw - final_w))
            y = min(y, max(0, sh - final_h))
            dlg.geometry(f"{final_w}x{final_h}+{x}+{y}")
        except Exception:
            try:
                dlg.geometry(f"{min_w}x{min_h}")
            except Exception:
                pass

    def show_hardware_alarm_popup(self, device_type):
        """
        Menampilkan popup alarm modal di tengah layar saat hardware terputus tiba-tiba (v3.0).
        Dilengkapi suara alarm (bell), info detail perangkat, tombol 'Coba Hubungkan Ulang' dan 'Tutup'.
        Mencegah spam dialog ganda untuk perangkat yang sama via _active_alarm_dialogs.
        """
        if threading.current_thread() is not threading.main_thread():
            try:
                self.root.after(0, lambda: self.show_hardware_alarm_popup(device_type))
            except Exception:
                pass
            return

        if not hasattr(self, '_active_alarm_dialogs'):
            self._active_alarm_dialogs = {}

        # Cek jika dialog untuk perangkat ini sudah aktif dan masih terbuka
        if device_type in self._active_alarm_dialogs:
            existing_win = self._active_alarm_dialogs[device_type]
            try:
                if existing_win and existing_win.winfo_exists():
                    existing_win.lift()
                    existing_win.attributes("-topmost", True)
                    return
            except Exception:
                pass

        # Audio Feedback
        try:
            self.root.bell()
        except Exception:
            pass

        # Identifikasi perangkat
        if device_type == "printer":
            ip = self.ip_addr.get().strip() or "192.168.100.10"
            port = self.ip_port.get().strip() or "6008"
            dev_name = tr("dev_name_printer", ip=ip, port=port)
        elif device_type == "scanner1":
            ip = self.scanner1_ip.get().strip() or "192.168.100.100"
            port = self.scanner1_port.get().strip() or "9004"
            dev_name = tr("dev_name_scanner1", ip=ip, port=port)
        elif device_type == "scanner2":
            ip = self.scanner2_ip.get().strip() or "192.168.100.101"
            port = self.scanner2_port.get().strip() or "9004"
            dev_name = tr("dev_name_scanner2", ip=ip, port=port)
        elif device_type == "modbus":
            mode = self.modbus_mode.get() if hasattr(self, 'modbus_mode') else "TCP"
            role = self.modbus_role.get() if hasattr(self, 'modbus_role') else "Server"
            if mode == "TCP" and role.startswith("Server"):
                m_port = self.modbus_port.get().strip() if hasattr(self, 'modbus_port') else "502"
                target_str = f"TCP Server Port {m_port}"
            elif mode == "TCP":
                m_ip = self.modbus_ip.get().strip() if hasattr(self, 'modbus_ip') else "192.168.100.111"
                m_port = self.modbus_port.get().strip() if hasattr(self, 'modbus_port') else "502"
                target_str = f"{m_ip}:{m_port}"
            else:
                m_com = self.modbus_com.get().strip() if hasattr(self, 'modbus_com') else "COM1"
                target_str = f"RTU {m_com}"
            dev_name = tr("dev_name_modbus", target=target_str)
        else:
            dev_name = f"Hardware ({device_type})"

        win = tk.Toplevel(self.root)
        win.withdraw()
        self._active_alarm_dialogs[device_type] = win
        win.title(tr("alarm_hw_title"))
        win.configure(bg="#f8fafc")
        win.resizable(False, False)
        win.transient(self.root)
        try:
            win.attributes("-topmost", True)
        except Exception:
            pass

        def _on_close():
            if not self.require_admin_authorization("Tutup / Abaikan Alarm Hardware", parent=win):
                return
            self._active_alarm_dialogs.pop(device_type, None)
            try:
                win.grab_release()
            except Exception:
                pass
            try:
                win.destroy()
            except Exception:
                pass

        win.protocol("WM_DELETE_WINDOW", _on_close)
        try:
            win.grab_set()
        except Exception:
            pass

        # 1. Header Merah Alarm
        top_f = tk.Frame(win, bg="#dc2626", padx=18, pady=12)
        top_f.pack(fill=tk.X)

        tk.Label(
            top_f,
            text=tr('alarm_hw_title'),
            font=("Segoe UI", 11, "bold"),
            fg="#ffffff",
            bg="#dc2626"
        ).pack(anchor="w")

        tk.Label(
            top_f,
            text=tr("alarm_hw_subtitle"),
            font=("Segoe UI", 8),
            fg="#fee2e2",
            bg="#dc2626"
        ).pack(anchor="w", pady=(2, 0))

        # 2. Footer Tombol Aksi — di-pack SEBELUM content_f agar tidak tergencet di DPI 125%/150% (ver8.4)
        btn_f = tk.Frame(win, bg="#f8fafc", padx=18, pady=12, highlightthickness=1, highlightbackground="#e2e8f0")
        btn_f.pack(fill=tk.X, side=tk.BOTTOM)

        # 3. Konten Tengah
        content_f = tk.Frame(win, bg="#f8fafc", padx=18, pady=12)
        content_f.pack(fill=tk.BOTH, expand=True)

        card = tk.Frame(
            content_f, bg="#ffffff",
            highlightthickness=1, highlightbackground="#fca5a5", highlightcolor="#fca5a5",
            padx=12, pady=10
        )
        card.pack(fill=tk.X, pady=(0, 10))

        h_card = tk.Frame(card, bg="#ffffff")
        h_card.pack(fill=tk.X)

        lbl_badge = tk.Label(
            h_card, text="TERPUTUS / OFFLINE",
            font=("Segoe UI", 8, "bold"),
            fg="#dc2626", bg="#fee2e2",
            padx=6, pady=2
        )
        lbl_badge.pack(side=tk.LEFT)

        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        tk.Label(
            h_card, text=tr("alarm_hw_detected_at", time=now_str),
            font=("Segoe UI", 8), fg="#64748b", bg="#ffffff"
        ).pack(side=tk.RIGHT)

        tk.Label(
            card, text=dev_name,
            font=("Segoe UI", 11, "bold"),
            fg="#0f172a", bg="#ffffff"
        ).pack(anchor="w", pady=(6, 0))

        tk.Label(
            content_f, text=tr("alarm_hw_desc"),
            font=("Segoe UI", 8), fg="#475569", bg="#f8fafc",
            wraplength=480, justify="left"
        ).pack(anchor="w")

        def _on_retry():
            if not self.require_admin_authorization("Coba Hubungkan Ulang Perangkat Terputus", parent=win):
                return
            self._active_alarm_dialogs.pop(device_type, None)
            try:
                win.grab_release()
            except Exception:
                pass
            try:
                win.destroy()
            except Exception:
                pass
            if device_type == "printer":
                self.test_tcp()
            elif device_type == "scanner1":
                threading.Thread(target=lambda: self.connect_scanner(1), daemon=True).start()
            elif device_type == "scanner2":
                threading.Thread(target=lambda: self.connect_scanner(2), daemon=True).start()
            elif device_type == "modbus":
                self._manual_disconnect_modbus = False
                if not getattr(self, 'is_io_running', False):
                    self.toggle_io_monitoring()
                else:
                    mode = self.modbus_mode.get() if hasattr(self, 'modbus_mode') else "TCP"
                    role = self.modbus_role.get() if hasattr(self, 'modbus_role') else "Server"
                    if mode == "TCP" and not role.startswith("Server"):
                        threading.Thread(target=self.test_modbus_tcp, daemon=True).start()
                    elif mode != "TCP":
                        threading.Thread(target=self.test_modbus_rtu, daemon=True).start()
                    else:
                        self.log_msg("[MODBUS] Menunggu koneksi/polling ulang dari PLC ke Modbus TCP Server...")

        btn_retry = tk.Button(
            btn_f, text=tr("btn_retry_connect"),
            font=("Segoe UI", 9, "bold"),
            bg="#dc2626", fg="#ffffff", activebackground="#b91c1c", activeforeground="#ffffff",
            relief="flat", bd=0, padx=16, pady=6, cursor="hand2",
            command=_on_retry
        )
        btn_retry.pack(side=tk.LEFT, padx=(0, 8))

        btn_close = tk.Button(
            btn_f, text=tr("btn_dismiss_alarm"),
            font=("Segoe UI", 9),
            bg="#e2e8f0", fg="#334155", activebackground="#cbd5e1", activeforeground="#0f172a",
            relief="flat", bd=0, padx=16, pady=6, cursor="hand2",
            command=_on_close
        )
        btn_close.pack(side=tk.LEFT)

        win.btn_retry = btn_retry
        win.btn_close = btn_close
        self._auto_fit_and_center_dialog(win, 520, 290)
        try:
            win.deiconify()
            win.lift()
            win.attributes("-topmost", True)
            win.focus_force()
        except Exception:
            pass

    def _dismiss_alarm_popup(self, device_type):
        """Menutup popup alarm hardware tertentu secara otomatis saat terhubung kembali (v3.0)"""
        def _do_dismiss():
            if hasattr(self, '_active_alarm_dialogs') and device_type in self._active_alarm_dialogs:
                win = self._active_alarm_dialogs.pop(device_type, None)
                if win:
                    try:
                        win.grab_release()
                    except Exception:
                        pass
                    try:
                        win.destroy()
                    except Exception:
                        pass
                self._sync_conveyor_permissive()
        if threading.current_thread() is threading.main_thread():
            _do_dismiss()
        else:
            try:
                self.root.after(0, _do_dismiss)
            except Exception:
                pass

    # ==========================================
    # MANAJEMEN OTORITAS & SESI USER
    # ==========================================
    def apply_user_permissions(self):
        """Menerapkan batasan otoritas pengguna berdasarkan peran dan hak akses granular"""
        if not self.current_user:
            return

        role = self.current_user.get("role", "operator")
        username = self.current_user.get("username", "operator")
        name = self.current_user.get("name", username)
        perms = self.current_user.get("permissions")
        if not perms or not isinstance(perms, dict):
            perms = self.auth_manager.get_default_permissions(role)

        allowed_pages = list(perms.get("pages", ["upload", "main", "history", "logs"]))
        if "main" in allowed_pages and "upload" not in allowed_pages:
            allowed_pages.insert(0, "upload")
        allowed_feats = list(perms.get("features", ["export_csv"]))
        if role == "developer":
            allowed_pages = ["upload", "main", "history", "conn", "logs", "master"]
            allowed_feats = ["export_csv", "fetch_api", "simulation_mode", "manage_users", "developer_tools"]
        elif role == "admin":
            allowed_pages = ["upload", "main", "history", "conn", "logs", "master"]
            allowed_feats = ["export_csv", "fetch_api", "manage_users"]

        # 1. Update Judul Jendela & Header Badge
        if role == "developer":
            badge_text = tr("badge_developer", name=name)
            badge_bg = "#7c3aed" # Ungu Modern Industrial
            self.root.title(tr("app_title_developer", name=name))
        elif role == "admin":
            badge_text = tr("badge_admin", name=name)
            badge_bg = "#d97706"
            self.root.title(tr("app_title_admin", name=name))
        else:
            badge_text = tr("badge_operator", name=name)
            badge_bg = "#1e73be"
            self.root.title(tr("app_title_operator", name=name))

        if hasattr(self, 'lbl_user_badge'):
            self.lbl_user_badge.config(text=badge_text, bg=badge_bg)

        if hasattr(self, 'lbl_footer_user'):
            self.lbl_footer_user.config(text=tr("footer_user", name=name, role=role.upper()))

        # 2. Otoritas Tab Berdasarkan Hak Akses Halaman (pages)
        hidden_navs = set()
        for nid in self.nav_items_order:
            if nid not in allowed_pages:
                hidden_navs.add(nid)
        self._repack_nav_buttons(hidden_navs)

        # Jika tab yang sedang aktif tidak diizinkan, kembalikan ke tab utama (main)
        if getattr(self, 'active_nav', None) in hidden_navs:
            self.switch_nav("main")

        # 3. Kontrol Mode Simulasi (Eksklusif Developer - Admin & Operator dilarang)
        can_sim = (role == "developer")
        if hasattr(self, 'chk_simulation'):
            if not can_sim:
                self.is_simulation.set(False)
                self.chk_simulation.config(state="disabled")
            else:
                self.chk_simulation.config(state="normal")
        if hasattr(self, 'chk_auto_judge'):
            if not can_sim:
                self.auto_judge_sim.set(False)
                self.chk_auto_judge.config(state="disabled")
            else:
                self.chk_auto_judge.config(state="normal")
        if hasattr(self, 'card_sim'):
            if not can_sim:
                self.card_sim.pack_forget()
            elif not self.card_sim.winfo_manager():
                if hasattr(self, 'card_web_ana') and self.card_web_ana.winfo_manager():
                    self.card_sim.pack(fill=tk.X, pady=(0, 8), before=self.card_web_ana)
                else:
                    self.card_sim.pack(fill=tk.X, pady=(0, 8))

        # 4. Kontrol Fitur Ekspor CSV
        can_export = "export_csv" in allowed_feats or role == "admin"
        if hasattr(self, 'btn_export_history_csv'):
            self.btn_export_history_csv.config(state="normal" if can_export else "disabled")
        if hasattr(self, 'btn_export_all_coupons'):
            self.btn_export_all_coupons.config(state="normal" if can_export else "disabled")

        # 5. Kontrol Fitur Kelola Pengguna & Retensi di Tab Master
        can_manage = "manage_users" in allowed_feats or role == "admin"
        if hasattr(self, 'btn_master_add_user'):
            self.btn_master_add_user.config(state="normal" if can_manage else "disabled")
        if hasattr(self, 'btn_master_edit_user'):
            self.btn_master_edit_user.config(state="normal" if can_manage else "disabled")
        if hasattr(self, 'btn_master_del_user'):
            self.btn_master_del_user.config(state="normal" if can_manage else "disabled")
        if hasattr(self, 'btn_save_retention'):
            self.btn_save_retention.config(state="normal" if can_manage else "disabled")

    def on_initial_login_success(self, user_info):
        """Dipanggil saat login awal berhasil"""
        self.current_user = user_info
        self.apply_user_permissions()
        self.root.update_idletasks()
        self.root.deiconify()
        try:
            self.root.state('zoomed')
        except Exception:
            pass
        self.root.lift()
        self.root.focus_force()
        self.log_msg(f"[AUTH] Login berhasil sebagai '{user_info.get('username')}' ({user_info.get('role').upper()}).")

        # Auto-connect perangkat keras (Printer & Scanner) secara non-blocking di awal running
        self.root.after(350, self.auto_connect_hardware_on_startup)

        # Periksa dan pulihkan sesi batch yang terputus mendadak akibat mati listrik/crash (ver6.0 Auto-Stop Recovery)
        self.root.after(600, self.check_interrupted_session_on_startup)

    def auto_connect_hardware_on_startup(self):
        """Menghubungkan printer, scanner, dan Modbus I/O secara otomatis dan senyap saat sistem pertama kali running"""
        self.log_msg("[STARTUP] Memulai koneksi otomatis ke Printer Omega MX, Dual Scanner Keyence & Modbus I/O...")
        # Non-blocking auto connect ke printer
        self.test_tcp(silent=True)
        # Non-blocking auto connect ke kedua scanner Keyence
        self.connect_all_scanners(silent=True)
        # Non-blocking auto connect ke Modbus I/O monitoring
        if not getattr(self, 'is_io_running', False):
            self.toggle_io_monitoring()

    def request_switch_user(self):
        """Meminta ganti akun / switch user saat aplikasi berjalan"""
        if self.is_printing:
            messagebox.showwarning(
                "Peringatan",
                "Proses Batch Printing sedang berjalan!\nHarap hentikan (STOP) Batch sebelum ganti user.",
                parent=self.root
            )
            return

        LoginDialog(self.root, self.auth_manager, on_login_success=self.on_switch_user_success, is_switch_user=True)

    def on_switch_user_success(self, user_info):
        """Dipanggil saat switch user berhasil"""
        prev_user = self.current_user.get("username", "Unknown") if self.current_user else "Unknown"
        self.current_user = user_info
        self.apply_user_permissions()
        self.log_msg(f"[AUTH] Pengguna berganti dari '{prev_user}' ke '{user_info.get('username')}' ({user_info.get('role').upper()}).")

    def open_change_password(self):
        """Membuka dialog ubah password"""
        if not self.current_user:
            return
        ChangePasswordDialog(self.root, self.auth_manager, self.current_user)

    def require_admin_authorization(self, action_name="Tindakan Sistem", parent=None) -> bool:
        """
        Memeriksa apakah tindakan memerlukan otorisasi Supervisor / Administrator (ver6.6).
        Jika pengguna saat ini adalah Admin atau Developer, tindakan langsung diizinkan (True).
        Jika pengguna saat ini adalah Operator, menampilkan popup otorisasi admin (Four-Eyes Principle).
        """
        if not self.current_user:
            return True
        current_role = str(self.current_user.get("role", "operator")).lower()
        if current_role in ("admin", "developer"):
            return True

        target_parent = parent or self.root
        auth_ok, admin_user = prompt_admin_authorization(
            parent=target_parent,
            auth_manager=self.auth_manager,
            action_name=action_name
        )
        if auth_ok:
            op_name = self.current_user.get("username", "operator") if self.current_user else "operator"
            self.log_msg(f"[AUDIT] Tindakan '{action_name}' oleh Operator '{op_name}' disetujui & diotorisasi oleh: '{admin_user}'.")
            return True
        else:
            self.log_msg(f"[AUDIT] Tindakan '{action_name}' dibatalkan / gagal otorisasi Admin.")
            return False

    def _format_chip_text(self, text, max_len=24):
        """Memotong teks nama file/WO yang terlalu panjang agar tidak mendesak kontrol lain di baris Data Source"""
        s = str(text or "").strip()
        if len(s) > max_len:
            return s[:max_len - 3] + "..."
        return s

    # ==============================================================
    # TAB UPLOAD FILE (MANAJEMEN DATA MASTER & ANTREAN PRODUKSI v5.0)
    # ==============================================================
    def build_upload_tab(self):
        """Membangun Tab Upload File untuk manajemen antrean master dan validasi berkas"""
        # 1. Header & Deskripsi
        f_top = tk.Frame(self.tab_upload, bg="#ffffff", relief="flat", bd=0,
                         highlightthickness=1, highlightbackground="#cbd5e1", padx=12, pady=10)
        f_top.pack(fill=tk.X, pady=(0, 8))

        self.lbl_upload_hdr = tk.Label(f_top, text=tr("lbl_upload_title"), font=("Segoe UI", 11, "bold"), fg="#0f172a", bg="#ffffff")
        self.lbl_upload_hdr.pack(anchor="w")

        self.lbl_upload_sub = tk.Label(f_top, text=tr("lbl_upload_sub"),
                                       font=("Segoe UI", 8), fg="#64748b", bg="#ffffff")
        self.lbl_upload_sub.pack(anchor="w", pady=(2, 6))

        # Action Buttons
        f_actions = tk.Frame(f_top, bg="#ffffff")
        f_actions.pack(fill=tk.X, pady=(4, 0))

        self.btn_upload_files = ttk.Button(
            f_actions, text=tr("btn_select_files"), style="Primary.TButton",
            cursor="hand2", command=self.on_upload_files
        )
        self.btn_upload_files.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_upload_petani_api = tk.Button(
            f_actions,
            text=tr("btn_upload_petani_api"),
            font=("Segoe UI", 8, "bold"),
            bg="#ea580c", fg="#ffffff",
            activebackground="#c2410c", activeforeground="#ffffff",
            relief="flat", bd=0, padx=12, pady=5, cursor="hand2",
            command=self.open_petani_api_batch_dialog
        )
        self.btn_upload_petani_api.pack(side=tk.LEFT, padx=(0, 6))
        self._bind_hover(self.btn_upload_petani_api, "#ea580c", "#c2410c")

        self.btn_upload_folder = ttk.Button(
            f_actions, text=tr("btn_choose_folder"), style="Toolbar.TButton",
            cursor="hand2", command=self.on_choose_upload_folder
        )
        self.btn_upload_folder.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_upload_template = ttk.Button(
            f_actions, text=tr("btn_download_template"), style="Toolbar.TButton",
            cursor="hand2", command=self.on_download_template
        )
        self.btn_upload_template.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_rejected_history = ttk.Button(
            f_actions, text=tr("btn_rejected_history"), style="Toolbar.TButton",
            cursor="hand2", command=self.open_rejected_history_dialog
        )
        self.btn_rejected_history.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_clear_queue = ttk.Button(
            f_actions, text=tr("btn_clear_master"), style="Toolbar.TButton",
            cursor="hand2", command=self.on_clear_master_queue
        )
        self.btn_clear_queue.pack(side=tk.RIGHT)

        self.lbl_retention_badge = tk.Label(
            f_actions,
            text=f"Retensi Duplikat: {self.data_manager.get_history_retention_days()} Hari",
            font=("Segoe UI", 8, "bold"), fg="#1e40af", bg="#eff6ff",
            relief="flat", bd=0, highlightthickness=1, highlightbackground="#bfdbfe",
            padx=8, pady=4
        )
        self.lbl_retention_badge.pack(side=tk.RIGHT, padx=(0, 8))

        # 2. Filter & Counter Bar
        f_filter = tk.Frame(self.tab_upload, bg="#ffffff", relief="flat", bd=0,
                            highlightthickness=1, highlightbackground="#cbd5e1", padx=12, pady=8)
        f_filter.pack(fill=tk.X, pady=(0, 8))

        self.lbl_flt_po = tk.Label(f_filter, text=tr("lbl_filter_po"), font=("Segoe UI", 8, "bold"), fg="#334155", bg="#ffffff")
        self.lbl_flt_po.pack(side=tk.LEFT, padx=(0, 4))
        self.cb_upload_filter_po = ttk.Combobox(f_filter, state="readonly", width=14)
        self.cb_upload_filter_po.pack(side=tk.LEFT, padx=(0, 10))
        self.cb_upload_filter_po.bind("<<ComboboxSelected>>", self.on_upload_filter_changed)

        self.lbl_flt_batch = tk.Label(f_filter, text=tr("lbl_filter_batch"), font=("Segoe UI", 8, "bold"), fg="#334155", bg="#ffffff")
        self.lbl_flt_batch.pack(side=tk.LEFT, padx=(0, 4))
        self.cb_upload_filter_batch = ttk.Combobox(f_filter, state="readonly", width=14)
        self.cb_upload_filter_batch.pack(side=tk.LEFT, padx=(0, 10))
        self.cb_upload_filter_batch.bind("<<ComboboxSelected>>", self.on_upload_filter_changed)

        self.lbl_flt_status = tk.Label(f_filter, text=tr("lbl_filter_status"), font=("Segoe UI", 8, "bold"), fg="#334155", bg="#ffffff")
        self.lbl_flt_status.pack(side=tk.LEFT, padx=(0, 4))
        all_txt = "ALL" if i18n.get_lang() == "en" else "SEMUA"
        self.cb_upload_filter_status = ttk.Combobox(f_filter, values=[all_txt, "READY", "PASS", "FAILED", "UNUSED"], state="readonly", width=10)
        self.cb_upload_filter_status.set(all_txt)
        self.cb_upload_filter_status.pack(side=tk.LEFT, padx=(0, 10))
        self.cb_upload_filter_status.bind("<<ComboboxSelected>>", self.on_upload_filter_changed)

        self.btn_refresh_upload = ttk.Button(f_filter, text=tr("btn_refresh"), style="Toolbar.TButton", command=self.refresh_upload_table)
        self.btn_refresh_upload.pack(side=tk.LEFT, padx=(0, 10))

        # Counter Chip (Total Data saja sesuai UX ver5.0)
        self.lbl_upload_stat_chip = tk.Label(f_filter, text="Total Data: 0",
                                             font=("Segoe UI", 8, "bold"), fg="#0f766e", bg="#f0fdfa",
                                             highlightthickness=1, highlightbackground="#99f6e4", padx=8, pady=3)
        self.lbl_upload_stat_chip.pack(side=tk.RIGHT)

        # 3. Master Data Treeview
        card_tree = tk.Frame(self.tab_upload, bg="#ffffff", relief="flat", bd=0,
                             highlightthickness=1, highlightbackground="#cbd5e1")
        card_tree.pack(fill=tk.BOTH, expand=True)

        cols = ("id", "time", "file", "sku", "coupon", "matl", "po", "batch", "status")
        self.tree_master = ttk.Treeview(card_tree, columns=cols, show='headings', height=14)
        self.tree_master.heading("id", text=tr("col_upload_id"))
        self.tree_master.heading("time", text=tr("col_upload_time"))
        self.tree_master.heading("file", text=tr("col_upload_file"))
        self.tree_master.heading("sku", text=tr("col_upload_sku"))
        self.tree_master.heading("coupon", text=tr("col_upload_coupon"))
        self.tree_master.heading("matl", text=tr("col_upload_mat"))
        self.tree_master.heading("po", text=tr("col_upload_po"))
        self.tree_master.heading("batch", text=tr("col_upload_batch"))
        self.tree_master.heading("status", text=tr("col_upload_status"))

        self.tree_master.column("id", width=45, anchor=tk.CENTER)
        self.tree_master.column("time", width=125, anchor=tk.CENTER)
        self.tree_master.column("file", width=140)
        self.tree_master.column("sku", width=110)
        self.tree_master.column("coupon", width=160)
        self.tree_master.column("matl", width=150)
        self.tree_master.column("po", width=95, anchor=tk.CENTER)
        self.tree_master.column("batch", width=95, anchor=tk.CENTER)
        self.tree_master.column("status", width=80, anchor=tk.CENTER)

        sb_v = ttk.Scrollbar(card_tree, orient="vertical", command=self.tree_master.yview)
        self.tree_master.configure(yscrollcommand=sb_v.set)
        sb_v.pack(side=tk.RIGHT, fill=tk.Y)

        sb_h = ttk.Scrollbar(card_tree, orient="horizontal", command=self.tree_master.xview)
        self.tree_master.configure(xscrollcommand=sb_h.set)
        sb_h.pack(side=tk.BOTTOM, fill=tk.X)

        self.tree_master.pack(fill=tk.BOTH, expand=True)

        self.tree_master.tag_configure('ready', background='#ffffff', foreground='#0f172a')
        self.tree_master.tag_configure('ok', background='#f0fdf4', foreground='#166534')
        self.tree_master.tag_configure('ng', background='#fef2f2', foreground='#991b1b')
        self.tree_master.tag_configure('unused', background='#f8fafc', foreground='#94a3b8')

    def populate_upload_filter_combos(self):
        """Memperbarui daftar pilihan filter PO dan Batch di Tab Upload"""
        if not hasattr(self, 'cb_upload_filter_po') or not hasattr(self, 'cb_upload_filter_batch'):
            return
        all_lbl = "ALL" if i18n.get_lang() == "en" else "SEMUA"
        pos = self.data_manager.get_available_pos()
        cur_po = self.cb_upload_filter_po.get()
        self.cb_upload_filter_po['values'] = [all_lbl] + pos
        if cur_po in pos:
            self.cb_upload_filter_po.set(cur_po)
        else:
            self.cb_upload_filter_po.set(all_lbl)

        cur_po_filter = self.cb_upload_filter_po.get()
        po_param = None if cur_po_filter in ("SEMUA", "ALL", "") else cur_po_filter
        batches = self.data_manager.get_available_batches(po=po_param)
        cur_batch = self.cb_upload_filter_batch.get()
        self.cb_upload_filter_batch['values'] = [all_lbl] + batches
        if cur_batch in batches:
            self.cb_upload_filter_batch.set(cur_batch)
        else:
            self.cb_upload_filter_batch.set(all_lbl)

    def on_upload_filter_changed(self, event=None):
        """Handler saat filter PO, Batch, atau Status diubah di Tab Upload"""
        self.refresh_upload_table(refresh_combos=False)

    def refresh_upload_table(self, refresh_combos=True):
        """Menyegarkan data pada tabel master queue sesuai filter PO, Batch, dan Status"""
        if not hasattr(self, 'tree_master'):
            return
        flt_po = self.cb_upload_filter_po.get().strip() if hasattr(self, 'cb_upload_filter_po') else ""
        flt_batch = self.cb_upload_filter_batch.get().strip() if hasattr(self, 'cb_upload_filter_batch') else ""
        flt_st = self.cb_upload_filter_status.get().strip() if hasattr(self, 'cb_upload_filter_status') else ""

        df = self.data_manager.get_master_queue(po=flt_po, batch=flt_batch, status=flt_st)
        for it in self.tree_master.get_children():
            self.tree_master.delete(it)

        total_cnt = len(df)
        ready_cnt = 0
        ok_cnt = 0
        ng_cnt = 0
        unused_cnt = 0

        if not df.empty:
            for _, r in df.iterrows():
                st = str(r.get("Status", "READY")).strip().upper()
                if st == "READY":
                    ready_cnt += 1
                    tag = ('ready',)
                elif st in ("PASS", "OK"):
                    st = "PASS"
                    ok_cnt += 1
                    tag = ('ok',)
                elif st in ("FAILED", "FAIL", "NG", "REMOVED"):
                    st = "FAILED" if st in ("NG", "FAIL") else st
                    ng_cnt += 1
                    tag = ('ng',)
                elif st == "UNUSED":
                    unused_cnt += 1
                    tag = ('unused',)
                else:
                    tag = ()

                self.tree_master.insert("", tk.END, values=(
                    r.get("ID", "-"),
                    r.get("Upload_Time", "-"),
                    r.get("Source_File", "-"),
                    r.get("SKU", "-"),
                    r.get("Coupon", "-"),
                    r.get("Material", "-"),
                    r.get("PO", "-"),
                    r.get("Batch", "-"),
                    st
                ), tags=tag)

        # Update status badge/chip (Total Data saja sesuai UX ver5.0)
        if hasattr(self, 'lbl_upload_stat_chip'):
            self.lbl_upload_stat_chip.config(text=f"Total Data: {total_cnt}")
        if hasattr(self, 'lbl_retention_badge'):
            rd = self.data_manager.get_history_retention_days()
            txt = f"Duplicate Retention: {rd} Days" if i18n.get_lang() == "en" else f"Retensi Duplikat: {rd} Hari"
            self.lbl_retention_badge.config(text=txt)
        if refresh_combos:
            self.populate_upload_filter_combos()
            self.populate_po_batch_selectors()

    def on_upload_files(self):
        """Memilih dan mengunggah satu atau beberapa berkas Excel/CSV ke antrean master"""
        files = filedialog.askopenfilenames(
            title="Pilih Berkas Master (Excel / CSV)",
            filetypes=[("Excel & CSV", "*.xlsx *.xls *.csv"), ("All Files", "*.*")]
        )
        if files:
            summary = self.data_manager.upload_and_clean_files(list(files))
            if isinstance(summary, dict):
                summary["_source_files"] = list(files)
                live_res = self.try_live_append_rows(summary.get("valid_rows", []), source="UPLOAD")
                if live_res.get("appended_count", 0) > 0:
                    summary["_live_append_info"] = live_res
            self.show_upload_validation_dialog(summary)
            self.refresh_upload_table(refresh_combos=True)
            self.populate_po_batch_selectors()

    def open_petani_api_batch_dialog(self):
        """Membuka form daftar batch 30 hari terakhir (POST /api/printer/qr-file) & tarik kupon (POST /api/printer/coupon) - API Klien v2 (ver9.0)"""
        dlg = tk.Toplevel(self.root)
        dlg.withdraw()
        dlg.title(tr("dlg_petani_api_title"))
        dlg.resizable(False, False)
        dlg.configure(bg="#ffffff")
        dlg.transient(self.root)

        # Header industrial gelap dengan garis aksen oranye
        f_hdr = tk.Frame(dlg, bg="#1e293b", padx=18, pady=12)
        f_hdr.pack(fill=tk.X, side=tk.TOP)
        tk.Label(
            f_hdr, text=tr("dlg_petani_api_title"),
            font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#1e293b"
        ).pack(anchor="w")
        tk.Label(
            f_hdr, text=tr("dlg_petani_api_sub"),
            font=("Segoe UI", 8), fg="#cbd5e1", bg="#1e293b"
        ).pack(anchor="w", pady=(2, 0))
        tk.Frame(dlg, bg="#ea580c", height=3).pack(fill=tk.X, side=tk.TOP)

        # Footer buttons — WAJIB di-pack SEBELUM f_body agar tidak terpotong pada Windows DPI 125%/150% (ver8.4 / ver9.0)
        f_btns = tk.Frame(dlg, bg="#f8fafc", padx=16, pady=12, highlightthickness=1, highlightbackground="#e2e8f0")
        f_btns.pack(fill=tk.X, side=tk.BOTTOM)

        # Body
        f_body = tk.Frame(dlg, bg="#ffffff", padx=18, pady=12)
        f_body.pack(fill=tk.BOTH, expand=True)

        b_url_disp = self.petani_base_url.get().strip() if hasattr(self, 'petani_base_url') else "https://petani-nk.com"
        tk.Label(
            f_body,
            text=f"Endpoint: POST {b_url_disp.rstrip('/')}/api/printer/qr-file  |  POST /api/printer/coupon",
            font=("Consolas", 8), fg="#64748b", bg="#f8fafc",
            highlightthickness=1, highlightbackground="#e2e8f0",
            padx=8, pady=4, anchor="w"
        ).pack(fill=tk.X, pady=(0, 10))

        # Input Kode Batch (tetap bisa ketik manual atau otomatis terisi dari klik tabel 30 hari terakhir)
        tk.Label(
            f_body, text=tr("lbl_petani_batch_code"),
            font=("Segoe UI", 9, "bold"), fg="#0f172a", bg="#ffffff"
        ).pack(anchor="w", pady=(0, 4))

        f_in = tk.Frame(f_body, bg="#ffffff")
        f_in.pack(fill=tk.X, pady=(0, 3))

        var_batch = tk.StringVar(value="")
        ent_batch = ttk.Entry(f_in, textvariable=var_batch, font=("Segoe UI", 10))
        ent_batch.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3, padx=(0, 8))

        btn_refresh_batches = tk.Button(
            f_in, text=tr("btn_petani_refresh_batches"),
            font=("Segoe UI", 8, "bold"),
            bg="#f1f5f9", fg="#1e293b",
            activebackground="#e2e8f0", activeforeground="#0f172a",
            relief="flat", bd=0, highlightthickness=1, highlightbackground="#cbd5e1",
            padx=10, pady=4, cursor="hand2"
        )
        btn_refresh_batches.pack(side=tk.RIGHT)
        self._bind_hover(btn_refresh_batches, "#f1f5f9", "#e2e8f0")

        tk.Label(
            f_body,
            text="Contoh format: NK212-2611-0001 (maksimal 64 karakter). Ketik untuk menyaring daftar atau langsung klik baris di bawah." if i18n.get_lang() == "id"
            else "Example format: NK212-2611-0001 (max 64 chars). Type to filter list or click a row below.",
            font=("Segoe UI", 8, "italic"), fg="#64748b", bg="#ffffff"
        ).pack(anchor="w", pady=(0, 8))

        # Daftar Batch 30 Hari Terakhir (POST /api/printer/qr-file)
        tk.Label(
            f_body, text=tr("lbl_petani_recent_batches"),
            font=("Segoe UI", 8, "bold"), fg="#334155", bg="#ffffff"
        ).pack(anchor="w", pady=(0, 4))

        f_tbl = tk.Frame(f_body, bg="#ffffff", highlightthickness=1, highlightbackground="#cbd5e1")
        f_tbl.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        cols = ("batch_code", "material_code", "tanggal_generate", "total_epg")
        batch_tree = ttk.Treeview(f_tbl, columns=cols, show="headings", height=7, selectmode="browse")
        batch_tree.heading("batch_code", text=tr("col_petani_batch"))
        batch_tree.heading("material_code", text=tr("col_petani_material"))
        batch_tree.heading("tanggal_generate", text=tr("col_petani_tgl_gen"))
        batch_tree.heading("total_epg", text=tr("col_petani_total_epg"))
        batch_tree.column("batch_code", width=230, anchor="w")
        batch_tree.column("material_code", width=140, anchor="center")
        batch_tree.column("tanggal_generate", width=120, anchor="center")
        batch_tree.column("total_epg", width=100, anchor="center")

        sb_batch = ttk.Scrollbar(f_tbl, orient="vertical", command=batch_tree.yview)
        batch_tree.configure(yscrollcommand=sb_batch.set)
        batch_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb_batch.pack(side=tk.RIGHT, fill=tk.Y)

        lbl_status = tk.Label(
            f_body, text="", font=("Segoe UI", 8, "bold"),
            fg="#334155", bg="#ffffff", anchor="w", justify="left", wraplength=600
        )
        lbl_status.pack(fill=tk.X, pady=(2, 0))

        fetch_state = {"busy": False, "loading_list": False, "selecting_row": False, "all_batches": []}

        def _populate_batch_tree(filter_text=""):
            if not dlg.winfo_exists():
                return
            for iid in batch_tree.get_children():
                batch_tree.delete(iid)
            q = str(filter_text or "").strip().lower()
            for it in fetch_state["all_batches"]:
                bc = it.get("batch_code", "")
                mc = it.get("material_code", "")
                tg = it.get("tanggal_generate", "")
                te = it.get("total_epg", 0)
                if q and (q not in bc.lower() and q not in mc.lower() and q not in tg.lower()):
                    continue
                batch_tree.insert("", tk.END, values=(bc, mc, tg, te))

        def _on_tree_select(event=None):
            sel = batch_tree.selection()
            if not sel:
                return
            vals = batch_tree.item(sel[0], "values")
            if vals and vals[0]:
                fetch_state["selecting_row"] = True
                try:
                    var_batch.set(str(vals[0]))
                finally:
                    fetch_state["selecting_row"] = False

        def _on_var_batch_changed(*args):
            if fetch_state["selecting_row"] or not fetch_state["all_batches"]:
                return
            _populate_batch_tree(var_batch.get())

        var_batch.trace_add("write", _on_var_batch_changed)
        batch_tree.bind("<<TreeviewSelect>>", _on_tree_select)

        def _load_recent_batches():
            if fetch_state["loading_list"] or fetch_state["busy"]:
                return
            b_url = self.petani_base_url.get().strip() if hasattr(self, 'petani_base_url') else ""
            c_key = self.petani_printer_key.get().strip() if hasattr(self, 'petani_printer_key') else ""
            c_sec = self.petani_printer_secret.get().strip() if hasattr(self, 'petani_printer_secret') else ""
            try:
                tout = float(self.petani_timeout.get().strip())
            except Exception:
                tout = 10.0

            if not b_url or not c_key or not c_sec:
                lbl_status.config(
                    text=(
                        "Konfigurasi API Klien Petani App (Base URL, X-Client-Key, X-Client-Secret) belum lengkap. "
                        "Silakan atur di Tab Koneksi."
                        if i18n.get_lang() == "id" else
                        "Petani App Client API config (Base URL, X-Client-Key, X-Client-Secret) is incomplete. "
                        "Configure it in Connectivity tab."
                    ),
                    fg="#b45309"
                )
                return

            fetch_state["loading_list"] = True
            btn_refresh_batches.config(state="disabled")
            lbl_status.config(text=tr("msg_petani_loading_batches"), fg="#1d4ed8")

            def _worker_list():
                res = self.api_manager.fetch_petani_recent_batches(
                    base_url=b_url,
                    client_key=c_key,
                    client_secret=c_sec,
                    timeout=tout,
                )

                def _on_list_done():
                    fetch_state["loading_list"] = False
                    if not dlg.winfo_exists():
                        return
                    btn_refresh_batches.config(state="normal")
                    if not res.get("success"):
                        code = res.get("code", "ERROR")
                        msg = res.get("message", "Gagal memuat daftar batch.")
                        req_id = res.get("request_id", "")
                        req_sfx = f" [req: {req_id}]" if req_id else ""
                        lbl_status.config(text=f"[{code}] {msg}{req_sfx}", fg="#dc2626")
                        return
                    items = res.get("items", []) or []
                    fetch_state["all_batches"] = items
                    _populate_batch_tree(var_batch.get())
                    if items:
                        lbl_status.config(text=tr("msg_petani_batches_loaded", count=len(items)), fg="#15803d")
                    else:
                        lbl_status.config(text=tr("msg_petani_batches_empty"), fg="#64748b")

                self.schedule_gui_callback(_on_list_done)

            threading.Thread(target=_worker_list, daemon=True).start()

        btn_refresh_batches.config(command=_load_recent_batches)

        def _do_fetch(event=None):
            if fetch_state["busy"]:
                return
            bcode = var_batch.get().strip()
            if not bcode:
                lbl_status.config(
                    text="Pilih batch dari daftar atau masukkan kode batch terlebih dahulu." if i18n.get_lang() == "id" else "Please select a batch or enter a batch code first.",
                    fg="#dc2626"
                )
                ent_batch.focus_set()
                return

            b_url = self.petani_base_url.get().strip() if hasattr(self, 'petani_base_url') else ""
            p_key = self.petani_printer_key.get().strip() if hasattr(self, 'petani_printer_key') else ""
            p_sec = self.petani_printer_secret.get().strip() if hasattr(self, 'petani_printer_secret') else ""
            try:
                tout = float(self.petani_timeout.get().strip())
            except Exception:
                tout = 10.0

            if not b_url or not p_key or not p_sec:
                lbl_status.config(
                    text=(
                        "Konfigurasi API Klien Petani App (Base URL, X-Client-Key, X-Client-Secret) belum lengkap. "
                        "Silakan atur di Tab Koneksi."
                        if i18n.get_lang() == "id" else
                        "Petani App Client API config (Base URL, X-Client-Key, X-Client-Secret) is incomplete. "
                        "Configure it in Connectivity tab."
                    ),
                    fg="#dc2626"
                )
                return

            fetch_state["busy"] = True
            btn_fetch.config(state="disabled", text=tr("btn_petani_fetching"))
            btn_refresh_batches.config(state="disabled")
            ent_batch.config(state="disabled")
            lbl_status.config(
                text=f"Menghubungi API Klien Petani App untuk Batch {bcode}..." if i18n.get_lang() == "id"
                else f"Contacting Petani App Client API for Batch {bcode}...",
                fg="#1d4ed8"
            )

            def _worker():
                res = self.api_manager.fetch_petani_batch_coupons(
                    bcode,
                    base_url=b_url,
                    client_key=p_key,
                    client_secret=p_sec,
                    timeout=tout,
                )

                def _on_res():
                    fetch_state["busy"] = False
                    if not dlg.winfo_exists():
                        return
                    if not res.get("success"):
                        code = res.get("code", "ERROR")
                        msg = res.get("message", "Gagal mengambil data batch.")
                        req_id = res.get("request_id", "")
                        req_sfx = f" [req: {req_id}]" if req_id else ""
                        lbl_status.config(text=f"[{code}] {msg}{req_sfx}", fg="#dc2626")
                        btn_fetch.config(state="normal", text=tr("btn_petani_fetch"))
                        btn_refresh_batches.config(state="normal")
                        ent_batch.config(state="normal")
                        ent_batch.focus_set()
                        self.log_msg(f"[PETANI API ERROR] Batch {bcode}: [{code}] {msg}{req_sfx}")
                        return

                    api_data = res.get("data", {})
                    try:
                        dlg.grab_release()
                    except Exception:
                        pass
                    try:
                        dlg.destroy()
                    except Exception:
                        pass

                    summary = self.data_manager.ingest_petani_api_batch(api_data)
                    if isinstance(summary, dict):
                        live_res = self.try_live_append_rows(summary.get("valid_rows", []), source="API PETANI")
                        if live_res.get("appended_count", 0) > 0:
                            summary["_live_append_info"] = live_res
                    self.log_msg(
                        f"[PETANI API] Batch {bcode} berhasil ditarik "
                        f"(Dimuat: {summary.get('total_loaded', 0)}, Sah: {summary.get('valid_count', 0)}, "
                        f"Ditolak: {summary.get('invalid_count', 0)})."
                    )
                    self.show_upload_validation_dialog(summary)
                    self.refresh_upload_table(refresh_combos=True)
                    self.populate_po_batch_selectors()

                self.schedule_gui_callback(_on_res)

            threading.Thread(target=_worker, daemon=True).start()

        def _on_tree_double_click(event=None):
            _on_tree_select()
            if var_batch.get().strip():
                _do_fetch()

        batch_tree.bind("<Double-1>", _on_tree_double_click)

        btn_cancel = tk.Button(
            f_btns,
            text="Batal" if i18n.get_lang() == "id" else "Cancel",
            font=("Segoe UI", 9, "bold"),
            bg="#e2e8f0", fg="#334155",
            activebackground="#cbd5e1", activeforeground="#0f172a",
            relief="flat", bd=0, padx=16, pady=6, cursor="hand2",
            command=dlg.destroy
        )
        btn_cancel.pack(side=tk.LEFT)
        self._bind_hover(btn_cancel, "#e2e8f0", "#cbd5e1")

        btn_fetch = tk.Button(
            f_btns,
            text=tr("btn_petani_fetch"),
            font=("Segoe UI", 9, "bold"),
            bg="#ea580c", fg="#ffffff",
            activebackground="#c2410c", activeforeground="#ffffff",
            relief="flat", bd=0, padx=16, pady=6, cursor="hand2",
            command=_do_fetch
        )
        btn_fetch.pack(side=tk.RIGHT)
        self._bind_hover(btn_fetch, "#ea580c", "#c2410c")

        ent_batch.bind("<Return>", _do_fetch)
        dlg.ent_batch = ent_batch
        dlg.btn_fetch = btn_fetch
        dlg.btn_cancel = btn_cancel
        dlg.btn_refresh_batches = btn_refresh_batches
        dlg.batch_tree = batch_tree
        dlg.f_btns = f_btns
        dlg.lbl_status = lbl_status
        dlg.var_batch = var_batch
        dlg.load_recent_batches = _load_recent_batches
        self._auto_fit_and_center_dialog(dlg, 660, 480)
        try:
            dlg.deiconify()
            dlg.lift()
            dlg.grab_set()
            ent_batch.focus_set()
        except Exception:
            pass
        self._last_petani_api_dlg = dlg
        # Muat daftar batch 30 hari terakhir secara otomatis & non-blocking
        dlg.after(80, _load_recent_batches)

    def on_choose_upload_folder(self):
        """Memilih folder untuk memuat seluruh berkas Excel/CSV di dalamnya ke antrean master"""
        folder = filedialog.askdirectory(title="Pilih Folder Berkas Master")
        if folder:
            valid_exts = ('.xlsx', '.xls', '.csv')
            found_files = []
            for fname in os.listdir(folder):
                if fname.startswith(('~', 'temp_')):
                    continue
                ext = os.path.splitext(fname)[1].lower()
                if ext in valid_exts:
                    found_files.append(os.path.join(folder, fname))

            if found_files:
                summary = self.data_manager.upload_and_clean_files(found_files)
                if isinstance(summary, dict):
                    summary["_source_files"] = list(found_files)
                    live_res = self.try_live_append_rows(summary.get("valid_rows", []), source="UPLOAD")
                    if live_res.get("appended_count", 0) > 0:
                        summary["_live_append_info"] = live_res
                self.show_upload_validation_dialog(summary)
                self.refresh_upload_table(refresh_combos=True)
                self.populate_po_batch_selectors()
            else:
                messagebox.showinfo("Folder Kosong", "Tidak ditemukan berkas Excel/CSV di dalam folder tersebut.", parent=self.root)

    def on_download_template(self):
        """Mengunduh berkas template Excel kosong dengan kolom standar"""
        target = filedialog.asksaveasfilename(
            title="Unduh Template Excel",
            defaultextension=".xlsx",
            initialfile="Template_Master_Omega.xlsx",
            filetypes=[("Excel Files", "*.xlsx")]
        )
        if target:
            if self.data_manager.generate_excel_template(target):
                messagebox.showinfo("Sukses", f"Berkas template Excel berhasil dibuat di:\n{target}", parent=self.root)
            else:
                messagebox.showerror("Gagal", "Gagal membuat berkas template Excel.", parent=self.root)

    def on_clear_master_queue(self):
        """Menghapus data dari antrean master (sesuai filter aktif atau keseluruhan, mendukung bahasa ID/EN)"""
        flt_po = self.cb_upload_filter_po.get().strip() if hasattr(self, 'cb_upload_filter_po') else ""
        flt_batch = self.cb_upload_filter_batch.get().strip() if hasattr(self, 'cb_upload_filter_batch') else ""

        is_po_filtered = flt_po.upper() not in ("SEMUA", "ALL", "")
        is_batch_filtered = flt_batch.upper() not in ("SEMUA", "ALL", "")

        if is_po_filtered and is_batch_filtered:
            msg = f"Hapus seluruh data antrean untuk PO: {flt_po} | Batch: {flt_batch}?"
            po_arg, batch_arg = flt_po, flt_batch
        elif is_po_filtered:
            msg = f"Hapus seluruh data antrean untuk PO: {flt_po}?"
            po_arg, batch_arg = flt_po, None
        elif is_batch_filtered:
            msg = f"Hapus seluruh data antrean untuk Batch: {flt_batch}?"
            po_arg, batch_arg = None, flt_batch
        else:
            msg = "Apakah Anda yakin ingin MENGHAPUS SELURUH antrean data master?"
            po_arg, batch_arg = None, None

        if messagebox.askyesno("Konfirmasi Bersihkan Antrean", msg, parent=self.root):
            deleted = self.data_manager.clear_master_items(po=po_arg, batch=batch_arg)
            if hasattr(self.data_manager, 'clear_batch_session'):
                self.data_manager.clear_batch_session()
            messagebox.showinfo("Selesai", f"{deleted} data antrean berhasil dihapus.", parent=self.root)
            self.refresh_upload_table(refresh_combos=True)
            self.populate_po_batch_selectors()

    def show_upload_validation_dialog(self, summary: dict):
        """Menampilkan dialog ringkasan hasil validasi & cleaning berkas yang fleksibel & informatif (UX Bab 3.4 & 3.5)"""
        dlg = tk.Toplevel(self.root)
        dlg.title(tr("dlg_upload_summary_title"))
        dlg.geometry("920x600")
        dlg.minsize(760, 480)
        dlg.resizable(True, True)
        dlg.transient(self.root)
        dlg.grab_set()
        self._last_validation_dlg = dlg

        container = tk.Frame(dlg, bg="#f8fafc", padx=16, pady=16)
        container.pack(fill=tk.BOTH, expand=True)

        tk.Label(container, text=tr("dlg_upload_summary_title"), font=("Segoe UI", 12, "bold"),
                 fg="#0f172a", bg="#f8fafc").pack(anchor="w", pady=(0, 4))
        
        files_count = summary.get("files_processed", 1)
        ret_days = summary.get("retention_days", self.data_manager.get_history_retention_days())
        petani_meta = summary.get("petani_meta") if isinstance(summary, dict) else None
        if isinstance(petani_meta, dict):
            if i18n.get_lang() == "en":
                sub_text = (
                    f"Petani App API | Batch: {petani_meta.get('batch_code', '-')} | "
                    f"Allocation: {petani_meta.get('total_alokasi', 0)} | "
                    f"Unprinted: {petani_meta.get('total_belum_cetak', 0)} "
                    f"(Duplicate History Filter: {ret_days} Days):"
                )
            else:
                sub_text = (
                    f"API Petani App | Batch: {petani_meta.get('batch_code', '-')} | "
                    f"Alokasi: {petani_meta.get('total_alokasi', 0)} | "
                    f"Belum Cetak: {petani_meta.get('total_belum_cetak', 0)} "
                    f"(Filter Duplikat Riwayat: {ret_days} Hari):"
                )
        elif i18n.get_lang() == "en":
            sub_text = f"Inspection results from {files_count} file(s) loaded (Duplicate History Filter: {ret_days} Days):"
        else:
            sub_text = f"Hasil pemeriksaan dari {files_count} berkas yang dimuat (Filter Duplikat Riwayat: {ret_days} Hari):"
        tk.Label(container, text=sub_text, font=("Segoe UI", 9), fg="#64748b", bg="#f8fafc").pack(anchor="w", pady=(0, 12))

        # 3 KPI Cards: DIMUAT, SAH, TIDAK SAH
        f_cards = tk.Frame(container, bg="#f8fafc")
        f_cards.pack(fill=tk.X, pady=(0, 14))

        # Card Dimuat
        c_load = tk.Frame(f_cards, bg="#ffffff", relief="flat", highlightthickness=1, highlightbackground="#cbd5e1", padx=12, pady=10)
        c_load.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(0, 5))
        tk.Label(c_load, text=tr("card_total_loaded"), font=("Segoe UI", 8, "bold"), fg="#475569", bg="#ffffff").pack()
        tk.Label(c_load, text=str(summary.get("total_loaded", 0)), font=("Segoe UI", 20, "bold"), fg="#1e293b", bg="#ffffff").pack()

        # Card Sah
        state_counts = {
            "valid": int(summary.get("valid_count", 0)),
            "invalid": int(summary.get("invalid_count", 0)),
        }
        c_valid = tk.Frame(f_cards, bg="#f0fdf4", relief="flat", highlightthickness=1, highlightbackground="#86efac", padx=12, pady=10)
        c_valid.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(5, 5))
        tk.Label(c_valid, text=tr("card_valid_count"), font=("Segoe UI", 8, "bold"), fg="#15803d", bg="#f0fdf4").pack()
        lbl_valid_num = tk.Label(c_valid, text=str(state_counts["valid"]), font=("Segoe UI", 20, "bold"), fg="#16a34a", bg="#f0fdf4")
        lbl_valid_num.pack()

        # Card Tidak Sah
        c_invalid = tk.Frame(f_cards, bg="#fef2f2", relief="flat", highlightthickness=1, highlightbackground="#fca5a5", padx=12, pady=10)
        c_invalid.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(5, 0))
        tk.Label(c_invalid, text=tr("card_invalid_count"), font=("Segoe UI", 8, "bold"), fg="#b91c1c", bg="#fef2f2").pack()
        lbl_invalid_num = tk.Label(c_invalid, text=str(state_counts["invalid"]), font=("Segoe UI", 20, "bold"), fg="#dc2626", bg="#fef2f2")
        lbl_invalid_num.pack()

        dlg.lbl_valid_num = lbl_valid_num
        dlg.lbl_invalid_num = lbl_invalid_num

        # Banner Live Batch Append (ver7.0): tampil jika kupon valid/reuse otomatis masuk ke batch berjalan
        f_live_banner = tk.Frame(
            container, bg="#ecfdf5", relief="flat",
            highlightthickness=1, highlightbackground="#10b981", padx=12, pady=7
        )
        lbl_live_append_banner = tk.Label(
            f_live_banner, text="", font=("Segoe UI", 9, "bold"),
            fg="#065f46", bg="#ecfdf5", anchor="w", justify="left"
        )
        lbl_live_append_banner.pack(fill=tk.X)
        live_banner_state = {"count": 0, "batch": "", "total": 0, "packed": False}

        def _update_live_append_banner(live_info: dict):
            if not isinstance(live_info, dict):
                return
            add_cnt = int(live_info.get("appended_count", 0))
            if add_cnt <= 0:
                return
            live_banner_state["count"] += add_cnt
            live_banner_state["batch"] = str(live_info.get("batch", live_banner_state["batch"] or "-"))
            live_banner_state["total"] = int(live_info.get("new_total", live_banner_state["total"]))
            lbl_live_append_banner.config(
                text=tr(
                    "msg_live_append_banner",
                    count=live_banner_state["count"],
                    batch=live_banner_state["batch"],
                    total=live_banner_state["total"]
                )
            )
            if not live_banner_state["packed"]:
                f_live_banner.pack(fill=tk.X, pady=(0, 10), after=f_cards)
                live_banner_state["packed"] = True

        dlg.lbl_live_append_banner = lbl_live_append_banner
        dlg.f_live_banner = f_live_banner
        if isinstance(summary.get("_live_append_info"), dict):
            _update_live_append_banner(summary.get("_live_append_info"))

        # Tabel Baris Ditolak jika ada
        active_rejected_rows = list(summary.get("rejected_rows", []))
        archived_history_id = summary.get("_archived_history_id")
        if active_rejected_rows and not archived_history_id and hasattr(self.data_manager, "save_rejected_upload_history"):
            try:
                cur_uname = self.current_user.get("username", "system") if getattr(self, 'current_user', None) else "system"
                archived_entry = self.data_manager.save_rejected_upload_history(
                    summary,
                    username=cur_uname,
                    source_files=summary.get("_source_files")
                )
                if isinstance(archived_entry, dict) and archived_entry.get("ID"):
                    archived_history_id = archived_entry["ID"]
                    summary["_archived_history_id"] = archived_history_id
            except Exception as e_arch:
                print(f"[REJECTED HISTORY ARCHIVE ERROR] {e_arch}")
        dlg.archived_history_id = archived_history_id
        item_row_map = {}           # iid -> dict baris rejected
        reusable_iids = set()       # iid yang memenuhi syarat REUSE (khusus UNUSED)
        selected_reuse_iids = set() # iid UNUSED yang sedang dicentang
        btn_select_all_unused = None
        btn_reuse_unused = None
        btn_dl_rej = None

        if active_rejected_rows:
            f_rej_hdr = tk.Frame(container, bg="#f8fafc")
            f_rej_hdr.pack(fill=tk.X, pady=(4, 4))

            lbl_rej = tk.Label(f_rej_hdr, text=tr("lbl_rejection_list_title"), font=("Segoe UI", 9, "bold"), fg="#b91c1c", bg="#f8fafc")
            lbl_rej.pack(side=tk.LEFT, anchor="w")

            f_rej_tree = tk.Frame(container, bg="#ffffff", highlightthickness=1, highlightbackground="#fca5a5")
            f_rej_tree.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

            rej_cols = ("select", "row", "file", "coupon", "hist_status", "reason")
            tree_rej = ttk.Treeview(f_rej_tree, columns=rej_cols, show='headings', height=6)
            tree_rej.heading("select", text=tr("col_rejected_select"))
            tree_rej.heading("row", text=tr("col_rejected_row"))
            tree_rej.heading("file", text=tr("col_rejected_file"))
            tree_rej.heading("coupon", text=tr("col_upload_coupon"))
            tree_rej.heading("hist_status", text=tr("col_rejected_hist_status"))
            tree_rej.heading("reason", text=tr("col_rejected_reason"))

            tree_rej.column("select", width=55, minwidth=48, stretch=False, anchor=tk.CENTER)
            tree_rej.column("row", width=55, minwidth=45, stretch=False, anchor=tk.CENTER)
            tree_rej.column("file", width=190, minwidth=130, stretch=False)
            tree_rej.column("coupon", width=125, minwidth=95, stretch=False, anchor=tk.CENTER)
            tree_rej.column("hist_status", width=105, minwidth=85, stretch=False, anchor=tk.CENTER)
            tree_rej.column("reason", width=370, minwidth=240, stretch=True)

            tree_rej.tag_configure("hist_ok", foreground="#15803d")
            tree_rej.tag_configure("hist_ng", foreground="#dc2626")
            tree_rej.tag_configure("hist_unused", foreground="#b45309")
            tree_rej.tag_configure("hist_unused_checked", foreground="#92400e", background="#fef3c7")

            sb_rej_y = ttk.Scrollbar(f_rej_tree, orient="vertical", command=tree_rej.yview)
            sb_rej_x = ttk.Scrollbar(f_rej_tree, orient="horizontal", command=tree_rej.xview)
            tree_rej.configure(yscrollcommand=sb_rej_y.set, xscrollcommand=sb_rej_x.set)

            sb_rej_y.pack(side=tk.RIGHT, fill=tk.Y)
            sb_rej_x.pack(side=tk.BOTTOM, fill=tk.X)
            tree_rej.pack(fill=tk.BOTH, expand=True)

            # Panel Rincian Alasan Penolakan yang Fleksibel & Tidak Terpotong
            f_detail = tk.Frame(container, bg="#ffffff", relief="flat", highlightthickness=1, highlightbackground="#e2e8f0", padx=12, pady=8)
            f_detail.pack(fill=tk.X, pady=(0, 8))

            f_detail_hdr = tk.Frame(f_detail, bg="#ffffff")
            f_detail_hdr.pack(fill=tk.X, pady=(0, 4))

            lbl_detail_title = tk.Label(f_detail_hdr, text=tr("lbl_rejection_detail_title"), font=("Segoe UI", 9, "bold"), fg="#1e293b", bg="#ffffff")
            lbl_detail_title.pack(side=tk.LEFT)

            lbl_detail_meta = tk.Label(f_detail_hdr, text="", font=("Segoe UI", 9), fg="#64748b", bg="#ffffff")
            lbl_detail_meta.pack(side=tk.LEFT, padx=(10, 0))

            lbl_detail_val = tk.Label(
                f_detail,
                text=tr("lbl_rejection_detail_prompt"),
                font=("Segoe UI", 9),
                fg="#dc2626",
                bg="#ffffff",
                justify="left",
                anchor="w",
                wraplength=800
            )
            lbl_detail_val.pack(fill=tk.X, anchor="w")

            def _on_row_select(event=None):
                sel = tree_rej.selection()
                if not sel:
                    return
                vals = tree_rej.item(sel[0]).get("values", [])
                if len(vals) >= 6:
                    row_num, file_name, coupon_code, hist_status, reason_txt = vals[1], vals[2], vals[3], vals[4], vals[5]
                elif len(vals) == 5:
                    row_num, file_name, coupon_code, hist_status, reason_txt = vals[0], vals[1], vals[2], vals[3], vals[4]
                elif len(vals) == 4:
                    row_num, file_name, coupon_code, reason_txt = vals[0], vals[1], vals[2], vals[3]
                    hist_status = "-"
                else:
                    return

                if i18n.get_lang() == "en":
                    meta_txt = f"Row #{row_num}  |  File: {file_name}  |  Coupon: {coupon_code}  |  History: {hist_status}"
                else:
                    meta_txt = f"Baris #{row_num}  |  Berkas: {file_name}  |  Kupon: {coupon_code}  |  Riwayat: {hist_status}"
                lbl_detail_meta.config(text=meta_txt)
                lbl_detail_val.config(text=str(reason_txt), fg="#b91c1c", font=("Segoe UI", 9, "bold"))

            def _refresh_reuse_controls():
                total_unused = len(reusable_iids)
                sel_cnt = len(selected_reuse_iids)
                if btn_select_all_unused is not None:
                    if total_unused > 0:
                        if sel_cnt == total_unused:
                            btn_select_all_unused.config(
                                text=tr("btn_deselect_all_unused", count=total_unused),
                                state="normal",
                                bg="#fef3c7", fg="#92400e"
                            )
                        else:
                            btn_select_all_unused.config(
                                text=tr("btn_select_all_unused", count=total_unused),
                                state="normal",
                                bg="#ffffff", fg="#b45309"
                            )
                    else:
                        btn_select_all_unused.config(
                            text=tr("btn_select_all_unused", count=0),
                            state="disabled",
                            bg="#f1f5f9", fg="#94a3b8"
                        )
                if btn_reuse_unused is not None:
                    btn_reuse_unused.config(text=tr("btn_reuse_unused", count=sel_cnt))
                    if sel_cnt > 0:
                        btn_reuse_unused.config(state="normal", bg="#d97706", fg="#ffffff")
                    else:
                        btn_reuse_unused.config(state="disabled", bg="#cbd5e1", fg="#64748b")
                if btn_dl_rej is not None:
                    btn_dl_rej.config(state="normal" if active_rejected_rows else "disabled")

            def _toggle_iid_reuse(iid):
                if iid not in reusable_iids:
                    return False
                if iid in selected_reuse_iids:
                    selected_reuse_iids.remove(iid)
                    tree_rej.set(iid, "select", "[ ]")
                    tree_rej.item(iid, tags=("hist_unused",))
                else:
                    selected_reuse_iids.add(iid)
                    tree_rej.set(iid, "select", "[X]")
                    tree_rej.item(iid, tags=("hist_unused_checked",))
                _refresh_reuse_controls()
                return True

            def _toggle_select_all_unused():
                if not reusable_iids:
                    return
                if len(selected_reuse_iids) == len(reusable_iids):
                    for iid in list(reusable_iids):
                        selected_reuse_iids.discard(iid)
                        tree_rej.set(iid, "select", "[ ]")
                        tree_rej.item(iid, tags=("hist_unused",))
                else:
                    for iid in list(reusable_iids):
                        selected_reuse_iids.add(iid)
                        tree_rej.set(iid, "select", "[X]")
                        tree_rej.item(iid, tags=("hist_unused_checked",))
                _refresh_reuse_controls()

            def _on_tree_click(event):
                col = tree_rej.identify_column(event.x)
                iid = tree_rej.identify_row(event.y)
                if col == "#1" and iid in reusable_iids:
                    _toggle_iid_reuse(iid)

            def _on_tree_double_click(event):
                iid = tree_rej.identify_row(event.y)
                if iid in reusable_iids:
                    _toggle_iid_reuse(iid)

            def _on_tree_space(event):
                sel = tree_rej.selection()
                for iid in sel:
                    if iid in reusable_iids:
                        _toggle_iid_reuse(iid)

            tree_rej.bind("<<TreeviewSelect>>", _on_row_select)
            tree_rej.bind("<Button-1>", _on_tree_click)
            tree_rej.bind("<Double-1>", _on_tree_double_click)
            tree_rej.bind("<space>", _on_tree_space)

            for r in active_rejected_rows:
                h_st = str(r.get("History_Status", r.get("Status", "-"))).strip().upper()
                if not h_st or h_st == "NAN":
                    h_st = "-"
                elif h_st == "OK":
                    h_st = "PASS"
                elif h_st in ("NG", "FAIL"):
                    h_st = "FAILED"

                is_reusable = (h_st == "UNUSED") and bool(r.get("Reusable", True))
                sel_mark = "[ ]" if is_reusable else "-"

                tag = ""
                if h_st == "PASS":
                    tag = "hist_ok"
                elif h_st in ("FAILED", "FAIL", "REMOVED"):
                    tag = "hist_ng"
                elif h_st == "UNUSED":
                    tag = "hist_unused"

                iid = tree_rej.insert("", "end", values=(
                    sel_mark,
                    r.get("Row", "-"),
                    r.get("File", "-"),
                    r.get("Coupon", "-"),
                    h_st,
                    r.get("Reason", "-")
                ), tags=(tag,) if tag else ())
                item_row_map[iid] = r
                if is_reusable:
                    reusable_iids.add(iid)

            if reusable_iids:
                btn_select_all_unused = tk.Button(
                    f_rej_hdr,
                    text=tr("btn_select_all_unused", count=len(reusable_iids)),
                    font=("Segoe UI", 8, "bold"),
                    fg="#b45309", bg="#ffffff",
                    activebackground="#fef3c7", activeforeground="#92400e",
                    relief="flat", highlightthickness=1, highlightbackground="#f59e0b",
                    padx=10, pady=2, cursor="hand2",
                    command=_toggle_select_all_unused
                )
                btn_select_all_unused.pack(side=tk.RIGHT)

            # Pilih baris pertama secara default agar rincian langsung terlihat
            children = tree_rej.get_children()
            if children:
                tree_rej.selection_set(children[0])
                tree_rej.focus(children[0])
                _on_row_select()

            # Responsif terhadap perubahan ukuran dialog
            def _on_dlg_configure(event=None):
                if event and event.widget == dlg:
                    new_w = max(500, dlg.winfo_width() - 60)
                    lbl_detail_val.config(wraplength=new_w)
            dlg.bind("<Configure>", _on_dlg_configure)

            # Simpan referensi widget & aksi untuk kemudahan pengetesan unit test
            dlg.tree_rej = tree_rej
            dlg.lbl_detail_val = lbl_detail_val
            dlg.lbl_detail_meta = lbl_detail_meta
            dlg.reusable_iids = reusable_iids
            dlg.selected_reuse_iids = selected_reuse_iids
            dlg.toggle_iid_reuse = _toggle_iid_reuse
            dlg.toggle_select_all_unused = _toggle_select_all_unused
            dlg.btn_select_all_unused = btn_select_all_unused

        # Bottom Buttons
        f_bot = tk.Frame(container, bg="#f8fafc")
        f_bot.pack(fill=tk.X, pady=(4, 0))

        if active_rejected_rows:
            def _export_csv():
                if not active_rejected_rows:
                    return
                fp = filedialog.asksaveasfilename(
                    parent=dlg,
                    title="Simpan CSV Baris Ditolak" if i18n.get_lang() == "id" else "Save Rejected Rows CSV",
                    defaultextension=".csv",
                    initialfile="Baris_Ditolak_Omega.csv",
                    filetypes=[("CSV Files", "*.csv")]
                )
                if fp:
                    if self.data_manager.export_rejected_rows_csv(active_rejected_rows, fp):
                        msg = f"Daftar baris ditolak berhasil disimpan ke:\n{fp}" if i18n.get_lang() == "id" else f"Rejected rows list saved to:\n{fp}"
                        title_done = "Sukses" if i18n.get_lang() == "id" else "Success"
                        messagebox.showinfo(title_done, msg, parent=dlg)

            btn_dl_rej = ttk.Button(f_bot, text=tr("btn_export_rejected_csv"), style="Toolbar.TButton", command=_export_csv)
            btn_dl_rej.pack(side=tk.LEFT)

            def _execute_reuse_selected():
                if not selected_reuse_iids:
                    return False
                sel_iids_snapshot = [iid for iid in tree_rej.get_children() if iid in selected_reuse_iids]
                sel_rows = [item_row_map[iid] for iid in sel_iids_snapshot if iid in item_row_map]
                if not sel_rows:
                    return False

                # 1. Konfirmasi eksplisit apakah kupon UNUSED benar-benar ingin di-REUSE
                ans = messagebox.askyesno(
                    tr("confirm_reuse_title"),
                    tr("confirm_reuse_body", count=len(sel_rows)),
                    parent=dlg
                )
                if not ans:
                    return False

                # 2. Otorisasi Admin / Developer (mengikuti aturan ver6.6: Operator wajib input kredensial Admin/Developer)
                if not self.require_admin_authorization(f"REUSE {len(sel_rows)} Kupon UNUSED", parent=dlg):
                    return False

                # 3. Eksekusi lepas history UNUSED & masukkan langsung ke master_queue.csv sebagai READY
                res_reuse = self.data_manager.reuse_unused_coupons(sel_rows)
                reused_cnt = int(res_reuse.get("reused_count", 0))
                reused_set = set(res_reuse.get("reused_coupons", []))

                if reused_cnt > 0:
                    batches_used = sorted(set(str(r.get("Batch", "-")) for r in sel_rows if str(r.get("Coupon", "")).strip() in reused_set))
                    cur_uname = self.current_user.get("username", "unknown") if getattr(self, 'current_user', None) else "unknown"
                    self.log_msg(
                        f"[AUDIT REUSE] {reused_cnt} kupon UNUSED dilepas dari kunci riwayat & dimasukkan ke antrean master "
                        f"(Batch: {', '.join(batches_used)}, User sesi: '{cur_uname}')."
                    )

                    # Kumpulkan objek baris yang berhasil di-REUSE sebelum dihapus dari item_row_map
                    reused_row_objs = []
                    # Hapus baris yang berhasil di-REUSE dari tree & active_rejected_rows
                    for iid in sel_iids_snapshot:
                        row_obj = item_row_map.get(iid)
                        if row_obj and str(row_obj.get("Coupon", "")).strip() in reused_set:
                            reused_row_objs.append(dict(row_obj))
                            try:
                                tree_rej.delete(iid)
                            except Exception:
                                pass
                            reusable_iids.discard(iid)
                            selected_reuse_iids.discard(iid)
                            item_row_map.pop(iid, None)
                            if row_obj in active_rejected_rows:
                                active_rejected_rows.remove(row_obj)

                    # Live Append otomatis jika kupon REUSE memiliki Batch sama dengan batch yang sedang berjalan (ver7.0)
                    reuse_live_res = self.try_live_append_rows(reused_row_objs, source="REUSE UNUSED")
                    if reuse_live_res.get("appended_count", 0) > 0:
                        _update_live_append_banner(reuse_live_res)

                    # Perbarui KPI Cards di dialog secara live
                    state_counts["valid"] += reused_cnt
                    state_counts["invalid"] = max(0, state_counts["invalid"] - reused_cnt)
                    lbl_valid_num.config(text=str(state_counts["valid"]))
                    lbl_invalid_num.config(text=str(state_counts["invalid"]))
                    _refresh_reuse_controls()

                    # Sinkronkan arsip riwayat invalid di disk setelah REUSE
                    if archived_history_id and hasattr(self.data_manager, "update_rejected_upload_history_after_reuse"):
                        try:
                            self.data_manager.update_rejected_upload_history_after_reuse(
                                archived_history_id,
                                active_rejected_rows,
                                state_counts["valid"],
                                reused_cnt
                            )
                        except Exception as e_upd_arch:
                            print(f"[REJECTED HISTORY UPDATE ERROR] {e_upd_arch}")

                    # Perbarui seleksi detail panel
                    rem_children = tree_rej.get_children()
                    if rem_children:
                        tree_rej.selection_set(rem_children[0])
                        tree_rej.focus(rem_children[0])
                        _on_row_select()
                    else:
                        lbl_detail_meta.config(text="")
                        lbl_detail_val.config(text=tr("msg_upload_success"), fg="#15803d", font=("Segoe UI", 9, "bold"))

                    # Refresh tabel File Upload & selector Print QR
                    try:
                        self.refresh_upload_table(refresh_combos=True)
                        self.populate_po_batch_selectors()
                    except Exception:
                        pass

                    reuse_msg = tr("msg_reuse_success_body", count=reused_cnt)
                    if reuse_live_res.get("appended_count", 0) > 0:
                        reuse_msg += tr(
                            "msg_reuse_live_append_suffix",
                            count=reuse_live_res["appended_count"],
                            batch=reuse_live_res["batch"],
                            total=reuse_live_res["new_total"]
                        )
                    messagebox.showinfo(
                        tr("msg_reuse_success_title"),
                        reuse_msg,
                        parent=dlg
                    )
                    return True
                return False

            if reusable_iids:
                btn_reuse_unused = tk.Button(
                    f_bot,
                    text=tr("btn_reuse_unused", count=0),
                    font=("Segoe UI", 9, "bold"),
                    fg="#64748b", bg="#cbd5e1",
                    activebackground="#b45309", activeforeground="#ffffff",
                    relief="flat", padx=14, pady=5, cursor="hand2",
                    state="disabled",
                    command=_execute_reuse_selected
                )
                dlg.btn_reuse_unused = btn_reuse_unused
                dlg.execute_reuse_selected = _execute_reuse_selected
                _refresh_reuse_controls()

        def _on_dlg_close():
            if active_rejected_rows:
                if not self.require_admin_authorization("Tutup Ringkasan Penolakan Data Master", parent=dlg):
                    return
            try:
                dlg.grab_release()
            except Exception:
                pass
            dlg.destroy()

        dlg.protocol("WM_DELETE_WINDOW", _on_dlg_close)
        btn_ok = ttk.Button(f_bot, text="OK", style="Primary.TButton", width=12, command=_on_dlg_close)
        btn_ok.pack(side=tk.RIGHT)
        if btn_reuse_unused is not None:
            btn_reuse_unused.pack(side=tk.RIGHT, padx=(0, 8))
        dlg.btn_ok = btn_ok

    def open_rejected_history_dialog(self):
        """
        Membuka jendela Riwayat Upload Data Invalid (Opsi A - ver6.9):
        Mode Read-Only + Download Rejected CSV, otomatis mengikuti data retention period.
        """
        dlg = tk.Toplevel(self.root)
        dlg.title(tr("dlg_rejected_history_title"))
        dlg.geometry("980x650")
        dlg.minsize(820, 520)
        dlg.resizable(True, True)
        dlg.transient(self.root)
        dlg.grab_set()
        self._last_rejected_history_dlg = dlg

        container = tk.Frame(dlg, bg="#f8fafc", padx=16, pady=14)
        container.pack(fill=tk.BOTH, expand=True)

        ret_days = self.data_manager.get_history_retention_days()
        tk.Label(
            container, text=tr("dlg_rejected_history_title"),
            font=("Segoe UI", 12, "bold"), fg="#0f172a", bg="#f8fafc"
        ).pack(anchor="w", pady=(0, 2))
        tk.Label(
            container, text=tr("dlg_rejected_history_sub", days=ret_days),
            font=("Segoe UI", 9), fg="#64748b", bg="#f8fafc"
        ).pack(anchor="w", pady=(0, 10))

        # Search Bar (Cari Nama File / Kode Kupon)
        f_search = tk.Frame(
            container, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", padx=10, pady=7
        )
        f_search.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            f_search, text=tr("lbl_rej_search"),
            font=("Segoe UI", 8, "bold"), fg="#334155", bg="#ffffff"
        ).pack(side=tk.LEFT, padx=(0, 6))

        search_var = tk.StringVar(value="")
        all_source_files = []

        def _refresh_known_files(all_sessions):
            all_source_files.clear()
            seen = set()
            for rec in all_sessions:
                raw_files = str(rec.get("Source_Files", "")).strip()
                if not raw_files or raw_files == "-":
                    continue
                for part in raw_files.split(","):
                    fn = part.strip()
                    if fn and fn != "-" and fn not in seen:
                        seen.add(fn)
                        all_source_files.append(fn)
            entry_search["values"] = list(all_source_files)

        def _on_search_postcommand():
            typed = search_var.get().strip().lower()
            if not typed or any(f.lower() == typed for f in all_source_files):
                entry_search["values"] = list(all_source_files)
            else:
                matched = [f for f in all_source_files if typed in f.lower()]
                entry_search["values"] = matched if matched else list(all_source_files)

        def _on_search_keyrelease(event=None):
            if event is not None:
                ks = getattr(event, "keysym", "")
                if ks in ("Up", "Down", "Left", "Right", "Home", "End", "Return", "KP_Enter", "Tab", "Escape"):
                    return
            typed = search_var.get().strip().lower()
            if not typed:
                entry_search["values"] = list(all_source_files)
            else:
                matched = [f for f in all_source_files if typed in f.lower()]
                entry_search["values"] = matched

        entry_search = ttk.Combobox(
            f_search, textvariable=search_var, state="normal", width=42,
            postcommand=_on_search_postcommand
        )
        entry_search.pack(side=tk.LEFT, padx=(0, 6))

        lbl_session_count = tk.Label(
            f_search, text="", font=("Segoe UI", 8, "bold"),
            fg="#0f766e", bg="#f0fdfa",
            highlightthickness=1, highlightbackground="#99f6e4", padx=8, pady=2
        )
        lbl_session_count.pack(side=tk.RIGHT)

        # Panel Atas: Daftar Sesi Upload Invalid
        tk.Label(
            container, text=tr("lbl_rej_sessions"),
            font=("Segoe UI", 9, "bold"), fg="#0f172a", bg="#f8fafc"
        ).pack(anchor="w", pady=(0, 4))

        f_sess = tk.Frame(
            container, bg="#ffffff", relief="flat",
            highlightthickness=1, highlightbackground="#cbd5e1"
        )
        f_sess.pack(fill=tk.BOTH, expand=False, pady=(0, 8))

        sess_cols = ("time", "user", "files", "loaded", "valid", "invalid", "reused")
        tree_sessions = ttk.Treeview(f_sess, columns=sess_cols, show="headings", height=5)
        tree_sessions.heading("time", text=tr("col_rej_hist_time"))
        tree_sessions.heading("user", text=tr("col_rej_hist_user"))
        tree_sessions.heading("files", text=tr("col_rej_hist_files"))
        tree_sessions.heading("loaded", text=tr("col_rej_hist_loaded"))
        tree_sessions.heading("valid", text=tr("col_rej_hist_valid"))
        tree_sessions.heading("invalid", text=tr("col_rej_hist_invalid"))
        tree_sessions.heading("reused", text=tr("col_rej_hist_reused"))

        tree_sessions.column("time", width=140, minwidth=120, anchor=tk.CENTER, stretch=False)
        tree_sessions.column("user", width=95, minwidth=80, anchor=tk.CENTER, stretch=False)
        tree_sessions.column("files", width=360, minwidth=180, anchor=tk.W, stretch=True)
        tree_sessions.column("loaded", width=70, minwidth=55, anchor=tk.CENTER, stretch=False)
        tree_sessions.column("valid", width=70, minwidth=55, anchor=tk.CENTER, stretch=False)
        tree_sessions.column("invalid", width=70, minwidth=55, anchor=tk.CENTER, stretch=False)
        tree_sessions.column("reused", width=70, minwidth=55, anchor=tk.CENTER, stretch=False)

        sb_sess_y = ttk.Scrollbar(f_sess, orient="vertical", command=tree_sessions.yview)
        tree_sessions.configure(yscrollcommand=sb_sess_y.set)
        sb_sess_y.pack(side=tk.RIGHT, fill=tk.Y)
        tree_sessions.pack(fill=tk.BOTH, expand=True)

        # Pack footer & detail reason box terlebih dahulu di bawah agar tidak pernah terpotong
        f_bot = tk.Frame(container, bg="#f8fafc")
        f_bot.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))

        f_reason = tk.Frame(
            container, bg="#ffffff", relief="flat",
            highlightthickness=1, highlightbackground="#cbd5e1", padx=12, pady=8
        )
        f_reason.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))

        f_reason_hdr = tk.Frame(f_reason, bg="#ffffff")
        f_reason_hdr.pack(fill=tk.X, pady=(0, 3))
        tk.Label(
            f_reason_hdr, text=tr("lbl_rejection_detail_title"),
            font=("Segoe UI", 9, "bold"), fg="#0f172a", bg="#ffffff"
        ).pack(side=tk.LEFT)
        lbl_reason_meta = tk.Label(
            f_reason_hdr, text="", font=("Segoe UI", 9), fg="#64748b", bg="#ffffff"
        )
        lbl_reason_meta.pack(side=tk.LEFT, padx=(10, 0))

        lbl_reason_val = tk.Label(
            f_reason, text=tr("lbl_rejection_detail_prompt"),
            font=("Segoe UI", 9), fg="#64748b", bg="#ffffff",
            justify="left", anchor="w", wraplength=900
        )
        lbl_reason_val.pack(fill=tk.X, anchor="w")

        # Panel Tengah-Bawah: Detail Baris Invalid (Read-Only, mengisi ruang tersisa)
        f_det_hdr = tk.Frame(container, bg="#f8fafc")
        f_det_hdr.pack(fill=tk.X, pady=(0, 4))
        tk.Label(
            f_det_hdr, text=tr("lbl_rej_details_tbl"),
            font=("Segoe UI", 9, "bold"), fg="#b91c1c", bg="#f8fafc"
        ).pack(side=tk.LEFT)
        lbl_detail_count = tk.Label(
            f_det_hdr, text="", font=("Segoe UI", 8), fg="#64748b", bg="#f8fafc"
        )
        lbl_detail_count.pack(side=tk.RIGHT)

        f_det_tbl = tk.Frame(
            container, bg="#ffffff", relief="flat",
            highlightthickness=1, highlightbackground="#fca5a5"
        )
        f_det_tbl.pack(fill=tk.BOTH, expand=True)

        det_cols = ("row", "file", "coupon", "hist_status", "reason")
        tree_detail = ttk.Treeview(f_det_tbl, columns=det_cols, show="headings", height=6)
        tree_detail.heading("row", text=tr("col_rejected_row"))
        tree_detail.heading("file", text=tr("col_rejected_file"))
        tree_detail.heading("coupon", text=tr("col_upload_coupon"))
        tree_detail.heading("hist_status", text=tr("col_rejected_hist_status"))
        tree_detail.heading("reason", text=tr("col_rejected_reason"))

        tree_detail.column("row", width=55, minwidth=45, anchor=tk.CENTER, stretch=False)
        tree_detail.column("file", width=190, minwidth=120, anchor=tk.W, stretch=False)
        tree_detail.column("coupon", width=130, minwidth=100, anchor=tk.CENTER, stretch=False)
        tree_detail.column("hist_status", width=105, minwidth=85, anchor=tk.CENTER, stretch=False)
        tree_detail.column("reason", width=440, minwidth=240, anchor=tk.W, stretch=True)

        tree_detail.tag_configure("hist_ok", foreground="#15803d")
        tree_detail.tag_configure("hist_ng", foreground="#dc2626")
        tree_detail.tag_configure("hist_unused", foreground="#b45309")

        sb_det_y = ttk.Scrollbar(f_det_tbl, orient="vertical", command=tree_detail.yview)
        sb_det_x = ttk.Scrollbar(f_det_tbl, orient="horizontal", command=tree_detail.xview)
        tree_detail.configure(yscrollcommand=sb_det_y.set, xscrollcommand=sb_det_x.set)
        sb_det_y.pack(side=tk.RIGHT, fill=tk.Y)
        sb_det_x.pack(side=tk.BOTTOM, fill=tk.X)
        tree_detail.pack(fill=tk.BOTH, expand=True)

        session_map = {}      # tree_sessions iid -> session record dict
        current_rows = []     # full rows of selected session
        selected_session = {"rec": None}

        def _on_detail_select(event=None):
            sel = tree_detail.selection()
            if not sel:
                return
            vals = tree_detail.item(sel[0]).get("values", [])
            if len(vals) < 5:
                return
            row_num, file_name, coupon_code, hist_status, reason_txt = vals[:5]
            if i18n.get_lang() == "en":
                meta_txt = f"Row #{row_num}  |  File: {file_name}  |  Coupon: {coupon_code}  |  History: {hist_status}"
            else:
                meta_txt = f"Baris #{row_num}  |  Berkas: {file_name}  |  Kupon: {coupon_code}  |  Riwayat: {hist_status}"
            lbl_reason_meta.config(text=meta_txt)
            lbl_reason_val.config(text=str(reason_txt), fg="#b91c1c", font=("Segoe UI", 9, "bold"))

        def _render_session_detail(sess_rec):
            selected_session["rec"] = sess_rec
            current_rows.clear()
            for it in tree_detail.get_children():
                tree_detail.delete(it)
            lbl_reason_meta.config(text="")

            if not sess_rec:
                lbl_detail_count.config(text="")
                lbl_reason_val.config(text=tr("msg_rej_hist_empty", days=ret_days), fg="#64748b", font=("Segoe UI", 9))
                btn_download_csv.config(state="disabled")
                return

            rows = self.data_manager.load_rejected_upload_rows(sess_rec.get("CSV_Path") or sess_rec.get("CSV_File", ""))
            current_rows.extend(rows)

            if not rows:
                lbl_detail_count.config(text="0 baris" if i18n.get_lang() == "id" else "0 rows")
                lbl_reason_val.config(text=tr("msg_rej_hist_all_reused"), fg="#15803d", font=("Segoe UI", 9, "bold"))
                btn_download_csv.config(state="disabled")
                return

            # Jika query pencarian cocok di level kupon/alasan, tampilkan baris yang cocok terlebih dahulu
            q = search_var.get().strip().lower()
            rows_to_show = rows
            if q:
                header_haystack = " ".join([
                    str(sess_rec.get("Timestamp", "")),
                    str(sess_rec.get("User", "")),
                    str(sess_rec.get("Source_Files", "")),
                ]).lower()
                if q not in header_haystack:
                    matched_rows = [
                        r for r in rows
                        if q in str(r.get("Coupon", "")).lower()
                        or q in str(r.get("File", "")).lower()
                        or q in str(r.get("Batch", "")).lower()
                        or q in str(r.get("PO", "")).lower()
                        or q in str(r.get("Reason", "")).lower()
                    ]
                    if matched_rows:
                        rows_to_show = matched_rows

            for r in rows_to_show:
                h_st = str(r.get("History_Status", r.get("Status", "-"))).strip().upper()
                if not h_st or h_st == "NAN":
                    h_st = "-"
                elif h_st == "OK":
                    h_st = "PASS"
                elif h_st in ("NG", "FAIL"):
                    h_st = "FAILED"

                tag = ""
                if h_st == "PASS":
                    tag = "hist_ok"
                elif h_st in ("FAILED", "FAIL", "REMOVED"):
                    tag = "hist_ng"
                elif h_st == "UNUSED":
                    tag = "hist_unused"

                tree_detail.insert("", "end", values=(
                    r.get("Row", "-"),
                    r.get("File", "-"),
                    r.get("Coupon", "-"),
                    h_st,
                    r.get("Reason", "-")
                ), tags=(tag,) if tag else ())

            if len(rows_to_show) != len(rows):
                cnt_txt = f"Menampilkan {len(rows_to_show)} / {len(rows)} baris" if i18n.get_lang() == "id" else f"Showing {len(rows_to_show)} / {len(rows)} rows"
            else:
                cnt_txt = f"{len(rows)} baris" if i18n.get_lang() == "id" else f"{len(rows)} rows"
            lbl_detail_count.config(text=cnt_txt)
            btn_download_csv.config(state="normal")

            det_children = tree_detail.get_children()
            if det_children:
                tree_detail.selection_set(det_children[0])
                tree_detail.focus(det_children[0])
                _on_detail_select()

        def _on_session_select(event=None):
            sel = tree_sessions.selection()
            if not sel:
                _render_session_detail(None)
                return
            _render_session_detail(session_map.get(sel[0]))

        def _load_sessions(event=None, refresh_files_dropdown=False):
            session_map.clear()
            for it in tree_sessions.get_children():
                tree_sessions.delete(it)

            q = search_var.get().strip()
            if refresh_files_dropdown or not all_source_files:
                all_sessions_raw = self.data_manager.get_rejected_upload_history(search_query="")
                _refresh_known_files(all_sessions_raw)
                sessions = all_sessions_raw if not q else self.data_manager.get_rejected_upload_history(search_query=q)
            else:
                sessions = self.data_manager.get_rejected_upload_history(search_query=q)
            sess_lbl = f"Total Sesi: {len(sessions)}" if i18n.get_lang() == "id" else f"Total Sessions: {len(sessions)}"
            lbl_session_count.config(text=sess_lbl)

            for rec in sessions:
                iid = tree_sessions.insert("", "end", values=(
                    rec.get("Timestamp", "-"),
                    rec.get("User", "-"),
                    rec.get("Source_Files", "-"),
                    rec.get("Loaded", "0"),
                    rec.get("Valid", "0"),
                    rec.get("Invalid", "0"),
                    rec.get("Reused", "0"),
                ))
                session_map[iid] = rec

            children = tree_sessions.get_children()
            if children:
                tree_sessions.selection_set(children[0])
                tree_sessions.focus(children[0])
                _on_session_select()
            else:
                _render_session_detail(None)

        def _reset_search():
            search_var.set("")
            _load_sessions(refresh_files_dropdown=True)

        def _export_selected_csv(target_path=None):
            if not current_rows:
                return False
            sess = selected_session.get("rec") or {}
            default_fn = os.path.basename(str(sess.get("CSV_File", "")).strip()) or "Baris_Ditolak_Omega.csv"
            fp = target_path
            if not fp:
                fp = filedialog.asksaveasfilename(
                    parent=dlg,
                    title="Simpan CSV Baris Ditolak" if i18n.get_lang() == "id" else "Save Rejected Rows CSV",
                    defaultextension=".csv",
                    initialfile=default_fn,
                    filetypes=[("CSV Files", "*.csv")]
                )
            if not fp:
                return False
            if self.data_manager.export_rejected_rows_csv(current_rows, fp):
                if not target_path:
                    msg = f"Daftar baris ditolak berhasil disimpan ke:\n{fp}" if i18n.get_lang() == "id" else f"Rejected rows list saved to:\n{fp}"
                    title_done = "Sukses" if i18n.get_lang() == "id" else "Success"
                    messagebox.showinfo(title_done, msg, parent=dlg)
                return True
            return False

        btn_search = ttk.Button(f_search, text=tr("btn_rej_search"), style="Toolbar.TButton", command=_load_sessions)
        btn_search.pack(side=tk.LEFT, padx=(0, 4))
        btn_reset = ttk.Button(f_search, text=tr("btn_rej_clear_search"), style="Toolbar.TButton", command=_reset_search)
        btn_reset.pack(side=tk.LEFT)
        entry_search.bind("<Return>", _load_sessions)
        entry_search.bind("<<ComboboxSelected>>", _load_sessions)
        entry_search.bind("<KeyRelease>", _on_search_keyrelease)

        btn_download_csv = ttk.Button(
            f_bot, text=tr("btn_export_rejected_csv"),
            style="Toolbar.TButton", state="disabled", command=_export_selected_csv
        )
        btn_download_csv.pack(side=tk.LEFT)

        def _close_dlg():
            try:
                dlg.grab_release()
            except Exception:
                pass
            dlg.destroy()

        btn_close = ttk.Button(f_bot, text=tr("btn_close"), style="Primary.TButton", width=12, command=_close_dlg)
        btn_close.pack(side=tk.RIGHT)
        dlg.protocol("WM_DELETE_WINDOW", _close_dlg)

        tree_sessions.bind("<<TreeviewSelect>>", _on_session_select)
        tree_detail.bind("<<TreeviewSelect>>", _on_detail_select)

        def _on_cfg(event=None):
            if event and event.widget == dlg:
                lbl_reason_val.config(wraplength=max(500, dlg.winfo_width() - 60))
        dlg.bind("<Configure>", _on_cfg)

        # Expose referensi untuk unit test
        dlg.tree_sessions = tree_sessions
        dlg.tree_detail = tree_detail
        dlg.entry_search = entry_search
        dlg.search_var = search_var
        dlg.btn_download_csv = btn_download_csv
        dlg.btn_close = btn_close
        dlg.load_sessions = _load_sessions
        dlg.export_selected_csv = _export_selected_csv
        dlg.lbl_reason_val = lbl_reason_val
        dlg.on_search_keyrelease = _on_search_keyrelease
        dlg.on_search_postcommand = _on_search_postcommand

        _load_sessions(refresh_files_dropdown=True)

    # ==============================================================
    # HELPER METODE SELEKSI PO & BATCH UNTUK TAB PRINT QR (ver5.0 / ver6.9)
    # ==============================================================
    def _is_batch_selector_locked(self) -> bool:
        """Mengembalikan True jika batch sedang berjalan (RUNNING/PAUSED/FINALISASI) atau sudah dikirim/diinisialisasi."""
        if getattr(self, 'is_printing', False) or getattr(self, 'is_spooling', False):
            return True
        if getattr(self, 'batch_initialized', False):
            return True
        if getattr(self, 'active_sys_status', '') in ('RUNNING', 'PAUSED', 'DIJEDA', 'FINALISASI'):
            return True
        return False

    def _apply_batch_selector_lock(self):
        """Membekukan seluruh kontrol selektor PO, Batch, Refresh, dan tombol Kirim Batch saat mode berjalan."""
        if hasattr(self, 'cb_active_po'):
            self.cb_active_po.config(state="disabled")
        if hasattr(self, 'cb_active_batch'):
            self.cb_active_batch.config(state="disabled")
        if hasattr(self, 'btn_refresh_po_batch'):
            self.btn_refresh_po_batch.config(state="disabled")
        if hasattr(self, 'btn_init_batch'):
            self.btn_init_batch.config(state="disabled")

    def _on_batch_combo_postcommand(self):
        """Saat dropdown Nomor Batch dibuka: tampilkan daftar penuh jika teks sudah exact match/kosong, atau hasil filter jika sedang mengetik."""
        if self._is_batch_selector_locked() or not hasattr(self, 'cb_active_batch'):
            return
        typed = self.cb_active_batch.get().strip()
        base_list = list(getattr(self, '_available_batches_for_print', []) or [])
        all_list = list(getattr(self, '_all_available_batches', []) or [])
        source = base_list if base_list else all_list
        if not source:
            return
        if not typed:
            self.cb_active_batch['values'] = source
            return
        low = typed.lower()
        # Jika teks yang ada sudah merupakan batch valid exact-match, tampilkan seluruh opsi agar mudah berpindah batch
        if any(str(b).strip().lower() == low for b in source):
            self.cb_active_batch['values'] = source
        elif all_list and any(str(b).strip().lower() == low for b in all_list):
            self.cb_active_batch['values'] = all_list

    def _on_batch_combo_keyrelease(self, event=None):
        """Filter real-time saat operator mengetik Nomor Batch pada Tab Print QR (ver6.9)."""
        if event is not None:
            keysym = getattr(event, 'keysym', '')
            if keysym in (
                'Up', 'Down', 'Left', 'Right', 'Home', 'End',
                'Return', 'KP_Enter', 'Tab', 'Escape',
                'Shift_L', 'Shift_R', 'Control_L', 'Control_R', 'Alt_L', 'Alt_R'
            ):
                return
        if self._is_batch_selector_locked():
            self._apply_batch_selector_lock()
            return
        if not hasattr(self, 'cb_active_batch'):
            return

        typed = self.cb_active_batch.get().strip()
        base_list = list(getattr(self, '_available_batches_for_print', []) or [])
        all_list = list(getattr(self, '_all_available_batches', []) or [])
        if not all_list:
            all_list = list(self.cb_active_batch['values']) if self.cb_active_batch['values'] else []
        if not base_list:
            base_list = list(all_list)

        if not typed:
            self.cb_active_batch['values'] = base_list
            self.selected_batch = ""
            if hasattr(self, 'btn_init_batch'):
                self.btn_init_batch.config(state="disabled")
            if hasattr(self, 'lbl_batch_info_chip'):
                self.lbl_batch_info_chip.config(text=self._format_chip_text(tr("lbl_prompt_select_batch")))
            return

        low = typed.lower()
        filtered = [b for b in base_list if low in str(b).lower()]
        if not filtered and all_list:
            filtered = [b for b in all_list if low in str(b).lower()]

        self.cb_active_batch['values'] = filtered

        exact_match = next((b for b in filtered if str(b).strip().lower() == low), None)
        if exact_match is not None:
            if self.cb_active_batch.get().strip() != str(exact_match):
                self.cb_active_batch.set(str(exact_match))
                try:
                    self.cb_active_batch.icursor(tk.END)
                except Exception:
                    pass
            self.on_batch_selected()
        else:
            self.selected_batch = ""
            if hasattr(self, 'btn_init_batch'):
                self.btn_init_batch.config(state="disabled")
            if hasattr(self, 'lbl_batch_info_chip'):
                if not filtered:
                    self.lbl_batch_info_chip.config(text=self._format_chip_text(tr("lbl_batch_not_found", batch=typed)))
                else:
                    self.lbl_batch_info_chip.config(text=self._format_chip_text(tr("lbl_prompt_select_batch")))

    def _on_batch_combo_commit(self, event=None, allow_single_autocomplete=False):
        """Menyelesaikan pilihan batch saat operator menekan Enter atau keluar fokus dari kotak ketik Batch."""
        if self._is_batch_selector_locked():
            self._apply_batch_selector_lock()
            return
        if not hasattr(self, 'cb_active_batch'):
            return

        typed = self.cb_active_batch.get().strip()
        if not typed:
            return

        base_list = list(getattr(self, '_available_batches_for_print', []) or [])
        all_list = list(getattr(self, '_all_available_batches', []) or [])
        if not all_list:
            all_list = list(self.cb_active_batch['values']) if self.cb_active_batch['values'] else []
        if not base_list:
            base_list = list(all_list)

        low = typed.lower()
        filtered = [b for b in base_list if low in str(b).lower()]
        if not filtered and all_list:
            filtered = [b for b in all_list if low in str(b).lower()]

        matched = next((b for b in filtered if str(b).strip().lower() == low), None)
        if matched is None and allow_single_autocomplete and len(filtered) == 1:
            matched = filtered[0]

        if matched is not None:
            self.cb_active_batch.set(str(matched))
            self.on_batch_selected()

    def populate_po_batch_selectors(self):
        """Memperbarui dropdown seleksi PO dan Batch untuk Tab Print QR (mendukung PO kosong/null)"""
        if not hasattr(self, 'cb_active_po') or not hasattr(self, 'cb_active_batch'):
            return
        if self._is_batch_selector_locked():
            self._apply_batch_selector_lock()
            return
        pos = self.data_manager.get_available_pos()
        batches = self.data_manager.get_available_batches()
        self._all_available_batches = list(batches)
        self._available_batches_for_print = list(batches)
        self.cb_active_po['values'] = pos
        self.cb_active_batch['values'] = batches

        cur_po = self.cb_active_po.get().strip()
        cur_batch = self.cb_active_batch.get().strip()

        if cur_po and cur_po in pos and cur_batch and cur_batch in batches:
            self.on_batch_selected()
        elif cur_batch and cur_batch in batches:
            self.on_batch_selected()
        elif cur_po and cur_po in pos:
            self.on_po_selected()
        elif len(batches) == 1:
            b0 = batches[0]
            b_pos = self.data_manager.get_pos_for_batch(b0)
            p0 = b_pos[0] if b_pos else ""
            self.cb_active_po.set(p0 if p0 else "-")
            self.cb_active_batch.set(b0)
            self.selected_po = p0
            self.selected_batch = b0
            self.on_batch_selected()
        else:
            self.cb_active_po.set("")
            self.cb_active_batch.set("")
            self.selected_po = ""
            self.selected_batch = ""
            if hasattr(self, 'btn_init_batch'):
                self.btn_init_batch.config(state="disabled")
            if hasattr(self, 'lbl_batch_info_chip'):
                self.lbl_batch_info_chip.config(text=self._format_chip_text(tr("lbl_prompt_select_batch")))

    def on_po_selected(self, event=None):
        """Dipanggil saat pengguna memilih nomor PO - otomatis menyelaraskan dan memfilter nomor Batch"""
        if getattr(self, '_syncing_po_batch', False):
            return
        if not hasattr(self, 'cb_active_po') or not hasattr(self, 'cb_active_batch'):
            return
        if self._is_batch_selector_locked():
            self._apply_batch_selector_lock()
            return
        self._syncing_po_batch = True
        try:
            po_raw = self.cb_active_po.get().strip()
            po_val = "" if po_raw in ("-", "(Tanpa PO)", "(No PO)") else po_raw
            self.selected_po = po_val
            all_batches = self.data_manager.get_available_batches()
            batches = self.data_manager.get_available_batches(po=po_val) if po_val else all_batches
            self._all_available_batches = list(all_batches)
            self._available_batches_for_print = list(batches)
            self.cb_active_batch['values'] = batches
            cur_b = self.cb_active_batch.get().strip()

            if len(batches) == 1:
                self.cb_active_batch.set(batches[0])
                self.selected_batch = batches[0]
                self._update_selected_batch_info(po_val, batches[0])
            elif cur_b and cur_b in batches:
                self.cb_active_batch.set(cur_b)
                self.selected_batch = cur_b
                self._update_selected_batch_info(po_val, cur_b)
            else:
                self.cb_active_batch.set("")
                self.selected_batch = ""
                if hasattr(self, 'btn_init_batch'):
                    self.btn_init_batch.config(state="disabled")
                if hasattr(self, 'lbl_batch_info_chip'):
                    self.lbl_batch_info_chip.config(text=self._format_chip_text(tr("lbl_prompt_select_batch")))
        finally:
            self._syncing_po_batch = False

    def on_batch_selected(self, event=None):
        """Dipanggil saat nomor Batch dipilih - otomatis menyelaraskan PO (atau membiarkan kosong jika PO null)"""
        if getattr(self, '_syncing_po_batch', False):
            return
        if not hasattr(self, 'cb_active_batch'):
            return
        if self._is_batch_selector_locked():
            self._apply_batch_selector_lock()
            return
        self._syncing_po_batch = True
        try:
            batch_val = self.cb_active_batch.get().strip()
            self.selected_batch = batch_val

            if batch_val:
                pos = self.data_manager.get_pos_for_batch(batch_val)
                cur_po = self.cb_active_po.get().strip()
                if cur_po in ("-", "(Tanpa PO)", "(No PO)"):
                    cur_po = ""
                if pos:
                    if not cur_po or cur_po not in pos:
                        self.cb_active_po.set(pos[0])
                        self.selected_po = pos[0]
                        po_batches = self.data_manager.get_available_batches(po=pos[0])
                        self._available_batches_for_print = list(po_batches)
                        self.cb_active_batch['values'] = po_batches
                        if self.cb_active_batch.get() != batch_val:
                            self.cb_active_batch.set(batch_val)
                    else:
                        self.selected_po = cur_po
                else:
                    # Batch valid tanpa PO (PO null)
                    self.cb_active_po.set("-")
                    self.selected_po = ""

            po_val = getattr(self, 'selected_po', '')
            if batch_val:
                self._update_selected_batch_info(po_val, batch_val)
            else:
                if hasattr(self, 'btn_init_batch'):
                    self.btn_init_batch.config(state="disabled")
                if hasattr(self, 'lbl_batch_info_chip'):
                    self.lbl_batch_info_chip.config(text=self._format_chip_text(tr("lbl_prompt_select_batch")))
        finally:
            self._syncing_po_batch = False

    def _update_selected_batch_info(self, po_val, batch_val):
        """Helper untuk memperbarui tampilan info chip dan status tombol Kirim Batch"""
        po_filter = po_val if po_val and po_val not in ("-", "(Tanpa PO)", "(No PO)") else "-"
        summary = self.data_manager.get_batch_summary(po_filter, batch_val)
        ready_cnt = summary.get('ready', 0)
        sku_val = summary.get('sku', '-')
        chip_txt = tr("lbl_batch_ready_count", count=ready_cnt, sku=sku_val)
        if hasattr(self, 'lbl_batch_info_chip'):
            self.lbl_batch_info_chip.config(text=self._format_chip_text(chip_txt, max_len=55))
        if hasattr(self, 'btn_init_batch'):
            can_send = (ready_cnt > 0) and (not self._is_batch_selector_locked())
            self.btn_init_batch.config(state="normal" if can_send else "disabled")

    def on_init_batch_clicked(self):
        """Menampilkan dialog konfirmasi Kirim Batch cetak (mendukung PO kosong/null & terkunci saat running)"""
        if self._is_batch_selector_locked():
            self._apply_batch_selector_lock()
            return
        po_raw = self.cb_active_po.get().strip()
        po = "" if po_raw in ("-", "(Tanpa PO)", "(No PO)") else po_raw
        batch = self.cb_active_batch.get().strip()
        if not batch:
            return
        all_list = list(getattr(self, '_all_available_batches', []) or [])
        exact = next((b for b in all_list if str(b).strip().lower() == batch.lower()), None)
        if exact is not None:
            batch = str(exact).strip()
        po_filter = po if po else "-"
        summary = self.data_manager.get_batch_summary(po_filter, batch)
        ready_cnt = summary.get('ready', 0)
        if ready_cnt <= 0:
            messagebox.showwarning(
                "Batch Kosong",
                f"Tidak ada kupon berstatus READY untuk Batch: {batch} (PO: {po if po else '-'}).",
                parent=self.root
            )
            return

        confirm_msg = tr("confirm_init_batch_body", batch=batch, po=(po if po else "-"), count=ready_cnt)
        ans = messagebox.askyesno(
            tr("confirm_init_batch_title"),
            confirm_msg,
            parent=self.root
        )
        if not ans:
            return

        self.load_batch_from_master(po, batch)

    def load_batch_from_master(self, po: str, batch: str):
        """Memuat antrean kupon siap cetak (READY) dari master queue ke memory kerja Tab Print QR (mendukung PO null)"""
        po_clean = "" if (not po or str(po).strip() in ("-", "(Tanpa PO)", "(No PO)")) else str(po).strip()
        po_filter = po_clean if po_clean else "-"
        df_batch = self.data_manager.get_master_queue(po=po_filter, batch=batch)
        if df_batch.empty and not po_clean:
            df_batch = self.data_manager.get_master_queue(po=None, batch=batch)
        if df_batch.empty:
            messagebox.showwarning("Perhatian", "Data antrean master kosong.", parent=self.root)
            return

        df_ready = df_batch[df_batch["Status"] == "READY"]
        if df_ready.empty:
            messagebox.showwarning("Perhatian", f"Semua kupon pada Batch: {batch} sudah selesai diproses.", parent=self.root)
            return

        self.selected_po = po_clean
        self.selected_batch = str(batch).strip()
        self.current_filename = f"PO_{po_clean}_Batch_{batch}.xlsx" if po_clean else f"Batch_{batch}.xlsx"
        self.current_work_order_id = f"PO_{po_clean}_Batch_{batch}" if po_clean else f"Batch_{batch}"
        self.df = df_batch
        self.total_load_data = len(df_ready)
        self.total_valid_print_data = len(df_ready)
        self.expected_total_judgments = len(df_ready)
        self.raw_master_batch_data = df_ready.to_dict('records')
        self.active_batch_items = list(self.raw_master_batch_data)
        self.current_batch_is_petani_api = any(
            str(r.get("Source_File", "")).strip().upper().startswith("API_PETANI:")
            for r in self.raw_master_batch_data
        )
        self.history_records.clear()

        # Bersihkan tabel treeview (tidak memuat ribuan baris kosong di awal sesuai UX ver5.0)
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.table_items_data.clear()

        # Siapkan struktur data kupon siap cetak (termasuk PO, Batch, Remark, Tanggal Generate)
        self.batch_item_keys = []
        for idx, row in enumerate(self.raw_master_batch_data):
            iid = f"batch_{idx+1}"
            self.batch_item_keys.append(iid)
            row_po = str(row.get("PO", po_clean) or "").strip()
            if row_po in ("-", "nan", "None"):
                row_po = ""
            row_batch = str(row.get("Batch", self.selected_batch) or "").strip()
            row_remark = str(row.get("Remark", "") or "").strip()
            if row_remark in ("-", "nan", "None"):
                row_remark = ""
            row_tgl_gen = str(row.get("Tanggal_Generate", row.get("Tanggal Generate", "")) or "").strip()
            self.table_items_data[iid] = {
                'no': idx + 1,
                'sku': str(row.get("SKU", "-")),
                'qr': str(row.get("Coupon", "-")),
                'mat': str(row.get("Material", "-")),
                'po': row_po,
                'batch': row_batch,
                'remark': row_remark,
                'tanggal_generate': row_tgl_gen,
                'status': tr("status_waiting"),
                'status_key': "status_waiting",
                'status_args': {},
                'r1': "",
                'r2': ""
            }

        # Update Card Sedang Diproses dengan kupon pertama
        first_row = self.raw_master_batch_data[0]
        self.update_active_coupon_display(
            coupon=first_row.get("Coupon", "-"),
            order=1,
            total=len(df_ready),
            batch=batch,
            sku=first_row.get("SKU", "-"),
            material=first_row.get("Material", "-"),
            status=tr("status_waiting"),
            r1="-",
            r2="-"
        )

        # Update chip keterangan batch
        summary = self.data_manager.get_batch_summary(po_filter, batch)
        po_disp_chip = po_clean if po_clean else "-"
        self._active_batch_sku = summary.get('sku', '-')
        self._active_batch_mat = summary.get('material', '-')
        self._live_print_items = []
        self._live_appended_pos = set()
        self.consecutive_ng_count = 0
        self.consecutive_ng_has_mismatch = False
        self._pending_finalize_after_cascade = False
        self.is_resyncing_printer = False
        self.printer_cstatus_offset = 0
        self._spool_idx = 0
        self.batch_completed = False
        self._completion_handling_active = False
        chip_txt = f"SKU: {self._active_batch_sku} | Mat: {self._active_batch_mat} | PO: {po_disp_chip} | Batch: {batch} | Total: {len(df_ready)} Box"
        if hasattr(self, 'lbl_batch_info_chip'):
            self.lbl_batch_info_chip.config(text=self._format_chip_text(chip_txt, max_len=55))

        # Reset counters & gauge
        self.count_ok = 0
        self.count_ng = 0
        self.preloaded_coupon_qr = None
        self.stat_ok.set("0")
        self.stat_ng.set("0")
        self.stat_total.set(str(len(df_ready)))
        self.current_judgments = 0
        if hasattr(self, 'draw_progress_gauge'):
            self.draw_progress_gauge(0, len(df_ready), 0)

        # Nonaktifkan selektor agar operator tidak mengganti/mengirim ulang batch saat proses berjalan
        self.batch_initialized = True
        self._apply_batch_selector_lock()

        if hasattr(self, 'btn_batch_print'):
            self.btn_batch_print.config(state="normal")

        # Log & auto start
        self.log_msg(f"[BATCH INIT] PO: {po_disp_chip} | Batch: {batch} diinisialisasi ({len(df_ready)} siap cetak).")
        threading.Thread(target=self.auto_start_printer, daemon=True).start()
        self.start_warmup_lock(10)

    def _can_live_append_to_active_batch(self) -> bool:
        """Mengembalikan True jika ada batch aktif (diinisialisasi atau sedang berjalan) dan belum finalisasi/selesai."""
        active_batch = str(getattr(self, 'selected_batch', '') or '').strip()
        if not active_batch:
            return False
        if not (getattr(self, 'batch_initialized', False) or getattr(self, 'is_printing', False)):
            return False
        if getattr(self, 'batch_completed', False) or getattr(self, 'stop_requested', False):
            return False
        if getattr(self, '_completion_handling_active', False):
            return False
        if getattr(self, 'active_sys_status', '') in ('FINALISASI', 'STOPPED'):
            return False
        return True

    def try_live_append_rows(self, candidate_rows: list, source: str = "UPLOAD") -> dict:
        """
        Live Batch Append / Hot Top-Up (ver7.0):
        Jika user mengunggah atau me-REUSE kupon dengan nomor Batch sama dengan batch yang sedang berjalan
        (tanpa interlock SKU), kupon baru otomatis masuk ke antrean print yang sedang berjalan dan memperbarui progress.
        """
        active_batch = str(getattr(self, 'selected_batch', '') or '').strip()
        empty_res = {
            "appended_count": 0,
            "prev_total": int(getattr(self, 'expected_total_judgments', 0) or 0),
            "new_total": int(getattr(self, 'expected_total_judgments', 0) or 0),
            "batch": active_batch,
            "appended_coupons": []
        }
        if not candidate_rows:
            return empty_res

        lock = getattr(self, '_batch_append_lock', None)
        if lock is None:
            lock = threading.Lock()
            self._batch_append_lock = lock

        new_session_coupons = []
        appended_coupons = []
        with lock:
            if not self._can_live_append_to_active_batch():
                return empty_res

            active_batch = str(getattr(self, 'selected_batch', '') or '').strip()
            existing_qrs = {
                str(v.get('qr', '')).strip()
                for v in getattr(self, 'table_items_data', {}).values()
                if v and v.get('qr')
            }

            matching_rows = []
            for r in candidate_rows:
                if not isinstance(r, dict):
                    continue
                r_batch = str(r.get("Batch", "") or "").strip()
                if r_batch != active_batch:
                    continue
                qr_val = str(r.get("Coupon", r.get("QR", r.get("CouponCode", ""))) or "").strip()
                if not qr_val or qr_val in existing_qrs:
                    continue
                existing_qrs.add(qr_val)
                matching_rows.append((r, qr_val))

            if not matching_rows:
                return empty_res

            if not hasattr(self, 'batch_item_keys') or self.batch_item_keys is None:
                self.batch_item_keys = []
            if not hasattr(self, 'raw_master_batch_data') or self.raw_master_batch_data is None:
                self.raw_master_batch_data = []
            if not hasattr(self, 'active_batch_items') or self.active_batch_items is None:
                self.active_batch_items = []
            if not hasattr(self, '_live_appended_pos') or self._live_appended_pos is None:
                self._live_appended_pos = set()

            prev_total = int(getattr(self, 'expected_total_judgments', 0) or len(self.batch_item_keys))
            po_default = str(getattr(self, 'selected_po', '') or '').strip()

            for r, qr_val in matching_rows:
                next_no = len(self.batch_item_keys) + 1
                iid = f"batch_{next_no}"
                while iid in self.table_items_data:
                    next_no += 1
                    iid = f"batch_{next_no}"

                row_sku = str(r.get("SKU", r.get("ProductSKU", "-")) or "-").strip() or "-"
                row_mat = str(r.get("Material", r.get("MaterialCode", "-")) or "-").strip() or "-"
                row_po = str(r.get("PO", po_default) or "").strip()
                if row_po in ("-", "nan", "None"):
                    row_po = ""
                row_remark = str(r.get("Remark", "") or "").strip()
                if row_remark in ("-", "nan", "None"):
                    row_remark = ""
                row_tgl_gen = str(r.get("Tanggal_Generate", r.get("Tanggal Generate", "")) or "").strip()

                self.batch_item_keys.append(iid)
                self.table_items_data[iid] = {
                    'no': next_no,
                    'sku': row_sku,
                    'qr': qr_val,
                    'mat': row_mat,
                    'po': row_po,
                    'batch': active_batch,
                    'remark': row_remark,
                    'tanggal_generate': row_tgl_gen,
                    'status': tr("status_waiting"),
                    'status_key': "status_waiting",
                    'status_args': {},
                    'r1': "",
                    'r2': ""
                }

                norm_rec = {
                    "SKU": row_sku,
                    "Coupon": qr_val,
                    "Material": row_mat,
                    "PO": row_po,
                    "Batch": active_batch,
                    "Remark": row_remark,
                    "Tanggal_Generate": row_tgl_gen,
                    "Source_File": str(r.get("Source_File", "") or "").strip(),
                    "Status": "READY"
                }
                if (
                    str(source).strip().upper() == "API PETANI"
                    or norm_rec["Source_File"].upper().startswith("API_PETANI:")
                ):
                    self.current_batch_is_petani_api = True
                self.raw_master_batch_data.append(norm_rec)
                self.active_batch_items.append(norm_rec)
                if getattr(self, 'is_printing', False) or getattr(self, '_live_print_items', None):
                    self._live_print_items.append(iid)

                if row_po != po_default:
                    self._live_appended_pos.add(row_po)

                appended_coupons.append(qr_val)
                new_session_coupons.append({
                    "no": next_no,
                    "sku": row_sku,
                    "qr": qr_val,
                    "mat": row_mat,
                    "po": row_po,
                    "batch": active_batch,
                    "remark": row_remark,
                    "tanggal_generate": row_tgl_gen
                })

            appended_cnt = len(appended_coupons)
            new_total = prev_total + appended_cnt
            self.total_load_data = new_total
            self.total_valid_print_data = new_total
            self.expected_total_judgments = new_total

            if getattr(self, 'is_printing', False) and hasattr(self, 'data_manager') and hasattr(self.data_manager, 'append_batch_session_coupons'):
                try:
                    self.data_manager.append_batch_session_coupons(new_session_coupons, new_total)
                except Exception as e_sess_app:
                    print(f"[LIVE APPEND SESSION ERROR] {e_sess_app}")

        # Perbarui tampilan UI secara thread-safe
        def _upd_ui():
            try:
                if hasattr(self, 'stat_total'):
                    self.stat_total.set(str(new_total))
                if hasattr(self, 'update_live_stats'):
                    self.update_live_stats()
                po_disp_chip = getattr(self, 'selected_po', '') or "-"
                sku_disp = getattr(self, '_active_batch_sku', '-')
                mat_disp = getattr(self, '_active_batch_mat', '-')
                chip_txt = f"SKU: {sku_disp} | Mat: {mat_disp} | PO: {po_disp_chip} | Batch: {active_batch} | Total: {new_total} Box"
                if hasattr(self, 'lbl_batch_info_chip'):
                    self.lbl_batch_info_chip.config(text=self._format_chip_text(chip_txt, max_len=55))
                if hasattr(self, 'lbl_active_coupon_sub'):
                    cur_order = getattr(self, 'current_judgments', 0) + 1
                    cur_sku = sku_disp
                    if getattr(self, 'waiting_queue', None):
                        front_row = self.table_items_data.get(self.waiting_queue[0], {})
                        cur_order = front_row.get('no', cur_order)
                        cur_sku = front_row.get('sku', cur_sku)
                    elif self.raw_master_batch_data and (cur_order - 1) < len(self.raw_master_batch_data):
                        cur_sku = self.raw_master_batch_data[cur_order - 1].get('SKU', cur_sku)
                    self.lbl_active_coupon_sub.config(text=f"Urut #{cur_order}/{new_total} · Batch {active_batch} · SKU {cur_sku}")
            except Exception as e_ui:
                print(f"[LIVE APPEND UI ERROR] {e_ui}")

        if threading.current_thread() is threading.main_thread():
            _upd_ui()
        else:
            try:
                self.root.after(0, _upd_ui)
            except Exception:
                pass

        self.log_msg(
            f"[LIVE APPEND] +{appended_cnt} kupon baru ({source}) otomatis ditambahkan ke Batch {active_batch} "
            f"yang sedang berjalan (Total: {prev_total} -> {new_total})."
        )

        return {
            "appended_count": appended_cnt,
            "prev_total": prev_total,
            "new_total": new_total,
            "batch": active_batch,
            "appended_coupons": appended_coupons
        }

    def update_active_coupon_display(self, coupon: str, order: int = 1, total: int = 0, batch: str = "-", sku: str = "-", material: str = "-", status: str = None, r1: str = None, r2: str = None):
        """Memperbarui informasi kartu SEDANG DIPROSES (Kupon Aktif Berikutnya) secara thread-safe"""
        def _upd():
            if hasattr(self, 'lbl_active_coupon_code'):
                self.lbl_active_coupon_code.config(text=coupon if coupon else "-")
            if hasattr(self, 'lbl_active_coupon_sub'):
                tot_str = f"/{total}" if total > 0 else ""
                self.lbl_active_coupon_sub.config(text=f"Urut #{order}{tot_str} · Batch {batch} · SKU {sku}")
            if hasattr(self, 'lbl_active_status_pill') and status is not None:
                if status in (tr("status_printing"), "SEDANG CETAK", "PRINTING"):
                    self.lbl_active_status_pill.config(text=status, fg="#1e40af", bg="#dbeafe")
                elif status in (tr("st_qc_ok"), "OK", "PASS"):
                    self.lbl_active_status_pill.config(text=status, fg="#166534", bg="#dcfce7")
                elif status in (tr("st_qc_ng"), "NG", "FAIL", "FAILED"):
                    self.lbl_active_status_pill.config(text=status, fg="#991b1b", bg="#fee2e2")
                else:
                    self.lbl_active_status_pill.config(text=status, fg="#475569", bg="#e2e8f0")
            if hasattr(self, 'lbl_live_r1') and r1 is not None:
                self.lbl_live_r1.config(text=f"Reader 1: {r1}")
            if hasattr(self, 'lbl_live_r2') and r2 is not None:
                self.lbl_live_r2.config(text=f"Reader 2: {r2}")

        if threading.current_thread() is threading.main_thread():
            _upd()
        else:
            try:
                self.root.after(0, _upd)
            except Exception:
                pass

    def set_table_filter(self, filter_mode: str):
        """Menyaring tampilan kupon pada tabel Print QR (SEMUA / PASS / FAILED) sesuai UX Bab 4.3"""
        norm_mode = str(filter_mode).strip().upper()
        if norm_mode == "OK":
            norm_mode = "PASS"
        elif norm_mode in ("NG", "FAIL", "FAILED"):
            norm_mode = "FAILED"
        self.active_table_filter = norm_mode
        if hasattr(self, 'btn_filter_all'):
            if norm_mode == "SEMUA":
                self.btn_filter_all.config(bg="#2563eb", fg="#ffffff")
            else:
                self.btn_filter_all.config(bg="#f1f5f9", fg="#334155")
        if hasattr(self, 'btn_filter_ok'):
            if norm_mode == "PASS":
                self.btn_filter_ok.config(bg="#16a34a", fg="#ffffff")
            else:
                self.btn_filter_ok.config(bg="#f1f5f9", fg="#166534")
        if hasattr(self, 'btn_filter_ng'):
            if norm_mode == "FAILED":
                self.btn_filter_ng.config(bg="#dc2626", fg="#ffffff")
            else:
                self.btn_filter_ng.config(bg="#f1f5f9", fg="#991b1b")

        self.apply_table_filter()

    def apply_table_filter(self):
        """Menerapkan filter tabel Print QR tanpa mengubah data master queue"""
        if not hasattr(self, 'tree'):
            return
        filter_mode = str(getattr(self, 'active_table_filter', "SEMUA")).strip().upper()
        if filter_mode == "OK":
            filter_mode = "PASS"
        elif filter_mode in ("NG", "FAIL", "FAILED"):
            filter_mode = "FAILED"

        # Jika sudah ada riwayat cetak batch aktif (mode streamlined TERAKHIR)
        if getattr(self, 'history_records', None):
            for item in self.tree.get_children():
                self.tree.delete(item)
            for r in reversed(self.history_records):
                st = str(r.get("Status", "PASS")).strip().upper()
                is_pass = st in ("PASS", "OK")
                is_fail = st in ("FAILED", "FAIL", "NG", "REMOVED")
                if filter_mode == "PASS" and not is_pass:
                    continue
                if filter_mode == "FAILED" and not is_fail:
                    continue
                tag = ('ok',) if is_pass else ('ng',)
                if st == "REMOVED":
                    st_txt = tr("st_removed_manual")
                else:
                    st_txt = tr("st_qc_ok") if is_pass else tr("st_qc_ng")
                self.tree.insert(
                    "", tk.END,
                    values=(r.get("No"), r.get("SKU"), r.get("QR"), r.get("Matl Code"), st_txt, r.get("Scanner 1", ""), r.get("Scanner 2", "")),
                    tags=tag
                )
            return

        # Fallback jika memuat seluruh data batch (misal dari tes atau mode legacy)
        self.table_items_data.clear()
        for item in self.tree.get_children():
            self.tree.delete(item)

        items = getattr(self, 'raw_master_batch_data', [])

        idx_display = 1
        for row in items:
            st = str(row.get("Status", "READY")).strip().upper()
            is_pass = st in ("PASS", "OK")
            is_fail = st in ("FAILED", "FAIL", "NG", "REMOVED")
            if filter_mode == "PASS" and not is_pass:
                continue
            if filter_mode == "FAILED" and not is_fail:
                continue

            sku_val = str(row.get("SKU", "-"))
            coupon_val = str(row.get("Coupon", "-"))
            mat_val = str(row.get("Material", "-"))
            r1_val = str(row.get("Reader1", ""))
            r2_val = str(row.get("Reader2", ""))

            if is_pass:
                tag = ('ok',)
                st_key = "st_qc_ok"
            elif is_fail:
                tag = ('ng',)
                st_key = "st_removed_manual" if st == "REMOVED" else "st_qc_ng"
            elif st == "UNUSED":
                tag = ('unused',)
                st_key = "st_unused"
            else:
                tag = ()
                st_key = "st_ready_print"

            status_str = tr(st_key)
            item_id = self.tree.insert("", tk.END, values=(idx_display, sku_val, coupon_val, mat_val, status_str, r1_val, r2_val), tags=tag)
            self.table_items_data[item_id] = {
                'no': idx_display,
                'sku': sku_val,
                'qr': coupon_val,
                'mat': mat_val,
                'status': status_str,
                'status_key': st_key,
                'status_args': {},
                'r1': r1_val,
                'r2': r2_val
            }
            idx_display += 1

    def build_main_tab(self):
        """Membangun tab Operasi Cetak dengan layout 2 kolom: Kiri (Data & Tabel) | Kanan (Metrik & Kontrol)"""
        # Container 2 Kolom
        main_panes = tk.Frame(self.tab_main, bg="#f1f5f9", padx=12, pady=10)
        main_panes.pack(fill=tk.BOTH, expand=True)

        # Pack right_pane (lebar tetap 315px) terlebih dahulu di sisi KANAN agar tidak pernah terpotong
        # meskipun jendela tidak dalam mode full-screen (un-maximized)
        right_pane = tk.Frame(main_panes, bg="#f1f5f9", width=315)
        right_pane.pack(side=tk.RIGHT, fill=tk.Y)
        right_pane.pack_propagate(False)

        # ==========================================
        # KOLOM KIRI: SUMBER DATA & TABEL UTAMA
        # ==========================================
        left_pane = tk.Frame(main_panes, bg="#f1f5f9")
        left_pane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        # Card 1: Seleksi PO & Batch Produksi dari Antrean Master (ver5.0)
        card_src = tk.Frame(
            left_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1",
            padx=10, pady=8
        )
        card_src.pack(fill=tk.X, pady=(0, 8))

        f_po_batch = tk.Frame(card_src, bg="#ffffff")
        f_po_batch.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.lbl_po_selector = tk.Label(f_po_batch, text=tr("lbl_po_selector"), font=("Segoe UI", 8, "bold"), fg="#0f172a", bg="#ffffff")
        self.lbl_po_selector.pack(side=tk.LEFT, padx=(0, 3))

        self.cb_active_po = ttk.Combobox(f_po_batch, state="readonly", width=12)
        self.cb_active_po.pack(side=tk.LEFT, padx=(0, 6))
        self.cb_active_po.bind("<<ComboboxSelected>>", self.on_po_selected)

        self.lbl_batch_selector = tk.Label(f_po_batch, text=tr("lbl_batch_selector"), font=("Segoe UI", 8, "bold"), fg="#0f172a", bg="#ffffff")
        self.lbl_batch_selector.pack(side=tk.LEFT, padx=(0, 3))

        self.cb_active_batch = ttk.Combobox(
            f_po_batch, state="normal", width=14,
            postcommand=self._on_batch_combo_postcommand
        )
        self.cb_active_batch.pack(side=tk.LEFT, padx=(0, 6))
        self.cb_active_batch.bind("<<ComboboxSelected>>", self.on_batch_selected)
        self.cb_active_batch.bind("<KeyRelease>", self._on_batch_combo_keyrelease)
        self.cb_active_batch.bind("<Return>", lambda e: self._on_batch_combo_commit(e, allow_single_autocomplete=True))
        self.cb_active_batch.bind("<FocusOut>", lambda e: self._on_batch_combo_commit(e, allow_single_autocomplete=False))

        self.btn_refresh_po_batch = ttk.Button(f_po_batch, text=tr("btn_refresh"), style="Toolbar.TButton", command=self.populate_po_batch_selectors)
        self.btn_refresh_po_batch.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_init_batch = ttk.Button(
            f_po_batch, text=tr("btn_init_batch"), style="Primary.TButton",
            state="disabled", cursor="hand2", command=self.on_init_batch_clicked
        )
        self.btn_init_batch.pack(side=tk.LEFT, padx=(0, 6))

        self.lbl_batch_info_chip = tk.Label(
            f_po_batch, text=self._format_chip_text(tr("lbl_prompt_select_batch")), font=("Segoe UI", 8, "bold"),
            fg="#0f766e", bg="#f0fdfa", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#99f6e4", padx=8, pady=4
        )
        self.lbl_batch_info_chip.pack(side=tk.LEFT, padx=(0, 6))
        self.lbl_file_chip = self.lbl_batch_info_chip

        # Backward compatibility widget holders (tersembunyi dari layar utama)
        f_compat = tk.Frame(card_src)
        self.lbl_data_source = tk.Label(f_compat, text=tr("lbl_data_source"))
        self.btn_load = ttk.Button(f_compat, text=tr("btn_select_file"), command=self.load_file)
        self.btn_apply_col = ttk.Button(f_compat, text=tr("btn_apply"), command=self.update_table)
        self.cb_matl = ttk.Combobox(f_compat, textvariable=self.sel_matl)
        self.cb_qr = ttk.Combobox(f_compat, textvariable=self.sel_qr)
        self.cb_sku = ttk.Combobox(f_compat, textvariable=self.sel_sku)

        # Card 2: Sedang Diproses (Kupon Aktif Berikutnya yang akan/sedang dicetak)
        self.card_active_coupon = tk.Frame(
            left_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", padx=12, pady=10
        )
        self.card_active_coupon.pack(fill=tk.X, pady=(0, 8))

        f_proc_top = tk.Frame(self.card_active_coupon, bg="#ffffff")
        f_proc_top.pack(fill=tk.X)

        self.lbl_proc_title = tk.Label(
            f_proc_top, text="SEDANG DIPROSES", font=("Segoe UI", 8, "bold"),
            fg="#64748b", bg="#ffffff"
        )
        self.lbl_proc_title.pack(side=tk.LEFT)

        self.lbl_active_status_pill = tk.Label(
            f_proc_top, text=tr("status_waiting"), font=("Segoe UI", 7, "bold"),
            fg="#475569", bg="#e2e8f0", padx=8, pady=2
        )
        self.lbl_active_status_pill.pack(side=tk.RIGHT)

        # Big active coupon code
        self.lbl_active_coupon_code = tk.Label(
            self.card_active_coupon, text="-", font=("Segoe UI", 22, "bold"),
            fg="#0f172a", bg="#ffffff", anchor="w"
        )
        self.lbl_active_coupon_code.pack(anchor="w", pady=(2, 0))

        # Subtitle info: Urut #, Batch, SKU
        self.lbl_active_coupon_sub = tk.Label(
            self.card_active_coupon, text="Urut #- · Batch - · SKU -", font=("Segoe UI", 8),
            fg="#64748b", bg="#ffffff", anchor="w"
        )
        self.lbl_active_coupon_sub.pack(anchor="w", pady=(0, 4))

        # Live dual reader feedback row (S1 / S2)
        f_readers_live = tk.Frame(self.card_active_coupon, bg="#ffffff")
        f_readers_live.pack(fill=tk.X, pady=(2, 0))

        self.lbl_live_r1 = tk.Label(
            f_readers_live, text="Reader 1: -", font=("Segoe UI", 8, "bold"),
            fg="#334155", bg="#f8fafc", relief="flat", highlightthickness=1, highlightbackground="#e2e8f0",
            padx=8, pady=3
        )
        self.lbl_live_r1.pack(side=tk.LEFT, padx=(0, 8))

        self.lbl_live_r2 = tk.Label(
            f_readers_live, text="Reader 2: -", font=("Segoe UI", 8, "bold"),
            fg="#334155", bg="#f8fafc", relief="flat", highlightthickness=1, highlightbackground="#e2e8f0",
            padx=8, pady=3
        )
        self.lbl_live_r2.pack(side=tk.LEFT)

        # Baris Header Tabel & Quick Filter Pills [SEMUA] [OK] [NG]
        f_table_hdr = tk.Frame(left_pane, bg="#f1f5f9")
        f_table_hdr.pack(fill=tk.X, pady=(0, 4))

        self.lbl_table_terakhir = tk.Label(
            f_table_hdr, text="TERAKHIR (PRODUK SELESAI)", font=("Segoe UI", 8, "bold"),
            fg="#475569", bg="#f1f5f9"
        )
        self.lbl_table_terakhir.pack(side=tk.LEFT)

        f_pills = tk.Frame(f_table_hdr, bg="#f1f5f9")
        f_pills.pack(side=tk.RIGHT)

        self.btn_filter_all = tk.Button(
            f_pills, text=tr("btn_filter_all"), font=("Segoe UI", 8, "bold"),
            bg="#2563eb", fg="#ffffff", relief="flat", bd=0, padx=8, pady=3, cursor="hand2",
            command=lambda: self.set_table_filter("SEMUA")
        )
        self.btn_filter_all.pack(side=tk.LEFT, padx=(0, 2))

        self.btn_filter_ok = tk.Button(
            f_pills, text=tr("btn_filter_ok"), font=("Segoe UI", 8, "bold"),
            bg="#f1f5f9", fg="#166534", relief="flat", bd=0, padx=8, pady=3, cursor="hand2",
            command=lambda: self.set_table_filter("PASS")
        )
        self.btn_filter_ok.pack(side=tk.LEFT, padx=(0, 2))

        self.btn_filter_ng = tk.Button(
            f_pills, text=tr("btn_filter_ng"), font=("Segoe UI", 8, "bold"),
            bg="#f1f5f9", fg="#991b1b", relief="flat", bd=0, padx=8, pady=3, cursor="hand2",
            command=lambda: self.set_table_filter("FAILED")
        )
        self.btn_filter_ng.pack(side=tk.LEFT, padx=(0, 2))

        # Card 3: Tabel Data Full-Width dengan Scrollbar
        card_table = tk.Frame(
            left_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1"
        )
        card_table.pack(fill=tk.BOTH, expand=True)

        cols = ("no", "sku", "kupon", "matl", "status", "r1", "r2")
        self.tree = ttk.Treeview(card_table, columns=cols, displaycolumns=("no", "sku", "kupon", "matl", "r1", "r2", "status"), show='headings', height=12)
        self.tree.heading("no", text=tr("col_no"))
        self.tree.heading("sku", text=tr("col_sku"))
        self.tree.heading("kupon", text=tr("col_qr"))
        self.tree.heading("matl", text=tr("col_matl"))
        self.tree.heading("r1", text="Reader 1")
        self.tree.heading("r2", text="Reader 2")
        self.tree.heading("status", text=tr("col_status"))
        self.tree.column("no", width=45, anchor=tk.CENTER)
        self.tree.column("sku", width=140)
        self.tree.column("kupon", width=190)
        self.tree.column("matl", width=140)
        self.tree.column("r1", width=110)
        self.tree.column("r2", width=110)
        self.tree.column("status", width=120, anchor=tk.CENTER)

        sb_tree = ttk.Scrollbar(card_table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb_tree.set)
        sb_tree.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.tree.tag_configure('waiting', background='#fffbeb', foreground='#92400e')
        self.tree.tag_configure('ok', background='#f0fdf4', foreground='#166534')
        self.tree.tag_configure('ng', background='#fef2f2', foreground='#991b1b')
        self.tree.tag_configure('unused', background='#f8fafc', foreground='#94a3b8')
        self.tree.tag_configure('duplicate', background='#fff1f2', foreground='#9f1239')

        # ==========================================
        # KOLOM KANAN: METRIK, GAUGE & KONTROL BATCH
        # ==========================================

        # Card 1: Batch Progress Ring Gauge
        card_progress = tk.Frame(
            right_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1",
            padx=12, pady=10
        )
        card_progress.pack(fill=tk.X, pady=(0, 8))
        self.lbl_batch_progress = tk.Label(card_progress, text=tr("lbl_batch_progress"), font=("Segoe UI", 9, "bold"), fg="#0f172a", bg="#ffffff")
        self.lbl_batch_progress.pack(anchor="w", pady=(0, 2))

        self.canvas_gauge = tk.Canvas(card_progress, width=285, height=100, bg="#ffffff", highlightthickness=0)
        self.canvas_gauge.pack()
        self.draw_progress_gauge(0, 0, 0)

        # Card 2: Counters OK / NG (Side by Side)
        card_counters = tk.Frame(right_pane, bg="#f1f5f9")
        card_counters.pack(fill=tk.X, pady=(0, 8))

        card_ok = tk.Frame(
            card_counters, bg="#f0fdf4", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#86efac", highlightcolor="#86efac",
            padx=10, pady=10
        )
        card_ok.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(0, 4))
        self.lbl_total_ok = tk.Label(card_ok, text=tr("lbl_total_ok"), font=("Segoe UI", 8, "bold"), fg="#15803d", bg="#f0fdf4")
        self.lbl_total_ok.pack()
        tk.Label(card_ok, textvariable=self.stat_ok, font=("Segoe UI", 22, "bold"), fg="#16a34a", bg="#f0fdf4").pack(pady=(2, 0))

        card_ng = tk.Frame(
            card_counters, bg="#fef2f2", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#fca5a5", highlightcolor="#fca5a5",
            padx=10, pady=10
        )
        card_ng.pack(side=tk.RIGHT, expand=True, fill=tk.BOTH, padx=(4, 0))
        self.lbl_total_ng = tk.Label(card_ng, text=tr("lbl_total_ng"), font=("Segoe UI", 8, "bold"), fg="#b91c1c", bg="#fef2f2")
        self.lbl_total_ng.pack()
        tk.Label(card_ng, textvariable=self.stat_ng, font=("Segoe UI", 22, "bold"), fg="#dc2626", bg="#fef2f2").pack(pady=(2, 0))

        # Card 3: Tombol Aksi Batch Utama
        card_action = tk.Frame(
            right_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1",
            padx=10, pady=10
        )
        card_action.pack(fill=tk.X, pady=(0, 8))

        self.btn_batch_print = tk.Button(
            card_action, text=tr("btn_start_batch"),
            font=("Segoe UI", 10, "bold"), bg="#16a34a", fg="#ffffff",
            activebackground="#15803d", activeforeground="#ffffff",
            relief="flat", bd=0, pady=9, cursor="hand2",
            command=self.run_batch_print
        )
        self.btn_batch_print.pack(fill=tk.X, pady=(0, 7))
        self._bind_hover(self.btn_batch_print, "#16a34a", "#15803d")

        f_action_sub = tk.Frame(card_action, bg="#ffffff")
        f_action_sub.pack(fill=tk.X)

        self.btn_pause_print = tk.Button(
            f_action_sub, text=tr("btn_pause"),
            font=("Segoe UI", 9, "bold"), bg="#d97706", fg="#ffffff",
            activebackground="#b45309", activeforeground="#ffffff",
            relief="flat", bd=0, pady=7, cursor="hand2",
            command=self.toggle_pause_batch, state="disabled"
        )
        self.btn_pause_print.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 4))
        self._bind_hover(self.btn_pause_print, "#d97706", "#b45309")

        self.btn_stop_print = tk.Button(
            f_action_sub, text=tr("btn_stop"),
            font=("Segoe UI", 9, "bold"), bg="#dc2626", fg="#ffffff",
            activebackground="#b91c1c", activeforeground="#ffffff",
            relief="flat", bd=0, pady=7, cursor="hand2",
            command=self.stop_batch_print, state="normal"
        )
        self.btn_stop_print.pack(side=tk.RIGHT, expand=True, fill=tk.X, padx=(4, 0))
        self._bind_hover(self.btn_stop_print, "#dc2626", "#b91c1c")

        # Card 5: Alat Simulasi & Koreksi Antrean (Admin Only - Collapsible)
        self.card_sim = tk.Frame(
            right_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1",
            padx=10, pady=8
        )
        self.card_sim.pack(fill=tk.X, pady=(0, 8))

        self.sim_expanded = False
        self.btn_toggle_sim = ttk.Button(
            self.card_sim, text=tr("btn_sim_tools"), style="Toolbar.TButton",
            cursor="hand2", command=self.toggle_sim_panel
        )
        self.btn_toggle_sim.pack(fill=tk.X)

        self.f_sim_body = tk.Frame(self.card_sim, bg="#ffffff", pady=6)

        self.chk_simulation = ttk.Checkbutton(self.f_sim_body, text=tr("chk_sim_mode"), variable=self.is_simulation)
        self.chk_simulation.pack(anchor="w", pady=2)

        self.chk_auto_judge = ttk.Checkbutton(self.f_sim_body, text=tr("chk_auto_judge"), variable=self.auto_judge_sim)
        self.chk_auto_judge.pack(anchor="w", pady=2)

        self.btn_resync_queue = ttk.Button(self.f_sim_body, text=tr("btn_resync_queue"), command=self.manual_resync_queue)
        self.btn_resync_queue.pack(fill=tk.X, pady=(4, 3))

        f_j = tk.Frame(self.f_sim_body, bg="#ffffff")
        f_j.pack(fill=tk.X, pady=(2, 2))
        self.btn_judge_ok = ttk.Button(f_j, text=tr("btn_judge_ok"), command=lambda: self.simulate_judge(True))
        self.btn_judge_ok.pack(fill=tk.X)

        f_j_fail = tk.Frame(self.f_sim_body, bg="#ffffff")
        f_j_fail.pack(fill=tk.X, pady=(2, 2))
        self.btn_judge_ng = ttk.Button(
            f_j_fail, text=tr("btn_judge_ng_noread"),
            command=lambda: self.simulate_judge(False, side1_val="(No Read)", side2_val="(No Read)")
        )
        self.btn_judge_ng.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        self.btn_judge_ng_mismatch = ttk.Button(
            f_j_fail, text=tr("btn_judge_ng_mismatch"),
            command=lambda: self.simulate_judge(False, side1_val="SIM_MISMATCH_QR", side2_val="SIM_MISMATCH_QR")
        )
        self.btn_judge_ng_mismatch.pack(side=tk.RIGHT, expand=True, fill=tk.X, padx=(2, 0))

        # Card 6: Tombol Akses Web Analytics (Di bawah Alat Simulasi)
        self.card_web_ana = tk.Frame(
            right_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1",
            padx=10, pady=8
        )
        self.card_web_ana.pack(fill=tk.X)

        self.btn_web_ana = ttk.Button(
            self.card_web_ana, text=tr("btn_web_analytics"), style="Accent.TButton",
            cursor="hand2", command=self.open_web_analytics
        )
        self.btn_web_ana.pack(fill=tk.X)

        # Card 7: Last NG Capture (v3.0)
        self.card_last_ng = tk.Frame(
            right_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1",
            padx=10, pady=8
        )
        self.card_last_ng.pack(fill=tk.X, pady=(0, 8))

        f_ng_head = tk.Frame(self.card_last_ng, bg="#ffffff")
        f_ng_head.pack(fill=tk.X, pady=(0, 4))

        self.lbl_ng_title = tk.Label(
            f_ng_head, text=tr("card_last_ng"),
            font=("Segoe UI", 9, "bold"), fg="#0f172a", bg="#ffffff"
        )
        self.lbl_ng_title.pack(side=tk.LEFT)

        self.lbl_ng_badge = tk.Label(
            f_ng_head, text="READY",
            font=("Segoe UI", 7, "bold"), fg="#64748b", bg="#f1f5f9",
            padx=6, pady=1
        )
        self.lbl_ng_badge.pack(side=tk.RIGHT)

        # Box info metadata lengkap (Box #, SKU, Coupon QR, Material Code)
        f_ng_meta = tk.Frame(self.card_last_ng, bg="#f8fafc", padx=8, pady=5, highlightthickness=1, highlightbackground="#e2e8f0")
        f_ng_meta.pack(fill=tk.X, pady=(0, 4))

        self.lbl_ng_info = tk.Label(
            f_ng_meta, text="Box #- | SKU: - | --:--:--",
            font=("Segoe UI", 8, "bold"), fg="#0f172a", bg="#f8fafc", anchor="w"
        )
        self.lbl_ng_info.pack(fill=tk.X)

        self.lbl_ng_qr = tk.Label(
            f_ng_meta, text="Coupon QR: -",
            font=("Segoe UI", 8, "bold"), fg="#dc2626", bg="#f8fafc", anchor="w"
        )
        self.lbl_ng_qr.pack(fill=tk.X, pady=(2, 0))

        self.lbl_ng_mat = tk.Label(
            f_ng_meta, text="Material Code: -",
            font=("Segoe UI", 8), fg="#334155", bg="#f8fafc", anchor="w"
        )
        self.lbl_ng_mat.pack(fill=tk.X, pady=(1, 0))

        self.lbl_ng_image = tk.Label(
            self.card_last_ng, bg="#f1f5f9", relief="solid", bd=1,
            cursor="hand2"
        )
        self.lbl_ng_image.pack(fill=tk.X, pady=(0, 2))
        self.lbl_ng_image.bind("<Button-1>", lambda e: self._on_click_ng_image())

        self.lbl_ng_hint = tk.Label(
            self.card_last_ng, text=tr("ng_click_zoom"),
            font=("Segoe UI", 7), fg="#94a3b8", bg="#ffffff"
        )
        self.lbl_ng_hint.pack(anchor="e")

        self._init_ng_placeholder()

        # Card 8: Ink Cartridge Level (v3.0)
        self.card_ink_level = tk.Frame(
            right_pane, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1",
            padx=10, pady=8
        )
        self.card_ink_level.pack(fill=tk.X, pady=(0, 8))

        f_ink_head = tk.Frame(self.card_ink_level, bg="#ffffff")
        f_ink_head.pack(fill=tk.X, pady=(0, 4))

        self.lbl_ink_title = tk.Label(
            f_ink_head, text=tr("card_ink_level"),
            font=("Segoe UI", 9, "bold"), fg="#0f172a", bg="#ffffff"
        )
        self.lbl_ink_title.pack(side=tk.LEFT)

        self.lbl_ink_time = tk.Label(
            f_ink_head, text="-",
            font=("Segoe UI", 7), fg="#94a3b8", bg="#ffffff"
        )
        self.lbl_ink_time.pack(side=tk.RIGHT)

        self.f_ink_bars = tk.Frame(self.card_ink_level, bg="#ffffff")
        self.f_ink_bars.pack(fill=tk.X, pady=(2, 0))

        self.lbl_ink_empty = tk.Label(
            self.f_ink_bars, text=tr("ink_waiting"),
            font=("Segoe UI", 8), fg="#94a3b8", bg="#ffffff", pady=4
        )
        self.lbl_ink_empty.pack(fill=tk.X)
        if self.current_ink_levels:
            self.update_ink_level_ui(self.current_ink_levels, is_online=False)

    def _init_ng_placeholder(self):
        """Menampilkan gambar placeholder saat belum ada kejadian NG"""
        try:
            pil_img = self.ng_image_manager.get_placeholder_pil(
                target_width=250, target_height=140, text=tr("ng_no_capture")
            )
            if pil_img and hasattr(self, 'lbl_ng_image'):
                self.current_ng_photo = ImageTk.PhotoImage(pil_img)
                self.lbl_ng_image.config(image=self.current_ng_photo)
        except Exception:
            pass

    def _on_click_ng_image(self):
        """Membuka gambar NG dalam ukuran asli saat diklik"""
        if getattr(self, 'current_ng_image_path', None) and os.path.exists(self.current_ng_image_path):
            self.ng_image_manager.open_image_fullscreen(self.current_ng_image_path)

    def _schedule_hardware_ui_refresh(self):
        """Loop refresh GUI per detik agar lampu indikator hardware di header selalu sinkron real-time"""
        try:
            if not hasattr(self, 'root') or not self.root.winfo_exists():
                return
            self.update_hardware_indicators()
            self._refresh_timer_id = self.root.after(1000, self._schedule_hardware_ui_refresh)
        except Exception:
            pass

    def _start_hardware_watchdog_thread(self):
        """
        Watchdog background thread:
        Memantau koneksi aktual printer (Heartbeat STATUS) dan scanner secara berkala (tiap 3 detik).
        Mendeteksi kabel lepas seketika dan memperbarui status sistem secara real-time.
        Dilengkapi filter debounce printer dan daemon auto-reconnect untuk scanner Keyence (v3.0).
        """
        def _watchdog_loop():
            time.sleep(2.0)
            printer_fail_count = 0
            last_printer_check = 0.0
            PRINTER_CHECK_INTERVAL = 9.0  # Polling santai setiap 9 detik saat standby (ver6.7)
            while True:
                try:
                    now = time.time()
                    # 1. Pantau Printer Omega MX secara santai (tiap 9s) dengan Filter Debounce (2x kegagalan berturut-turut)
                    if not getattr(self, 'is_printing', False) and not self.check_is_simulation():
                        if now - last_printer_check >= PRINTER_CHECK_INTERVAL:
                            last_printer_check = now
                            try:
                                ip = self.ip_addr.get().strip()
                                port = int(self.ip_port.get().strip())
                            except Exception:
                                ip = "192.168.100.10"
                                port = 6008

                            is_online, rep = self.printer.check_status(ip, port)
                            if is_online:
                                printer_fail_count = 0
                                if not getattr(self, 'printer_connected', False):
                                    self.printer_connected = True
                                    self.log_msg(f"[PRINTER] Printer Omega MX ({ip}:{port}) Terhubung (Aktif).")
                                    self._dismiss_alarm_popup("printer")
                            else:
                                printer_fail_count += 1
                                if printer_fail_count >= 2 and getattr(self, 'printer_connected', False):
                                    self.printer_connected = False
                                    self.log_msg(f"[ALARM PRINTER] Koneksi ke Printer Omega MX ({ip}:{port}) Terputus! ({rep})")
                                    if not getattr(self, '_manual_disconnect_printer', False):
                                        if getattr(self, 'is_printing', False) and not self.is_simulation.get():
                                            self.pause_requested = True
                                            self.log_msg(f"[ALARM PRINTER] Printer terputus saat cetak! Batch otomatis di-PAUSE & Konveyor STOP.")
                                            self._sync_pause_button_ui()
                                            self._sync_conveyor_permissive()
                                        self.root.after(0, lambda: self.show_hardware_alarm_popup("printer"))
                    elif self.check_is_simulation():
                        self.printer_connected = True

                    # 2. Pantau & Auto-Reconnect Scanner Keyence 1 (Sisi A)
                    if (getattr(self, '_scanner1_auto_reconnect_enabled', False) and 
                        not getattr(self, 'is_listening1', False) and 
                        not getattr(self, '_manual_disconnect_s1', False) and 
                        not self.check_is_simulation()):
                        try:
                            if self.connect_scanner(1, silent=True):
                                self.log_msg("[AUTO-RECONNECT] Scanner 1 (Sisi A) Terhubung Kembali Secara Otomatis.")
                                self._dismiss_alarm_popup("scanner1")
                        except Exception:
                            pass

                    # 3. Pantau & Auto-Reconnect Scanner Keyence 2 (Sisi B)
                    if (getattr(self, '_scanner2_auto_reconnect_enabled', False) and 
                        not getattr(self, 'is_listening2', False) and 
                        not getattr(self, '_manual_disconnect_s2', False) and 
                        not self.check_is_simulation()):
                        try:
                            if self.connect_scanner(2, silent=True):
                                self.log_msg("[AUTO-RECONNECT] Scanner 2 (Sisi B) Terhubung Kembali Secara Otomatis.")
                                self._dismiss_alarm_popup("scanner2")
                        except Exception:
                            pass

                except Exception:
                    pass
                time.sleep(3.0)

        t = threading.Thread(target=_watchdog_loop, daemon=True)
        t.start()

    def _start_ink_polling_thread(self):
        """Memulai background daemon untuk polling level tinta per 10 menit (600s)"""
        def _ink_loop():
            # Jeda awal 3 detik agar GUI utama dan koneksi socket stabil
            time.sleep(3.0)
            while True:
                try:
                    self.query_ink_levels()
                except Exception:
                    pass
                for _ in range(600):
                    time.sleep(1.0)
        t = threading.Thread(target=_ink_loop, daemon=True)
        t.start()

    def query_ink_levels(self):
        """
        Mengambil level persentase tinta seluruh cartridge aktif via INKV.
        - Jika printer terhubung: perbarui data dan simpan ke disk sebagai data terakhir.
        - Jika printer terputus (offline): pertahankan & tampilkan data riil terakhir dengan tanda (Offline).
        """
        # Jika batch cetak sedang aktif menembakkan MFD, lewati query ini agar tidak mengganggu jalur transmisi
        if getattr(self, 'is_printing', False):
            return getattr(self, 'current_ink_levels', [])

        try:
            ip = self.ip_addr.get().strip()
            port = int(self.ip_port.get().strip())
        except Exception:
            ip = "192.168.100.10"
            port = 6008

        levels = self.printer.get_ink_levels(ip, port)
        if levels:
            now_str = datetime.datetime.now().strftime("%H:%M")
            self.current_ink_levels = levels
            self.ink_last_updated = now_str
            self.ink_is_online = True
            try:
                self.data_manager.save_last_ink_levels(levels, now_str)
            except Exception:
                pass
            self.update_ink_level_ui(levels, is_online=True)
            return levels
        else:
            # Gagal connect / offline: pertahankan data riil terakhir yang tersimpan jika ada
            self.ink_is_online = False
            if not getattr(self, 'current_ink_levels', None):
                try:
                    c_levels, c_time = self.data_manager.load_last_ink_levels()
                    if c_levels:
                        self.current_ink_levels = c_levels
                        self.ink_last_updated = c_time
                except Exception:
                    pass
            self.update_ink_level_ui(getattr(self, 'current_ink_levels', []), is_online=False)
            return getattr(self, 'current_ink_levels', [])

    def update_ink_level_ui(self, levels, is_online=True):
        """Memperbarui bar level tinta di panel GUI secara thread-safe dan dinamis (2-4 cartridge)"""
        def _apply():
            if not hasattr(self, 'f_ink_bars'):
                return
            self.current_ink_levels = levels or []
            self.ink_is_online = is_online

            if hasattr(self, 'lbl_ink_time'):
                if not levels:
                    self.lbl_ink_time.config(text=tr("ink_offline") if not is_online else "-")
                else:
                    t_str = self.ink_last_updated or datetime.datetime.now().strftime("%H:%M")
                    if is_online:
                        self.lbl_ink_time.config(text=t_str)
                    else:
                        self.lbl_ink_time.config(text=f"{t_str} (Offline)")

            for widget in self.f_ink_bars.winfo_children():
                widget.destroy()

            if not levels:
                lbl_msg = tr("ink_offline") if not is_online else tr("ink_waiting")
                lbl = tk.Label(
                    self.f_ink_bars, text=lbl_msg,
                    font=("Segoe UI", 8), fg="#94a3b8", bg="#ffffff", pady=4
                )
                lbl.pack(fill=tk.X)
                return

            for item in levels:
                c_num = item.get("cartridge", 1)
                lvl = float(item.get("level", 0.0))
                status = item.get("status", "ok")

                if status == "critical" or lvl < 15.0:
                    bar_color = "#dc2626"
                elif status == "warning" or lvl <= 30.0:
                    bar_color = "#d97706"
                else:
                    bar_color = "#16a34a"

                f_row = tk.Frame(self.f_ink_bars, bg="#ffffff")
                f_row.pack(fill=tk.X, pady=(2, 3))

                f_lbls = tk.Frame(f_row, bg="#ffffff")
                f_lbls.pack(fill=tk.X)

                lbl_name = tk.Label(
                    f_lbls, text=f"{tr('lbl_cartridge')} {c_num}",
                    font=("Segoe UI", 8, "bold"), fg="#334155", bg="#ffffff"
                )
                lbl_name.pack(side=tk.LEFT)

                lbl_val = tk.Label(
                    f_lbls, text=f"{lvl:.1f}%",
                    font=("Segoe UI", 8, "bold"), fg=bar_color, bg="#ffffff"
                )
                lbl_val.pack(side=tk.RIGHT)

                cv = tk.Canvas(f_row, height=8, bg="#f1f5f9", highlightthickness=1, highlightbackground="#e2e8f0", bd=0)
                cv.pack(fill=tk.X, pady=(2, 0))

                def _draw_bar(canvas=cv, pct=lvl, color=bar_color):
                    canvas.update_idletasks()
                    w = canvas.winfo_width()
                    if w <= 1:
                        w = 230
                    fill_w = max(0, min(w, int(w * (pct / 100.0))))
                    canvas.delete("all")
                    if fill_w > 0:
                        canvas.create_rectangle(0, 0, fill_w, 8, fill=color, outline="")

                cv.bind("<Configure>", lambda e, c=cv, p=lvl, clr=bar_color: _draw_bar(c, p, clr))
                _draw_bar(cv, lvl, bar_color)

        if threading.current_thread() is threading.main_thread():
            _apply()
        else:
            self.schedule_gui_callback(_apply)

    def _on_ftp_image_received(self, file_path):
        """Callback saat scanner menembakkan foto ke embedded FTP server"""
        def _apply():
            try:
                self.current_ng_image_path = file_path
                pil_thumb = self.ng_image_manager.get_thumbnail_pil(file_path, target_width=250, target_height=140)
                if pil_thumb and hasattr(self, 'lbl_ng_image'):
                    self.current_ng_photo = ImageTk.PhotoImage(pil_thumb)
                    self.lbl_ng_image.config(image=self.current_ng_photo)
            except Exception:
                pass
        try:
            self.root.after(0, _apply)
        except Exception:
            pass

    def trigger_ng_capture_update(self, box_no, box_sku, box_qr, box_mat, s1_str, s2_str):
        """Memperbarui card Last FAIL Capture secara thread-safe saat kardus dinilai FAIL"""
        keyence_errors = ["ERROR", "-ERROR-", "NG", "FAIL", "NOREAD", "NO-READ"]
        side = "Side A"
        reason = "MISMATCH"

        s1_upper = str(s1_str).upper()
        s2_upper = str(s2_str).upper()

        if any(e in s1_upper for e in keyence_errors) or s1_str != box_qr:
            side = "Side A"
            reason = "NOREAD" if any(e in s1_upper for e in keyence_errors) else "MISMATCH"
        elif any(e in s2_upper for e in keyence_errors) or s2_str != box_qr:
            side = "Side B"
            reason = "NOREAD" if any(e in s2_upper for e in keyence_errors) else "MISMATCH"

        now_dt = datetime.datetime.now()
        timestamp_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
        time_only = now_dt.strftime("%H:%M:%S")

        def _worker():
            is_sim = self.check_is_simulation()
            if not is_sim:
                # Jeda 0.35s agar transfer FTP dari Keyence selesai ditulis ke disk
                time.sleep(0.35)

            img_path = self.ng_image_manager.process_ng_capture(
                box_no=box_no,
                sku=box_sku,
                coupon_qr=box_qr,
                material_code=box_mat,
                timestamp_str=timestamp_str,
                incident_type=reason,
                side=side,
                is_sim=is_sim
            )

            self.current_ng_image_path = img_path
            pil_thumb = self.ng_image_manager.get_thumbnail_pil(img_path, target_width=250, target_height=140)

            def _apply_ui():
                try:
                    if pil_thumb and hasattr(self, 'lbl_ng_image'):
                        self.current_ng_photo = ImageTk.PhotoImage(pil_thumb)
                        self.lbl_ng_image.config(image=self.current_ng_photo)
                    if hasattr(self, 'lbl_ng_badge'):
                        self.lbl_ng_badge.config(text=f"{side.upper()} : {reason}", fg="#ffffff", bg="#dc2626")
                    if hasattr(self, 'lbl_ng_info'):
                        self.lbl_ng_info.config(text=f"Box #{box_no} | {box_sku} | {time_only}")
                    if hasattr(self, 'lbl_ng_qr'):
                        self.lbl_ng_qr.config(text=f"Coupon QR: {box_qr}")
                    if hasattr(self, 'lbl_ng_mat'):
                        self.lbl_ng_mat.config(text=f"Material Code: {box_mat}")
                except Exception as ex:
                    print(f"Error updating NG UI: {ex}")

            if threading.current_thread() is threading.main_thread():
                _apply_ui()
            else:
                try:
                    self.root.after(0, _apply_ui)
                except Exception:
                    pass

        if threading.current_thread() is threading.main_thread() and (self.check_is_simulation() or not getattr(self, 'is_printing', False)):
            _worker()
        else:
            threading.Thread(target=_worker, daemon=True).start()

    def toggle_sim_panel(self):
        """Buka / tutup panel alat simulasi & koreksi admin"""
        if getattr(self, 'sim_expanded', False):
            self.f_sim_body.pack_forget()
            self.btn_toggle_sim.config(text=tr("btn_sim_tools"))
            self.sim_expanded = False
        else:
            self.f_sim_body.pack(fill=tk.X, pady=(6, 0))
            self.btn_toggle_sim.config(text=tr("btn_sim_tools"))
            self.sim_expanded = True

    def draw_progress_gauge(self, processed, total, percent):
        """Menggambar visualisasi arc ring gauge progres batch secara responsif"""
        self._last_gauge_state = (processed, total, percent)
        if not hasattr(self, 'canvas_gauge'):
            return
        c = self.canvas_gauge
        c.delete("all")
        bbox = (24, 12, 148, 136)
        c.create_arc(bbox, start=180, extent=-180, style="arc", outline="#e2e8f0", width=13)
        arc_col = "#16a34a" if percent >= 100 else "#2563eb"
        extent = -180 * (min(max(percent, 0), 100) / 100.0)
        if percent > 0:
            c.create_arc(bbox, start=180, extent=extent, style="arc", outline=arc_col, width=13)

        c.create_text(86, 60, text=f"{percent}%", font=("Segoe UI", 16, "bold"), fill="#0f172a")
        c.create_text(86, 80, text=tr("gauge_progress"), font=("Segoe UI", 7, "bold"), fill="#64748b")

        c.create_text(218, 32, text=f"{processed} / {total}", font=("Segoe UI", 14, "bold"), fill="#0f172a")
        c.create_text(218, 52, text=tr("gauge_boxes_done"), font=("Segoe UI", 8), fill="#64748b")
        remaining = max(0, total - processed)
        c.create_text(218, 72, text=tr("gauge_remaining", rem=remaining), font=("Segoe UI", 9, "bold"), fill="#0f766e")

    def draw_conveyor(self, count):
        """Menggambar visualisasi lintasan konveyor dan kardus in-transit"""
        if not hasattr(self, 'canvas_conveyor'):
            return
        c = self.canvas_conveyor
        c.delete("all")
        c.create_line(20, 26, 260, 26, fill="#94a3b8", width=4)
        for rx in (20, 60, 100, 140, 180, 220, 260):
            c.create_oval(rx-4, 23, rx+4, 31, fill="#cbd5e1", outline="#64748b")

        c.create_text(50, 42, text=tr("conv_head_print"), font=("Segoe UI", 7), fill="#64748b")
        c.create_text(140, 42, text=tr("conv_dual_scanner"), font=("Segoe UI", 7), fill="#64748b")
        c.create_text(230, 42, text=tr("conv_pusher"), font=("Segoe UI", 7), fill="#64748b")

        stations = [(50, 14), (140, 14), (230, 14)]
        for i in range(min(count, 3)):
            bx, by = stations[i]
            c.create_rectangle(bx-14, by-10, bx+14, by+10, fill="#f59e0b", outline="#b45309", width=1)
            c.create_text(bx, by, text="BOX", font=("Segoe UI", 7, "bold"), fill="#ffffff")

    def build_history_tab(self):
        title_frame = ttk.Frame(self.tab_history, style="Surface.TFrame")
        title_frame.pack(fill=tk.X, pady=(0, 8))
        self.lbl_hist_title = ttk.Label(title_frame, text=tr("hist_title"), style="Surface.TLabel", font=("Segoe UI", 12, "bold"), foreground="#0f172a")
        self.lbl_hist_title.pack(side=tk.LEFT)
        
        # --- UI FILTER KALENDER ---
        self.lf_hist_filter = ttk.LabelFrame(self.tab_history, text=tr("hist_filter_frame"), padding="10")
        self.lf_hist_filter.pack(fill=tk.X, pady=(0, 8))
        
        self.rb_hist_last20 = ttk.Radiobutton(self.lf_hist_filter, text=tr("hist_last_20"), variable=self.history_filter, value="last_20", command=self.toggle_date_filter)
        self.rb_hist_last20.pack(side=tk.LEFT, padx=10)
        self.rb_hist_bydate = ttk.Radiobutton(self.lf_hist_filter, text=tr("hist_by_date"), variable=self.history_filter, value="by_date", command=self.toggle_date_filter)
        self.rb_hist_bydate.pack(side=tk.LEFT, padx=10)
        
        # Widget Kalender (Default disabled sampai Radio by_date dipilih)
        self.cal_start = DateEntry(self.lf_hist_filter, width=12, background='#1e3a8a', foreground='white', borderwidth=1, date_pattern='y-mm-dd', state='disabled', font=("Segoe UI", 9))
        self.cal_start.pack(side=tk.LEFT, padx=6)
        
        self.lbl_hist_date_to = ttk.Label(self.lf_hist_filter, text=tr("hist_date_to"))
        self.lbl_hist_date_to.pack(side=tk.LEFT, padx=2)
        
        self.cal_end = DateEntry(self.lf_hist_filter, width=12, background='#1e3a8a', foreground='white', borderwidth=1, date_pattern='y-mm-dd', state='disabled', font=("Segoe UI", 9))
        self.cal_end.pack(side=tk.LEFT, padx=6)
        
        self.btn_hist_show = ttk.Button(self.lf_hist_filter, text=tr("btn_show"), command=self.load_history_table)
        self.btn_hist_show.pack(side=tk.LEFT, padx=15)

        # --- CARD TABEL DATA HISTORI (Mengisi seluruh ruang vertikal sesuai UX ver5.0) ---
        hist_card = tk.Frame(
            self.tab_history, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1"
        )
        hist_card.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        self.hist_tree = ttk.Treeview(
            hist_card,
            columns=("waktu_mulai", "waktu_selesai", "durasi", "file_src", "load", "total_print", "total_ok", "total_ng", "unused", "laporan", "file_rep"), 
            displaycolumns=("waktu_mulai", "waktu_selesai", "durasi", "file_src", "load", "total_print", "total_ok", "total_ng", "unused", "laporan"),
            show='headings', height=10
        )
                                      
        self.hist_tree.heading("waktu_mulai", text=tr("hcol_start"), anchor=tk.CENTER)
        self.hist_tree.heading("waktu_selesai", text=tr("hcol_end"), anchor=tk.CENTER)
        self.hist_tree.heading("durasi", text=tr("hcol_duration"), anchor=tk.CENTER)
        self.hist_tree.heading("file_src", text=tr("hcol_source"), anchor=tk.W)
        self.hist_tree.heading("load", text=tr("hcol_total_data"), anchor=tk.CENTER)
        self.hist_tree.heading("total_print", text=tr("hcol_total_print"), anchor=tk.CENTER)
        self.hist_tree.heading("total_ok", text=tr("hcol_total_ok"), anchor=tk.CENTER)
        self.hist_tree.heading("total_ng", text=tr("hcol_total_ng"), anchor=tk.CENTER)
        self.hist_tree.heading("unused", text=tr("hcol_unused"), anchor=tk.CENTER)
        self.hist_tree.heading("laporan", text=tr("hcol_report"), anchor=tk.CENTER)
        
        self.hist_tree.column("waktu_mulai", width=135, minwidth=120, stretch=False, anchor=tk.CENTER)
        self.hist_tree.column("waktu_selesai", width=135, minwidth=120, stretch=False, anchor=tk.CENTER)
        self.hist_tree.column("durasi", width=85, minwidth=70, stretch=False, anchor=tk.CENTER)
        self.hist_tree.column("file_src", width=220, minwidth=150, stretch=False)
        self.hist_tree.column("load", width=75, minwidth=60, stretch=False, anchor=tk.CENTER)
        self.hist_tree.column("total_print", width=75, minwidth=60, stretch=False, anchor=tk.CENTER)
        self.hist_tree.column("total_ok", width=75, minwidth=60, stretch=False, anchor=tk.CENTER)
        self.hist_tree.column("total_ng", width=75, minwidth=60, stretch=False, anchor=tk.CENTER)
        self.hist_tree.column("unused", width=75, minwidth=60, stretch=False, anchor=tk.CENTER)
        self.hist_tree.column("laporan", width=145, minwidth=130, stretch=False, anchor=tk.CENTER)

        self.hist_tree.tag_configure("evenrow", background="#ffffff")
        self.hist_tree.tag_configure("oddrow", background="#f8fafc")

        self.hist_tree.bind("<Button-1>", self.on_hist_tree_click)
        self.hist_tree.bind("<Motion>", self.on_hist_tree_motion)

        sb_hist = ttk.Scrollbar(hist_card, orient="vertical")
        def _on_hist_tree_yview(*args):
            sb_hist.set(*args)
            if hasattr(self, '_update_hist_tree_overlays'):
                self._update_hist_tree_overlays()

        def _on_sb_hist_scroll(*args):
            self.hist_tree.yview(*args)
            if hasattr(self, '_update_hist_tree_overlays'):
                self._update_hist_tree_overlays()

        sb_hist.configure(command=_on_sb_hist_scroll)
        self.hist_tree.configure(yscrollcommand=_on_hist_tree_yview)
        self.hist_tree.bind("<Configure>", lambda e: self.root.after_idle(self._update_hist_tree_overlays) if hasattr(self, '_update_hist_tree_overlays') else None)
        self.hist_tree.bind("<MouseWheel>", lambda e: self.root.after_idle(self._update_hist_tree_overlays) if hasattr(self, '_update_hist_tree_overlays') else None)

        sb_hist.pack(side=tk.RIGHT, fill=tk.Y)
        self.hist_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        self.load_history_table()

            
    def _safe_get_str_var(self, var, default=""):
        try:
            val = var.get()
            return str(val).strip() if val is not None else default
        except Exception:
            return default

    def _safe_get_int_var(self, var, default=1):
        try:
            raw = var.get()
            if isinstance(raw, int):
                return raw
            raw_s = str(raw).strip()
            return int(raw_s) if raw_s else default
        except Exception:
            return default

    def _update_config_save_badge(self):
        """Memperbarui badge indikator status simpan konfigurasi pada Sticky Save Bar Tab Koneksi (ver8.4)."""
        if not hasattr(self, 'lbl_cfg_save_state'):
            return
        try:
            if getattr(self, '_config_dirty', False):
                self.lbl_cfg_save_state.config(
                    text=tr("cfg_status_unsaved"),
                    fg="#b45309", bg="#fffbeb", highlightbackground="#f59e0b"
                )
            else:
                saved_at = getattr(self, '_last_config_saved_at', None)
                txt = tr("cfg_status_saved_at", time=saved_at) if saved_at else tr("cfg_status_saved")
                self.lbl_cfg_save_state.config(
                    text=txt,
                    fg="#15803d", bg="#f0fdf4", highlightbackground="#86efac"
                )
        except Exception:
            pass

    def _mark_config_dirty(self, *args):
        if getattr(self, '_loading_config_flag', False):
            return
        self._config_dirty = True
        self._update_config_save_badge()

    def _bind_config_dirty_traces(self):
        if getattr(self, '_config_trace_bound', False):
            return
        self._config_trace_bound = True
        watched_attrs = [
            'ip_addr', 'ip_port', 'com_port', 'baudrate',
            'scanner1_ip', 'scanner1_port', 'scanner2_ip', 'scanner2_port',
            'dual_scan_timeout_var', 'pusher_delay_var', 'pusher_pulse_var', 'pass_pulse_var',
            'modbus_role', 'modbus_ip', 'modbus_port', 'modbus_com', 'modbus_baud',
            'modbus_databits', 'modbus_parity', 'modbus_stopbits', 'modbus_serial_mode',
            'slave_id', 'petani_base_url', 'petani_printer_key', 'petani_printer_secret', 'petani_timeout'
        ]
        for attr in watched_attrs:
            v = getattr(self, attr, None)
            if v is not None and hasattr(v, 'trace_add'):
                try:
                    v.trace_add('write', self._mark_config_dirty)
                except Exception:
                    pass

    def load_hardware_config(self):
        """Memuat konfigurasi hardware & API dari data/config.json dengan isolasi error per-field (ver8.4)."""
        cfg = self.data_manager.load_config()
        if not cfg:
            return
        self._loading_config_flag = True
        try:
            str_mappings = [
                ("printer_ip", "ip_addr"),
                ("printer_port", "ip_port"),
                ("com_port", "com_port"),
                ("baudrate", "baudrate"),
                ("scanner1_ip", "scanner1_ip"),
                ("scanner1_port", "scanner1_port"),
                ("scanner2_ip", "scanner2_ip"),
                ("scanner2_port", "scanner2_port"),
                ("dual_scan_timeout", "dual_scan_timeout_var"),
                ("pusher_delay", "pusher_delay_var"),
                ("pusher_pulse", "pusher_pulse_var"),
                ("pass_pulse", "pass_pulse_var"),
                ("modbus_role", "modbus_role"),
                ("modbus_ip", "modbus_ip"),
                ("modbus_port", "modbus_port"),
                ("modbus_com", "modbus_com"),
                ("modbus_baud", "modbus_baud"),
                ("modbus_databits", "modbus_databits"),
                ("modbus_parity", "modbus_parity"),
                ("modbus_stopbits", "modbus_stopbits"),
                ("modbus_serial_mode", "modbus_serial_mode"),
                ("petani_base_url", "petani_base_url"),
                ("petani_printer_key", "petani_printer_key"),
                ("petani_client_key", "petani_printer_key"),
                ("petani_printer_secret", "petani_printer_secret"),
                ("petani_client_secret", "petani_printer_secret"),
                ("petani_timeout", "petani_timeout"),
            ]
            for key, attr in str_mappings:
                if key in cfg and cfg[key] is not None and hasattr(self, attr):
                    try:
                        getattr(self, attr).set(str(cfg[key]).strip())
                    except Exception as e_fld:
                        print(f"Error loading config field {key}: {e_fld}")

            if "modbus_mode" in cfg and cfg["modbus_mode"] and hasattr(self, 'modbus_mode'):
                try:
                    self.modbus_mode.set(str(cfg["modbus_mode"]).strip())
                    self.on_modbus_mode_change(None)
                except Exception as e_mm:
                    print(f"Error loading modbus_mode: {e_mm}")

            if "slave_id" in cfg and hasattr(self, 'slave_id'):
                try:
                    sid_val = int(str(cfg["slave_id"]).strip())
                    self.slave_id.set(max(1, sid_val))
                except Exception:
                    self.slave_id.set(1)

            if hasattr(self, 'api_manager'):
                try:
                    self.api_manager.update_config(cfg)
                except Exception:
                    pass
            self._config_dirty = False
        finally:
            self._loading_config_flag = False
            self._update_config_save_badge()

    def save_hardware_config(self, show_msg=False):
        """Menyimpan seluruh konfigurasi hardware & API ke data/config.json dengan validasi aman (ver8.4)."""
        cfg = self.data_manager.load_config() or {}

        # Validasi & sanitasi angka kritikal agar 1 field kosong/invalid tidak pernah menggagalkan penyimpanan!
        def _clean_int_str(var, cfg_key, default_str, label, min_val=0):
            raw = self._safe_get_str_var(var, "")
            try:
                iv = int(float(raw))
                if iv < min_val:
                    raise ValueError(f"< {min_val}")
                clean_s = str(iv)
                if raw != clean_s:
                    self._loading_config_flag = True
                    try:
                        var.set(clean_s)
                    finally:
                        self._loading_config_flag = False
                return clean_s, True
            except Exception:
                if show_msg:
                    messagebox.showwarning(
                        "Input Tidak Valid",
                        f"Nilai '{label}' harus berupa angka (>= {min_val}).",
                        parent=self.root
                    )
                    return None, False
                fallback = str(cfg.get(cfg_key, default_str))
                return fallback, True

        dual_timeout_s, ok1 = _clean_int_str(self.dual_scan_timeout_var, "dual_scan_timeout", "2000", "Scan Pairing Timeout (ms)", min_val=100)
        if not ok1: return False
        pusher_delay_s, ok2 = _clean_int_str(self.pusher_delay_var, "pusher_delay", "0", "Pusher Delay (ms)", min_val=0)
        if not ok2: return False
        pusher_pulse_s, ok3 = _clean_int_str(self.pusher_pulse_var, "pusher_pulse", "500", "Pusher Pulse (ms)", min_val=50)
        if not ok3: return False
        pass_pulse_s, ok3b = _clean_int_str(self.pass_pulse_var, "pass_pulse", "800", "PASS Pulse (ms)", min_val=50)
        if not ok3b: return False
        petani_timeout_s, ok4 = _clean_int_str(self.petani_timeout, "petani_timeout", "10", "Timeout API Petani (dtk)", min_val=1)
        if not ok4: return False

        # Aman dari TclError ketika Entry Slave ID sedang kosong
        prev_slave = 1
        try:
            prev_slave = max(1, int(cfg.get("slave_id", 1)))
        except Exception:
            prev_slave = 1
        slave_val = max(1, self._safe_get_int_var(self.slave_id, default=prev_slave))
        try:
            self._loading_config_flag = True
            self.slave_id.set(slave_val)
        finally:
            self._loading_config_flag = False

        cfg.update({
            "printer_ip": self._safe_get_str_var(self.ip_addr, cfg.get("printer_ip", "192.168.100.10")),
            "printer_port": self._safe_get_str_var(self.ip_port, cfg.get("printer_port", "6008")),
            "com_port": self._safe_get_str_var(self.com_port, ""),
            "baudrate": self._safe_get_str_var(self.baudrate, "9600"),
            "scanner1_ip": self._safe_get_str_var(self.scanner1_ip, cfg.get("scanner1_ip", "192.168.100.100")),
            "scanner1_port": self._safe_get_str_var(self.scanner1_port, cfg.get("scanner1_port", "9004")),
            "scanner2_ip": self._safe_get_str_var(self.scanner2_ip, cfg.get("scanner2_ip", "192.168.100.101")),
            "scanner2_port": self._safe_get_str_var(self.scanner2_port, cfg.get("scanner2_port", "9004")),
            "dual_scan_timeout": dual_timeout_s,
            "pusher_delay": pusher_delay_s,
            "pusher_pulse": pusher_pulse_s,
            "pass_pulse": pass_pulse_s,
            "modbus_mode": self.modbus_mode.get() if hasattr(self, 'modbus_mode') else cfg.get("modbus_mode", "TCP"),
            "modbus_role": self._safe_get_str_var(self.modbus_role, cfg.get("modbus_role", "Server (Opsi B: PLC TCPMDR/W)")) if hasattr(self, 'modbus_role') else "Server (Opsi B: PLC TCPMDR/W)",
            "modbus_ip": self._safe_get_str_var(self.modbus_ip, cfg.get("modbus_ip", "127.0.0.1")),
            "modbus_port": self._safe_get_str_var(self.modbus_port, cfg.get("modbus_port", "502")),
            "modbus_com": self._safe_get_str_var(self.modbus_com, "COM1"),
            "modbus_baud": self._safe_get_str_var(self.modbus_baud, "9600"),
            "modbus_databits": self._safe_get_str_var(self.modbus_databits, "8"),
            "modbus_parity": self._safe_get_str_var(self.modbus_parity, "Even"),
            "modbus_stopbits": self._safe_get_str_var(self.modbus_stopbits, "1"),
            "modbus_serial_mode": self._safe_get_str_var(self.modbus_serial_mode, "RTU"),
            "slave_id": slave_val,
            "petani_base_url": self._safe_get_str_var(self.petani_base_url, "https://petani-nk.com") if hasattr(self, 'petani_base_url') else "https://petani-nk.com",
            "petani_printer_key": self._safe_get_str_var(self.petani_printer_key, "") if hasattr(self, 'petani_printer_key') else "",
            "petani_printer_secret": self._safe_get_str_var(self.petani_printer_secret, "") if hasattr(self, 'petani_printer_secret') else "",
            "petani_client_key": self._safe_get_str_var(self.petani_printer_key, "") if hasattr(self, 'petani_printer_key') else "",
            "petani_client_secret": self._safe_get_str_var(self.petani_printer_secret, "") if hasattr(self, 'petani_printer_secret') else "",
            "petani_timeout": petani_timeout_s,
            "language": i18n.get_lang()
        })
        success = self.data_manager.save_config(cfg)
        if hasattr(self, 'api_manager'):
            self.api_manager.update_config(cfg)
        if success:
            self._config_dirty = False
            self._last_config_saved_at = datetime.datetime.now().strftime("%H:%M:%S")
            self._update_config_save_badge()
        if show_msg:
            if success:
                messagebox.showinfo("OK", "Seluruh konfigurasi (Printer, Scanner, Scan Pairing, Pusher Delay/Pulse, Modbus, & API) berhasil disimpan ke data/config.json!", parent=self.root)
                self.log_msg(f"Konfigurasi berhasil disimpan ke data/config.json (Pairing={dual_timeout_s}ms, Delay={pusher_delay_s}ms, PusherPulse={pusher_pulse_s}ms, PassPulse={pass_pulse_s}ms).")
            else:
                messagebox.showerror("Error", "Gagal menyimpan konfigurasi ke data/config.json. Pastikan aplikasi memiliki izin tulis pada folder data/.", parent=self.root)
        return success

    def build_connectivity_tab(self):
        # --- STICKY CONFIG SAVE BAR (Selalu terlihat di atas tanpa scroll - ver8.4) ---
        sticky_bar = tk.Frame(
            self.tab_connectivity, bg="#ffffff", padx=14, pady=8,
            highlightthickness=1, highlightbackground="#cbd5e1"
        )
        sticky_bar.pack(side=tk.TOP, fill=tk.X, padx=4, pady=(4, 6))

        self.lbl_cfg_save_state = tk.Label(
            sticky_bar, text=tr("cfg_status_saved"),
            font=("Segoe UI", 8, "bold"),
            fg="#15803d", bg="#f0fdf4",
            highlightthickness=1, highlightbackground="#86efac",
            padx=10, pady=4
        )
        self.lbl_cfg_save_state.pack(side=tk.LEFT)

        self.lbl_cfg_sticky_hint = tk.Label(
            sticky_bar, text=tr("cfg_sticky_hint"),
            font=("Segoe UI", 8), fg="#64748b", bg="#ffffff"
        )
        self.lbl_cfg_sticky_hint.pack(side=tk.LEFT, padx=(12, 8))

        self.btn_save_all_cfg = tk.Button(
            sticky_bar, text=tr("btn_save_all_cfg"),
            font=("Segoe UI", 9, "bold"),
            bg="#2563eb", fg="#ffffff",
            activebackground="#1d4ed8", activeforeground="#ffffff",
            relief="flat", bd=0, padx=16, pady=5, cursor="hand2",
            command=lambda: self.save_hardware_config(show_msg=True)
        )
        self.btn_save_all_cfg.pack(side=tk.RIGHT)
        self._bind_hover(self.btn_save_all_cfg, "#2563eb", "#1d4ed8")

        # Buat scrollable container di tab_connectivity agar seluruh section (Printer, Scanner, Modbus, API) dapat diakses nyaman di semua resolusi monitor
        canvas = tk.Canvas(self.tab_connectivity, bg="#f1f5f9", highlightthickness=0)
        v_scroll = ttk.Scrollbar(self.tab_connectivity, orient="vertical", command=canvas.yview)
        scroll_content = ttk.Frame(canvas, style="Surface.TFrame")

        scroll_content.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas_window = canvas.create_window((0, 0), window=scroll_content, anchor="nw")

        def _on_canvas_configure(event):
            canvas.itemconfig(canvas_window, width=event.width)
        canvas.bind("<Configure>", _on_canvas_configure)

        def _on_mousewheel(event):
            if str(getattr(self, 'active_nav', '')) == "conn":
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.tab_connectivity.bind_all("<MouseWheel>", _on_mousewheel)

        v_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        canvas.configure(yscrollcommand=v_scroll.set)

        # --- 1. PRINTER GROUP ---
        self.lf_conn_printer = ttk.LabelFrame(scroll_content, text=tr("conn_printer_group"), padding="12")
        self.lf_conn_printer.pack(fill=tk.X, pady=(2, 8))
        ttk.Label(self.lf_conn_printer, text="IP:").grid(row=0, column=0)
        ttk.Entry(self.lf_conn_printer, textvariable=self.ip_addr, width=15).grid(row=0, column=1, padx=5)
        ttk.Label(self.lf_conn_printer, text="Port:").grid(row=0, column=2)
        ttk.Entry(self.lf_conn_printer, textvariable=self.ip_port, width=7).grid(row=0, column=3, padx=5)
        self.btn_test_printer = ttk.Button(self.lf_conn_printer, text=tr("btn_test_conn"), command=self.test_tcp)
        self.btn_test_printer.grid(row=0, column=4, padx=10)
        self.btn_save_printer_cfg = ttk.Button(self.lf_conn_printer, text=tr("btn_save_cfg"), command=lambda: self.save_hardware_config(show_msg=True))
        self.btn_save_printer_cfg.grid(row=0, column=5, padx=5)
        self.lbl_status_printer = tk.Label(self.lf_conn_printer, text=tr("lbl_disconnected"), fg="#dc2626", bg="#ffffff", font=("Segoe UI", 8, "bold"))
        self.lbl_status_printer.grid(row=0, column=6, padx=(10, 5))
       
        # --- 2. DUAL SCANNER GROUP ---
        self.lf_conn_scanner = ttk.LabelFrame(scroll_content, text=tr("conn_scanner_group"), padding="12")
        self.lf_conn_scanner.pack(fill=tk.X, pady=(0, 8))

        # Baris Atas: 2 Card Berdampingan (Scanner 1 & Scanner 2)
        grid_scanners = ttk.Frame(self.lf_conn_scanner)
        grid_scanners.pack(fill=tk.X, expand=True)
        grid_scanners.columnconfigure(0, weight=1)
        grid_scanners.columnconfigure(1, weight=1)

        # === SCANNER 1 (SISI A) ===
        self.lf_box_s1 = ttk.LabelFrame(grid_scanners, text=tr("conn_s1_box"), padding="10")
        self.lf_box_s1.grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        
        f_s1_net = ttk.Frame(self.lf_box_s1)
        f_s1_net.pack(fill=tk.X, pady=2)
        ttk.Label(f_s1_net, text="IP:").pack(side=tk.LEFT)
        ttk.Entry(f_s1_net, textvariable=self.scanner1_ip, width=14).pack(side=tk.LEFT, padx=3)
        ttk.Label(f_s1_net, text="Port:").pack(side=tk.LEFT, padx=(5, 0))
        ttk.Entry(f_s1_net, textvariable=self.scanner1_port, width=6).pack(side=tk.LEFT, padx=3)
        self.btn_conn_s1 = ttk.Button(f_s1_net, text=tr("btn_connect_s", id=1), command=lambda: self.toggle_scanner(1))
        self.btn_conn_s1.pack(side=tk.LEFT, padx=5)
        self.lbl_status_s1 = tk.Label(f_s1_net, text=tr("lbl_disconnected"), fg="#dc2626", bg="#ffffff", font=("Segoe UI", 8, "bold"))
        self.lbl_status_s1.pack(side=tk.LEFT, padx=5)
        
        f_s1_mon = ttk.Frame(self.lf_box_s1)
        f_s1_mon.pack(fill=tk.X, pady=4)
        self.lbl_scan_res1 = ttk.Label(f_s1_mon, text=tr("lbl_scan_result"))
        self.lbl_scan_res1.pack(side=tk.LEFT)
        self.ent_scan_monitor1 = ttk.Entry(f_s1_mon, textvariable=self.last_scan_result1, state='readonly')
        self.ent_scan_monitor1.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)

        # === SCANNER 2 (SISI B) ===
        self.lf_box_s2 = ttk.LabelFrame(grid_scanners, text=tr("conn_s2_box"), padding="10")
        self.lf_box_s2.grid(row=0, column=1, padx=(6, 0), sticky="nsew")
        
        f_s2_net = ttk.Frame(self.lf_box_s2)
        f_s2_net.pack(fill=tk.X, pady=2)
        ttk.Label(f_s2_net, text="IP:").pack(side=tk.LEFT)
        ttk.Entry(f_s2_net, textvariable=self.scanner2_ip, width=14).pack(side=tk.LEFT, padx=3)
        ttk.Label(f_s2_net, text="Port:").pack(side=tk.LEFT, padx=(5, 0))
        ttk.Entry(f_s2_net, textvariable=self.scanner2_port, width=6).pack(side=tk.LEFT, padx=3)
        self.btn_conn_s2 = ttk.Button(f_s2_net, text=tr("btn_connect_s", id=2), command=lambda: self.toggle_scanner(2))
        self.btn_conn_s2.pack(side=tk.LEFT, padx=5)
        self.lbl_status_s2 = tk.Label(f_s2_net, text=tr("lbl_disconnected"), fg="#dc2626", bg="#ffffff", font=("Segoe UI", 8, "bold"))
        self.lbl_status_s2.pack(side=tk.LEFT, padx=5)
        
        f_s2_mon = ttk.Frame(self.lf_box_s2)
        f_s2_mon.pack(fill=tk.X, pady=4)
        self.lbl_scan_res2 = ttk.Label(f_s2_mon, text=tr("lbl_scan_result"))
        self.lbl_scan_res2.pack(side=tk.LEFT)
        self.ent_scan_monitor2 = ttk.Entry(f_s2_mon, textvariable=self.last_scan_result2, state='readonly')
        self.ent_scan_monitor2.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=4)

        # Baris Bawah: Tombol Cepat Hubungkan Semua, Timeout Pairing & Info Logika
        f_s_footer = ttk.Frame(self.lf_conn_scanner)
        f_s_footer.pack(fill=tk.X, pady=(8, 0))
        self.btn_conn_both_s = ttk.Button(f_s_footer, text=tr("btn_connect_both"), command=self.connect_all_scanners)
        self.btn_conn_both_s.pack(side=tk.LEFT, padx=3)
        self.btn_disc_all_s = ttk.Button(f_s_footer, text=tr("btn_disconnect_all"), command=self.disconnect_all_scanners)
        self.btn_disc_all_s.pack(side=tk.LEFT, padx=3)
        
        self.lbl_pairing_timeout = ttk.Label(f_s_footer, text=tr("lbl_pairing_timeout"))
        self.lbl_pairing_timeout.pack(side=tk.LEFT, padx=(12, 2))
        ttk.Entry(f_s_footer, textvariable=self.dual_scan_timeout_var, width=6).pack(side=tk.LEFT, padx=2)
        self.btn_save_scanner_cfg = ttk.Button(f_s_footer, text=tr("btn_save_cfg"), command=lambda: self.save_hardware_config(show_msg=True))
        self.btn_save_scanner_cfg.pack(side=tk.LEFT, padx=(8, 2))

        self.lbl_scanner_info = ttk.Label(
            f_s_footer, 
            text=tr("lbl_scanner_info"),
            font=("Segoe UI", 8, "italic"),
            foreground="#64748b"
        )
        self.lbl_scanner_info.pack(side=tk.RIGHT, padx=5)

        # --- 3. MODBUS I/O GROUP ---
        self.io_frame = ttk.LabelFrame(scroll_content, text=tr("conn_modbus_group"), padding="12")
        self.io_frame.pack(fill=tk.X, pady=(0, 8))

        # Header: Mode & Slave ID
        header_f = ttk.Frame(self.io_frame)
        header_f.pack(fill=tk.X, pady=(0, 4))
        
        ttk.Label(header_f, text="Mode:").pack(side=tk.LEFT)
        self.modbus_mode = ttk.Combobox(header_f, values=["TCP", "RTU"], width=7, state="readonly")
        self.modbus_mode.set("TCP")
        self.modbus_mode.pack(side=tk.LEFT, padx=5)
        self.modbus_mode.bind("<<ComboboxSelected>>", lambda e: [self.on_modbus_mode_change(e), self._mark_config_dirty()])

        ttk.Label(header_f, text="Peran:").pack(side=tk.LEFT, padx=(8, 2))
        self.cb_modbus_role = ttk.Combobox(header_f, textvariable=self.modbus_role,
                                            values=["Server (Opsi B: PLC TCPMDR/W)", "Client (Opsi A: PC Request)"],
                                            width=28, state="readonly")
        self.cb_modbus_role.pack(side=tk.LEFT, padx=4)

        ttk.Label(header_f, text="Slave ID:").pack(side=tk.LEFT, padx=(8, 2))
        ttk.Entry(header_f, textvariable=self.slave_id, width=5).pack(side=tk.LEFT)

        # Container untuk Dynamic Settings (TCP vs RTU)
        self.modbus_settings_container = ttk.Frame(self.io_frame)
        self.modbus_settings_container.pack(fill=tk.X, pady=6)
        
        # Area Tombol Aksi I/O (Baris 1: Start Monitor & Uji Sinyal O0 / O1 / O6 - ver8.5)
        action_bar = ttk.Frame(self.io_frame)
        action_bar.pack(fill=tk.X, pady=(2, 4))

        self.btn_io_connect = ttk.Button(action_bar, text=tr("btn_start_io"), command=self.toggle_io_monitoring)
        self.btn_io_connect.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_test_reject = ttk.Button(action_bar, text=tr("btn_test_pusher"), command=self.manual_test_rejector)
        self.btn_test_reject.pack(side=tk.LEFT, padx=5)

        self.btn_test_alarm = ttk.Button(action_bar, text=tr("btn_test_alarm"), command=self.manual_test_alarm)
        self.btn_test_alarm.pack(side=tk.LEFT, padx=5)

        self.btn_test_pass = ttk.Button(action_bar, text=tr("btn_test_pass"), command=self.manual_test_pass_signal)
        self.btn_test_pass.pack(side=tk.LEFT, padx=5)

        # Area Parameter Timing Pulsa (Baris 2: Pusher Delay, Pusher Pulse, PASS Pulse, Simpan - ver8.5)
        timing_bar = ttk.Frame(self.io_frame)
        timing_bar.pack(fill=tk.X, pady=(2, 8))

        self.lbl_pusher_delay = ttk.Label(timing_bar, text=tr("lbl_pusher_delay"))
        self.lbl_pusher_delay.pack(side=tk.LEFT, padx=(0, 2))
        ttk.Entry(timing_bar, textvariable=self.pusher_delay_var, width=6).pack(side=tk.LEFT, padx=2)

        self.lbl_pusher_pulse = ttk.Label(timing_bar, text=tr("lbl_pusher_pulse"))
        self.lbl_pusher_pulse.pack(side=tk.LEFT, padx=(12, 2))
        ttk.Entry(timing_bar, textvariable=self.pusher_pulse_var, width=5).pack(side=tk.LEFT, padx=2)

        self.lbl_pass_pulse = ttk.Label(timing_bar, text=tr("lbl_pass_pulse"))
        self.lbl_pass_pulse.pack(side=tk.LEFT, padx=(12, 2))
        ttk.Entry(timing_bar, textvariable=self.pass_pulse_var, width=5).pack(side=tk.LEFT, padx=2)

        self.btn_save_modbus_cfg = ttk.Button(timing_bar, text=tr("btn_save_cfg"), command=lambda: self.save_hardware_config(show_msg=True))
        self.btn_save_modbus_cfg.pack(side=tk.LEFT, padx=(12, 2))

        # --- PEMETAAN DAN DESKRIPSI ALAMAT I/O (DI / DO) ---
        self.lf_io_mapping = ttk.LabelFrame(self.io_frame, text=tr("conn_io_map_group"), padding="10")
        self.lf_io_mapping.pack(fill=tk.X, pady=(2, 0))

        col_input = ttk.Frame(self.lf_io_mapping)
        col_input.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 15))

        col_output = ttk.Frame(self.lf_io_mapping)
        col_output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(15, 5))

        # Header Kolom
        self.lbl_io_input_hdr = ttk.Label(col_input, text=tr("lbl_io_input_hdr"), font=("Segoe UI", 9, "bold"), foreground="#0f172a")
        self.lbl_io_input_hdr.pack(anchor=tk.W, pady=(0, 6))
        self.lbl_io_output_hdr = ttk.Label(col_output, text=tr("lbl_io_output_hdr"), font=("Segoe UI", 9, "bold"), foreground="#0f172a")
        self.lbl_io_output_hdr.pack(anchor=tk.W, pady=(0, 6))

        self.di_leds = []
        self.do_leds = []
        self.di_label_pairs = []
        self.do_label_pairs = []

        di_data = [
            ("I0", "10001", "di0_title", "di0_desc"),
            ("I1", "10002", "di1_title", "di1_desc"),
            ("I2", "10003", "di2_title", "di2_desc"),
            ("I3", "10004", "di3_title", "di3_desc"),
            ("I4", "10005", "di4_title", "di4_desc"),
            ("I5", "10006", "di5_title", "di5_desc")
        ]

        do_data = [
            ("O0", "00001", "do0_title", "do0_desc"),
            ("O1", "00002", "do1_title", "do1_desc"),
            ("O2", "00003", "do2_title", "do2_desc"),
            ("O3", "00004", "do3_title", "do3_desc"),
            ("O4", "00005", "do4_title", "do4_desc"),
            ("O5", "00006", "do5_title", "do5_desc"),
            ("O6", "00007", "do6_title", "do6_desc")
        ]

        for code, addr, t_key, d_key in di_data:
            r = ttk.Frame(col_input)
            r.pack(fill=tk.X, pady=2)
            led = tk.Frame(r, width=13, height=13, bg="#cbd5e1", highlightthickness=1, highlightbackground="#94a3b8")
            led.pack(side=tk.LEFT, padx=(0, 6))
            self.di_leds.append(led)
            ttk.Label(r, text=f"[{code}] {addr} :", font=("Consolas", 8, "bold"), width=14).pack(side=tk.LEFT)
            lbl_t = ttk.Label(r, text=tr(t_key), font=("Segoe UI", 8, "bold"))
            lbl_t.pack(side=tk.LEFT)
            lbl_d = ttk.Label(r, text=f" — {tr(d_key)}", font=("Segoe UI", 8, "italic"), foreground="#64748b")
            lbl_d.pack(side=tk.LEFT)
            self.di_label_pairs.append((lbl_t, lbl_d, t_key, d_key))

        for code, addr, t_key, d_key in do_data:
            r = ttk.Frame(col_output)
            r.pack(fill=tk.X, pady=2)
            led = tk.Frame(r, width=13, height=13, bg="#cbd5e1", highlightthickness=1, highlightbackground="#94a3b8")
            led.pack(side=tk.LEFT, padx=(0, 6))
            self.do_leds.append(led)
            ttk.Label(r, text=f"[{code}] {addr} :", font=("Consolas", 8, "bold"), width=14).pack(side=tk.LEFT)
            lbl_t = ttk.Label(r, text=tr(t_key), font=("Segoe UI", 8, "bold"))
            lbl_t.pack(side=tk.LEFT)
            lbl_d = ttk.Label(r, text=f" — {tr(d_key)}", font=("Segoe UI", 8, "italic"), foreground="#64748b")
            lbl_d.pack(side=tk.LEFT)
            self.do_label_pairs.append((lbl_t, lbl_d, t_key, d_key))

        # Panggil fungsi pertama kali untuk set view TCP
        self.on_modbus_mode_change(None)

        # --- 4. API PETANI APP (PRINTER BENDERANG) - ver8.0 ---
        self.petani_api_frame = ttk.LabelFrame(scroll_content, text=tr("conn_petani_api_group"), padding="12")
        self.petani_api_frame.pack(fill=tk.X, pady=(0, 8))

        petani_hdr = ttk.Frame(self.petani_api_frame)
        petani_hdr.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(
            petani_hdr,
            text="Endpoint: POST /api/printer/qr-file, /api/printer/coupon & /api/printer/result",
            font=("Consolas", 8),
            foreground="#64748b"
        ).pack(side=tk.LEFT)
        self.lbl_petani_api_status = tk.Label(
            petani_hdr,
            textvariable=self.petani_api_status_text,
            font=("Segoe UI", 8, "bold"),
            fg="#475569", bg="#f8fafc",
            padx=10, pady=3, relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1"
        )
        self.lbl_petani_api_status.pack(side=tk.RIGHT)

        # Row 1: Base URL & Timeout
        p_row1 = ttk.Frame(self.petani_api_frame)
        p_row1.pack(fill=tk.X, pady=3)
        self.lbl_petani_base_url = ttk.Label(p_row1, text=tr("lbl_petani_base_url"), width=18)
        self.lbl_petani_base_url.pack(side=tk.LEFT)
        self.ent_petani_url = ttk.Entry(p_row1, textvariable=self.petani_base_url, width=48)
        self.ent_petani_url.pack(side=tk.LEFT, padx=(0, 15))
        ttk.Label(p_row1, text="Timeout (dtk):").pack(side=tk.LEFT)
        self.ent_petani_timeout = ttk.Entry(p_row1, textvariable=self.petani_timeout, width=6)
        self.ent_petani_timeout.pack(side=tk.LEFT, padx=5)

        # Row 2: X-Printer-Key
        p_row2 = ttk.Frame(self.petani_api_frame)
        p_row2.pack(fill=tk.X, pady=3)
        self.lbl_petani_key = ttk.Label(p_row2, text=tr("lbl_petani_key"), width=18)
        self.lbl_petani_key.pack(side=tk.LEFT)
        self.ent_petani_key = ttk.Entry(p_row2, textvariable=self.petani_printer_key, width=48)
        self.ent_petani_key.pack(side=tk.LEFT, padx=(0, 8))
        ttk.Label(p_row2, text="(Header: X-Client-Key)", font=("Segoe UI", 8, "italic"), foreground="#64748b").pack(side=tk.LEFT)

        # Row 3: X-Printer-Secret + Show/Hide
        p_row3 = ttk.Frame(self.petani_api_frame)
        p_row3.pack(fill=tk.X, pady=3)
        self.lbl_petani_secret = ttk.Label(p_row3, text=tr("lbl_petani_secret"), width=18)
        self.lbl_petani_secret.pack(side=tk.LEFT)
        self.ent_petani_secret = ttk.Entry(p_row3, textvariable=self.petani_printer_secret, width=48, show="*")
        self.ent_petani_secret.pack(side=tk.LEFT, padx=(0, 6))

        self.var_show_petani_secret = tk.BooleanVar(value=False)
        def _toggle_petani_secret_vis():
            if self.var_show_petani_secret.get():
                self.ent_petani_secret.config(show="")
                self.btn_petani_sec_vis.config(text=tr("btn_hide_key"))
            else:
                self.ent_petani_secret.config(show="*")
                self.btn_petani_sec_vis.config(text=tr("btn_show_key"))

        self.btn_petani_sec_vis = tk.Button(
            p_row3, text=tr("btn_show_key"), font=("Segoe UI", 8, "bold"),
            bg="#f8fafc", fg="#334155", activebackground="#e2e8f0",
            relief="flat", bd=0, highlightthickness=1, highlightbackground="#cbd5e1",
            padx=8, pady=2, cursor="hand2",
            command=lambda: [self.var_show_petani_secret.set(not self.var_show_petani_secret.get()), _toggle_petani_secret_vis()]
        )
        self.btn_petani_sec_vis.pack(side=tk.LEFT, padx=(0, 10))
        self._bind_hover(self.btn_petani_sec_vis, "#f8fafc", "#e2e8f0")
        ttk.Label(p_row3, text="(Header: X-Client-Secret)", font=("Segoe UI", 8, "italic"), foreground="#64748b").pack(side=tk.LEFT)

        # Row 4: Action buttons
        p_row4 = ttk.Frame(self.petani_api_frame)
        p_row4.pack(fill=tk.X, pady=(6, 2))
        self.btn_test_petani_api = tk.Button(
            p_row4, text=tr("btn_test_petani_api"),
            font=("Segoe UI", 8, "bold"),
            bg="#ea580c", fg="#ffffff", activebackground="#c2410c", activeforeground="#ffffff",
            relief="flat", bd=0, padx=12, pady=5, cursor="hand2",
            command=self.test_petani_api_connection
        )
        self.btn_test_petani_api.pack(side=tk.LEFT, padx=(0, 8))
        self._bind_hover(self.btn_test_petani_api, "#ea580c", "#c2410c")

        self.btn_save_petani_api = ttk.Button(
            p_row4, text=tr("btn_save_cfg"),
            command=lambda: self.save_hardware_config(show_msg=True)
        )
        self.btn_save_petani_api.pack(side=tk.LEFT)

        # --- INFO DEVELOPER ---
        dev_frame = ttk.Frame(scroll_content, style="Surface.TFrame")
        dev_frame.pack(fill=tk.X, pady=(4, 0))
        ttk.Separator(dev_frame, orient='horizontal').pack(fill=tk.X, pady=4)
        ttk.Label(
            dev_frame,
            text="PT SMARTEK SISTEM INOVASI  |  Industrial Automation & Software Solutions  |  Developer: WLDN  |  v2.0 API Ready",
            style="Surface.TLabel",
            font=("Segoe UI", 8, "italic"),
            foreground="#64748b"
        ).pack(pady=2)
        self._bind_config_dirty_traces()
        self._update_config_save_badge()
           
    def build_logs_tab(self):
        log_card = tk.Frame(
            self.tab_logs, bg="#0f172a", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#cbd5e1", highlightcolor="#cbd5e1"
        )
        log_card.pack(fill=tk.BOTH, expand=True)
        scrollbar = ttk.Scrollbar(log_card)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text = tk.Text(
            log_card, yscrollcommand=scrollbar.set, state=tk.DISABLED,
            bg="#0f172a", fg="#34d399", font=("Consolas", 9),
            relief="flat", bd=0, padx=12, pady=10, highlightthickness=0
        )
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.log_text.yview)

    # ==========================================
    # 2. LOGGER, CLEANUP & HISTORY MANAGEMENT
    # ==========================================
    def log_msg(self, message):
        """Menulis pesan ke tab Activity Log, CMD, dan File txt Harian secara Thread-Safe dengan Audit User (T6)"""
        now = datetime.datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")
        user_prefix = ""
        if hasattr(self, 'current_user') and self.current_user and isinstance(self.current_user, dict):
            uname = self.current_user.get("username")
            if uname:
                user_prefix = f"[{uname}] "
        full_msg = f"[{date_str} {time_str}] {user_prefix}{message}\n"
        
        # Eksekusi pembaruan widget GUI di Main Thread agar thread-safe
        def _write_gui():
            try:
                self.log_text.config(state=tk.NORMAL)
                self.log_text.insert(tk.END, full_msg)
                self.log_text.see(tk.END)
                self.log_text.config(state=tk.DISABLED)
            except Exception:
                pass

        if threading.current_thread() is threading.main_thread():
            _write_gui()
        else:
            try:
                self.root.after(0, _write_gui)
            except Exception:
                pass

        print(full_msg.strip())
        
        # --- SIMPAN ACTIVITY LOG KE FILE HARIAN ---
        log_file_path = os.path.join(self.log_dir, f"activity_log_{date_str}.txt")
        try:
            with open(log_file_path, "a", encoding="utf-8") as f:
                f.write(full_msg)
        except Exception: pass

    def toggle_date_filter(self):
        """Fungsi yang dipanggil saat Radio Button Filter diganti"""
        if self.history_filter.get() == "by_date":
            self.cal_start.config(state='normal')
            self.cal_end.config(state='normal')
        else:
            self.cal_start.config(state='disabled')
            self.cal_end.config(state='disabled')
            self.load_history_table() # Langsung refresh kalau pilih 20 Terakhir
    
    def load_history_table(self):
        for item in self.hist_tree.get_children(): self.hist_tree.delete(item)
        
        start_date = self.cal_start.get() + " 00:00:00" if self.history_filter.get() == "by_date" else None
        end_date = self.cal_end.get() + " 23:59:59" if self.history_filter.get() == "by_date" else None
        
        df = self.data_manager.get_filtered_history(self.history_filter.get(), start_date, end_date)
        
        if not df.empty:
            for idx, (_, row) in enumerate(df.iterrows()):
                raw_tot = row.get("Total_Data", 0)
                raw_tp  = row.get("Total_Print", 0)
                raw_tok = row.get("Total_PASS", row.get("Total_OK", None))
                raw_tng = row.get("Total_FAILED", row.get("Total_FAIL", row.get("Total_NG", 0)))
                raw_un  = row.get("Total_Unused", None)
                
                try:
                    total_data_val = int(raw_tot)
                except Exception:
                    total_data_val = 0

                try:
                    total_print_val = int(raw_tp)
                except Exception:
                    total_print_val = 0

                try:
                    total_ng_val = int(raw_tng)
                except Exception:
                    total_ng_val = 0

                if raw_tok is not None and str(raw_tok).strip() != "" and str(raw_tok).strip().lower() != "nan":
                    try:
                        total_ok_val = int(raw_tok)
                    except Exception:
                        total_ok_val = max(0, total_print_val - total_ng_val)
                else:
                    total_ok_val = max(0, total_print_val - total_ng_val)

                if raw_un is not None and str(raw_un).strip() != "" and str(raw_un).strip().lower() != "nan":
                    try:
                        unused_val = int(raw_un)
                    except Exception:
                        unused_val = max(0, total_data_val - total_print_val)
                else:
                    unused_val = max(0, total_data_val - total_print_val)

                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.hist_tree.insert("", tk.END, values=(
                    row["Waktu_Mulai"], row["Waktu_Selesai"], row.get("Durasi", "-"), 
                    row["Source"], total_data_val, total_print_val, 
                    total_ok_val, total_ng_val, unused_val, "[ CSV ]   [ XLSX ]", row["Report_File"]
                ), tags=(row_tag,))

        if hasattr(self, 'root') and self.root:
            self.root.after_idle(self._update_hist_tree_overlays)

    def _update_hist_tree_overlays(self, event=None):
        """Menampilkan angka Total OK berwarna hijau (#16a34a) dan Total NG berwarna merah (#dc2626) sesuai UX ver5.0"""
        if not hasattr(self, '_hist_overlays'):
            self._hist_overlays = []
        for w in self._hist_overlays:
            try:
                w.destroy()
            except Exception:
                pass
        self._hist_overlays.clear()

        if not hasattr(self, 'hist_tree') or not self.hist_tree.winfo_exists():
            return

        for item in self.hist_tree.get_children():
            tags = self.hist_tree.item(item, "tags") or ()
            bg_col = "#f8fafc" if "oddrow" in tags else "#ffffff"

            # Overlay Total OK (Warna Hijau #16a34a)
            bx_ok = self.hist_tree.bbox(item, "total_ok")
            if bx_ok and bx_ok[2] > 0 and bx_ok[3] > 0:
                val_ok = self.hist_tree.set(item, "total_ok")
                lbl_ok = tk.Label(
                    self.hist_tree, text=str(val_ok),
                    font=("Segoe UI", 9, "bold"), fg="#16a34a", bg=bg_col,
                    anchor=tk.CENTER
                )
                lbl_ok.place(x=bx_ok[0], y=bx_ok[1], width=bx_ok[2], height=bx_ok[3])
                lbl_ok.bind("<Button-1>", lambda e, it=item: (self.hist_tree.selection_set(it), self.hist_tree.focus(it)))
                self._hist_overlays.append(lbl_ok)

            # Overlay Total NG (Warna Merah #dc2626)
            bx_ng = self.hist_tree.bbox(item, "total_ng")
            if bx_ng and bx_ng[2] > 0 and bx_ng[3] > 0:
                val_ng = self.hist_tree.set(item, "total_ng")
                lbl_ng = tk.Label(
                    self.hist_tree, text=str(val_ng),
                    font=("Segoe UI", 9, "bold"), fg="#dc2626", bg=bg_col,
                    anchor=tk.CENTER
                )
                lbl_ng.place(x=bx_ng[0], y=bx_ng[1], width=bx_ng[2], height=bx_ng[3])
                lbl_ng.bind("<Button-1>", lambda e, it=item: (self.hist_tree.selection_set(it), self.hist_tree.focus(it)))
                self._hist_overlays.append(lbl_ng)

    def on_hist_tree_click(self, event):
        """Menangani klik mouse pada tombol aksi [ CSV ] atau [ XLSX ] di kolom LAPORAN tabel riwayat"""
        region = self.hist_tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self.hist_tree.identify_column(event.x)
        item = self.hist_tree.identify_row(event.y)
        if not item:
            return
        
        disp_cols = self.hist_tree['displaycolumns']
        try:
            col_idx = int(col.replace('#', '')) - 1
            col_id = disp_cols[col_idx] if 0 <= col_idx < len(disp_cols) else ""
        except Exception:
            col_id = ""

        if col_id == "laporan":
            bbox = self.hist_tree.bbox(item, col)
            if bbox:
                cell_x, cell_y, cell_w, cell_h = bbox
                click_rel_x = event.x - cell_x
                if click_rel_x < cell_w / 2:
                    self.export_single_history_csv(item)
                else:
                    self.open_single_history_excel(item)

    def on_hist_tree_motion(self, event):
        """Memberikan indikasi kursor hand2 saat mouse melayang di atas tombol aksi kolom LAPORAN"""
        region = self.hist_tree.identify_region(event.x, event.y)
        if region == "cell":
            col = self.hist_tree.identify_column(event.x)
            disp_cols = self.hist_tree['displaycolumns']
            try:
                col_idx = int(col.replace('#', '')) - 1
                col_id = disp_cols[col_idx] if 0 <= col_idx < len(disp_cols) else ""
            except Exception:
                col_id = ""
            if col_id == "laporan":
                self.hist_tree.config(cursor="hand2")
                return
        self.hist_tree.config(cursor="")

    def open_single_history_excel(self, item_id):
        """Membuka berkas Excel laporan untuk baris riwayat terpilih"""
        if not item_id:
            return
        vals = self.hist_tree.item(item_id).get('values', [])
        if not vals:
            return
        report_relative_path = str(vals[-1])
        full_path = os.path.abspath(os.path.join(self.history_dir, report_relative_path))
        if not full_path.startswith(os.path.abspath(self.history_dir)):
            return messagebox.showerror("Error", "Akses path tidak valid!", parent=self.root)
        
        if os.path.exists(full_path):
            self.log_msg(f"Membuka file excel report: {report_relative_path}")
            os.startfile(full_path)
        else:
            messagebox.showerror("Error", f"File tidak ditemukan:\n{full_path}", parent=self.root)

    def export_single_history_csv(self, item_id):
        """Mengekspor laporan CSV untuk baris riwayat produksi terpilih"""
        if not item_id:
            return
        vals = self.hist_tree.item(item_id).get('values', [])
        if not vals:
            return
        report_relative_path = str(vals[-1])
        base_name = os.path.splitext(os.path.basename(report_relative_path))[0]
        default_fn = f"Laporan_{base_name}.csv"

        file_path = filedialog.asksaveasfilename(
            parent=self.root,
            title=tr("btn_download_report"),
            initialfile=default_fn,
            defaultextension=".csv",
            filetypes=[("Berkas CSV (*.csv)", "*.csv"), ("Semua Berkas (*.*)", "*.*")]
        )
        if not file_path:
            return

        ok = self.data_manager.export_history_batch_csv(report_relative_path, file_path)
        if ok:
            self.log_msg(f"[EKSPOR] Laporan batch CSV berhasil disimpan: {file_path}")
            if messagebox.askyesno("Ekspor Berhasil", f"Laporan CSV berhasil disimpan ke:\n{file_path}\n\nApakah Anda ingin membuka folder lokasi berkas?", parent=self.root):
                try:
                    os.startfile(os.path.dirname(os.path.abspath(file_path)))
                except Exception:
                    pass
        else:
            messagebox.showerror("Gagal Ekspor", "Terjadi kesalahan saat mengekspor laporan CSV batch.", parent=self.root)

    def open_selected_history(self):
        selected = self.hist_tree.selection()
        if not selected:
            return messagebox.showwarning("Peringatan", "Pilih salah satu riwayat di tabel terlebih dahulu.")
        self.open_single_history_excel(selected[0])

    # ==========================================
    # 3. DATA MANAGEMENT (Load & Table)
    # ==========================================
    def start_warmup_lock(self, duration_sec=10):
        """
        Mengunci tombol cetak dan mengaktifkan countdown warm-up (10 detik) setelah memuat data,
        memastikan background printer auto-start dan hardware stabil sebelum operator menekan cetak.
        """
        self.cancel_warmup_lock()
        self._warmup_remaining = int(duration_sec)
        self.log_msg(tr("log_warmup_start", sec=duration_sec))

        # Non-aktifkan tombol cetak
        if hasattr(self, 'btn_batch_print'):
            self.btn_batch_print.config(state="disabled")

        def _tick():
            if getattr(self, '_warmup_remaining', 0) > 0:
                sec = self._warmup_remaining
                # Update status pill
                status_text = tr("status_initializing", sec=sec)
                self.set_system_status(status_text)

                # Update teks tombol batch print
                if hasattr(self, 'btn_batch_print'):
                    btn_text = tr("btn_warming_up", sec=sec)
                    self.btn_batch_print.config(text=btn_text, state="disabled")

                self._warmup_remaining -= 1
                try:
                    self._warmup_timer_id = self.root.after(1000, _tick)
                except Exception:
                    self._warmup_timer_id = None
            else:
                self._warmup_timer_id = None
                self._warmup_remaining = 0
                self.set_system_status("READY")
                if hasattr(self, 'btn_batch_print'):
                    self.btn_batch_print.config(text=tr("btn_start_batch"), state="normal" if not getattr(self, 'is_printing', False) else "disabled")
                self.log_msg(tr("log_warmup_done"))

        _tick()

    def cancel_warmup_lock(self):
        """Membatalkan countdown warm-up secara aman jika batch dibatalkan atau data di-reset"""
        timer_id = getattr(self, '_warmup_timer_id', None)
        if timer_id:
            try:
                self.root.after_cancel(timer_id)
            except Exception:
                pass
        self._warmup_timer_id = None
        self._warmup_remaining = 0
        if hasattr(self, 'btn_batch_print') and not getattr(self, 'is_printing', False):
            self.btn_batch_print.config(text=tr("btn_start_batch"))

    def load_file(self):
        file_path = filedialog.askopenfilename(filetypes=[("Excel/CSV", "*.xlsx *.xls *.csv")])
        if file_path:
            try:
                self.df, self.current_filename = self.data_manager.load_source_file(file_path)
                self.current_work_order_id = f"EXCEL_{os.path.splitext(self.current_filename)[0]}"
                
                self.total_load_data = len(self.df)
                self.stat_total.set(str(self.total_load_data)) 
                if hasattr(self, 'lbl_file_chip'):
                    self.lbl_file_chip.config(text=self._format_chip_text(self.current_filename))
                if hasattr(self, 'draw_progress_gauge'):
                    self.draw_progress_gauge(0, self.total_load_data, 0) 

                self.resumed_checkpoint = None
                self.checkpoint_judged_map = {}
                self.reset_stats() 
                
                cols = self.df.columns.tolist()
                self.cb_sku['values'] = cols
                self.cb_qr['values'] = cols
                self.cb_matl['values'] = cols
                if len(cols) >= 3:
                    self.sel_sku.set(cols[0]); self.sel_qr.set(cols[1]); self.sel_matl.set(cols[2])
                
                self.update_table()
                self.log_msg(f"Berhasil load file: {self.current_filename} ({self.total_load_data} data)")
                
                # --- LOGIKA BARU: Pemanasan Printer di Belakang Layar ---
                threading.Thread(target=self.auto_start_printer, daemon=True).start()
                
                if not (getattr(self, 'is_listening1', False) or getattr(self, 'is_listening2', False)): 
                    ans = messagebox.askyesno(
                        tr("load_success_title"),
                        tr("load_scanner_prompt", total=self.total_load_data)
                    )
                    if ans: self.connect_all_scanners()

                # --- 10-DETIK WARM-UP LOCK UNTUK KEAMANAN HARDWARE & OPERATOR ---
                self.start_warmup_lock(10)
                        
            except Exception as e: 
                messagebox.showerror(tr("load_error_title"), tr("load_error_msg", err=str(e)))
                self.log_msg(f"ERROR Load File: {str(e)}")

    def auto_start_printer(self, start_index: int = 0):
        """Inisialisasi printer saat Load File/Batch atau Resume Checkpoint berhasil (Berjalan di background thread - ver8.2)"""
        self.is_auto_starting = True
        try:
            if not getattr(self, 'is_printing', False):
                # 1. RESET|2: Mereset counter printout fisik
                self.log_msg("-> [Auto-Start] 1. Mereset counter print (RESET|2)...")
                self.send_and_read("RESET|2")
                time.sleep(0.3)

                # 2. CLR: Membersihkan buffer residu dari batch sebelumnya
                self.log_msg("-> [Auto-Start] 2. Membersihkan buffer printer (CLR)...")
                self.send_and_read("CLR")
                time.sleep(0.3)

                # 3. MFD: Mengirim Kupon pertama yang belum dicetak (index start_index) ke printer
                f_sku, f_qr, f_mat = None, None, None
                idx_eff = max(0, int(start_index or 0))
                if hasattr(self, 'raw_master_batch_data') and self.raw_master_batch_data:
                    if idx_eff < len(self.raw_master_batch_data):
                        first_row = self.raw_master_batch_data[idx_eff]
                    else:
                        first_row = self.raw_master_batch_data[0]
                    f_sku = first_row.get("SKU", "-")
                    f_qr  = first_row.get("Coupon", "-")
                    f_mat = first_row.get("Material", "-")
                elif hasattr(self, 'table_items_data') and self.table_items_data:
                    keys_list = list(self.table_items_data.keys())
                    first_k = keys_list[idx_eff] if idx_eff < len(keys_list) else keys_list[0]
                    r = self.table_items_data[first_k]
                    f_sku = r.get("sku", "-")
                    f_qr  = r.get("qr", "-")
                    f_mat = r.get("mat", "-")

                if f_qr and f_qr != "-":
                    init_mfd = f"MFD|SKU01:{f_sku}|QRC02:{f_qr}|MAT03:{f_mat}"
                    self.log_msg(f"-> [Auto-Start] 3. Mengirim Kupon #{idx_eff + 1} ({f_qr}) ke printer...")
                    mfd_reply = self.send_and_read(init_mfd)
                    if mfd_reply and not mfd_reply.startswith("ERROR_CONN:") and "ERR" not in mfd_reply.upper():
                        self.preloaded_coupon_qr = f_qr
                    else:
                        self.preloaded_coupon_qr = None
                    time.sleep(0.3)

                # 4. STATUS: Memastikan printer hidup & dalam mode PLAY (jika posisi STOP, kirim START)
                self.log_msg("-> [Auto-Start] 4. Memeriksa status printer (STATUS)...")
                stat_reply = self.send_and_read("STATUS")
                if stat_reply and ("STOP" in stat_reply.upper() or "STATUS|0" in stat_reply):
                    self.log_msg("   [!] Printer posisi STOP. Mengirim perintah START...")
                    self.send_and_read("START")
                    time.sleep(1.0)
                else:
                    self.log_msg(f"   [V] Printer sudah posisi PLAY/RUN. (Reply: {stat_reply})")
                    time.sleep(0.5)
        finally:
            self.is_auto_starting = False

    def update_table(self):
        if self.df is None: return
        self.table_items_data.clear()
        for item in self.tree.get_children(): self.tree.delete(item)
        c_sku, c_qr, c_matl = self.sel_sku.get(), self.sel_qr.get(), self.sel_matl.get()
        if all(c in self.df.columns for c in [c_sku, c_qr, c_matl]):
            # Pengecekan data riwayat cetak 30 hari terakhir
            retention_days = self.data_manager.get_history_retention_days()
            past_coupons = self.data_manager.get_coupons_in_last_days(days=retention_days)
            seen_in_current_file = {}
            dup_30d_count = 0
            dup_file_count = 0

            for idx, (_, row) in enumerate(self.df.iterrows(), start=1):
                raw_sku = self.data_manager.sanitize_field(row[c_sku])
                raw_qr  = self.data_manager.sanitize_field(row[c_qr])
                raw_mat = self.data_manager.sanitize_field(row[c_matl])
                idx_str = str(idx)

                # Prioritas 0: Cek jika QR kosong atau bernilai 'nan'
                if not raw_qr or raw_qr.lower() == 'nan':
                    st_key, st_args = "st_err_empty_qr", {}
                    tag = ('duplicate',)
                    dup_file_count += 1
                elif raw_qr in past_coupons:
                    past_info = past_coupons[raw_qr]
                    ts_date = past_info.get('timestamp', '')[:10]
                    st_key, st_args = "st_dup_days", {"days": retention_days, "date": ts_date}
                    tag = ('duplicate',)
                    dup_30d_count += 1
                elif raw_qr in seen_in_current_file:
                    first_row = seen_in_current_file[raw_qr]
                    st_key, st_args = "st_dup_file", {"row": first_row}
                    tag = ('duplicate',)
                    dup_file_count += 1
                else:
                    seen_in_current_file[raw_qr] = idx
                    st_key, st_args = "st_ready_print", {}
                    tag = ()

                status_str = tr(st_key, **st_args)
                item_id = self.tree.insert("", tk.END, values=(idx, raw_sku, raw_qr, raw_mat, status_str), tags=tag)
                # Simpan teks asli tanpa konversi angka agar leading zeroes (00123) 100% aman
                self.table_items_data[item_id] = {
                    'no': idx,
                    'sku': raw_sku,
                    'qr': raw_qr,
                    'mat': raw_mat,
                    'status': status_str,
                    'status_key': st_key,
                    'status_args': st_args
                }

            total_duplicate = dup_30d_count + dup_file_count
            valid_count = len(self.df) - total_duplicate
            self.total_valid_print_data = valid_count

            if total_duplicate > 0:
                self.stat_total.set(tr("stat_skip", valid=valid_count, skip=total_duplicate))
                warn_msg = tr("dup_warn_header", total=total_duplicate)
                if dup_30d_count > 0:
                    warn_msg += tr("dup_warn_days", count=dup_30d_count, days=retention_days)
                if dup_file_count > 0:
                    warn_msg += tr("dup_warn_file", count=dup_file_count)
                warn_msg += tr("dup_warn_footer", valid=valid_count, total=len(self.df))
                
                self.log_msg(tr("dup_log_done", total=total_duplicate, dup_days=dup_30d_count, days=retention_days, dup_file=dup_file_count, valid=valid_count))
                messagebox.showwarning(tr("dup_warn_title"), warn_msg)
            else:
                self.stat_total.set(str(len(self.df)))
                self.log_msg(tr("dup_log_all_unique", total=len(self.df), days=retention_days))

    # ==========================================
    # 4. GRAPHICS & RENDER (Preview & PDF)
    # ==========================================
    def generate_label_preview(self):
        selected = self.tree.selection()
        txt_sku, txt_qr, txt_matl = ("SKU-S", "QR-S", "MAT-S") if not selected else [str(x) for x in self.tree.item(selected[0])['values'][1:4]]
        
        # Minta "Sang Seniman" untuk menggambar preview
        self.preview_img, p_w, p_h = self.renderer.generate_preview(txt_sku, txt_qr, txt_matl, self.coords)
        
        # Update canvas di UI
        self.canvas_preview.config(width=p_w, height=p_h)
        self.canvas_preview.create_image(p_w // 2, p_h // 2, image=self.preview_img)

    def export_test_pdf(self):
        self.log_msg("Mengekspor layout ke PDF...")
        selected = self.tree.selection()
        if not selected:
            return messagebox.showwarning("Peringatan", "Pilih data di tabel dulu untuk di-export!")
            
        val = self.tree.item(selected[0])['values']
        txt_sku, txt_qr, txt_matl = str(val[1]), str(val[2]), str(val[3])

        # Minta "Sang Seniman" untuk membuat PDF
        pdf_path = self.renderer.export_pdf(txt_sku, txt_qr, txt_matl, self.coords)
        
        messagebox.showinfo("Sukses", f"File siap di-print!\nTersimpan di: {pdf_path}")
        try: 
            os.startfile(os.path.abspath(pdf_path))
        except: 
            pass
        
    # ==========================================
    # 5. BATCH QUEUE & LOGIC
    # ==========================================
    # ==========================================
    # KONEKSI PRINTER OMEGA (Wrapper)
    # ==========================================
    def test_tcp(self, silent=False):
        """Uji koneksi printer secara non-blocking di worker thread (S2)"""
        self._manual_disconnect_printer = False

        if self.check_is_simulation():
            self.printer_connected = True
            self.update_hardware_indicators()
            self.log_msg("Test Koneksi Omega MX (Mode Simulasi) - OK")
            threading.Thread(target=self.query_ink_levels, daemon=True).start()
            if not silent:
                messagebox.showinfo("OK", "Printer Online (Mode Simulasi)!", parent=self.root)
        else:
            ip = self.ip_addr.get().strip()
            port = self.ip_port.get().strip()
            self.log_msg(f"Menguji koneksi ke Printer Omega MX ({ip}:{port})...")
            def _worker_test():
                success, msg = self.printer.test_connection(ip, port)
                def _on_done():
                    self.printer_connected = success
                    self.update_hardware_indicators()
                    self._sync_conveyor_permissive()
                    if success:
                        self.log_msg(f"Test Koneksi Omega MX (Aktual) - Berhasil ({msg})")
                        threading.Thread(target=self.query_ink_levels, daemon=True).start()
                        if not silent:
                            messagebox.showinfo("OK", f"Printer Online!\n{msg}", parent=self.root)
                    else:
                        self.log_msg(f"Test Koneksi Omega MX Gagal: {msg}")
                        if not silent:
                            messagebox.showerror("Gagal", f"Printer Offline:\n{msg}", parent=self.root)
                try:
                    self.root.after(0, _on_done)
                except Exception:
                    pass
            threading.Thread(target=_worker_test, daemon=True).start()
        
    def check_is_simulation(self):
        """Pemeriksaan status mode simulasi secara thread-safe"""
        try:
            return bool(getattr(self, 'is_simulation', None) and self.is_simulation.get())
        except Exception:
            return False

    def check_is_auto_judge_sim(self):
        """Pemeriksaan status auto-scan mode simulasi secara thread-safe"""
        try:
            if not self.check_is_simulation():
                return False
            return bool(getattr(self, 'auto_judge_sim', None) and self.auto_judge_sim.get())
        except Exception:
            return False

    def _on_printer_comm_event(self, event):
        """Mencatat log komunikasi TX/RX printer ke Activity Logs (Opsi B: non-polling selalu dicatat, polling hanya saat anomali/retry)"""
        if not isinstance(event, dict):
            return
        cmd_clean = str(event.get("cmd", "")).strip()
        reply_clean = str(event.get("reply", "")).strip()
        status = str(event.get("status", "OK")).upper()
        elapsed_ms = event.get("elapsed_ms", 0)
        note = event.get("note")

        cmd_upper = cmd_clean.upper()
        is_polling = cmd_upper in ("STATUS", "INKV")

        if not hasattr(self, '_last_polling_err_logged') or self._last_polling_err_logged is None:
            self._last_polling_err_logged = {}

        if is_polling:
            if status == "OK":
                self._last_polling_err_logged.pop(cmd_upper, None)
                return
            elif status == "RETRY_OK":
                self._last_polling_err_logged.pop(cmd_upper, None)
            elif status == "ERR_CONN":
                prev_err = self._last_polling_err_logged.get(cmd_upper)
                if prev_err == reply_clean:
                    return
                self._last_polling_err_logged[cmd_upper] = reply_clean

        note_suffix = f" | {note}" if note else ""
        self.log_msg(f'[PRINTER COMM] [{status}] ({elapsed_ms}ms) TX="{cmd_clean}" -> RX="{reply_clean}"{note_suffix}')

    def send_and_read(self, message):
        """Meneruskan pesan ke modul printer_omega.py dengan penanganan mode simulasi"""
        is_sim = self.check_is_simulation()

        if is_sim:
            cmd = message.strip()
            if cmd == "STATUS":
                sim_reply = "STATUS|1,PLAY"
            elif cmd == "CSTATUS":
                sim_reply = f"CSTATUS|{getattr(self, 'current_judgments', 0)},0"
            elif cmd == "INKV":
                sim_reply = "INKV|99.72,100.0"
            else:
                sim_reply = "OK"
            if cmd.upper() not in ("STATUS", "INKV"):
                self.log_msg(f'[PRINTER COMM] [SIM] (0ms) TX="{cmd}" -> RX="{sim_reply}"')
            return sim_reply

        try:
            ip = self.ip_addr.get()
            port = self.ip_port.get()
        except Exception:
            ip = "192.168.1.100"
            port = "6007"

        reply = self.printer.send_and_read(ip, port, message)
        
        if reply.startswith("ERROR_CONN:"):
            self.log_msg(f"ERROR KONEKSI PRINTER: {reply}")
            # Verifikasi keterjangkauan fisik TCP seperti Scanner sebelum memicu alarm terputus
            is_physically_alive, _ = self.printer.test_connection(ip, port)
            if not is_physically_alive:
                prev_status = getattr(self, 'printer_connected', False)
                self.printer_connected = False
                self.update_hardware_indicators()
                if prev_status and not getattr(self, '_manual_disconnect_printer', False) and not getattr(self, 'is_printing', False):
                    self.root.after(0, lambda: self.show_hardware_alarm_popup("printer"))
            return None
        return reply

    def get_current_print_count(self):
        """Meneruskan permintaan hitungan ke modul printer_omega.py via send_and_read"""
        try:
            is_sim = self.check_is_simulation()
        except Exception:
            is_sim = False

        if is_sim:
            return getattr(self, 'current_judgments', 0)

        reply = self.send_and_read("CSTATUS")
        if reply and "CSTATUS|" in reply:
            try:
                data_part = reply.split("|")[1]
                parts = [p.strip() for p in data_part.split(",") if p.strip()]
                # Format: CSTATUS|0,239 atau CSTATUS|239,0 atau CSTATUS|239
                if len(parts) >= 2 and parts[1].isdigit() and int(parts[0]) == 0 and int(parts[1]) > 0:
                    return int(parts[1])
                return int(parts[0])
            except Exception:
                pass
        return -1 
  
    def run_batch_print(self):
        if getattr(self, '_warmup_timer_id', None) is not None and getattr(self, '_warmup_remaining', 0) > 0:
            if not self.check_is_simulation():
                return messagebox.showwarning(
                    tr("warmup_active_title"),
                    tr("warmup_active_msg", sec=self._warmup_remaining),
                    parent=self.root
                )
            else:
                self.cancel_warmup_lock()

        if getattr(self, 'is_printing', False):
            return messagebox.showwarning("Sedang Berjalan", "Proses cetak batch sedang berlangsung!")

        if getattr(self, 'modbus_alarm_active', False) and not getattr(self, 'panel_bypass_mode', False) and not self.check_is_simulation():
            return messagebox.showwarning(
                "PLC / Modbus I/O Terputus",
                "Tidak dapat memulai cetak batch!\n\n"
                "Koneksi ke PLC / Modbus I/O sedang terputus (Offline).\n"
                "Periksa kabel LAN/Serial dan daya PLC hingga indikator Modbus I/O kembali HIJAU.",
                parent=self.root
            )

        if (getattr(self, 'interlock_alarm_active', False) or getattr(self, 'last_stop_btn_state', False)) and not getattr(self, 'panel_bypass_mode', False):
            return messagebox.showwarning(
                "Interlock Safety Aktif",
                "Tidak dapat memulai cetak batch!\n\n"
                "Sinyal Emergency Stop (DI 3) atau Tombol Stop Panel (DI 4) masih dalam posisi aktif di PLC.\n"
                "Lepaskan/putar kembali tombol Emergency atau lepaskan tombol Stop fisik terlebih dahulu.",
                parent=self.root
            )

        all_items = self.tree.get_children()
        resumed_idx = int(getattr(self, '_resumed_start_index', 0) or 0)
        if getattr(self, 'batch_item_keys', None):
            if resumed_idx > 0 and resumed_idx < len(self.batch_item_keys):
                items_to_print = list(self.batch_item_keys[resumed_idx:])
            elif resumed_idx >= len(self.batch_item_keys):
                items_to_print = []
            else:
                items_to_print = list(self.batch_item_keys)
        elif all_items:
            # Filter hanya data yang BUKAN duplikat, BELUM pernah selesai di-judge, dan BUKAN UNUSED
            items_to_print = [
                it for it in all_items 
                if 'duplicate' not in self.tree.item(it, 'tags')
                and 'ok' not in self.tree.item(it, 'tags')
                and 'ng' not in self.tree.item(it, 'tags')
                and 'unused' not in self.tree.item(it, 'tags')
            ]
        else:
            return messagebox.showwarning("!", "Tabel Kosong!")

        if not items_to_print:
            po_txt = getattr(self, 'selected_po', '-')
            batch_txt = getattr(self, 'selected_batch', '-')
            return messagebox.showinfo(
                tr("no_ready_coupons_title"),
                tr("no_ready_coupons_body", po=po_txt, batch=batch_txt),
                parent=self.root
            )

        po_txt = getattr(self, 'selected_po', '')
        batch_txt = getattr(self, 'selected_batch', '')
        if po_txt and batch_txt:
            confirm_msg = f"Mulai cetak {len(items_to_print)} data pada PO: {po_txt} | Batch: {batch_txt}?"
        else:
            confirm_msg = f"Mulai cetak {len(items_to_print)} data?"

        if not self.check_is_simulation() and not (getattr(self, 'is_listening1', False) or getattr(self, 'is_listening2', False)):
            if messagebox.askyesno("Scanner Terputus", "Scanner Keyence belum terhubung!\nHubungkan kedua scanner sekarang?"):
                # Koneksi berjalan di background; batch dilanjutkan otomatis bila kedua scanner berhasil terhubung
                self.connect_all_scanners(on_finished=lambda ok: self.run_batch_print() if ok else None)
                return
            else:
                if not self.require_admin_authorization("Mencetak TANPA Scanner (Mode Manual)", parent=self.root):
                    return
                if not messagebox.askyesno("Peringatan", "Mencetak TANPA Scanner (Mode Manual). Lanjutkan?"): return

        # Pre-flight Interlock PLC / Modbus I/O (ver9.1: setara dengan interlock Scanner)
        if not self.check_is_simulation() and not getattr(self, 'panel_bypass_mode', False) and not getattr(self, 'modbus_connected', False):
            if messagebox.askyesno(
                "PLC / Modbus I/O Terputus",
                "Koneksi ke PLC / Modbus I/O belum terhubung!\n\n"
                "Tanpa koneksi PLC, sinyal Pusher Rejector (O0), PASS (O6), 3x FAILED (O5), dan E-Stop tidak akan berfungsi.\n\n"
                "Aktifkan / hubungkan ulang Monitor Modbus I/O sekarang?",
                parent=self.root
            ):
                self._manual_disconnect_modbus = False
                if not getattr(self, 'is_io_running', False):
                    self.toggle_io_monitoring()
                return
            else:
                if not self.require_admin_authorization("Mencetak TANPA PLC / Modbus I/O (Mode Manual)", parent=self.root):
                    return
                if not messagebox.askyesno("Peringatan", "Mencetak TANPA koneksi PLC / Modbus I/O (Mode Manual). Lanjutkan?", parent=self.root):
                    return
        
        if not messagebox.askyesno("Batch", confirm_msg) : return

        self.waiting_queue.clear()
        self.ng_boxes_waiting_reject.clear()
        self.ng_list.clear()
        
        # Hitung data yang sebelumnya sudah di-judge agar counter progres akurat (termasuk Checkpoint Resume ver8.2)
        already_ok_items = [it for it in all_items if 'ok' in self.tree.item(it, 'tags')]
        already_ng_items = [it for it in all_items if 'ng' in self.tree.item(it, 'tags')]
        if resumed_idx > 0 and getattr(self, 'history_records', None):
            self.count_ok = sum(1 for r in self.history_records if str(r.get("Status", "")).upper() in ("PASS", "OK"))
            self.count_ng = sum(1 for r in self.history_records if str(r.get("Status", "")).upper() in ("FAILED", "FAIL", "NG", "REMOVED"))
            self.current_judgments = len(self.history_records)
            if not getattr(self, 'batch_start_time', None):
                self.batch_start_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        else:
            if not already_ok_items and not already_ng_items:
                self.history_records.clear()
                self.batch_start_time = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            self.count_ok = len(already_ok_items)
            self.count_ng = len(already_ng_items)
            self.current_judgments = len(already_ok_items) + len(already_ng_items)
        self.print_cycle = 1
        for item in items_to_print:
            if item in self.tree.get_children():
                self.tree.item(item, tags=())

        self.expected_total_judgments = getattr(self, 'total_valid_print_data', len(items_to_print) + self.current_judgments)
        self.is_printing = True
        self.is_spooling = True
        self.batch_completed = False
        self._completion_handling_active = False
        self.stop_requested = False
        self.pause_requested = False
        if resumed_idx <= 0:
            self.consecutive_ng_count = 0
            self.consecutive_ng_has_mismatch = False
        self.cascade_warning_active = False
        self._pending_finalize_after_cascade = False
        self.is_resyncing_printer = False
        self.printer_cstatus_offset = self.current_judgments if resumed_idx > 0 else 0
        self._resumed_start_index = 0
        self._spool_idx = 0

        if self.check_is_simulation():
            self.interlock_alarm_active = False
            self.modbus_alarm_active = False
            self.cascade_warning_active = False
            self.pause_requested = False

        # Update status tombol UI & Indikator Sistem
        self._apply_batch_selector_lock()
        if hasattr(self, 'btn_batch_print'): self.btn_batch_print.config(state="disabled")
        if hasattr(self, 'btn_stop_print'): self.btn_stop_print.config(state="normal")
        if hasattr(self, 'btn_pause_print'): self.btn_pause_print.config(text=tr("btn_pause"), state="normal")
        self.set_system_status("RUNNING")
        self._sync_conveyor_permissive()

        if hasattr(self, 'draw_progress_gauge'):
            self.draw_progress_gauge(self.current_judgments, self.expected_total_judgments, 0)

        self.log_msg(f"=== MEMULAI BATCH PRINTING ({len(items_to_print)} DATA) ===")
        if self.check_is_simulation():
            if self.check_is_auto_judge_sim():
                self.log_msg("[SIMULASI] Mode Simulasi Aktif dengan Auto-Scan QC Otomatis.")
            else:
                self.log_msg("[SIMULASI] Mode Simulasi Aktif (Auto-Scan QC Tidak Dicentang). Silakan gunakan tombol 'JUDGE PASS' atau 'JUDGE FAIL' untuk memproses kardus, atau centang 'Auto-Scan QC'.")
        
        # Jalankan loop cetak di Background Thread agar GUI tetap mulus dan responsif
        threading.Thread(target=self._worker_batch_print, args=(list(items_to_print),), daemon=True).start()

    def toggle_pause_batch(self):
        """Toggle jeda / lanjut batch printing oleh operator"""
        if not getattr(self, 'is_printing', False):
            return

        if not getattr(self, 'pause_requested', False):
            self.pause_requested = True
            self._clear_pending_dual_scan()
            self.log_msg("-> [PAUSE] Operator menjeda pengiriman batch printing...")
            if not self.is_simulation.get():
                self.send_and_read("STOP")
        else:
            if getattr(self, 'is_resyncing_printer', False):
                self.log_msg("[PERINGATAN] Proses Sinkronisasi Printer masih berlangsung. Harap tunggu hingga selesai.")
                return
            if getattr(self, 'modbus_alarm_active', False) and not getattr(self, 'panel_bypass_mode', False) and not self.check_is_simulation():
                self.log_msg("[PERINGATAN] Komunikasi PLC / Modbus I/O masih terputus. Hubungkan PLC terlebih dahulu sebelum melanjutkan.")
                if not self.require_admin_authorization("Peringatan PLC / Modbus I/O Terputus", parent=self.root):
                    return
                messagebox.showwarning(
                    "PLC / Modbus I/O Terputus",
                    "Tidak dapat melanjutkan batch!\n\n"
                    "Koneksi ke PLC / Modbus I/O masih terputus (Offline).\n"
                    "Periksa kabel jaringan/serial dan daya PLC hingga indikator Modbus I/O kembali HIJAU.",
                    parent=self.root
                )
                return
            if getattr(self, 'interlock_alarm_active', False) and not getattr(self, 'panel_bypass_mode', False):
                self.log_msg("[PERINGATAN] Sinyal Emergency Stop (DI 3) masih aktif di PLC. Lepaskan E-Stop terlebih dahulu sebelum melanjutkan.")
                if not self.require_admin_authorization("Peringatan Emergency Stop Aktif (DI 3)", parent=self.root):
                    return
                messagebox.showwarning(
                    "Emergency Stop Aktif",
                    "Tidak dapat melanjutkan batch!\n\n"
                    "Sinyal Emergency Stop (DI 3) masih dalam posisi aktif di PLC.\n"
                    "Lepaskan/putar kembali tombol Emergency fisik terlebih dahulu hingga normal (DI 3 = 0).",
                    parent=self.root
                )
                return
            if getattr(self, 'last_stop_btn_state', False) and not self.check_is_simulation():
                self.log_msg("[PERINGATAN] Tombol Stop fisik di panel PLC masih aktif (DI 4 ON). Lepaskan tombol sebelum melanjutkan.")
                if not self.require_admin_authorization("Peringatan Tombol Stop Fisik Aktif (DI 4)", parent=self.root):
                    return
                messagebox.showwarning("Tombol Stop Aktif", "Tombol Stop pada panel PLC masih dalam posisi tertekan!\nLepaskan tombol terlebih dahulu untuk melanjutkan.", parent=self.root)
                return

            # ver8.3: Pertahankan counter FAILED beruntun (< 3) saat PAUSE -> RESUME biasa
            # agar skenario FAILED #1 -> FAILED #2 -> PAUSE -> RESUME -> FAILED #3 tetap memicu alarm 3x FAILED (O5).
            # Counter hanya direset di sini bila memang sedang dalam kondisi alarm 3x FAILED (>= 3 / cascade aktif).
            if getattr(self, 'consecutive_ng_count', 0) >= 3 or getattr(self, 'cascade_warning_active', False):
                self.consecutive_ng_count = 0
                self.consecutive_ng_has_mismatch = False
                self.cascade_warning_active = False
            if hasattr(self, 'do_leds') and len(self.do_leds) >= 2:
                self.do_leds[1].config(bg="grey")
            if hasattr(self, 'do_leds') and len(self.do_leds) >= 6:
                self.do_leds[5].config(bg="grey")

            # Paksa reset sinyal Modbus DO 1 (Fault Signal) & DO 5 (3x FAILED Signal) menjadi False (0) seketika
            try:
                mode = self.modbus_mode.get() if hasattr(self, 'modbus_mode') else "TCP"
                slave = self.slave_id.get() if hasattr(self, 'slave_id') else 1
                is_server = (mode == "TCP" and hasattr(self, 'modbus_role') and self.modbus_role.get().startswith("Server"))
                if is_server:
                    self.modbus.server_set_coil(1, False)
                    self.modbus.server_set_coil(5, False)
                elif mode == "TCP":
                    ip = self.modbus_ip.get().strip()
                    port = self.modbus_port.get().strip()
                    self.modbus.write_coil_tcp(ip, port, address=1, value=False, slave_id=slave)
                    self.modbus.write_coil_tcp(ip, port, address=5, value=False, slave_id=slave)
                else:
                    com = self.modbus_com.get().strip()
                    baud = self.modbus_baud.get().strip()
                    parity = self.modbus_parity.get().strip()
                    stopbits = self.modbus_stopbits.get().strip()
                    databits = self.modbus_databits.get().strip()
                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=1, value=False, slave_id=slave)
                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=5, value=False, slave_id=slave)
            except Exception:
                pass

            # Evaluasi apakah hardware masih putus (Interlock Hardware)
            if not self.check_is_simulation():
                # 1. Cek Scanner Keyence
                if not (getattr(self, 'is_listening1', False) or getattr(self, 'is_listening2', False)):
                    self.log_msg("[PERINGATAN] Scanner Keyence belum terhubung. Hubungkan scanner terlebih dahulu sebelum melanjutkan batch.")
                    if not self.require_admin_authorization("Peringatan Scanner Keyence Terputus", parent=self.root):
                        return
                    self._sync_conveyor_permissive()
                    messagebox.showwarning("Scanner Terputus", "Scanner Keyence belum terhubung!\nHubungkan scanner terlebih dahulu untuk melanjutkan batch.", parent=self.root)
                    return

                # 2. Cek Printer Omega MX
                if not getattr(self, 'printer_connected', False):
                    self.log_msg("[PERINGATAN] Printer Omega MX belum terhubung. Hubungkan printer terlebih dahulu sebelum melanjutkan batch.")
                    if not self.require_admin_authorization("Peringatan Printer Omega Terputus", parent=self.root):
                        return
                    self._sync_conveyor_permissive()
                    messagebox.showwarning("Printer Terputus", "Printer Omega MX belum terhubung!\nHubungkan printer terlebih dahulu untuk melanjutkan batch.", parent=self.root)
                    return

                # 3. Cek PLC / Modbus I/O (ver9.1: setara dengan Printer & Scanner)
                if not getattr(self, 'panel_bypass_mode', False) and not getattr(self, 'modbus_connected', False):
                    self.log_msg("[PERINGATAN] PLC / Modbus I/O belum terhubung. Hubungkan PLC / Modbus terlebih dahulu sebelum melanjutkan batch.")
                    if not self.require_admin_authorization("Peringatan PLC / Modbus I/O Terputus", parent=self.root):
                        return
                    self._sync_conveyor_permissive()
                    messagebox.showwarning("PLC / Modbus I/O Terputus", "PLC / Modbus I/O belum terhubung!\nHubungkan PLC / Modbus terlebih dahulu untuk melanjutkan batch.", parent=self.root)
                    return

            # Tutup popup alarm hardware jika ada yang masih terbuka
            if hasattr(self, '_active_alarm_dialogs') and self._active_alarm_dialogs:
                for dev, win in list(self._active_alarm_dialogs.items()):
                    try:
                        win.grab_release()
                        win.destroy()
                    except Exception:
                        pass
                self._active_alarm_dialogs.clear()

            self.pause_requested = False
            self.log_msg("-> [RESUME] Melanjutkan pengiriman batch printing (Sinyal Fault di-reset ke False)...")
            if not self.check_is_simulation():
                self.send_and_read("START")

        self._sync_pause_button_ui()
        self._sync_conveyor_permissive()

    def _sync_pause_button_ui(self):
        """Sinkronisasi teks tombol PAUSE/RESUME di GUI secara thread-safe"""
        def _upd():
            if hasattr(self, 'btn_pause_print'):
                if getattr(self, 'pause_requested', False):
                    is_e_stop = getattr(self, 'interlock_alarm_active', False)
                    self.btn_pause_print.config(
                        text=tr("btn_resume"),
                        state="disabled" if is_e_stop else "normal"
                    )
                    self.set_system_status("ALARM" if is_e_stop else "PAUSED")
                else:
                    self.btn_pause_print.config(text=tr("btn_pause"), state="normal" if getattr(self, 'is_printing', False) else "disabled")
                    self.set_system_status("RUNNING" if getattr(self, 'is_printing', False) else "READY")
        if threading.current_thread() is threading.main_thread():
            _upd()
        else:
            try:
                self.root.after(0, _upd)
            except Exception:
                pass

    def stop_and_purge_printer(self, log_prefix="PRINTER"):
        """Menghentikan printer dan membersihkan memory secara aman (STOP -> jeda 5s -> RESET|2 -> CLR) di background thread."""
        def _do_purge():
            try:
                self.log_msg(f"-> [{log_prefix}] Mematikan Mode Print & Membersihkan memory printer (STOP -> RESET|2 -> CLR)...")
                self.send_and_read("STOP")
                time.sleep(5.0)
                self.send_and_read("RESET|2")
                time.sleep(1.0)
                self.send_and_read("CLR")
                self.log_msg(f"-> [{log_prefix}] Memory printer dibersihkan (STOP -> RESET|2 -> CLR).")
            except Exception as e:
                self.log_msg(f"-> [{log_prefix} WARNING] Gagal purge buffer printer: {e}")
        threading.Thread(target=_do_purge, daemon=True).start()

    def stop_batch_print(self, skip_confirm=False):
        """Meminta penghentian proses cetak batch oleh operator dan penutupan batch (Option A ver5.0)"""
        is_active = getattr(self, 'is_printing', False) or getattr(self, 'pause_requested', False) or (getattr(self, 'current_judgments', 0) > 0 and not getattr(self, 'batch_completed', False))
        if is_active:
            # 1. Hitung jumlah kupon target, kupon yang sudah divalidasi (OK & NG), dan sisa yang belum divalidasi (UNUSED)
            total_target = getattr(self, 'total_valid_print_data', getattr(self, 'total_load_data', 0))
            if total_target == 0 and hasattr(self, 'raw_master_batch_data') and self.raw_master_batch_data:
                total_target = len(self.raw_master_batch_data)
            if total_target == 0 and hasattr(self, 'batch_item_keys') and self.batch_item_keys:
                total_target = len(self.batch_item_keys)
            if total_target == 0 and hasattr(self, 'tree') and self.tree.get_children():
                total_target = len(self.tree.get_children())
            if total_target == 0 and hasattr(self, 'waiting_queue') and self.waiting_queue:
                total_target = len(self.waiting_queue) + getattr(self, 'count_ok', 0) + getattr(self, 'count_ng', 0)

            total_ok = getattr(self, 'count_ok', 0)
            total_ng = getattr(self, 'count_ng', 0)
            tree_ok = len(self.tree.tag_has('ok')) if hasattr(self, 'tree') else 0
            tree_ng = len(self.tree.tag_has('ng')) if hasattr(self, 'tree') else 0
            total_judged = max(total_ok + total_ng, tree_ok + tree_ng, getattr(self, 'current_judgments', 0), len(self.history_records))
            queue_len = len(self.waiting_queue) if hasattr(self, 'waiting_queue') else 0
            total_unused = max(queue_len, max(0, total_target - total_judged))

            msg = tr("confirm_stop_batch_body", count=total_unused)
            if not skip_confirm:
                ans = messagebox.askyesno(tr("confirm_stop_batch_title"), msg, parent=self.root)
                if not ans:
                    return

            self.stop_requested = True
            self.pause_requested = False
            self.is_printing = False
            self.batch_completed = True
            self.is_spooling = False
            self.cancel_warmup_lock()
            self._cancel_dual_scan_timer()
            self.current_box_scans = {"side1": None, "side2": None}
            self.ng_boxes_waiting_reject.clear()
            self.log_msg("-> [STOP] Operator menghentikan dan menutup batch produksi.")
            self.set_system_status("STOPPED")
            self._sync_pause_button_ui()
            self._sync_conveyor_permissive()

            # 2. Update kupon yang belum divalidasi menjadi UNUSED di master queue dan GUI
            po_cur = getattr(self, 'selected_po', '')
            batch_cur = getattr(self, 'selected_batch', '')

            unprinted_coupons = []
            if hasattr(self, 'raw_master_batch_data') and self.raw_master_batch_data:
                for r in self.raw_master_batch_data[total_judged:]:
                    c = r.get("Coupon") or r.get("coupon") or r.get("QR") or r.get("Coupon QR")
                    if c:
                        unprinted_coupons.append(str(c))
            elif hasattr(self, 'batch_item_keys') and self.batch_item_keys:
                for k in self.batch_item_keys[total_judged:]:
                    if k in self.table_items_data:
                        c = self.table_items_data[k].get('qr', '')
                        if c:
                            unprinted_coupons.append(str(c))

            if batch_cur:
                try:
                    self.data_manager.mark_batch_unused(po_cur, batch_cur)
                    for extra_po in list(getattr(self, '_live_appended_pos', set()) or []):
                        self.data_manager.mark_batch_unused(extra_po, batch_cur)
                except Exception as e:
                    print(f"Error marking batch unused in master queue: {e}")

            # Catatan ver5.0: Kupon UNUSED TIDAK dihapus dari database index kupon (remove_unprinted_coupons).
            # Kupon UNUSED diperlakukan sama seperti OK dan NG (hangus, kena proteksi duplikasi, dan tercatat di laporan).

            unused_str = tr("st_unused")
            for it in list(self.waiting_queue):
                try:
                    self.tree.set(it, "status", unused_str)
                    self.tree.item(it, tags=('unused',))
                    if hasattr(self, 'table_items_data') and it in self.table_items_data:
                        self.table_items_data[it]['status'] = unused_str
                except Exception:
                    pass

            self.waiting_queue.clear()
            self.update_queue_ui()
            self.log_msg(f"-> [STOP] Batch ditutup. {total_unused} kupon ditandai sebagai UNUSED.")

            # 3. Kirim sinyal STOP -> RESET|2 -> CLR ke printer di background thread
            self.stop_and_purge_printer(log_prefix="STOP")

            # 4. Simpan laporan riwayat batch dengan jumlah UNUSED
            self.generate_history_excel(total_unused=total_unused)
            self._restore_print_buttons()

        else:
            # Posisi READY (Belum mulai cetak / tidak sedang cetak)
            has_data = bool(self.tree.get_children() or getattr(self, 'df', None) is not None)
            if has_data:
                file_info = self.current_filename if getattr(self, 'current_filename', None) else "antrean saat ini"
                msg = tr("stop_confirm_ready_has_data", filename=file_info)
                if not skip_confirm:
                    ans = messagebox.askyesno(tr("stop_confirm_title"), msg, parent=self.root)
                    if not ans:
                        return

                # Bersihkan tabel & data yang sudah dimuat agar operator siap load baru
                self.cancel_warmup_lock()
                self.batch_initialized = False
                self.df = None
                self.current_filename = ""
                self.selected_po = ""
                self.selected_batch = ""
                self.total_load_data = 0
                self.stat_total.set("0")
                self.table_items_data.clear()
                for it in self.tree.get_children():
                    self.tree.delete(it)
                if hasattr(self, 'cb_active_po'):
                    self.cb_active_po.config(state="readonly")
                if hasattr(self, 'cb_active_batch'):
                    self.cb_active_batch.config(state="normal")
                if hasattr(self, 'btn_refresh_po_batch'):
                    self.btn_refresh_po_batch.config(state="normal")
                if hasattr(self, 'btn_init_batch'):
                    self.btn_init_batch.config(state="disabled")
                if hasattr(self, 'lbl_file_chip'):
                    self.lbl_file_chip.config(text=self._format_chip_text(tr("lbl_no_file")))
                if hasattr(self, 'draw_progress_gauge'):
                    self.draw_progress_gauge(0, 0, 0)
                self.waiting_queue.clear()
                self.update_queue_ui()
                self.populate_po_batch_selectors()
                self.log_msg("-> [STOP] Operator membatalkan & mengosongkan data yang dimuat dalam mode Siap Cetak (READY).")
            else:
                self.cancel_warmup_lock()
                msg = tr("stop_info_ready_empty")
                messagebox.showinfo(tr("stop_confirm_title"), msg, parent=self.root)

    def _restore_print_buttons(self):
        """Mengembalikan status tombol print di GUI saat batch benar-benar selesai atau dibatalkan"""
        def _res():
            # Jika batch masih aktif (ada kardus di waiting_queue atau inspeksi QC belum tuntas),
            # pertahankan status RUNNING dan tombol PAUSE/STOP agar operator tetap memegang kendali konveyor!
            is_active = getattr(self, 'is_printing', False) and not getattr(self, 'stop_requested', False) and not getattr(self, 'batch_completed', False) and (
                len(getattr(self, 'waiting_queue', [])) > 0 or 
                getattr(self, 'current_judgments', 0) < getattr(self, 'expected_total_judgments', 0)
            )
            if is_active:
                if hasattr(self, 'btn_batch_print'): self.btn_batch_print.config(state="disabled")
                if hasattr(self, 'btn_stop_print'): self.btn_stop_print.config(state="normal")
                if hasattr(self, 'btn_pause_print'):
                    is_e_stop = getattr(self, 'interlock_alarm_active', False)
                    self.btn_pause_print.config(
                        text=tr("btn_resume") if getattr(self, 'pause_requested', False) else tr("btn_pause"),
                        state="disabled" if (getattr(self, 'pause_requested', False) and is_e_stop) else "normal"
                    )
                if getattr(self, 'interlock_alarm_active', False):
                    self.set_system_status("ALARM")
                else:
                    self.set_system_status("PAUSED" if getattr(self, 'pause_requested', False) else "RUNNING")
                return

            if hasattr(self, 'btn_batch_print'):
                has_ready = bool(
                    getattr(self, 'df', None) is not None 
                    and len(self.tree.get_children()) > 0 
                    and not getattr(self, 'batch_completed', False)
                    and not getattr(self, 'interlock_alarm_active', False)
                    and not getattr(self, 'last_stop_btn_state', False)
                )
                self.btn_batch_print.config(state="normal" if has_ready else "disabled")
            if hasattr(self, 'btn_stop_print'): self.btn_stop_print.config(state="disabled")
            if hasattr(self, 'btn_pause_print'): self.btn_pause_print.config(text=tr("btn_pause"), state="disabled")
            if not getattr(self, 'interlock_alarm_active', False):
                self.set_system_status("READY")
            else:
                self.set_system_status("ALARM")
        if threading.current_thread() is threading.main_thread():
            _res()
        else:
            try:
                self.root.after(0, _res)
            except Exception:
                pass

    def _worker_batch_print(self, items_to_print):
        """Looping pencetakan batch di background thread dengan Flow Control (Backpressure), Live Append (ver7.0) & Auto-Recovery"""
        try:
            with self._batch_append_lock:
                self.batch_completed = False
                self._live_print_items = list(items_to_print)
                self._spool_idx = 0
                self.expected_total_judgments = max(
                    int(getattr(self, 'total_valid_print_data', 0) or 0),
                    len(self._live_print_items)
                )
            self.current_judgments = self.count_ok + self.count_ng

            # Inisialisasi Write-Ahead Session Journaling (ver6.0 / ver8.2 Checkpoint Resume)
            try:
                all_session_keys = (
                    list(self.batch_item_keys)
                    if getattr(self, 'batch_item_keys', None) and len(self.batch_item_keys) >= len(items_to_print)
                    else list(items_to_print)
                )
                raw_coupons_list = []
                for itm in all_session_keys:
                    row_item = self.table_items_data.get(itm) if hasattr(self, 'table_items_data') else None
                    if row_item:
                        raw_coupons_list.append({
                            "no": row_item.get('no', 0),
                            "sku": str(row_item.get('sku', '-')),
                            "qr": str(row_item.get('qr', '-')),
                            "mat": str(row_item.get('mat', '-')),
                            "po": str(row_item.get('po', '')),
                            "batch": str(row_item.get('batch', getattr(self, 'selected_batch', '-'))),
                            "remark": str(row_item.get('remark', '')),
                            "tanggal_generate": str(row_item.get('tanggal_generate', ''))
                        })
                    elif hasattr(self, 'tree') and itm in self.tree.get_children():
                        v = self.tree.item(itm)['values']
                        raw_coupons_list.append({
                            "no": v[0],
                            "sku": str(v[1]),
                            "qr": str(v[2]),
                            "mat": str(v[3])
                        })
                self.data_manager.start_batch_session(
                    po=getattr(self, 'selected_po', '-'),
                    batch=getattr(self, 'selected_batch', '-'),
                    source_filename=getattr(self, 'current_filename', ''),
                    total_target=self.expected_total_judgments,
                    raw_coupons=raw_coupons_list,
                    start_time=getattr(self, 'batch_start_time', None),
                    is_petani_api=bool(getattr(self, 'current_batch_is_petani_api', False)),
                    existing_judged_records=list(getattr(self, 'history_records', []) or [])
                )
            except Exception as e_sess:
                print(f"[SESSION START ERROR] {e_sess}")

            # Tahap start print: Tidak mengirim command ke printer, cukup ubah status mesin ke RUNNING
            self.log_msg("-> [!] Memulai batch printing (Mesin running).")

            # Loop background otomatis scan QC untuk mode simulasi bila Auto-Scan QC aktif
            if self.check_is_simulation():
                def _sim_auto_scan_runner():
                    while getattr(self, 'is_printing', False) and not getattr(self, 'stop_requested', False):
                        time.sleep(0.4)
                        if getattr(self, 'pause_requested', False):
                            continue
                        if self.check_is_simulation() and self.check_is_auto_judge_sim():
                            if self.waiting_queue:
                                try:
                                    self.root.after(0, lambda: self.simulate_judge(True))
                                except Exception:
                                    pass
                threading.Thread(target=_sim_auto_scan_runner, daemon=True).start()

            logged_all_sent = False
            send_aborted = False

            while not getattr(self, 'stop_requested', False):
                # Jika sedang pause atau sinkronisasi printer, tunggu sebelum mengambil item berikutnya
                while getattr(self, 'pause_requested', False) or getattr(self, 'is_resyncing_printer', False):
                    if getattr(self, 'stop_requested', False):
                        break
                    time.sleep(0.2)
                if getattr(self, 'stop_requested', False):
                    self.log_msg("-> Pengiriman data dihentikan sebelum selesai.")
                    break

                next_item = None
                with self._batch_append_lock:
                    if self._spool_idx < len(self._live_print_items):
                        next_item = self._live_print_items[self._spool_idx]
                        idx = self._spool_idx
                        self._spool_idx += 1

                if next_item is None:
                    # Semua item yang ada sejauh ini sudah terkirim ke printer.
                    # Tunggu selama masih ada kardus in-transit di waiting_queue;
                    # jika ada Live Batch Append masuk sebelum kardus terakhir dinilai, loop otomatis lanjut kirim!
                    if (self.waiting_queue or getattr(self, 'cascade_warning_active', False) or getattr(self, '_pending_finalize_after_cascade', False)) and not getattr(self, 'batch_completed', False):
                        if not logged_all_sent:
                            self.log_msg("-> Semua data batch telah terkirim ke printer. Menunggu proses scan/judgement kardus terakhir...")
                            logged_all_sent = True
                        time.sleep(0.25)
                        if self.waiting_queue and self.check_is_simulation() and self.check_is_auto_judge_sim():
                            try:
                                self.root.after(0, lambda: self.simulate_judge(True))
                            except Exception:
                                pass
                        continue
                    break

                logged_all_sent = False
                item = next_item

                # 1. Backpressure Control: Tunggu jika antrean in-transit sudah mencapai batas maksimum (mencegah overflow buffer)
                max_queue = 50 if self.check_is_simulation() else getattr(self, 'max_queue_transit', 3)
                while len(self.waiting_queue) >= max_queue:
                    if getattr(self, 'stop_requested', False) or getattr(self, 'is_resyncing_printer', False):
                        break
                    time.sleep(0.15)

                # 2. Pause / Resync Handling: Tunggu selama status pause atau sinkronisasi aktif
                if getattr(self, 'pause_requested', False) or getattr(self, 'is_resyncing_printer', False):
                    # Kembalikan item ini ke antrean spooler jika belum terkirim agar sinkronisasi memegang kendali penuh
                    with self._batch_append_lock:
                        if self._spool_idx == idx + 1:
                            self._spool_idx = idx
                    continue

                if getattr(self, 'stop_requested', False):
                    self.log_msg("-> Pengiriman data dihentikan sebelum selesai.")
                    break

                # Ambil data dari cache asli string (mencegah thread violation Tkinter & mempertahankan '00123')
                row_data = self.table_items_data.get(item)
                if row_data:
                    item_no = row_data['no']
                    txt_sku = row_data['sku']
                    txt_qr  = row_data['qr']
                    txt_mat = row_data['mat']
                else:
                    val = self.tree.item(item)['values']
                    item_no = val[0]
                    txt_sku = str(val[1])
                    txt_qr  = str(val[2])
                    txt_mat = str(val[3])

                # Update live card Sedang Diproses dengan status SEDANG CETAK hanya untuk kupon pertama saat antrean mulai berjalan
                # Kardus berikutnya akan diperbarui secara sinkron oleh simulate_judge saat kardus terdepan selesai dinilai
                if idx == 0:
                    def _upd_card_printing(c=txt_qr, no=item_no, tot=self.expected_total_judgments, b=getattr(self, 'selected_batch', '-'), s=txt_sku, m=txt_mat):
                        self.update_active_coupon_display(
                            coupon=c, order=no, total=tot, batch=b, sku=s, material=m,
                            status=tr("status_printing"),
                            r1="-",
                            r2="-"
                        )
                    try:
                        self.root.after(0, _upd_card_printing)
                    except Exception:
                        pass

                # 3. Kirim MFD ke Printer (Lewati jika Kupon #1 sudah aktif di printer dari tahap Inisiasi)
                is_preloaded = (idx == 0 and getattr(self, 'preloaded_coupon_qr', None) == txt_qr)
                if is_preloaded:
                    self.log_msg(f"-> [BUFFER SYNC] Kupon #{item_no} ({txt_qr}) sudah aktif di printer sejak inisiasi. Menambahkan ke antrean tracking...")
                    self.preloaded_coupon_qr = None
                    send_success = True
                else:
                    mfd_payload = f"MFD|SKU01:{txt_sku}|QRC02:{txt_qr}|MAT03:{txt_mat}"
                    send_success = False
                    max_retries = 2

                    for attempt in range(1, max_retries + 1):
                        if getattr(self, 'stop_requested', False):
                            break
                        reply = self.send_and_read(mfd_payload)
                        if reply is not None and not reply.startswith("ERROR_CONN:") and not reply.startswith("ERR") and "ERROR" not in reply.upper():
                            send_success = True
                            break
                        else:
                            err_detail = reply if reply else "No Reply"
                            self.log_msg(f"[PRINTER] Upaya {attempt}/{max_retries} kirim No.{item_no} gagal ({err_detail}). Menghubungkan ulang...")
                            time.sleep(float(getattr(self, '_mfd_retry_delay', 1.0)))

                    # Jika tetap gagal setelah 2x percobaan (4x upaya TCP): Auto-Pause + Modal Blocking Auto-Reconnect & Resync Buffer (ver8.4)
                    if not send_success:
                        if getattr(self, 'stop_requested', False):
                            break
                        with self._batch_append_lock:
                            if self._spool_idx == idx + 1:
                                self._spool_idx = idx
                        self.printer_connected = False
                        self.pause_requested = True
                        self._clear_pending_dual_scan()
                        self.log_msg(f"[ALARM PRINTER] Komunikasi ke printer terputus pada data No.{item_no}! Batch otomatis di-PAUSE dan menunggu printer terhubung kembali...")

                        reconnect_done_ev = threading.Event()
                        outcome = {"action": None}

                        def _on_printer_reconnected():
                            self.log_msg("-> [AUTO-RECOVERY PRINTER] Printer kembali terhubung! Menyinkronkan ulang 3 buffer MFD terdepan...")
                            self.resync_printer_buffer_sequence(run_async=False)
                            outcome["action"] = "reconnected"
                            reconnect_done_ev.set()

                        def _on_printer_abort():
                            outcome["action"] = "abort"
                            self.stop_requested = True
                            self.pause_requested = False
                            reconnect_done_ev.set()
                            self.schedule_gui_callback(lambda: self.stop_batch_printing(skip_confirm=True))

                        def _open_mid_batch_modal(_item_no=item_no, _txt_qr=txt_qr):
                            self.update_hardware_indicators()
                            self._sync_pause_button_ui()
                            self._sync_conveyor_permissive()
                            self.show_printer_reconnect_modal(
                                mode="mid_batch",
                                context_info=f"Kupon tertunda: No.{_item_no} ({_txt_qr})",
                                on_reconnected=_on_printer_reconnected,
                                on_abort=_on_printer_abort
                            )

                        self.schedule_gui_callback(_open_mid_batch_modal)

                        # Tunggu sampai printer berhasil reconnect + resync ATAU operator Force Stop
                        reconnect_done_ev.wait()

                        if outcome["action"] == "reconnected" and not getattr(self, 'stop_requested', False):
                            # Resync sudah memuat 3 buffer terdepan & memundurkan _spool_idx;
                            # loop akan menunggu di pause_requested sampai operator klik RESUME (START)
                            continue
                        else:
                            send_aborted = True
                            break

                if not send_success:
                    send_aborted = True
                    break

                # 4. Tambahkan ke waiting_queue software HANYA setelah data berhasil diterima printer!
                # Catat kupon ke database duplikat secara real-time (T1) agar aman dari crash/listrik padam
                self.data_manager.record_single_coupon(txt_qr, source_file=self.current_filename)
                self.waiting_queue.append(item)
                def _update_tree_queue(it=item):
                    try:
                        if it in self.tree.get_children():
                            self.tree.item(it, tags=('waiting',))
                            st_txt = tr("st_in_queue")
                            self.tree.set(it, "status", st_txt)
                        if it in self.table_items_data:
                            st_txt = tr("st_in_queue")
                            self.table_items_data[it]['status'] = st_txt
                            self.table_items_data[it]['status_key'] = "st_in_queue"
                            self.table_items_data[it]['status_args'] = {}
                        self.update_queue_ui()
                    except Exception:
                        pass
                try:
                    self.root.after(0, _update_tree_queue)
                except Exception:
                    pass

                if is_preloaded:
                    self.log_msg(f"-> Data {txt_sku} | Coupon: {txt_qr} | Mat: {txt_mat} aktif dari inisiasi ({idx+1}/{self.expected_total_judgments})")
                else:
                    self.log_msg(f"-> Data {txt_sku} | Coupon: {txt_qr} | Mat: {txt_mat} terkirim ({idx+1}/{self.expected_total_judgments})")
                
                # Simulasi Auto-Scan QC otomatis bila Mode Simulasi & Auto-Scan aktif
                if self.check_is_simulation() and self.check_is_auto_judge_sim():
                    def _auto_judge():
                        time.sleep(0.6)
                        if self.waiting_queue and not getattr(self, 'stop_requested', False):
                            try:
                                self.root.after(0, lambda: self.simulate_judge(True))
                            except Exception:
                                pass
                    threading.Thread(target=_auto_judge, daemon=True).start()

                time.sleep(0.4) # Jeda antar-cetak terkontrol

            if not getattr(self, 'stop_requested', False) and not send_aborted:
                if not logged_all_sent:
                    self.log_msg("-> Semua data batch telah terkirim ke printer. Menunggu proses scan/judgement kardus terakhir...")
                self.log_msg("-> Seluruh kardus selesai dinilai. Mengatur Layar Printer ke Tampilan COMPLETE...")
                complete_payload = "MFD|SKU01:COMPLETE|QRC02:Semua QR Terkirim|MAT03:xxxxxxxxx"
                self.send_and_read(complete_payload)
                self.log_msg("INFO: Menunggu proses finalisasi batch...")

        except Exception as e:
            self.log_msg(f"ERROR saat proses cetak batch: {e}")
        finally:
            self.is_spooling = False
            # Jika kardus masih berjalan di konveyor / dalam antrean QC dan belum di-stop:
            # Batch TETAP AKTIF (is_printing = True, status = RUNNING), tombol STOP dan PAUSE tetap aktif!
            is_still_inspecting = not getattr(self, 'stop_requested', False) and not getattr(self, 'batch_completed', False) and (
                len(getattr(self, 'waiting_queue', [])) > 0 or 
                getattr(self, 'current_judgments', 0) < getattr(self, 'expected_total_judgments', 0) or
                getattr(self, 'cascade_warning_active', False) or
                getattr(self, '_pending_finalize_after_cascade', False)
            )
            if not is_still_inspecting:
                self.is_printing = False
                self.pause_requested = False
            else:
                self.log_msg("-> Seluruh antrean data terkirim ke printer. Batch tetap AKTIF (RUNNING) menunggu proses Scan/QC konveyor...")
            try:
                self.root.after(0, self._restore_print_buttons)
            except Exception:
                pass

    def do_printing_loop(self, items_to_print):
        """Wrapper kompatibilitas untuk memulai worker batch"""
        self.is_printing = True
        self.stop_requested = False
        self.pause_requested = False
        self._apply_batch_selector_lock()
        if hasattr(self, 'btn_batch_print'): self.btn_batch_print.config(state="disabled")
        if hasattr(self, 'btn_stop_print'): self.btn_stop_print.config(state="normal")
        if hasattr(self, 'btn_pause_print'): self.btn_pause_print.config(text=tr("btn_pause"), state="normal")
        threading.Thread(target=self._worker_batch_print, args=(list(items_to_print),), daemon=True).start()

    def update_queue_ui(self):
        def _upd():
            q_len = len(self.waiting_queue)
            if hasattr(self, 'lbl_queue_count'):
                self.lbl_queue_count.config(text=tr("lbl_in_transit", count=q_len))
            if hasattr(self, 'draw_conveyor'):
                self.draw_conveyor(q_len)
        if threading.current_thread() is threading.main_thread():
            _upd()
        else:
            try:
                self.root.after(0, _upd)
            except Exception:
                pass

    # ==========================================
    # 6. DUAL SCANNER LISTENER & QC LOGIC (KEYENCE SR)
    # ==========================================
    def update_scanner_ui_status(self, scanner_id):
        """Update label status dan teks tombol connect untuk Scanner 1 atau 2 (Thread-Safe)"""
        def _update():
            is_conn = (self.is_listening1 if scanner_id == 1 else self.is_listening2)
            btn = getattr(self, f"btn_conn_s{scanner_id}", None)
            lbl = getattr(self, f"lbl_status_s{scanner_id}", None)
            if btn:
                btn.config(text=tr("btn_disconnect_s", id=scanner_id) if is_conn else tr("btn_connect_s", id=scanner_id))
            if lbl:
                lbl.config(
                    text=tr("lbl_connected") if is_conn else tr("lbl_disconnected"),
                    fg="#1e7e34" if is_conn else "#c0392b"
                )
            self.is_listening = bool(self.is_listening1 or self.is_listening2)
            if hasattr(self, 'update_hardware_indicators'):
                self.update_hardware_indicators()
            if hasattr(self, '_sync_conveyor_permissive'):
                self._sync_conveyor_permissive()

        if threading.current_thread() is threading.main_thread():
            _update()
        else:
            try:
                self.root.after(0, _update)
            except Exception:
                pass

    def toggle_scanner(self, scanner_id):
        is_conn = (self.is_listening1 if scanner_id == 1 else self.is_listening2)
        if is_conn:
            self.disconnect_scanner(scanner_id)
        else:
            threading.Thread(target=lambda: self.connect_scanner(scanner_id), daemon=True).start()

    def connect_scanner(self, scanner_id=1, silent=False):
        """Menghubungkan Scanner Keyence berdasarkan ID (1 = Sisi A, 2 = Sisi B)"""
        is_conn = (self.is_listening1 if scanner_id == 1 else self.is_listening2)
        if is_conn: return True

        ip_var = self.scanner1_ip if scanner_id == 1 else self.scanner2_ip
        port_var = self.scanner1_port if scanner_id == 1 else self.scanner2_port
        side_name = "Sisi A" if scanner_id == 1 else "Sisi B"

        if self.is_simulation.get():
            if scanner_id == 1: 
                self.is_listening1 = True
                self._manual_disconnect_s1 = False
                self._scanner1_auto_reconnect_enabled = True
            else: 
                self.is_listening2 = True
                self._manual_disconnect_s2 = False
                self._scanner2_auto_reconnect_enabled = True
            self.update_scanner_ui_status(scanner_id)
            self.log_msg(f"Scanner {scanner_id} ({side_name}) terhubung (Mode Simulasi).")
            if not silent:
                self.root.after(0, lambda: messagebox.showinfo(f"Scanner {scanner_id} OK", f"Scanner {scanner_id} ({side_name}) Terhubung (SIMULASI).", parent=self.root))
            return True

        try:
            old_sock = self.scanner1_socket if scanner_id == 1 else self.scanner2_socket
            if old_sock:
                try: old_sock.close()
                except Exception: pass

            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            if hasattr(socket, 'TCP_KEEPCNT'):
                try:
                    # Putuskan soket setelah 3 kali probe gagal (~6 detik)
                    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
                except Exception:
                    pass
            if hasattr(socket, 'SIO_KEEPALIVE_VALS'):
                try:
                    # Windows TCP KeepAlive: aktif (1), idle 3000ms, probe interval 1000ms (~6 detik total)
                    sock.ioctl(socket.SIO_KEEPALIVE_VALS, (1, 3000, 1000))
                except Exception:
                    pass
            sock.settimeout(2.5)
            sock.connect((ip_var.get().strip(), int(port_var.get().strip())))
            sock.settimeout(1.0) # Non-blocking timeout agar thread responsif saat kabel dicabut (T2)

            if scanner_id == 1:
                self.scanner1_socket = sock
                self.scanner_socket = sock
                self.is_listening1 = True
                self._manual_disconnect_s1 = False
                self._scanner1_auto_reconnect_enabled = True
            else:
                self.scanner2_socket = sock
                self.is_listening2 = True
                self._manual_disconnect_s2 = False
                self._scanner2_auto_reconnect_enabled = True

            self.update_scanner_ui_status(scanner_id)
            threading.Thread(target=self.listen_to_scanner, args=(scanner_id,), daemon=True).start()
            self.log_msg(f"Scanner {scanner_id} ({side_name} - {ip_var.get()}:{port_var.get()}) Aktual Terhubung.")
            if not silent:
                self.root.after(0, lambda: messagebox.showinfo(f"Scanner {scanner_id} OK", f"Scanner {scanner_id} ({side_name}) Aktual Terhubung!", parent=self.root))
            return True
        except Exception as e:
            if scanner_id == 1: self.is_listening1 = False
            else: self.is_listening2 = False
            self.update_scanner_ui_status(scanner_id)
            self.log_msg(f"Gagal koneksi Scanner {scanner_id} ({side_name}): {e}")
            if not silent:
                self.root.after(0, lambda: messagebox.showerror("Gagal", f"Tidak bisa terhubung ke Scanner {scanner_id} ({side_name}).\n\nError: {e}", parent=self.root))
            return False

    def disconnect_scanner(self, scanner_id):
        """Memutus koneksi Scanner Keyence 1 atau 2"""
        side_name = "Sisi A" if scanner_id == 1 else "Sisi B"
        if scanner_id == 1:
            self._manual_disconnect_s1 = True
            self._scanner1_auto_reconnect_enabled = False
            self.is_listening1 = False
            if self.scanner1_socket:
                try: self.scanner1_socket.close()
                except Exception: pass
                self.scanner1_socket = None
        else:
            self._manual_disconnect_s2 = True
            self._scanner2_auto_reconnect_enabled = False
            self.is_listening2 = False
            if self.scanner2_socket:
                try: self.scanner2_socket.close()
                except Exception: pass
                self.scanner2_socket = None
        self.update_scanner_ui_status(scanner_id)
        self.log_msg(f"Scanner {scanner_id} ({side_name}) diputuskan.")
        if getattr(self, 'is_printing', False) and not self.is_simulation.get():
            if not (getattr(self, 'is_listening1', False) or getattr(self, 'is_listening2', False)):
                self.pause_requested = True
                self.log_msg(f"[ALARM SCANNER] Seluruh scanner diputuskan saat cetak! Batch otomatis di-PAUSE & Konveyor STOP.")
                self._sync_pause_button_ui()
                self._sync_conveyor_permissive()

    def connect_all_scanners(self, on_finished=None, silent=False):
        """Menghubungkan kedua scanner Keyence (Scanner 1 & Scanner 2) di worker thread (S2).
        on_finished(ok: bool) dipanggil di main thread setelah koneksi selesai."""
        self.log_msg("Menghubungkan kedua scanner Keyence...")
        def _worker_connect():
            s1_ok = self.connect_scanner(1, silent=True)
            s2_ok = self.connect_scanner(2, silent=True)
            def _on_done():
                if not silent:
                    if s1_ok and s2_ok:
                        messagebox.showinfo("Dual Scanner OK", "Kedua Scanner Keyence (Sisi A & Sisi B) Berhasil Terhubung!", parent=self.root)
                    elif s1_ok and not s2_ok:
                        messagebox.showwarning("Sebagian Terhubung", "Scanner 1 (Sisi A) Terhubung, tetapi Scanner 2 (Sisi B) Gagal!", parent=self.root)
                    elif not s1_ok and s2_ok:
                        messagebox.showwarning("Sebagian Terhubung", "Scanner 2 (Sisi B) Terhubung, tetapi Scanner 1 (Sisi A) Gagal!", parent=self.root)
                    else:
                        messagebox.showerror("Gagal", "Kedua Scanner Gagal Terhubung! Periksa kabel LAN, IP & Port masing-masing scanner.", parent=self.root)
                else:
                    if s1_ok and s2_ok:
                        self.log_msg("[STARTUP] Kedua Scanner Keyence Berhasil Terhubung Otomatis.")
                    else:
                        self.log_msg(f"[STARTUP WARNING] Scanner auto-connect: S1={'OK' if s1_ok else 'FAIL'}, S2={'OK' if s2_ok else 'FAIL'}")
                if on_finished:
                    on_finished(bool(s1_ok and s2_ok))
            try:
                self.root.after(0, _on_done)
            except Exception:
                pass
        threading.Thread(target=_worker_connect, daemon=True).start()

    def disconnect_all_scanners(self):
        """Memutus kedua scanner Keyence"""
        self.disconnect_scanner(1)
        self.disconnect_scanner(2)
        messagebox.showinfo("Scanner Disconnected", "Kedua Scanner telah diputuskan.", parent=self.root)

    def listen_to_scanner(self, scanner_id):
        """Mendengarkan data scanner dengan buffer akumulasi dan timeout non-blocking (T2)"""
        buffer = ""
        sock = self.scanner1_socket if scanner_id == 1 else self.scanner2_socket
        side_name = "Sisi A" if scanner_id == 1 else "Sisi B"
        while (self.is_listening1 if scanner_id == 1 else self.is_listening2):
            try:
                if not sock: break
                try:
                    chunk = sock.recv(1024)
                except (socket.timeout, TimeoutError):
                    continue # Polling timeout 1.0s normal: lanjut cek loop is_listening

                if not chunk:
                    self.log_msg(f"Koneksi Scanner {scanner_id} ({side_name}) Terputus (remote host close).")
                    if scanner_id == 1: self.is_listening1 = False
                    else: self.is_listening2 = False
                    self.update_scanner_ui_status(scanner_id)
                    self.update_hardware_indicators()
                    was_manual = getattr(self, f"_manual_disconnect_s{scanner_id}", False)
                    if not was_manual:
                        if getattr(self, 'is_printing', False) and not self.is_simulation.get():
                            self.pause_requested = True
                            self.log_msg(f"[ALARM SCANNER] Koneksi Scanner {scanner_id} ({side_name}) terputus saat cetak! Batch otomatis di-PAUSE & Konveyor STOP.")
                            self._sync_pause_button_ui()
                            self._sync_conveyor_permissive()
                        self.root.after(0, lambda sid=scanner_id: self.show_hardware_alarm_popup(f"scanner{sid}"))
                    break
                
                buffer += chunk.decode('utf-8', errors='ignore')
                
                # Standar Keyence menggunakan terminasi \r, \n, atau \r\n
                while '\r' in buffer or '\n' in buffer:
                    buffer = buffer.replace('\r\n', '\n').replace('\r', '\n')
                    parts = buffer.split('\n', 1)
                    barcode = parts[0].strip()
                    buffer = parts[1] if len(parts) > 1 else ""
                    
                    if barcode:
                        # Kirim ke UI thread secara aman tanpa closure late-binding
                        self.root.after(0, lambda sid=scanner_id, b=barcode: self.process_scanned_data(sid, b))
            except Exception as e:
                is_active = (self.is_listening1 if scanner_id == 1 else self.is_listening2)
                if is_active:
                    self.log_msg(f"Koneksi Scanner {scanner_id} ({side_name}) Terputus: {e}")
                if scanner_id == 1: self.is_listening1 = False
                else: self.is_listening2 = False
                self.update_scanner_ui_status(scanner_id)
                self.update_hardware_indicators()
                was_manual = getattr(self, f"_manual_disconnect_s{scanner_id}", False)
                if is_active and not was_manual:
                    if getattr(self, 'is_printing', False) and not self.is_simulation.get():
                        self.pause_requested = True
                        self.log_msg(f"[ALARM SCANNER] Koneksi Scanner {scanner_id} ({side_name}) terputus saat cetak! Batch otomatis di-PAUSE & Konveyor STOP.")
                        self._sync_pause_button_ui()
                        self._sync_conveyor_permissive()
                    self.root.after(0, lambda sid=scanner_id: self.show_hardware_alarm_popup(f"scanner{sid}"))
                break

    def _cancel_dual_scan_timer(self):
        """Membatalkan timer timeout pairing dual-scanner jika sedang aktif"""
        if hasattr(self, '_dual_scan_timer_id') and self._dual_scan_timer_id is not None:
            try:
                self.root.after_cancel(self._dual_scan_timer_id)
            except Exception:
                pass
            self._dual_scan_timer_id = None

    def _clear_pending_dual_scan(self):
        """Membatalkan timer pairing dan mengosongkan buffer setengah-bacaan scanner saat masuk PAUSE/STOP/ALARM (ver8.5)."""
        try:
            self._cancel_dual_scan_timer()
        except Exception:
            pass
        self.current_box_scans = {"side1": None, "side2": None}

    def is_accepting_qc_scan(self):
        """
        Interlock Scanner (ver8.5): Hanya mengizinkan nilai scanner masuk ke judgement QC
        ketika mesin benar-benar berada pada status RUNNING aktif.
        Mengembalikan tuple (allowed: bool, state_label: str).
        """
        if getattr(self, 'interlock_alarm_active', False):
            return False, "ALARM (E-STOP)"
        if getattr(self, 'cascade_warning_active', False):
            return False, "ALARM (3x FAILED)"
        if getattr(self, '_printer_reconnect_active', False):
            return False, "RECONNECT PRINTER"
        if getattr(self, 'is_resyncing_printer', False):
            return False, "RESYNC PRINTER"
        if getattr(self, 'stop_requested', False):
            return False, "STOPPED"
        if getattr(self, 'batch_completed', False):
            return False, "COMPLETED"
        if getattr(self, 'pause_requested', False):
            return False, "PAUSED"
        if not getattr(self, 'is_printing', False):
            return False, "READY"
        return True, "RUNNING"

    def _on_dual_scan_timeout(self):
        """
        Dipanggil saat salah satu scanner membaca barcode namun scanner sisi pasangannya
        tidak merespons dalam batas waktu timeout pairing (mencegah deadlock & cross-matching).
        """
        self._dual_scan_timer_id = None
        can_accept, state_lbl = self.is_accepting_qc_scan()
        if not can_accept:
            self.current_box_scans = {"side1": None, "side2": None}
            self.log_msg(f"[SCAN INTERLOCK] Timer dual-scan dibatalkan karena status {state_lbl}.")
            return
        if not self.waiting_queue:
            self.current_box_scans = {"side1": None, "side2": None}
            return

        s1 = self.current_box_scans.get("side1")
        s2 = self.current_box_scans.get("side2")

        if s1 is None and s2 is None:
            return

        missing_side = "Sisi B (Scanner 2)" if s2 is None else "Sisi A (Scanner 1)"
        present_side = "Sisi A (Scanner 1)" if s1 is not None else "Sisi B (Scanner 2)"
        present_val = s1 if s1 is not None else s2
        
        self.log_msg(f"[DUAL-SCAN TIMEOUT] {missing_side} tidak merespons! (Hanya {present_side} terdeteksi: '{present_val}'). Box dinilai FAIL.")

        s1_val = s1 if s1 is not None else "(Timeout / No Read)"
        s2_val = s2 if s2 is not None else "(Timeout / No Read)"
        self.current_box_scans = {"side1": None, "side2": None}

        # Keputusan: NG karena salah satu sisi tidak terbaca
        self.simulate_judge(is_ok=False, side1_val=s1_val, side2_val=s2_val)

    def process_scanned_data(self, scanner_id, scanned_text):
        """Memproses data masuk dari Scanner 1 atau 2 dan sinkronisasi dual-scan"""
        scanned_text = str(scanned_text).strip()
        side_name = "Sisi A" if scanner_id == 1 else "Sisi B"
        other_id = 2 if scanner_id == 1 else 1
        other_name = "Sisi B" if scanner_id == 1 else "Sisi A"
        side_key = f"side{scanner_id}"
        other_key = f"side{other_id}"

        # 1. Update Monitor di Tab Connectivity
        if scanner_id == 1:
            self.last_scan_result1.set(scanned_text)
            self.last_scan_result.set(scanned_text)
        else:
            self.last_scan_result2.set(scanned_text)
            
        # 2. Interlock Scanner (ver8.5): Blokir masuk ke QC / waiting_queue jika status BUKAN RUNNING aktif
        can_accept, state_lbl = self.is_accepting_qc_scan()
        if not can_accept:
            self._clear_pending_dual_scan()
            self.log_msg(f"[SCAN INTERLOCK] Scanner {scanner_id} ({side_name}) menerima '{scanned_text}' saat status {state_lbl} -> Diabaikan (sequence terlindungi).")
            return

        # 3. Logika QC jika ada box di queue
        if not self.waiting_queue: 
            self.log_msg(f"SCANNER {scanner_id} ({side_name}) IDLE: '{scanned_text}'")
            return
            
        self.log_msg(f"-> Scanner {scanner_id} ({side_name}) Read: '{scanned_text}'")
        
        # 3. Mode Inspeksi: Apakah kedua scanner aktif atau hanya satu (komisioning)?
        dual_active = bool(self.is_listening1 and self.is_listening2)
        
        if dual_active:
            # Proteksi Overrun: Jika sisi ini SUDAH memiliki data yang belum berpasangan,
            # berarti kardus sebelumnya terlewat oleh sisi pasangannya, dan kardus baru sudah tiba di sisi ini!
            if self.current_box_scans[side_key] is not None:
                self.log_msg(f"[DUAL-SCAN OVERRUN] {side_name} menerima kardus baru sebelum {other_name} merespons kardus sebelumnya. Menyelesaikan kardus sebelumnya sebagai FAIL.")
                self._cancel_dual_scan_timer()
                prev_val = self.current_box_scans[side_key]
                self.current_box_scans = {"side1": None, "side2": None}
                if scanner_id == 1:
                    self.simulate_judge(is_ok=False, side1_val=prev_val, side2_val="(Terlewat / No Read)")
                else:
                    self.simulate_judge(is_ok=False, side1_val="(Terlewat / No Read)", side2_val=prev_val)
                
                if not self.waiting_queue:
                    return

            # Simpan hasil scan ke sisi yang bersangkutan
            self.current_box_scans[side_key] = scanned_text

            # Cek apakah sisi pasangannya SUDAH ada di buffer
            if self.current_box_scans[other_key] is not None:
                # KEDUA SISI LENGKAP: Batalkan timer timeout & evaluasi pencocokan
                self._cancel_dual_scan_timer()
                item_id = self.waiting_queue[0]
                row_data = self.table_items_data.get(item_id)
                expected_qr = row_data['qr'].strip() if row_data else str(self.tree.item(item_id)['values'][2]).strip()
                s1 = str(self.current_box_scans["side1"]).strip()
                s2 = str(self.current_box_scans["side2"]).strip()
                self.current_box_scans = {"side1": None, "side2": None} # reset buffer untuk box berikutnya
                
                # Standar Keyence Error Strings
                keyence_errors = ["ERROR", "-ERROR-", "NG", "FAIL", "NOREAD", "NO-READ"]
                is_s1_err = (s1.upper() in keyence_errors)
                is_s2_err = (s2.upper() in keyence_errors)
                
                is_s1_ok = (not is_s1_err) and (s1 == expected_qr)
                is_s2_ok = (not is_s2_err) and (s2 == expected_qr)
                is_both_ok = (is_s1_ok and is_s2_ok)
                
                self.simulate_judge(is_ok=is_both_ok, side1_val=s1, side2_val=s2)
            else:
                # SISI PERTAMA MASUK: Pasang timer timeout menunggu sisi pasangannya & update reader label
                self._cancel_dual_scan_timer()
                def _upd_r(sid=scanner_id, st=scanned_text):
                    if sid == 1 and hasattr(self, 'lbl_live_r1'):
                        self.lbl_live_r1.config(text=f"Reader 1: {st}")
                    elif sid == 2 and hasattr(self, 'lbl_live_r2'):
                        self.lbl_live_r2.config(text=f"Reader 2: {st}")
                try:
                    self.root.after(0, _upd_r)
                except Exception:
                    pass
                try:
                    timeout_ms = int(self.dual_scan_timeout_var.get().strip())
                except Exception:
                    timeout_ms = 2000
                self._dual_scan_timer_id = self.root.after(timeout_ms, self._on_dual_scan_timeout)
        else:
            # Single-scanner mode fallback (misal saat testing hanya 1 unit aktif)
            self._cancel_dual_scan_timer()
            item_id = self.waiting_queue[0]
            row_data = self.table_items_data.get(item_id)
            expected_qr = row_data['qr'].strip() if row_data else str(self.tree.item(item_id)['values'][2]).strip()
            val_scanned = scanned_text
            self.current_box_scans = {"side1": None, "side2": None}
            keyence_errors = ["ERROR", "-ERROR-", "NG", "FAIL", "NOREAD", "NO-READ"]
            is_err = (val_scanned.upper() in keyence_errors)
            is_ok = (not is_err) and (val_scanned == expected_qr)
            if scanner_id == 1:
                self.simulate_judge(is_ok=is_ok, side1_val=val_scanned, side2_val="(Scanner 2 Non-Aktif)")
            else:
                self.simulate_judge(is_ok=is_ok, side1_val="(Scanner 1 Non-Aktif)", side2_val=val_scanned)

    def simulate_judge(self, is_ok, side1_val=None, side2_val=None):
        """Mengevaluasi hasil inspeksi QC dan memutuskan OK atau Rejector Solenoid"""
        if not self.waiting_queue: return
        self._cancel_dual_scan_timer()
        if hasattr(self.waiting_queue, 'popleft'):
            item_id = self.waiting_queue.popleft()
        else:
            item_id = self.waiting_queue.pop(0)
        self.current_box_scans = {"side1": None, "side2": None} # Reset buffer jika ada sisa
        row_data = self.table_items_data.get(item_id)
        if row_data:
            box_no  = row_data['no']
            box_sku = row_data['sku']
            box_qr  = row_data['qr']
            box_mat = row_data['mat']
        else:
            val = self.tree.item(item_id)['values']
            box_no  = val[0]
            box_sku = str(val[1])
            box_qr  = str(val[2])
            box_mat = str(val[3])
        
        now_dt_judge = datetime.datetime.now()
        now_packing_ts = now_dt_judge.strftime("%d-%m-%Y %H:%M:%S")
        now_iso_ts = now_dt_judge.strftime("%Y-%m-%d %H:%M:%S")
        box_po = row_data.get('po', getattr(self, 'selected_po', '')) if row_data else getattr(self, 'selected_po', '')
        box_batch = row_data.get('batch', getattr(self, 'selected_batch', '')) if row_data else getattr(self, 'selected_batch', '')
        box_remark = row_data.get('remark', '') if row_data else ''
        box_tgl_gen = row_data.get('tanggal_generate', '') if row_data else ''

        s1_str = str(side1_val) if side1_val is not None else ("PASS" if is_ok else "FAILED")
        s2_str = str(side2_val) if side2_val is not None else ("PASS" if is_ok else "FAILED")
        
        self.history_records.append({
            "Cycle": self.print_cycle,
            "Time Stamp": now_iso_ts,
            "No": box_no, "SKU": box_sku, "QR": box_qr, "Matl Code": box_mat,
            "ProductSKU": box_sku,
            "CouponCode": box_qr,
            "MaterialCode": box_mat,
            "PO": box_po,
            "Batch": box_batch,
            "Tanggal Packing": now_packing_ts,
            "Remark": box_remark,
            "Tanggal Generate": box_tgl_gen,
            "Status": "PASS" if is_ok else "FAILED",
            "Scanner 1": s1_str,
            "Scanner 2": s2_str
        })
        
        # Rekam ke jurnal sesi disk secara instan (ver6.0 Write-Ahead Journaling)
        try:
            if hasattr(self, 'data_manager') and hasattr(self.data_manager, 'append_session_record'):
                self.data_manager.append_session_record(self.history_records[-1])
        except Exception as e_rec:
            print(f"[SESSION APPEND ERROR] {e_rec}")
        
        if is_ok:
            self.consecutive_ng_count = 0
            self.consecutive_ng_has_mismatch = False
            self.cascade_warning_active = False
            self.count_ok += 1
            if not self.check_is_simulation():
                threading.Thread(target=self.ng_image_manager.cleanup_incoming_ftp_images, daemon=True).start() 
            if side1_val is not None or side2_val is not None:
                self.log_msg(f"[PASS] No.{box_no} (S1: {s1_str} | S2: {s2_str})")
            else:
                self.log_msg(f"[PASS] No.{box_no}")
            st_ok_txt = tr("st_qc_ok")
            if item_id in self.tree.get_children():
                self.tree.item(item_id, tags=('ok',))
                self.tree.set(item_id, "status", st_ok_txt)
                self.tree.set(item_id, "r1", s1_str)
                self.tree.set(item_id, "r2", s2_str)
            else:
                self.tree.insert("", 0, iid=item_id, values=(box_no, box_sku, box_qr, box_mat, st_ok_txt, s1_str, s2_str), tags=('ok',))
            if item_id in self.table_items_data:
                self.table_items_data[item_id]['status'] = st_ok_txt
                self.table_items_data[item_id]['status_key'] = "st_qc_ok"
                self.table_items_data[item_id]['status_args'] = {}
                self.table_items_data[item_id]['r1'] = s1_str
                self.table_items_data[item_id]['r2'] = s2_str
            # Kirim sinyal pulsa PASS di Modbus O6 (DO 6 / 00007) seketika tanpa pusher_delay (ver8.5)
            self.trigger_pass_signal(box_no)
        else:
            self.count_ng += 1 
            self.consecutive_ng_count += 1
            is_this_mismatch = (
                self._is_scan_value_mismatch(s1_str, box_qr) or
                self._is_scan_value_mismatch(s2_str, box_qr)
            )
            if is_this_mismatch:
                self.consecutive_ng_has_mismatch = True
            if side1_val is not None or side2_val is not None:
                mm_tag = " [MISMATCH]" if is_this_mismatch else ""
                self.log_msg(f"[FAILED]{mm_tag} No.{box_no} (S1: {s1_str} | S2: {s2_str})")
            else:
                self.log_msg(f"[FAILED] No.{box_no}")
            st_ng_txt = tr("st_qc_ng")
            if item_id in self.tree.get_children():
                self.tree.item(item_id, tags=('ng',))
                self.tree.set(item_id, "status", st_ng_txt)
                self.tree.set(item_id, "r1", s1_str)
                self.tree.set(item_id, "r2", s2_str)
            else:
                self.tree.insert("", 0, iid=item_id, values=(box_no, box_sku, box_qr, box_mat, st_ng_txt, s1_str, s2_str), tags=('ng',))
            if item_id in self.table_items_data:
                self.table_items_data[item_id]['status'] = st_ng_txt
                self.table_items_data[item_id]['status_key'] = "st_qc_ng"
                self.table_items_data[item_id]['status_args'] = {}
                self.table_items_data[item_id]['r1'] = s1_str
                self.table_items_data[item_id]['r2'] = s2_str
            self.ng_list.append(item_id) 
            
            # Khusus Logic NG:
            # - Jika NG biasa (< 3 berturut-turut): Kirim DO 0 SAJA (Pusher rejector), TIDAK kirim DO 1.
            # - Jika NG 3 kali berturut-turut: Kirim DO 1 SAJA (Fault signal), TIDAK memicu DO 0 (Pusher).
            #   ver7.1: Bedakan antara 3x FAIL dengan MISMATCH (tawarkan sinkronisasi printer) vs tanpa MISMATCH (cek tinta/head).
            is_last_coupon_reached = (
                getattr(self, 'expected_total_judgments', 0) > 0 and
                (getattr(self, 'current_judgments', 0) + 1) >= getattr(self, 'expected_total_judgments', 0)
            )
            if self.consecutive_ng_count >= 3:
                if is_last_coupon_reached:
                    self._pending_finalize_after_cascade = True
                    self._warn_cascade_ng(
                        has_mismatch=bool(getattr(self, 'consecutive_ng_has_mismatch', False)),
                        is_last_coupon=True
                    )
                else:
                    self._warn_cascade_ng(has_mismatch=bool(getattr(self, 'consecutive_ng_has_mismatch', False)))
            else:
                self.schedule_box_rejection(box_no)

            # Update Last NG Capture (v3.0)
            try:
                self.trigger_ng_capture_update(box_no, box_sku, box_qr, box_mat, s1_str, s2_str)
            except Exception as e_ng:
                self.log_msg(f"[NG CAPTURE ERROR] {e_ng}")
        
        # TINGKATKAN COUNTER JUDGEMENT SEBELUM UPDATE LIVE STATS
        if not hasattr(self, 'current_judgments'):
            self.current_judgments = 0
        self.current_judgments += 1

        # Update live feedback di kartu SEDANG DIPROSES
        next_coupon = "-"
        next_order = self.current_judgments + 1
        next_sku = box_sku
        next_mat = box_mat
        next_batch = getattr(self, 'selected_batch', '-')
        next_status = tr("status_waiting")
        if self.waiting_queue:
            next_id = self.waiting_queue[0]
            next_row = self.table_items_data.get(next_id, {})
            next_coupon = next_row.get('qr', '-')
            next_order = next_row.get('no', next_order)
            next_sku = next_row.get('sku', next_sku)
            next_mat = next_row.get('mat', next_mat)
            next_status = tr("status_printing")
        elif self.current_judgments < self.expected_total_judgments and hasattr(self, 'raw_master_batch_data') and self.current_judgments < len(self.raw_master_batch_data):
            next_r = self.raw_master_batch_data[self.current_judgments]
            next_coupon = next_r.get('Coupon', '-')
            next_order = self.current_judgments + 1
            next_sku = next_r.get('SKU', next_sku)
            next_mat = next_r.get('Material', next_mat)
            next_status = tr("status_waiting")
        elif self.current_judgments >= self.expected_total_judgments:
            next_coupon = "SELESAI"
            next_status = "SELESAI"

        self.update_active_coupon_display(
            coupon=next_coupon,
            order=next_order,
            total=self.expected_total_judgments,
            batch=next_batch,
            sku=next_sku,
            material=next_mat,
            status=next_status,
            r1="-",
            r2="-"
        )

        self.update_live_stats()
        self.update_queue_ui()

        # Rekam ke mapping checkpoint & simpan ke disk secara incremental (Solusi 5)
        self.checkpoint_judged_map[str(box_no)] = {
            "status": "PASS" if is_ok else "FAILED",
            "s1": s1_str,
            "s2": s2_str,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        self.save_current_checkpoint()
        
        # JIKA JUMLAH SCAN == JUMLAH DATA YANG DIKIRIM (LOAD) (Atomik dengan _batch_append_lock)
        with self._batch_append_lock:
            reached_target = (self.current_judgments >= self.expected_total_judgments)
            if reached_target:
                if getattr(self, 'cascade_warning_active', False) or getattr(self, '_pending_finalize_after_cascade', False):
                    self._pending_finalize_after_cascade = True
                    should_finalize = False
                else:
                    self.batch_completed = True
                    should_finalize = True
            else:
                should_finalize = False
        if should_finalize:
            self.finalize_batch()

    def manual_resync_queue(self, skip_confirm=False):
        """
        Koreksi antrean manual jika kardus fisik diangkat/jatuh sebelum scanner,
        mencegah desinkronisasi antrean FIFO (Cascade NG).
        """
        if not self.waiting_queue:
            if not skip_confirm:
                messagebox.showinfo("Antrean Kosong", "Tidak ada kardus dalam antrean transit (Queue: 0).")
            return False

        item_id = self.waiting_queue[0]
        row_data = self.table_items_data.get(item_id)
        if row_data:
            val = [row_data['no'], row_data['sku'], row_data['qr'], row_data['mat']]
        else:
            val = self.tree.item(item_id)['values']
        box_no = val[0]
        box_sku = val[1]

        if not skip_confirm:
            ans = messagebox.askyesno(
                "Koreksi Antrean Kardus",
                f"Keluarkan kardus No.{box_no} ({box_sku}) dari antrean software?\n\n"
                f"Gunakan fitur ini jika kardus fisik terjatuh/diambil dari konveyor sebelum mencapai scanner, "
                f"agar antrean data software kembali sinkron dengan kardus fisik berikutnya."
            )
            if not ans:
                return False

        # Keluarkan kardus terdepan dari queue
        self._cancel_dual_scan_timer()
        self.waiting_queue.popleft()
        self.current_box_scans = {"side1": None, "side2": None}
        self.consecutive_ng_count = 0  # Reset alarm cascade NG
        self.cascade_warning_active = False

        # Tandai di tabel dan riwayat
        self.count_ng += 1
        self.ng_list.append(item_id)
        st_rem_txt = tr("st_removed_manual")
        s_manual = "(Dilepas Manual)"
        try:
            if hasattr(self, 'tree') and self.tree:
                if item_id in self.tree.get_children():
                    self.tree.item(item_id, tags=('ng',))
                    self.tree.set(item_id, "status", st_rem_txt)
                    if "r1" in self.tree["columns"]:
                        self.tree.set(item_id, "r1", s_manual)
                    if "r2" in self.tree["columns"]:
                        self.tree.set(item_id, "r2", s_manual)
                else:
                    self.tree.insert("", 0, iid=item_id, values=(val[0], val[1], val[2], val[3], st_rem_txt, s_manual, s_manual), tags=('ng',))
        except Exception as e_tree:
            self.log_msg(f"[WARNING] Gagal update baris tree removed: {e_tree}")

        if item_id in self.table_items_data:
            self.table_items_data[item_id]['status'] = st_rem_txt
            self.table_items_data[item_id]['status_key'] = "st_removed_manual"
            self.table_items_data[item_id]['status_args'] = {}
            self.table_items_data[item_id]['r1'] = s_manual
            self.table_items_data[item_id]['r2'] = s_manual
        
        now_dt_rem = datetime.datetime.now()
        rem_po = row_data.get('po', getattr(self, 'selected_po', '')) if row_data else getattr(self, 'selected_po', '')
        rem_batch = row_data.get('batch', getattr(self, 'selected_batch', '')) if row_data else getattr(self, 'selected_batch', '')
        rem_remark = row_data.get('remark', '') if row_data else ''
        rem_tgl_gen = row_data.get('tanggal_generate', '') if row_data else ''

        self.history_records.append({
            "Cycle": self.print_cycle,
            "Time Stamp": now_dt_rem.strftime("%Y-%m-%d %H:%M:%S"),
            "No": val[0], "SKU": val[1], "QR": val[2], "Matl Code": val[3],
            "ProductSKU": val[1],
            "CouponCode": val[2],
            "MaterialCode": val[3],
            "PO": rem_po,
            "Batch": rem_batch,
            "Tanggal Packing": now_dt_rem.strftime("%d-%m-%Y %H:%M:%S"),
            "Remark": rem_remark,
            "Tanggal Generate": rem_tgl_gen,
            "Status": "REMOVED",
            "Scanner 1": s_manual,
            "Scanner 2": s_manual
        })

        self.log_msg(f"[RESYNC] Kardus No.{box_no} ({box_sku}) dikeluarkan dari antrean software (Koreksi Desinkronisasi).")

        # Update penghitungan judgment batch sebelum update_live_stats
        if not hasattr(self, 'current_judgments'):
            self.current_judgments = 0
        self.current_judgments += 1

        # Perbarui kartu SEDANG DIPROSES ke kupon aktif berikutnya
        next_coupon = "-"
        next_order = self.current_judgments + 1
        next_sku = "-"
        next_mat = "-"
        next_batch = getattr(self, 'selected_batch', '-')
        next_status = tr("status_waiting")

        if self.waiting_queue:
            next_id = self.waiting_queue[0]
            next_row = self.table_items_data.get(next_id, {})
            next_coupon = next_row.get('qr', '-')
            next_order = next_row.get('no', 0)
            next_sku = next_row.get('sku', next_sku)
            next_mat = next_row.get('mat', next_mat)
            next_status = tr("status_printing")
        elif self.current_judgments < self.expected_total_judgments and hasattr(self, 'raw_master_batch_data') and self.current_judgments < len(self.raw_master_batch_data):
            next_r = self.raw_master_batch_data[self.current_judgments]
            next_coupon = next_r.get('Coupon', '-')
            next_order = self.current_judgments + 1
            next_sku = next_r.get('SKU', next_sku)
            next_mat = next_r.get('Material', next_mat)
            next_status = tr("status_waiting")
        elif self.current_judgments >= self.expected_total_judgments:
            next_coupon = "SELESAI"
            next_status = "SELESAI"

        self.update_active_coupon_display(
            coupon=next_coupon,
            order=next_order,
            total=self.expected_total_judgments,
            batch=next_batch,
            sku=next_sku,
            material=next_mat,
            status=next_status,
            r1="-",
            r2="-"
        )

        self.update_live_stats()
        self.update_queue_ui()

        # Rekam ke mapping checkpoint & simpan ke disk (Solusi 5)
        self.checkpoint_judged_map[str(val[0])] = {
            "status": "REMOVED",
            "s1": "(Dilepas Manual)",
            "s2": "(Dilepas Manual)",
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        self.save_current_checkpoint()

        with self._batch_append_lock:
            should_finalize = (self.current_judgments >= self.expected_total_judgments)
            if should_finalize:
                self.batch_completed = True
        if should_finalize:
            self.finalize_batch()

        return True

    def _is_scan_value_mismatch(self, scanned_val, expected_qr) -> bool:
        """
        Mengembalikan True jika scanner berhasil membaca kode QR valid namun TIDAK SAMA
        dengan expected_qr (MISMATCH). Gagal baca / ERROR / Timeout / No Read / Manual FAIL
        dikembalikan False (bukan mismatch).
        """
        val = str(scanned_val or "").strip()
        exp = str(expected_qr or "").strip()
        if not val or not exp or exp == "-":
            return False
        non_qr_tokens = {
            "ERROR", "-ERROR-", "NG", "FAIL", "PASS", "OK", "NOREAD", "NO-READ",
            "(NO READ)", "(TIMEOUT / NO READ)", "(TERLEWAT / NO READ)",
            "(DILEPAS MANUAL)", "(SCANNER 1 NON-AKTIF)", "(SCANNER 2 NON-AKTIF)", "-"
        }
        val_up = val.upper()
        if val_up in non_qr_tokens or val_up.startswith("("):
            return False
        return val != exp

    def _resync_sleep(self, seconds: float):
        """Helper jeda sekuens sinkronisasi printer (mudah di-override di unit test)."""
        time.sleep(seconds)

    def show_resync_modal_dialog(self):
        """Menampilkan modal loading 'SINKRONISASI PRINTER' selama sekuens STOP -> RESET|2 -> CLR -> MFD x3 -> START -> 10s."""
        if hasattr(self, '_dlg_resync') and self._dlg_resync and self._dlg_resync.winfo_exists():
            return

        dlg = tk.Toplevel(self.root)
        dlg.withdraw()
        dlg.title("Sinkronisasi Printer & Antrean")
        dlg.resizable(False, False)
        dlg.configure(bg="#ffffff")
        dlg.transient(self.root)
        dlg.protocol("WM_DELETE_WINDOW", lambda: None)

        f_hdr = tk.Frame(dlg, bg="#1e293b", padx=16, pady=10)
        f_hdr.pack(fill=tk.X)
        tk.Label(
            f_hdr, text="SINKRONISASI ULANG PRINTER & ANTREAN",
            font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#1e293b"
        ).pack(anchor="w")

        f_body = tk.Frame(dlg, bg="#ffffff", padx=20, pady=14)
        f_body.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            f_body, text="Menyamakan ulang buffer printer Omega MX dengan urutan terdepan aplikasi...",
            font=("Segoe UI", 9), fg="#475569", bg="#ffffff"
        ).pack(anchor="w", pady=(0, 8))

        c_status = tk.Frame(f_body, bg="#f8fafc", relief="flat", highlightthickness=1, highlightbackground="#cbd5e1", padx=12, pady=8)
        c_status.pack(fill=tk.X, pady=(0, 8))

        self.lbl_resync_step = tk.Label(
            c_status, text="Menyiapkan sinkronisasi printer...",
            font=("Segoe UI", 9, "bold"), fg="#1e3a8a", bg="#f8fafc"
        )
        self.lbl_resync_step.pack(anchor="w")

        tk.Label(
            f_body, text="Harap keluarkan kardus di antara Head Printer & Scanner. Setelah selesai, tekan RESUME.",
            font=("Segoe UI", 8, "italic"), fg="#64748b", bg="#ffffff"
        ).pack(anchor="w")

        self._dlg_resync = dlg
        self._auto_fit_and_center_dialog(dlg, 490, 210)
        try:
            dlg.deiconify()
            dlg.lift()
            dlg.grab_set()
        except Exception:
            pass

    def update_resync_modal_status(self, step_text):
        """Memperbarui teks tahapan pada modal sinkronisasi printer secara thread-safe."""
        def _upd():
            if hasattr(self, 'lbl_resync_step') and self.lbl_resync_step and self.lbl_resync_step.winfo_exists():
                self.lbl_resync_step.config(text=step_text)
        self.schedule_gui_callback(_upd)

    def close_resync_modal_dialog(self):
        """Menutup modal sinkronisasi printer secara thread-safe."""
        def _close():
            if hasattr(self, '_dlg_resync') and self._dlg_resync:
                try:
                    self._dlg_resync.grab_release()
                except Exception:
                    pass
                try:
                    self._dlg_resync.destroy()
                except Exception:
                    pass
                self._dlg_resync = None
        self.schedule_gui_callback(_close)

    def resync_printer_buffer_sequence(self, run_async=True):
        """
        Sinkronisasi Ulang Printer & Antrean (ver7.1 - 3x FAIL dengan MISMATCH):
        Urutan: STOP -> 5s -> RESET|2 -> 1s -> CLR -> 1s -> MFD 3 buffer terdepan -> 1s.
        Printer tetap posisi STOP (PAUSED) agar operator aman merapikan kardus;
        ketika tombol RESUME diklik, baru mengirim START ke printer & menjalankan motor konveyor.
        """
        if getattr(self, 'is_resyncing_printer', False):
            return False

        self.is_resyncing_printer = True
        self.pause_requested = True
        self.set_system_status("PAUSED")

        def _lock_resync_controls():
            if hasattr(self, 'btn_pause_print'):
                self.btn_pause_print.config(text=tr("btn_resume"), state="disabled")
            if hasattr(self, 'btn_stop_print'):
                self.btn_stop_print.config(state="disabled")
        self.schedule_gui_callback(_lock_resync_controls)
        self.schedule_gui_callback(self.show_resync_modal_dialog)

        def _worker_resync():
            sent_front_qrs = []
            try:
                # 1. STOP + tunggu 5 detik
                self.log_msg("-> [SINKRONISASI PRINTER] 1/4. Menghentikan printer (STOP)...")
                self.update_resync_modal_status("1/4. Mengirim STOP ke printer (tunggu 5 detik)...")
                self.send_and_read("STOP")
                self._resync_sleep(5.0)

                # 2. RESET|2 + tunggu 1 detik (catat offset CSTATUS agar verifikasi akhir tetap akurat)
                self.log_msg("-> [SINKRONISASI PRINTER] 2/4. Mereset counter printer (RESET|2)...")
                self.update_resync_modal_status("2/4. Mengirim RESET|2 ke printer (tunggu 1 detik)...")
                self.send_and_read("RESET|2")
                self.printer_cstatus_offset = getattr(self, 'printer_cstatus_offset', 0) + getattr(self, 'current_judgments', 0)
                self._resync_sleep(1.0)

                # 3. CLR + tunggu 1 detik
                self.log_msg("-> [SINKRONISASI PRINTER] 3/4. Membersihkan buffer memori printer (CLR)...")
                self.update_resync_modal_status("3/4. Mengirim CLR untuk bersihkan buffer printer (tunggu 1 detik)...")
                self.send_and_read("CLR")
                self._resync_sleep(1.0)

                # 4. Siapkan 3 buffer terdepan (sama persis dengan urutan terdepan di aplikasi) & kirim MFD + tunggu 1 detik
                with self._batch_append_lock:
                    max_buf = getattr(self, 'max_queue_transit', 3)
                    front_items = list(self.waiting_queue)
                    newly_pulled = []
                    source_items = self._live_print_items if self._live_print_items else list(getattr(self, 'batch_item_keys', []))
                    cur_spool = getattr(self, '_spool_idx', len(front_items) + getattr(self, 'current_judgments', 0))
                    while len(front_items) < max_buf and cur_spool < len(source_items):
                        cand = source_items[cur_spool]
                        cur_spool += 1
                        if cand not in front_items:
                            front_items.append(cand)
                            newly_pulled.append(cand)
                    front_items = front_items[:max_buf]
                    self.waiting_queue = deque(front_items)
                    # Kembalikan pointer spooler tepat setelah item terakhir di 3 buffer terdepan
                    # agar item yang sebelumnya terlanjur masuk waiting_queue (mis. Mode Simulasi max_queue=50)
                    # TIDAK ter-skip / hilang menjadi UNUSED!
                    if front_items and front_items[-1] in source_items:
                        cur_spool = source_items.index(front_items[-1]) + 1
                    self._spool_idx = cur_spool

                self.log_msg(f"-> [SINKRONISASI PRINTER] 4/4. Mengirim {len(front_items)} buffer MFD terdepan ke printer...")
                self.update_resync_modal_status(f"4/4. Mengirim {len(front_items)} buffer MFD terdepan (tunggu 1 detik)...")

                for b_idx, it in enumerate(front_items, start=1):
                    row_data = self.table_items_data.get(it)
                    if row_data:
                        sku_s = row_data.get('sku', '-')
                        qr_s = row_data.get('qr', '-')
                        mat_s = row_data.get('mat', '-')
                        no_s = row_data.get('no', b_idx)
                    else:
                        v = self.tree.item(it)['values']
                        no_s, sku_s, qr_s, mat_s = v[0], str(v[1]), str(v[2]), str(v[3])

                    mfd_cmd = f"MFD|SKU01:{sku_s}|QRC02:{qr_s}|MAT03:{mat_s}"
                    self.send_and_read(mfd_cmd)
                    sent_front_qrs.append(qr_s)
                    if it in newly_pulled and hasattr(self, 'data_manager'):
                        try:
                            self.data_manager.record_single_coupon(qr_s, source_file=getattr(self, 'current_filename', ''))
                        except Exception:
                            pass
                    self.log_msg(f"   -> [SINKRONISASI MFD #{b_idx}] No.{no_s} | Coupon: {qr_s} | SKU: {sku_s}")

                self._resync_sleep(1.0)

                # Sinkronkan tampilan kartu SEDANG DIPROSES dengan kupon #1 buffer baru
                if front_items:
                    first_row = self.table_items_data.get(front_items[0], {})
                    self.update_active_coupon_display(
                        coupon=first_row.get('qr', '-'),
                        order=first_row.get('no', getattr(self, 'current_judgments', 0) + 1),
                        total=getattr(self, 'expected_total_judgments', 0),
                        batch=getattr(self, 'selected_batch', '-'),
                        sku=first_row.get('sku', '-'),
                        material=first_row.get('mat', '-'),
                        status=tr("status_printing"),
                        r1="-",
                        r2="-"
                    )
                    self.update_queue_ui()

                self.log_msg(
                    f"-> [SINKRONISASI SELESAI] Printer & antrean tersinkron ({len(sent_front_qrs)} buffer terdepan: "
                    f"{', '.join(sent_front_qrs) if sent_front_qrs else '-'}). Printer posisi STOP — tekan RESUME untuk START printer & menjalankan motor konveyor."
                )
            except Exception as e_resync:
                self.log_msg(f"[SINKRONISASI ERROR] Gagal menyelesaikan sinkronisasi printer: {e_resync}")
            finally:
                self.is_resyncing_printer = False
                self.consecutive_ng_count = 0
                self.consecutive_ng_has_mismatch = False
                self.cascade_warning_active = False
                self.close_resync_modal_dialog()

                def _finish_ui():
                    if hasattr(self, 'do_leds') and len(self.do_leds) >= 6:
                        self.do_leds[5].config(bg="grey")
                    if getattr(self, 'is_printing', False):
                        self.pause_requested = True
                        self.set_system_status("PAUSED")
                        if hasattr(self, 'btn_pause_print'):
                            self.btn_pause_print.config(text=tr("btn_resume"), state="normal")
                        if hasattr(self, 'btn_stop_print'):
                            self.btn_stop_print.config(state="normal")
                    else:
                        self.set_system_status("READY")
                    self._sync_conveyor_permissive()

                self.schedule_gui_callback(_finish_ui)

        if run_async:
            t = threading.Thread(target=_worker_resync, daemon=True)
            t.start()
            self._last_resync_thread = t
            return t
        else:
            _worker_resync()
            return True

    def _warn_cascade_ng(self, has_mismatch=None, is_last_coupon=False):
        """
        Penanganan 3x FAILED berturut-turut (ver8.1 / ver8.2):
        - Mengirim sinyal khusus DO 5 (O5 / Coil 5) secara latching sampai validasi popup selesai (terpisah dari O1 Fault).
        - Jika terjadi tepat pada kupon terakhir batch (is_last_coupon=True): tahan finalisasi batch sampai inspeksi fisik
          3 kardus terakhir dikonfirmasi & diotorisasi Admin, tanpa menawarkan Resync/RESUME -> lepas O5 lalu lanjut finalize_batch().
        - Jika di tengah batch & ada minimal 1x MISMATCH: tawarkan Sinkronisasi Ulang Printer (STOP -> RESET|2 -> CLR -> 3 buffer MFD).
        - Jika di tengah batch TANPA MISMATCH (gagal baca/ERROR/No Read): beri peringatan cek tinta/head -> lanjutkan via RESUME.
        """
        if self.cascade_warning_active:
            return
        if has_mismatch is None:
            has_mismatch = bool(getattr(self, 'consecutive_ng_has_mismatch', False))

        self.cascade_warning_active = True
        self._clear_pending_dual_scan()
        if is_last_coupon:
            self._pending_finalize_after_cascade = True
        self.set_system_status("ALARM")
        if is_last_coupon:
            mm_info = "dengan MISMATCH" if has_mismatch else "Tanpa Mismatch / Gagal Baca"
            self.log_msg(
                f"[ALARM 3x FAILED - KUPON TERAKHIR] Terdeteksi {self.consecutive_ng_count}x FAILED berturut-turut ({mm_info}) "
                "pada kupon terakhir batch! Mengirim sinyal 3x FAILED (DO 5 / O5) ke PLC & menahan finalisasi sampai inspeksi fisik selesai..."
            )
        elif has_mismatch:
            self.log_msg(f"[ALARM DESINKRONISASI] Terdeteksi {self.consecutive_ng_count}x FAILED berturut-turut dengan MISMATCH! Mengirim sinyal 3x FAILED (DO 5 / O5) ke PLC...")
        else:
            self.log_msg(f"[ALARM KUALITAS CETAK] Terdeteksi {self.consecutive_ng_count}x FAILED berturut-turut (Tanpa Mismatch / Gagal Baca)! Mengirim sinyal 3x FAILED (DO 5 / O5) ke PLC...")
        
        # Visual feedback LED DO 5 (O5 - 3x FAILED Signal) di GUI
        if hasattr(self, 'do_leds') and len(self.do_leds) >= 6:
            self.do_leds[5].config(bg="#ea580c")

        # Set status jeda/pause otomatis saat 3x FAILED beruntun agar konveyor STOP & tombol GUI menjadi 'Resume'
        if getattr(self, 'is_printing', False):
            self.pause_requested = True
            self._sync_pause_button_ui()

        # Kirim sinyal 3x FAILED (DO 5 / O5) seketika ke Modbus (terpisah dari O1 Fault)
        self._sync_conveyor_permissive()
        
        def _show_dialog():
            started_resync = False
            try:
                if is_last_coupon:
                    title_last = "Peringatan: 3x FAILED pada Kupon Terakhir Batch"
                    cause_desc = (
                        "dengan MISMATCH barcode (urutan cetak tidak cocok)"
                        if has_mismatch
                        else "(Tanpa Mismatch / Gagal Baca, periksa tinta/print head/scanner)"
                    )
                    body_last = (
                        f"Terdeteksi {self.consecutive_ng_count}x status FAILED berturut-turut {cause_desc} "
                        "tepat pada KUPON TERAKHIR batch!\n\n"
                        "Konveyor telah dihentikan (O5 aktif) dan pusher tidak dipicu pada kardus terakhir.\n"
                        "WAJIB periksa kondisi fisik 3 kardus terakhir di konveyor dan pisahkan kardus yang cacat/gagal cetak.\n\n"
                        "Seluruh kupon pada batch ini sudah selesai dinilai (tidak perlu sinkronisasi printer maupun RESUME).\n"
                        "Setelah konfirmasi & otorisasi Supervisor/Admin, sinyal 3x FAILED (O5) akan dilepas "
                        "dan sistem akan otomatis menjalankan Finalisasi Batch (pembersihan printer, laporan Excel, & sinkronisasi API)."
                    )
                    messagebox.showwarning(title_last, body_last, parent=self.root)
                    while not self.require_admin_authorization("Konfirmasi 3x FAILED Kupon Terakhir & Finalisasi Batch", parent=self.root):
                        messagebox.showwarning(
                            title_last,
                            "Otorisasi Supervisor/Admin diperlukan untuk menyelesaikan alarm 3x FAILED pada kupon terakhir sebelum Finalisasi Batch.",
                            parent=self.root
                        )
                elif has_mismatch:
                    title_mm = "Peringatan: Desinkronisasi Antrean (3x FAILED MISMATCH)"
                    body_mm = (
                        f"Terdeteksi {self.consecutive_ng_count}x status FAILED berturut-turut dengan MISMATCH barcode!\n\n"
                        "Antrean urutan cetak di printer dan aplikasi tidak sinkron (Queue Desync).\n\n"
                        "Apakah Anda ingin melakukan SINKRONISASI ULANG printer & antrean sekarang?\n"
                        "(Printer akan di-STOP, RESET|2, CLR, lalu diisi ulang 3 buffer terdepan sesuai aplikasi.\n"
                        "Pastikan kardus fisik di antara Head Printer & Scanner sudah dikosongkan, lalu klik RESUME untuk START printer & menjalankan konveyor.)"
                    )
                    ans = messagebox.askyesno(title_mm, body_mm, parent=self.root)
                    action_name = "Sinkronisasi Printer & Antrean (3x FAILED MISMATCH)" if ans else "Abaikan Sinkronisasi (3x FAILED MISMATCH)"
                    while not self.require_admin_authorization(action_name, parent=self.root):
                        ans = messagebox.askyesno(
                            title_mm,
                            f"Otorisasi Supervisor/Admin diperlukan untuk menyelesaikan alarm 3x FAILED MISMATCH!\n\n"
                            "Apakah Anda ingin melakukan SINKRONISASI ULANG printer & antrean sekarang?",
                            parent=self.root
                        )
                        action_name = "Sinkronisasi Printer & Antrean (3x FAILED MISMATCH)" if ans else "Abaikan Sinkronisasi (3x FAILED MISMATCH)"

                    # Validasi popup selesai -> lepas latch O5 (DO 5) segera!
                    self.consecutive_ng_count = 0
                    self.consecutive_ng_has_mismatch = False
                    self.cascade_warning_active = False
                    if hasattr(self, 'do_leds') and len(self.do_leds) >= 6:
                        self.do_leds[5].config(bg="grey")
                    self._sync_conveyor_permissive()

                    if ans:
                        started_resync = True
                        self.resync_printer_buffer_sequence(run_async=True)
                else:
                    title_no_mm = "Peringatan Kualitas Cetak / Pembacaan (3x FAILED)"
                    body_no_mm = (
                        f"Terdeteksi {self.consecutive_ng_count}x status FAILED berturut-turut (Tanpa Mismatch / Gagal Baca)!\n\n"
                        "Kemungkinan penyebab:\n"
                        "1. Tinta cartridge hampir habis, kering, atau nozzle tersumbat.\n"
                        "2. Posisi Print Head miring, kotor, atau jarak cetak berubah.\n"
                        "3. Pembacaan kamera scanner Keyence terhalang / pencahayaan kurang.\n\n"
                        "Urutan antrean tetap aman (tidak perlu sinkronisasi / skip).\n"
                        "Silakan periksa kondisi tinta & print head, lalu klik tombol RESUME untuk melanjutkan produksi."
                    )
                    messagebox.showwarning(title_no_mm, body_no_mm, parent=self.root)
                    while not self.require_admin_authorization("Konfirmasi Peringatan 3x FAILED (Tanpa Mismatch)", parent=self.root):
                        messagebox.showwarning(
                            title_no_mm,
                            "Otorisasi Supervisor/Admin diperlukan untuk menutup peringatan 3x FAILED (Tanpa Mismatch).",
                            parent=self.root
                        )
            finally:
                if not started_resync:
                    self.consecutive_ng_count = 0
                    self.consecutive_ng_has_mismatch = False
                    self.cascade_warning_active = False
                    if hasattr(self, 'do_leds') and len(self.do_leds) >= 6:
                        self.do_leds[5].config(bg="grey")

                    should_deferred_finalize = False
                    if getattr(self, '_pending_finalize_after_cascade', False):
                        self._pending_finalize_after_cascade = False
                        with self._batch_append_lock:
                            if (
                                not getattr(self, 'stop_requested', False) and
                                not getattr(self, 'batch_completed', False) and
                                getattr(self, 'expected_total_judgments', 0) > 0 and
                                getattr(self, 'current_judgments', 0) >= getattr(self, 'expected_total_judgments', 0)
                            ):
                                self.batch_completed = True
                                should_deferred_finalize = True

                    if should_deferred_finalize:
                        self.pause_requested = False
                        self._sync_pause_button_ui()
                        self._sync_conveyor_permissive()
                        self.log_msg("-> [3x FAILED KUPON TERAKHIR] Validasi Admin selesai & sinyal O5 dilepas. Melanjutkan Finalisasi Batch...")
                        self.finalize_batch()
                    else:
                        if getattr(self, 'is_printing', False):
                            if getattr(self, 'pause_requested', False):
                                self.set_system_status("PAUSED")
                            else:
                                self.set_system_status("RUNNING")
                        else:
                            self.set_system_status("READY")
                        self._sync_conveyor_permissive()

        self.root.after(100, _show_dialog)

    def show_finalizing_modal_dialog(self):
        """Menampilkan loading modal view 'FINALISASI BATCH' untuk mengunci interaksi operator saat printer sedang dihentikan & dibersihkan."""
        if hasattr(self, '_dlg_finalizing') and self._dlg_finalizing and self._dlg_finalizing.winfo_exists():
            return

        dlg = tk.Toplevel(self.root)
        dlg.withdraw()
        dlg.title("Finalisasi Batch")
        dlg.resizable(False, False)
        dlg.configure(bg="#ffffff")
        dlg.transient(self.root)
        dlg.protocol("WM_DELETE_WINDOW", lambda: None)  # Kunci tombol close paksa X

        # 1. Header Banner (Dark Industrial)
        f_hdr = tk.Frame(dlg, bg="#1e293b", padx=16, pady=10)
        f_hdr.pack(fill=tk.X)
        lbl_hdr = tk.Label(
            f_hdr, text="FINALISASI BATCH PRODUKSI",
            font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#1e293b"
        )
        lbl_hdr.pack(anchor="w")

        # 2. Body Area
        f_body = tk.Frame(dlg, bg="#ffffff", padx=20, pady=14)
        f_body.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            f_body, text="Sedang merapikan printer & menyusun ringkasan produksi...",
            font=("Segoe UI", 9), fg="#475569", bg="#ffffff"
        ).pack(anchor="w", pady=(0, 8))

        # Card status tahapan real-time
        c_status = tk.Frame(f_body, bg="#f8fafc", relief="flat", highlightthickness=1, highlightbackground="#cbd5e1", padx=12, pady=8)
        c_status.pack(fill=tk.X, pady=(0, 8))

        self.lbl_finalizing_step = tk.Label(
            c_status, text="Menyiapkan finalisasi printer...",
            font=("Segoe UI", 9, "bold"), fg="#1e3a8a", bg="#f8fafc"
        )
        self.lbl_finalizing_step.pack(anchor="w")

        tk.Label(
            f_body, text="Harap tunggu, seluruh kontrol dikunci sementara hingga dialog hasil muncul.",
            font=("Segoe UI", 8, "italic"), fg="#94a3b8", bg="#ffffff"
        ).pack(anchor="w")

        self._dlg_finalizing = dlg
        self._auto_fit_and_center_dialog(dlg, 460, 195)
        try:
            dlg.deiconify()
            dlg.lift()
            dlg.grab_set()
        except Exception:
            pass

    def update_finalizing_modal_status(self, step_text):
        """Memperbarui teks tahapan pada modal finalisasi secara thread-safe."""
        def _upd():
            if hasattr(self, 'lbl_finalizing_step') and self.lbl_finalizing_step and self.lbl_finalizing_step.winfo_exists():
                self.lbl_finalizing_step.config(text=step_text)
        self.schedule_gui_callback(_upd)

    def close_finalizing_modal_dialog(self):
        """Menutup modal finalisasi secara thread-safe."""
        def _close():
            if hasattr(self, '_dlg_finalizing') and self._dlg_finalizing:
                try:
                    self._dlg_finalizing.grab_release()
                except Exception:
                    pass
                try:
                    self._dlg_finalizing.destroy()
                except Exception:
                    pass
                self._dlg_finalizing = None
        self.schedule_gui_callback(_close)

    def finalize_batch(self):
        """Verifikasi akhir setelah semua ter-scan (dijalankan di background thread secara sekuensial - Kondisi B)"""
        self.log_msg("-> Seluruh data telah di-Scan! Memulai finalisasi printer di background...")
        self.set_system_status("FINALISASI")

        # Kunci tombol kontrol utama selama proses finalisasi
        def _lock_controls():
            self._apply_batch_selector_lock()
            if hasattr(self, 'btn_start_print'):
                self.btn_start_print.config(state="disabled")
            if hasattr(self, 'btn_stop_print'):
                self.btn_stop_print.config(state="disabled")
            if hasattr(self, 'btn_pause_print'):
                self.btn_pause_print.config(state="disabled")
        self.schedule_gui_callback(_lock_controls)

        # Buka modal dialog loading finalisasi di GUI
        self.schedule_gui_callback(self.show_finalizing_modal_dialog)

        def _worker_finalize():
            try:
                # 4.a Jeda 1.0 detik agar print fisik kardus terakhir selesai
                self.update_finalizing_modal_status("1/4. Menunggu print fisik kardus terakhir (1 detik)...")
                time.sleep(1.0)

                # 4.b Kirim CSTATUS untuk validasi counter printout fisik
                self.log_msg("-> [FINALISASI] 1. Memeriksa counter cetak fisik printer (CSTATUS)...")
                self.update_finalizing_modal_status("1/4. Memeriksa counter cetak fisik printer (CSTATUS)...")
                current_count = self.get_current_print_count()
                cstatus_offset = int(getattr(self, 'printer_cstatus_offset', 0) or 0)
                effective_count = (current_count + cstatus_offset) if current_count >= 0 else current_count
                if effective_count >= self.expected_total_judgments:
                    if cstatus_offset > 0:
                        self.log_msg(f"   [V] PRINTER MATCH! (CSTATUS: {current_count} + Offset Resync: {cstatus_offset} == Load: {self.expected_total_judgments})")
                    else:
                        self.log_msg(f"   [V] PRINTER MATCH! (CSTATUS: {current_count} == Load: {self.expected_total_judgments})")
                else:
                    self.log_msg(f"   [!] WARNING: CSTATUS Mesin ({effective_count}) lebih kecil dari target ({self.expected_total_judgments}).")

                # 4.c Jeda 2.0 detik dari CSTATUS ke STOP
                self.update_finalizing_modal_status("2/4. Menyiapkan perintah STOP...")
                time.sleep(2.0)

                # 4.d Kirim STOP ke printer
                self.log_msg("-> [FINALISASI] 2. Menghentikan printer (STOP)...")
                self.update_finalizing_modal_status("2/4. Menghentikan printer (STOP)...")
                self.send_and_read("STOP")

                # 4.e Jeda 5.0 detik agar printer menyelesaikan transisi ke mode STOP
                self.update_finalizing_modal_status("3/4. Menunggu transisi mode STOP printer (5 detik)...")
                time.sleep(5.0)

                # 4.f Kirim RESET|2 ke printer (berhasil karena printer sudah STOP)
                self.log_msg("-> [FINALISASI] 3. Mereset counter print (RESET|2)...")
                self.update_finalizing_modal_status("3/4. Mereset counter printer (RESET|2)...")
                self.send_and_read("RESET|2")

                # 4.g Jeda 1.0 detik
                self.update_finalizing_modal_status("4/4. Menyiapkan pembersihan buffer...")
                time.sleep(1.0)

                # 4.h Kirim CLR ke printer (membersihkan buffer total saat posisi STOP)
                self.log_msg("-> [FINALISASI] 4. Membersihkan buffer printer (CLR)...")
                self.update_finalizing_modal_status("4/4. Membersihkan buffer memori printer (CLR)...")
                self.send_and_read("CLR")
                self.log_msg("-> [FINALISASI] Seluruh tahapan pembersihan printer berhasil.")

            except Exception as e_fin:
                self.log_msg(f"   [!] Error saat finalisasi printer: {e_fin}")
            finally:
                # 5. HANYA SETELAH langkah 4 selesai sempurna: Tutup modal loading & panggil check_completion()
                self.close_finalizing_modal_dialog()
                self.batch_completed = True
                self.schedule_gui_callback(self.check_completion)

        threading.Thread(target=_worker_finalize, daemon=True).start()

    def check_completion(self):
        if not getattr(self, 'batch_completed', False):
            return
        if len(getattr(self, 'waiting_queue', [])) > 0:
            # Antrean transit belum kosong sempurna, cek lagi dalam 300 ms
            try:
                self.root.after(300, self.check_completion)
            except Exception:
                pass
            return

        if getattr(self, '_completion_handling_active', False):
            return
        self._completion_handling_active = True

        self.log_msg("=== BATCH PRODUKSI SELESAI ===")
        self.is_printing = False
        self.pause_requested = False
        self.set_system_status("READY")
        self._sync_pause_button_ui()
        self._sync_conveyor_permissive()

        # Simpan laporan riwayat batch & tampilkan dialog interaktif hasil ke operator
        self.generate_history_excel(total_unused=0)
        self._restore_print_buttons()

    # ==========================================
    # 7. EXPORT EXCEL HISTORY & SMART FOLDER
    # ==========================================
    def test_petani_api_connection(self):
        """Menguji koneksi & kredensial API Petani App (Printer Benderang) secara non-blocking - ver8.0"""
        b_url = self.petani_base_url.get().strip() if hasattr(self, 'petani_base_url') else ""
        p_key = self.petani_printer_key.get().strip() if hasattr(self, 'petani_printer_key') else ""
        p_sec = self.petani_printer_secret.get().strip() if hasattr(self, 'petani_printer_secret') else ""
        try:
            tout = float(self.petani_timeout.get().strip())
        except Exception:
            tout = 8.0

        self.petani_api_status_text.set("Menguji koneksi...")
        if hasattr(self, 'lbl_petani_api_status'):
            self.lbl_petani_api_status.config(fg="#1d4ed8", bg="#eff6ff", highlightbackground="#93c5fd")

        def _worker():
            ok, msg, latency = self.api_manager.test_petani_connection(
                base_url=b_url,
                printer_key=p_key,
                printer_secret=p_sec,
                timeout=tout,
            )

            def _on_done():
                if ok:
                    self.petani_api_status_text.set(f"Terhubung ({latency} ms)")
                    if hasattr(self, 'lbl_petani_api_status'):
                        self.lbl_petani_api_status.config(fg="#15803d", bg="#f0fdf4", highlightbackground="#86efac")
                    self.log_msg(f"[PETANI API] {msg}")
                    messagebox.showinfo("API Petani App", msg, parent=self.root)
                else:
                    self.petani_api_status_text.set("Gagal Terhubung")
                    if hasattr(self, 'lbl_petani_api_status'):
                        self.lbl_petani_api_status.config(fg="#b91c1c", bg="#fef2f2", highlightbackground="#fca5a5")
                    self.log_msg(f"[PETANI API ERROR] {msg}")
                    messagebox.showerror("API Petani App", msg, parent=self.root)
                self.update_hardware_indicators()

            self.schedule_gui_callback(_on_done)

        threading.Thread(target=_worker, daemon=True).start()

    def _dispatch_petani_result_sync(self, records: list, batch_code: str, on_progress=None, on_done=None):
        """
        Mengirim hasil produksi seluruh kupon batch ke POST /api/printer/result di background thread (ver8.0).
        Aman dipanggil dari Normal Completion, Force Stop, maupun Auto-Stop Crash Recovery.
        """
        recs = list(records or [])
        b_url = self.petani_base_url.get().strip() if hasattr(self, 'petani_base_url') else ""
        p_key = self.petani_printer_key.get().strip() if hasattr(self, 'petani_printer_key') else ""
        p_sec = self.petani_printer_secret.get().strip() if hasattr(self, 'petani_printer_secret') else ""
        try:
            tout = float(self.petani_timeout.get().strip()) if hasattr(self, 'petani_timeout') else 8.0
        except Exception:
            tout = 8.0

        def _worker():
            def _cb(done_cnt, total_cnt, ok_cnt, fail_cnt):
                if on_progress:
                    self.schedule_gui_callback(lambda d=done_cnt, t=total_cnt, o=ok_cnt, f=fail_cnt: on_progress(d, t, o, f))

            res = self.api_manager.send_petani_batch_results(
                recs,
                batch_code=batch_code,
                base_url=b_url,
                printer_key=p_key,
                printer_secret=p_sec,
                timeout=tout,
                max_workers=4,
                progress_callback=_cb,
            )
            ok_tot = res.get("sent_ok", 0) + res.get("duplicate", 0)
            tot = res.get("total", 0)
            f_cnt = res.get("failed_count", 0)
            self.log_msg(
                f"[PETANI API SYNC] Batch {batch_code}: {ok_tot}/{tot} terkirim "
                f"(OK: {res.get('sent_ok', 0)}, Duplicate: {res.get('duplicate', 0)}, Gagal: {f_cnt})."
            )
            if f_cnt > 0 and res.get("errors_sample"):
                self.log_msg(f"[PETANI API SYNC ERROR] Contoh gagal: {' | '.join(res['errors_sample'][:3])}")

            if on_done:
                self.schedule_gui_callback(lambda r=res: on_done(r))

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        return t

    def generate_history_excel(self, total_unused=0):
        if not self.history_records and total_unused == 0: return
        self.log_msg("Menyusun file Report Print History (Excel) di background thread (S2)...")
        
        target_total = getattr(self, 'total_valid_print_data', self.total_load_data)
        current_fn = getattr(self, 'current_filename', '')
        cycle = getattr(self, 'print_cycle', 1)
        records = list(self.history_records)
        start_time = getattr(self, 'batch_start_time', datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        po_cur = getattr(self, 'selected_po', '')
        batch_cur = getattr(self, 'selected_batch', '')
        is_petani_batch = bool(getattr(self, 'current_batch_is_petani_api', False))

        # Masukkan seluruh kupon yang belum divalidasi ke records dengan status UNUSED (Tanggal Packing dikosongkan)
        if total_unused > 0:
            total_judged = len(records)
            if hasattr(self, 'raw_master_batch_data') and self.raw_master_batch_data:
                for idx, r in enumerate(self.raw_master_batch_data[total_judged:]):
                    c_code = str(r.get("Coupon", "") or r.get("coupon", "") or r.get("QR", "") or r.get("Coupon QR", "-"))
                    r_sku = str(r.get("SKU", "-"))
                    r_mat = str(r.get("Material", "-"))
                    r_po = str(r.get("PO", po_cur) or "").strip()
                    r_batch = str(r.get("Batch", batch_cur) or "").strip()
                    r_rem = str(r.get("Remark", "") or "").strip()
                    r_tgen = str(r.get("Tanggal_Generate", r.get("Tanggal Generate", "")) or "").strip()
                    records.append({
                        "Cycle": cycle,
                        "Time Stamp": "",
                        "No": total_judged + idx + 1,
                        "SKU": r_sku,
                        "QR": c_code,
                        "Matl Code": r_mat,
                        "ProductSKU": r_sku,
                        "CouponCode": c_code,
                        "MaterialCode": r_mat,
                        "PO": r_po,
                        "Batch": r_batch,
                        "Tanggal Packing": "",
                        "Remark": r_rem,
                        "Tanggal Generate": r_tgen,
                        "Status": "UNUSED",
                        "Scanner 1": "-",
                        "Scanner 2": "-"
                    })
            elif hasattr(self, 'batch_item_keys') and self.batch_item_keys:
                for idx, k in enumerate(self.batch_item_keys[total_judged:]):
                    if k in self.table_items_data:
                        row_item = self.table_items_data[k]
                        r_sku = str(row_item.get("sku", "-"))
                        r_qr = str(row_item.get("qr", "-"))
                        r_mat = str(row_item.get("mat", "-"))
                        records.append({
                            "Cycle": cycle,
                            "Time Stamp": "",
                            "No": total_judged + idx + 1,
                            "SKU": r_sku,
                            "QR": r_qr,
                            "Matl Code": r_mat,
                            "ProductSKU": r_sku,
                            "CouponCode": r_qr,
                            "MaterialCode": r_mat,
                            "PO": str(row_item.get("po", po_cur) or "").strip(),
                            "Batch": str(row_item.get("batch", batch_cur) or "").strip(),
                            "Tanggal Packing": "",
                            "Remark": str(row_item.get("remark", "") or "").strip(),
                            "Tanggal Generate": str(row_item.get("tanggal_generate", "") or "").strip(),
                            "Status": "UNUSED",
                            "Scanner 1": "-",
                            "Scanner 2": "-"
                        })

        def _worker_save():
            success, msg_or_path = self.data_manager.save_history_excel(
                current_fn, target_total, cycle, records, start_time,
                po=po_cur, batch=batch_cur, total_unused=total_unused
            )
            def _on_done():
                if success:
                    self.log_msg(f"History tersimpan di: {msg_or_path}")
                    self.load_history_table()

                    # Reset status checkpoint & bersihkan jurnal sesi aktif karena batch berhasil dituntaskan (ver6.0)
                    self.resumed_checkpoint = None
                    self.checkpoint_judged_map = {}
                    if hasattr(self, 'data_manager') and hasattr(self.data_manager, 'clear_batch_session'):
                        self.data_manager.clear_batch_session()

                    # Hapus data batch yang selesai dari antrean master (mendukung PO null & PO tambahan dari Live Append)
                    if batch_cur:
                        try:
                            self.data_manager.clear_master_items(po=(po_cur if po_cur else "-"), batch=batch_cur)
                            for extra_po in list(getattr(self, '_live_appended_pos', set()) or []):
                                self.data_manager.clear_master_items(po=(extra_po if extra_po else "-"), batch=batch_cur)
                            self.log_msg(f"-> [MASTER QUEUE] Batch {batch_cur} (PO: {po_cur if po_cur else '-'}) berhasil disinkronisasi & dihapus dari antrean master.")
                        except Exception as e_del:
                            self.log_msg(f"-> [MASTER QUEUE WARNING] Gagal menghapus batch dari antrean: {e_del}")

                    po_disp = po_cur if po_cur else "-"
                    batch_disp = batch_cur if batch_cur else "-"
                    self.show_completion_interactive_dialog(
                        po=po_disp,
                        batch=batch_disp,
                        total=target_total,
                        ok=self.count_ok,
                        ng=self.count_ng,
                        unused=total_unused,
                        report_path=msg_or_path,
                        records=records,
                        is_petani_api=is_petani_batch
                    )
                else:
                    self.log_msg(f"ERROR Export Excel: {msg_or_path}")
            self.schedule_gui_callback(_on_done)

        threading.Thread(target=_worker_save, daemon=True).start()

    def show_completion_interactive_dialog(self, po: str, batch: str, total: int, ok: int, ng: int, unused: int = 0, report_path: str = "", records: list = None, is_petani_api: bool = False):
        """Menampilkan popup interaktif 'PRODUKSI SELESAI' dengan metrik PASS, FAILED, UNUSED & Auto-Sync API Petani App (ver8.0)"""
        records = records or []
        dlg = tk.Toplevel(self.root)
        dlg.title(tr("msg_batch_completed_interactive_title"))
        dlg_h = 378 if is_petani_api else 310
        dlg.geometry(f"560x{dlg_h}")
        dlg.resizable(False, False)
        dlg.configure(bg="#ffffff")
        dlg.transient(self.root)
        try:
            dlg.grab_set()
        except Exception:
            pass

        try:
            dlg.update_idletasks()
            x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 280
            y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (dlg_h // 2)
            dlg.geometry(f"+{x}+{y}")
        except Exception:
            pass

        # 1. Header Gelap (Dark Banner, flat industrial, no text-based icon)
        f_hdr = tk.Frame(dlg, bg="#1e293b", padx=18, pady=12)
        f_hdr.pack(fill=tk.X)
        lbl_hdr = tk.Label(
            f_hdr, text=tr("msg_batch_completed_interactive_title"),
            font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#1e293b"
        )
        lbl_hdr.pack(anchor="w")

        # 2. Body Area
        f_body = tk.Frame(dlg, bg="#ffffff", padx=18, pady=12)
        f_body.pack(fill=tk.BOTH, expand=True)

        meta_txt = f"PO: {po}   |   Batch: {batch}"
        if is_petani_api:
            meta_txt += "   |   Sumber: API Petani App"
        tk.Label(f_body, text=meta_txt, font=("Segoe UI", 9, "bold"), fg="#475569", bg="#ffffff").pack(anchor="w", pady=(0, 8))

        # 4 KPI Summary Cards: TOTAL, PASS, FAILED, UNUSED
        f_kpi = tk.Frame(f_body, bg="#ffffff")
        f_kpi.pack(fill=tk.X, pady=(0, 10))

        # Total Card
        c_tot = tk.Frame(f_kpi, bg="#f8fafc", relief="flat", highlightthickness=1, highlightbackground="#cbd5e1", padx=8, pady=6)
        c_tot.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(0, 4))
        tk.Label(c_tot, text="TOTAL", font=("Segoe UI", 8, "bold"), fg="#64748b", bg="#f8fafc").pack()
        tk.Label(c_tot, text=str(total), font=("Segoe UI", 16, "bold"), fg="#1e293b", bg="#f8fafc").pack()

        # PASS Card
        c_ok = tk.Frame(f_kpi, bg="#f0fdf4", relief="flat", highlightthickness=1, highlightbackground="#86efac", padx=8, pady=6)
        c_ok.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(2, 4))
        tk.Label(c_ok, text="PASS", font=("Segoe UI", 8, "bold"), fg="#15803d", bg="#f0fdf4").pack()
        tk.Label(c_ok, text=str(ok), font=("Segoe UI", 16, "bold"), fg="#16a34a", bg="#f0fdf4").pack()

        # FAILED Card
        c_ng = tk.Frame(f_kpi, bg="#fef2f2", relief="flat", highlightthickness=1, highlightbackground="#fca5a5", padx=8, pady=6)
        c_ng.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(2, 4))
        tk.Label(c_ng, text="FAILED", font=("Segoe UI", 8, "bold"), fg="#b91c1c", bg="#fef2f2").pack()
        tk.Label(c_ng, text=str(ng), font=("Segoe UI", 16, "bold"), fg="#dc2626", bg="#fef2f2").pack()

        # UNUSED Card
        c_un = tk.Frame(f_kpi, bg="#fffbeb", relief="flat", highlightthickness=1, highlightbackground="#fde68a", padx=8, pady=6)
        c_un.pack(side=tk.LEFT, expand=True, fill=tk.BOTH, padx=(2, 0))
        tk.Label(c_un, text="UNUSED", font=("Segoe UI", 8, "bold"), fg="#b45309", bg="#fffbeb").pack()
        tk.Label(c_un, text=str(unused), font=("Segoe UI", 16, "bold"), fg="#d97706", bg="#fffbeb").pack()

        # Deskripsi pesan
        if unused > 0:
            if i18n.get_lang() == "en":
                body_msg = (
                    f"Batch process has been stopped and closed.\n"
                    f"{unused} unvalidated products were marked as UNUSED and recorded into history.\n"
                    f"Download the report or Load New Batch to continue."
                )
            else:
                body_msg = (
                    f"Proses batch telah dihentikan dan ditutup.\n"
                    f"{unused} produk yang belum divalidasi ditandai sebagai UNUSED dan tersimpan di riwayat.\n"
                    f"Unduh laporannya, atau lakukan Muat Data Baru untuk batch berikutnya."
                )
        else:
            if i18n.get_lang() == "en":
                body_msg = (
                    f"All {total} products in this batch have been completely processed.\n"
                    f"Download the report or Load New Batch for the next production run."
                )
            else:
                body_msg = (
                    f"Seluruh {total} produk di batch ini sudah selesai diproses.\n"
                    f"Unduh laporannya, atau lakukan Muat Data Baru untuk batch berikutnya."
                )

        lbl_body = tk.Label(
            f_body, text=body_msg,
            font=("Segoe UI", 9), fg="#334155", bg="#ffffff",
            justify="left", anchor="w", wraplength=510
        )
        lbl_body.pack(fill=tk.X, pady=(2, 4))

        # Banner Status Sinkronisasi API Petani App (ver8.0)
        petani_sync_state = {"failed_records": []}
        btn_retry_petani = None
        if is_petani_api:
            f_petani_sync = tk.Frame(
                f_body, bg="#fff7ed", relief="flat",
                highlightthickness=1, highlightbackground="#fdba74", padx=10, pady=6
            )
            f_petani_sync.pack(fill=tk.X, pady=(6, 0))
            lbl_petani_sync = tk.Label(
                f_petani_sync,
                text=f"API Petani App: Mengirim 0/{len(records)} hasil kupon...",
                font=("Segoe UI", 8, "bold"), fg="#9a3412", bg="#fff7ed",
                anchor="w", justify="left", wraplength=495
            )
            lbl_petani_sync.pack(fill=tk.X)
            dlg.lbl_petani_sync = lbl_petani_sync

        # 3. Baris Tombol Aksi
        f_btns = tk.Frame(dlg, bg="#f8fafc", padx=16, pady=12, highlightthickness=1, highlightbackground="#e2e8f0")
        f_btns.pack(fill=tk.X, side=tk.BOTTOM)

        def _do_download_report():
            po_fn = "" if (not po or str(po).strip() == "-") else f"PO_{po}_"
            default_fn = f"Report_{po_fn}Batch_{batch}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            fp = filedialog.asksaveasfilename(
                parent=dlg,
                title=tr("btn_download_report"),
                initialfile=default_fn,
                defaultextension=".csv",
                filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")]
            )
            if fp:
                if self.data_manager.export_batch_records_csv(records, fp, po=po, batch=batch):
                    title_done = "Sukses" if i18n.get_lang() == "id" else "Success"
                    msg_done = f"Laporan CSV berhasil diunduh ke:\n{fp}" if i18n.get_lang() == "id" else f"CSV report successfully saved to:\n{fp}"
                    messagebox.showinfo(title_done, msg_done, parent=dlg)

        def _do_load_new_batch():
            dlg.destroy()
            self.reset_print_screen()
            if hasattr(self, 'cb_active_po'):
                self.cb_active_po.focus_set()

        def _do_close():
            dlg.destroy()
            self.reset_print_screen()

        dlg.protocol("WM_DELETE_WINDOW", _do_close)

        btn_dl = ttk.Button(f_btns, text=tr("btn_download_report"), style="Toolbar.TButton", command=_do_download_report)
        btn_dl.pack(side=tk.LEFT, padx=(0, 6))

        btn_load = ttk.Button(f_btns, text=tr("btn_load_new_batch"), style="Toolbar.TButton", command=_do_load_new_batch)
        btn_load.pack(side=tk.LEFT, padx=(0, 6))

        if is_petani_api:
            def _run_petani_sync(target_recs):
                if not target_recs:
                    return
                if btn_retry_petani and btn_retry_petani.winfo_exists():
                    btn_retry_petani.config(state="disabled")
                if dlg.winfo_exists():
                    f_petani_sync.config(bg="#fff7ed", highlightbackground="#fdba74")
                    lbl_petani_sync.config(
                        text=f"API Petani App: Mengirim 0/{len(target_recs)} hasil kupon...",
                        fg="#9a3412", bg="#fff7ed"
                    )

                def _on_prog(done_c, tot_c, ok_c, fail_c):
                    if dlg.winfo_exists():
                        lbl_petani_sync.config(
                            text=f"API Petani App: Mengirim {done_c}/{tot_c} kupon (Berhasil: {ok_c}, Gagal: {fail_c})..."
                        )

                def _on_sync_done(sync_res):
                    petani_sync_state["failed_records"] = list(sync_res.get("failed_records", []))
                    if not dlg.winfo_exists():
                        return
                    tot_c = sync_res.get("total", 0)
                    ok_new = sync_res.get("sent_ok", 0)
                    dup_c = sync_res.get("duplicate", 0)
                    f_cnt = sync_res.get("failed_count", 0)
                    if f_cnt == 0:
                        f_petani_sync.config(bg="#f0fdf4", highlightbackground="#86efac")
                        lbl_petani_sync.config(
                            text=f"API Petani App: {ok_new + dup_c}/{tot_c} kupon berhasil terkirim (OK: {ok_new}, Duplikat: {dup_c}).",
                            fg="#15803d", bg="#f0fdf4"
                        )
                        if btn_retry_petani and btn_retry_petani.winfo_exists():
                            btn_retry_petani.config(state="disabled")
                    else:
                        sample_err = sync_res.get("errors_sample", [])
                        err_hint = f" ({sample_err[0]})" if sample_err else ""
                        f_petani_sync.config(bg="#fef2f2", highlightbackground="#fca5a5")
                        lbl_petani_sync.config(
                            text=f"API Petani App: {ok_new + dup_c}/{tot_c} terkirim, {f_cnt} gagal{err_hint}",
                            fg="#b91c1c", bg="#fef2f2"
                        )
                        if btn_retry_petani and btn_retry_petani.winfo_exists():
                            btn_retry_petani.config(state="normal")

                self._dispatch_petani_result_sync(target_recs, batch, on_progress=_on_prog, on_done=_on_sync_done)

            btn_retry_petani = tk.Button(
                f_btns,
                text=tr("btn_retry_petani_sync"),
                font=("Segoe UI", 8, "bold"),
                bg="#ea580c", fg="#ffffff",
                activebackground="#c2410c", activeforeground="#ffffff",
                relief="flat", bd=0, padx=10, pady=5, cursor="hand2",
                state="disabled",
                command=lambda: _run_petani_sync(petani_sync_state["failed_records"] or records)
            )
            btn_retry_petani.pack(side=tk.LEFT, padx=(0, 6))
            dlg.btn_retry_petani = btn_retry_petani
            _run_petani_sync(records)

        btn_ok = ttk.Button(f_btns, text="OK", style="Primary.TButton", width=10, command=_do_close)
        btn_ok.pack(side=tk.RIGHT)

        self._last_completion_dlg = dlg

    def show_printer_reconnect_modal(self, mode: str = "mid_batch", context_info: str = "", on_reconnected=None, on_abort=None):
        """
        Modal blocking dengan animasi loading indeterminate yang tampil selama Printer Omega MX terputus (ver8.2).
        Mencegah operator menekan tombol lain di belakang layar, otomatis polling STATUS printer di background,
        dan mengeksekusi on_reconnected (auto-resync / auto-start) begitu printer kembali online.
        """
        if getattr(self, '_printer_reconnect_active', False):
            existing = getattr(self, '_printer_reconnect_modal', None)
            if existing and existing.winfo_exists():
                try:
                    existing.lift()
                except Exception:
                    pass
                return existing

        self._printer_reconnect_active = True
        stop_ev = threading.Event()
        start_ts = time.time()
        state = {"attempt": 0, "done": False}

        try:
            ip = self.ip_addr.get().strip()
            port = int(self.ip_port.get().strip())
        except Exception:
            ip = "192.168.100.10"
            port = 6008

        dlg = tk.Toplevel(self.root)
        dlg.withdraw()
        dlg.title(tr("dlg_printer_wait_title"))
        dlg.resizable(False, False)
        dlg.configure(bg="#ffffff")
        dlg.transient(self.root)
        # Blokir tombol [X] agar operator tidak menutup paksa tanpa pemulihan / otorisasi Force Stop
        dlg.protocol("WM_DELETE_WINDOW", lambda: None)

        # Header industrial gelap + aksen oranye
        f_hdr = tk.Frame(dlg, bg="#0f172a", padx=18, pady=12)
        f_hdr.pack(fill=tk.X, side=tk.TOP)
        tk.Label(
            f_hdr, text=tr("dlg_printer_wait_title"),
            font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#0f172a"
        ).pack(anchor="w")
        tk.Label(
            f_hdr, text=tr("dlg_printer_wait_sub"),
            font=("Segoe UI", 8), fg="#cbd5e1", bg="#0f172a"
        ).pack(anchor="w", pady=(2, 0))
        tk.Frame(dlg, bg="#ea580c", height=3).pack(fill=tk.X, side=tk.TOP)

        # Footer — WAJIB di-pack SEBELUM f_body agar tidak terpotong di DPI 125%/150% (ver8.4)
        f_btns = tk.Frame(dlg, bg="#f8fafc", padx=16, pady=10, highlightthickness=1, highlightbackground="#e2e8f0")
        f_btns.pack(fill=tk.X, side=tk.BOTTOM)

        # Body
        f_body = tk.Frame(dlg, bg="#ffffff", padx=18, pady=14)
        f_body.pack(fill=tk.BOTH, expand=True)

        target_txt = f"Target Printer: {ip}:{port}"
        if context_info:
            target_txt += f"   |   {context_info}"
        tk.Label(
            f_body, text=target_txt,
            font=("Consolas", 8, "bold"), fg="#1e293b", bg="#f8fafc",
            highlightthickness=1, highlightbackground="#cbd5e1",
            padx=10, pady=5, anchor="w"
        ).pack(fill=tk.X, pady=(0, 12))

        pb = ttk.Progressbar(f_body, mode="indeterminate", length=490)
        pb.pack(fill=tk.X, pady=(0, 10))
        pb.start(12)

        lbl_status = tk.Label(
            f_body,
            text="Percobaan #1 | Durasi tunggu: 0 dtk — Menghubungi Printer Omega MX...",
            font=("Segoe UI", 9, "bold"), fg="#9a3412", bg="#fff7ed",
            highlightthickness=1, highlightbackground="#fdba74",
            padx=10, pady=7, anchor="w", justify="left", wraplength=480
        )
        lbl_status.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            f_body, text=tr("dlg_printer_wait_tip"),
            font=("Segoe UI", 8, "italic"), fg="#64748b", bg="#ffffff",
            anchor="w", justify="left", wraplength=500
        ).pack(fill=tk.X)

        def _close_modal():
            state["done"] = True
            stop_ev.set()
            try:
                pb.stop()
            except Exception:
                pass
            try:
                if dlg.winfo_exists():
                    dlg.grab_release()
                    dlg.destroy()
            except Exception:
                pass
            self._printer_reconnect_active = False
            self._printer_reconnect_modal = None

        def _do_abort():
            if state["done"]:
                return
            if not self.require_admin_authorization("Hentikan Batch Saat Printer Terputus (Force Stop)", parent=dlg):
                return
            _close_modal()
            if on_abort:
                try:
                    on_abort()
                except Exception as e_ab:
                    self.log_msg(f"[RECONNECT ABORT ERROR] {e_ab}")

        btn_abort = tk.Button(
            f_btns,
            text=tr("btn_abort_batch_disconnect"),
            font=("Segoe UI", 8, "bold"),
            bg="#dc2626", fg="#ffffff",
            activebackground="#b91c1c", activeforeground="#ffffff",
            relief="flat", bd=0, padx=14, pady=5, cursor="hand2",
            command=_do_abort
        )
        btn_abort.pack(side=tk.RIGHT)

        def _tick_timer():
            if state["done"] or not dlg.winfo_exists():
                return
            elapsed = int(time.time() - start_ts)
            att = max(1, state["attempt"])
            if not getattr(dlg, "_is_syncing_stage", False):
                lbl_status.config(
                    text=f"Percobaan #{att} | Durasi tunggu: {elapsed} dtk — Menghubungkan ulang ke Printer ({ip}:{port})..."
                )
            try:
                dlg.after(1000, _tick_timer)
            except Exception:
                pass

        dlg.after(1000, _tick_timer)

        is_sim_initial = self.check_is_simulation()
        poll_interval = float(getattr(self, '_reconnect_poll_interval', 2.5))

        def _poll_reconnect_worker():
            while not stop_ev.is_set():
                state["attempt"] += 1
                is_online = False
                if is_sim_initial:
                    is_online = True
                else:
                    try:
                        is_online, _ = self.printer.check_status(ip, port)
                    except Exception:
                        is_online = False

                if stop_ev.is_set():
                    return

                if is_online:
                    self.printer_connected = True
                    self.log_msg(f"[AUTO-RECONNECT PRINTER] Printer Omega MX ({ip}:{port}) kembali terhubung setelah percobaan #{state['attempt']}.")
                    self.schedule_gui_callback(self.update_hardware_indicators)

                    def _show_syncing():
                        if dlg.winfo_exists():
                            dlg._is_syncing_stage = True
                            btn_abort.config(state="disabled")
                            lbl_status.config(
                                text="Printer terhubung! Menyinkronkan buffer & status printer...",
                                fg="#15803d", bg="#f0fdf4", highlightbackground="#86efac"
                            )

                    self.schedule_gui_callback(_show_syncing)

                    if on_reconnected:
                        try:
                            on_reconnected()
                        except Exception as e_rec:
                            self.log_msg(f"[AUTO-RECONNECT CALLBACK ERROR] {e_rec}")

                    self.schedule_gui_callback(_close_modal)
                    return

                stop_ev.wait(poll_interval)

        dlg.pb = pb
        dlg.lbl_status = lbl_status
        dlg.btn_abort = btn_abort
        dlg.stop_event = stop_ev
        dlg._is_syncing_stage = False
        self._printer_reconnect_modal = dlg
        self._auto_fit_and_center_dialog(dlg, 540, 305)
        try:
            dlg.deiconify()
            dlg.lift()
            dlg.grab_set()
        except Exception:
            pass

        threading.Thread(target=_poll_reconnect_worker, daemon=True).start()
        return dlg

    def check_interrupted_session_on_startup(self):
        """
        Memeriksa sesi produksi yang terhenti mendadak (mati listrik / crash) saat startup (ver8.2).
        Menampilkan popup pilihan interaktif: Lanjutkan Batch (Resume Checkpoint) vs Tutup & Jadikan UNUSED (Auto-Stop).
        """
        try:
            if not hasattr(self, 'data_manager') or not hasattr(self.data_manager, 'get_active_batch_session'):
                return
            session = self.data_manager.get_active_batch_session()
            if not session:
                return
            self.log_msg(
                f"-> [CHECKPOINT RECOVERY] Terdeteksi sesi produksi terhenti mendadak "
                f"(PO: {session.get('po')}, Batch: {session.get('batch')}, "
                f"Selesai: {len(session.get('judged_records', []))}/{session.get('total_target', 0)})."
            )
            self.show_checkpoint_choice_dialog(session)
        except Exception as e:
            self.log_msg(f"[RECOVERY ERROR] Gagal memeriksa sesi terhenti: {e}")

    def execute_interrupted_auto_stop(self, session: dict):
        """Mengeksekusi Auto-Stop untuk sesi terhenti (menutup laporan INTERRUPTED, hapus dari master_queue, sync API jika ada)."""
        res = self.data_manager.recover_interrupted_session(session)
        if res.get("success"):
            self.log_msg(
                f"-> [AUTO-STOP RECOVERY] Sesi berhasil ditutup otomatis. "
                f"PASS: {res.get('total_pass', res.get('total_ok'))}, "
                f"FAILED: {res.get('total_failed', res.get('total_fail', res.get('total_ng')))}, "
                f"UNUSED: {res.get('total_unused')}. Laporan tersimpan di: {res.get('report_path')}"
            )
            if hasattr(self, 'load_history_table'):
                self.load_history_table()
            if hasattr(self, 'refresh_upload_table'):
                self.refresh_upload_table(refresh_combos=True)
            if hasattr(self, 'populate_po_batch_selectors'):
                self.populate_po_batch_selectors()
            self.show_recovery_interrupted_dialog(res)
        else:
            self.log_msg(f"-> [AUTO-STOP RECOVERY ERROR] Gagal menutup sesi terhenti: {res.get('message')}")
        return res

    def show_checkpoint_choice_dialog(self, session: dict):
        """
        Popup interaktif saat startup mendeteksi sesi terhenti akibat mati listrik/crash (ver8.2):
        - Pilihan 1 (Utama): Lanjutkan Batch (Resume Checkpoint) tanpa upload ulang data.
        - Pilihan 2 (Cadangan): Tutup & Jadikan UNUSED (Auto-Stop) dengan otorisasi Admin.
        """
        po = str(session.get("po", "-") or "-").strip()
        batch = str(session.get("batch", "-") or "-").strip()
        total = int(session.get("total_target", 0) or 0)
        judged_records = list(session.get("judged_records", []) or [])
        raw_coupons = list(session.get("raw_coupons", []) or [])
        is_petani_api = bool(session.get("is_petani_api", False))

        done_cnt = len(judged_records)
        pass_cnt = sum(1 for r in judged_records if str(r.get("Status", "")).upper() in ("PASS", "OK"))
        fail_cnt = sum(1 for r in judged_records if str(r.get("Status", "")).upper() in ("FAILED", "FAIL", "NG", "REMOVED"))
        rem_cnt = max(0, total - done_cnt)

        next_qr = "-"
        next_sku = "-"
        if raw_coupons and done_cnt < len(raw_coupons):
            nxt = raw_coupons[done_cnt]
            next_qr = str(nxt.get("qr", nxt.get("Coupon", nxt.get("coupon", "-"))) or "-")
            next_sku = str(nxt.get("sku", nxt.get("SKU", "-")) or "-")

        dlg = tk.Toplevel(self.root)
        dlg.withdraw()
        dlg.title(tr("dlg_checkpoint_title"))
        dlg.resizable(False, False)
        dlg.configure(bg="#ffffff")
        dlg.transient(self.root)
        dlg.protocol("WM_DELETE_WINDOW", lambda: None)

        # Header
        f_hdr = tk.Frame(dlg, bg="#0f172a", padx=18, pady=12)
        f_hdr.pack(fill=tk.X, side=tk.TOP)
        tk.Label(
            f_hdr, text=tr("dlg_checkpoint_title"),
            font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#0f172a"
        ).pack(anchor="w")
        sub_meta = f"PO: {po}   |   Batch: {batch}   |   Target: {total} Box"
        if is_petani_api:
            sub_meta += "   |   API Petani App"
        tk.Label(
            f_hdr, text=sub_meta,
            font=("Segoe UI", 8), fg="#94a3b8", bg="#0f172a"
        ).pack(anchor="w", pady=(2, 0))
        tk.Frame(dlg, bg="#16a34a", height=3).pack(fill=tk.X, side=tk.TOP)

        # Footer Buttons — WAJIB di-pack SEBELUM f_body agar tidak terpotong di DPI 125%/150% (ver8.4)
        f_btns = tk.Frame(dlg, bg="#f8fafc", padx=16, pady=12, highlightthickness=1, highlightbackground="#e2e8f0")
        f_btns.pack(fill=tk.X, side=tk.BOTTOM)

        # Body
        f_body = tk.Frame(dlg, bg="#ffffff", padx=18, pady=12)
        f_body.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            f_body, text=tr("dlg_checkpoint_desc"),
            font=("Segoe UI", 9), fg="#334155", bg="#ffffff",
            justify="left", anchor="w", wraplength=545
        ).pack(fill=tk.X, pady=(0, 10))

        # 3 KPI Cards: PASS, FAILED, SISA
        f_cards = tk.Frame(f_body, bg="#ffffff")
        f_cards.pack(fill=tk.X, pady=(0, 10))

        c_ok = tk.Frame(f_cards, bg="#f0fdf4", padx=10, pady=8, highlightthickness=1, highlightbackground="#bbf7d0")
        c_ok.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
        tk.Label(c_ok, text="SELESAI PASS", font=("Segoe UI", 8, "bold"), fg="#166534", bg="#f0fdf4").pack()
        tk.Label(c_ok, text=str(pass_cnt), font=("Segoe UI", 18, "bold"), fg="#16a34a", bg="#f0fdf4").pack()

        c_ng = tk.Frame(f_cards, bg="#fef2f2", padx=10, pady=8, highlightthickness=1, highlightbackground="#fecaca")
        c_ng.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=3)
        tk.Label(c_ng, text="SELESAI FAILED", font=("Segoe UI", 8, "bold"), fg="#991b1b", bg="#fef2f2").pack()
        tk.Label(c_ng, text=str(fail_cnt), font=("Segoe UI", 18, "bold"), fg="#dc2626", bg="#fef2f2").pack()

        c_rem = tk.Frame(f_cards, bg="#eff6ff", padx=10, pady=8, highlightthickness=1, highlightbackground="#bfdbfe")
        c_rem.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(6, 0))
        tk.Label(c_rem, text="SISA BELUM CETAK", font=("Segoe UI", 8, "bold"), fg="#1e40af", bg="#eff6ff").pack()
        tk.Label(c_rem, text=str(rem_cnt), font=("Segoe UI", 18, "bold"), fg="#2563eb", bg="#eff6ff").pack()

        # Info Kupon Berikutnya + SOP Fisik
        f_next = tk.Frame(f_body, bg="#fffbeb", padx=12, pady=8, highlightthickness=1, highlightbackground="#fde68a")
        f_next.pack(fill=tk.X, pady=(0, 6))
        tk.Label(
            f_next,
            text=f"Kupon Berikutnya: Urut #{done_cnt + 1}/{total}  |  QR: {next_qr}  |  SKU: {next_sku}",
            font=("Segoe UI", 8, "bold"), fg="#92400e", bg="#fffbeb", anchor="w"
        ).pack(fill=tk.X)
        tk.Label(
            f_next,
            text="SOP Fisik: Keluarkan kardus yang masih berada di antara Head Printer & Scanner (jika sudah terlanjur tercetak) sebelum melanjutkan.",
            font=("Segoe UI", 8), fg="#78350f", bg="#fffbeb", anchor="w", justify="left", wraplength=520
        ).pack(fill=tk.X, pady=(2, 0))

        def _do_autostop():
            if not self.require_admin_authorization("Tutup Sesi Terhenti & Jadikan UNUSED (Auto-Stop)", parent=dlg):
                return
            try:
                dlg.grab_release()
                dlg.destroy()
            except Exception:
                pass
            self.execute_interrupted_auto_stop(session)

        def _do_resume():
            try:
                dlg.grab_release()
                dlg.destroy()
            except Exception:
                pass
            self.resume_batch_from_checkpoint(session)

        btn_autostop = tk.Button(
            f_btns,
            text=tr("btn_autostop_checkpoint"),
            font=("Segoe UI", 8, "bold"),
            bg="#dc2626", fg="#ffffff",
            activebackground="#b91c1c", activeforeground="#ffffff",
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2",
            command=_do_autostop
        )
        btn_autostop.pack(side=tk.LEFT)

        btn_resume = tk.Button(
            f_btns,
            text=tr("btn_resume_checkpoint"),
            font=("Segoe UI", 9, "bold"),
            bg="#16a34a", fg="#ffffff",
            activebackground="#15803d", activeforeground="#ffffff",
            relief="flat", bd=0, padx=16, pady=6, cursor="hand2",
            command=_do_resume
        )
        btn_resume.pack(side=tk.RIGHT)
        if rem_cnt <= 0:
            btn_resume.config(state="disabled")

        dlg.btn_resume = btn_resume
        dlg.btn_autostop = btn_autostop
        self._last_checkpoint_choice_dlg = dlg
        self._auto_fit_and_center_dialog(dlg, 590, 420)
        try:
            dlg.deiconify()
            dlg.lift()
            dlg.grab_set()
        except Exception:
            pass

    def resume_batch_from_checkpoint(self, session: dict):
        """
        Memulihkan tampilan Tab Cetak QR secara utuh (riwayat judgement sebelumnya, progress gauge,
        TOTAL PASS/FAILED, antrean kupon sisa, flag API Petani App) dari active_batch_session.json (ver8.2).
        Jika printer masih terputus, langsung memunculkan modal blocking animasi loading hingga printer terhubung.
        """
        po_raw = str(session.get("po", "-") or "-").strip()
        po_clean = "" if po_raw in ("-", "", "nan", "None") else po_raw
        batch = str(session.get("batch", "-") or "-").strip()
        source_fn = str(session.get("source_filename", "") or "").strip()
        total_target = int(session.get("total_target", 0) or 0)
        start_time = session.get("start_time") or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        judged_records = list(session.get("judged_records", []) or [])
        raw_coupons = list(session.get("raw_coupons", []) or [])
        is_petani_api = bool(session.get("is_petani_api", False))

        if not raw_coupons:
            self.log_msg("[CHECKPOINT WARNING] Data raw_coupons kosong di checkpoint. Dialihkan ke Auto-Stop.")
            return self.execute_interrupted_auto_stop(session)

        resumed_idx = len(judged_records)
        if resumed_idx >= len(raw_coupons):
            return self.execute_interrupted_auto_stop(session)

        total_eff = max(total_target, len(raw_coupons))

        # 1. Pulihkan metadata & data master batch di memori kerja Tab Cetak QR
        self.selected_po = po_clean
        self.selected_batch = batch
        self.current_filename = source_fn if source_fn else (f"PO_{po_clean}_Batch_{batch}.xlsx" if po_clean else f"Batch_{batch}.xlsx")
        self.current_work_order_id = f"PO_{po_clean}_Batch_{batch}" if po_clean else f"Batch_{batch}"
        self.batch_start_time = start_time
        self.current_batch_is_petani_api = is_petani_api
        self.total_load_data = total_eff
        self.total_valid_print_data = total_eff
        self.expected_total_judgments = total_eff

        norm_master_rows = []
        for idx, c in enumerate(raw_coupons, start=1):
            c_po = str(c.get("po", c.get("PO", po_clean)) or "").strip()
            if c_po in ("-", "nan", "None"):
                c_po = ""
            c_rem = str(c.get("remark", c.get("Remark", "")) or "").strip()
            if c_rem in ("-", "nan", "None"):
                c_rem = ""
            norm_master_rows.append({
                "SKU": str(c.get("sku", c.get("SKU", "-")) or "-").strip(),
                "Coupon": str(c.get("qr", c.get("Coupon", c.get("coupon", "-"))) or "-").strip(),
                "Material": str(c.get("mat", c.get("Material", "-")) or "-").strip(),
                "PO": c_po,
                "Batch": str(c.get("batch", c.get("Batch", batch)) or batch).strip(),
                "Remark": c_rem,
                "Tanggal_Generate": str(c.get("tanggal_generate", c.get("Tanggal_Generate", "")) or "").strip(),
                "Source_File": f"API_PETANI:{batch}" if is_petani_api else self.current_filename,
                "Status": "READY",
            })

        self.raw_master_batch_data = norm_master_rows
        self.active_batch_items = list(norm_master_rows)
        import pandas as pd
        self.df = pd.DataFrame(norm_master_rows)

        # 2. Pulihkan table_items_data & batch_item_keys untuk seluruh kupon (#1..#Total)
        self.table_items_data.clear()
        self.batch_item_keys = []
        for idx, row in enumerate(norm_master_rows):
            iid = f"batch_{idx + 1}"
            self.batch_item_keys.append(iid)
            if idx < resumed_idx:
                jrec = judged_records[idx]
                jst = str(jrec.get("Status", "PASS")).strip().upper()
                is_pass = jst in ("PASS", "OK")
                st_key = "st_qc_ok" if is_pass else "st_qc_ng"
                r1_v = str(jrec.get("Scanner 1", "") or "")
                r2_v = str(jrec.get("Scanner 2", "") or "")
            else:
                st_key = "status_waiting"
                r1_v = ""
                r2_v = ""
            self.table_items_data[iid] = {
                'no': idx + 1,
                'sku': row["SKU"],
                'qr': row["Coupon"],
                'mat': row["Material"],
                'po': row["PO"],
                'batch': row["Batch"],
                'remark': row["Remark"],
                'tanggal_generate': row["Tanggal_Generate"],
                'status': tr(st_key),
                'status_key': st_key,
                'status_args': {},
                'r1': r1_v,
                'r2': r2_v,
            }

        # 3. Pulihkan riwayat judgement sebelumnya & tampilkan di tabel TERAKHIR (PRODUK SELESAI)
        self.history_records = list(judged_records)
        self.count_ok = sum(1 for r in judged_records if str(r.get("Status", "")).upper() in ("PASS", "OK"))
        self.count_ng = sum(1 for r in judged_records if str(r.get("Status", "")).upper() in ("FAILED", "FAIL", "NG", "REMOVED"))
        self.current_judgments = resumed_idx
        self.stat_ok.set(str(self.count_ok))
        self.stat_ng.set(str(self.count_ng))
        self.stat_total.set(str(total_eff))
        self.waiting_queue.clear()
        self.ng_list.clear()
        self.preloaded_coupon_qr = None
        # ver8.3: Pulihkan counter FAILED beruntun (1 atau 2) dari ekor riwayat checkpoint
        trailing_ng_recs = []
        for rec in reversed(judged_records):
            st_u = str(rec.get("Status", "")).strip().upper()
            if st_u in ("FAILED", "FAIL", "NG"):
                trailing_ng_recs.append(rec)
            else:
                break
        restored_streak = len(trailing_ng_recs) % 3
        self.consecutive_ng_count = restored_streak
        self.consecutive_ng_has_mismatch = False
        if restored_streak > 0:
            for rec in trailing_ng_recs[:restored_streak]:
                exp_qr = str(rec.get("CouponCode") or rec.get("QR") or "").strip()
                s1_v = str(rec.get("Scanner 1", "") or "")
                s2_v = str(rec.get("Scanner 2", "") or "")
                if self._is_scan_value_mismatch(s1_v, exp_qr) or self._is_scan_value_mismatch(s2_v, exp_qr):
                    self.consecutive_ng_has_mismatch = True
                    break
        self.cascade_warning_active = False
        self._pending_finalize_after_cascade = False
        self.is_resyncing_printer = False
        self.printer_cstatus_offset = resumed_idx
        self._resumed_start_index = resumed_idx
        self._spool_idx = 0
        self.batch_completed = False
        self._completion_handling_active = False
        self._live_print_items = []
        self._live_appended_pos = set()

        self.apply_table_filter()
        if hasattr(self, 'draw_progress_gauge'):
            self.draw_progress_gauge(self.current_judgments, total_eff, 0)

        # 4. Perbarui Card SEDANG DIPROSES ke kupon berikutnya (#resumed_idx + 1) & chip info batch
        next_row = norm_master_rows[resumed_idx]
        self._active_batch_sku = next_row["SKU"]
        self._active_batch_mat = next_row["Material"]
        self.update_active_coupon_display(
            coupon=next_row["Coupon"],
            order=resumed_idx + 1,
            total=total_eff,
            batch=batch,
            sku=next_row["SKU"],
            material=next_row["Material"],
            status=tr("status_waiting"),
            r1="-",
            r2="-"
        )
        po_disp_chip = po_clean if po_clean else "-"
        chip_txt = f"SKU: {self._active_batch_sku} | Mat: {self._active_batch_mat} | PO: {po_disp_chip} | Batch: {batch} | Total: {total_eff} Box"
        if hasattr(self, 'lbl_batch_info_chip'):
            self.lbl_batch_info_chip.config(text=self._format_chip_text(chip_txt, max_len=55))
        if hasattr(self, 'cb_active_po'):
            try:
                self.cb_active_po.set(po_disp_chip)
            except Exception:
                pass
        if hasattr(self, 'cb_active_batch'):
            try:
                self.cb_active_batch.set(batch)
            except Exception:
                pass

        self.batch_initialized = True
        self._apply_batch_selector_lock()
        if hasattr(self, 'switch_nav'):
            self.switch_nav("main")

        self.log_msg(
            f"[CHECKPOINT RESUME] Batch {batch} dipulihkan ({resumed_idx}/{total_eff} selesai: "
            f"PASS={self.count_ok}, FAILED={self.count_ng}). Sisa {total_eff - resumed_idx} kupon mulai dari #{resumed_idx + 1} ({next_row['Coupon']})."
        )

        # 5. Inisiasi printer mulai dari kupon berikutnya (tampilkan modal blocking animasi jika printer belum online)
        def _finish_resume_init():
            if hasattr(self, 'btn_batch_print'):
                self.btn_batch_print.config(state="normal")
            self.start_warmup_lock(10)

        if self.check_is_simulation() or getattr(self, 'printer_connected', False):
            if hasattr(self, 'btn_batch_print'):
                self.btn_batch_print.config(state="normal")
            threading.Thread(target=lambda: self.auto_start_printer(start_index=resumed_idx), daemon=True).start()
            self.start_warmup_lock(10)
        else:
            if hasattr(self, 'btn_batch_print'):
                self.btn_batch_print.config(state="disabled")

            def _on_resume_printer_ready():
                self.auto_start_printer(start_index=resumed_idx)
                self.schedule_gui_callback(_finish_resume_init)

            def _on_resume_printer_abort():
                self.reset_print_screen()
                self.execute_interrupted_auto_stop(session)

            self.show_printer_reconnect_modal(
                mode="checkpoint_resume",
                context_info=f"Resume Batch {batch} mulai #{resumed_idx + 1} ({next_row['Coupon']})",
                on_reconnected=_on_resume_printer_ready,
                on_abort=_on_resume_printer_abort
            )

    def show_recovery_interrupted_dialog(self, res: dict):
        """Menampilkan popup dialog resmi bahwa sesi produksi sebelumnya yang terhenti mendadak telah berhasil di-Auto-Stop (ver8.0)"""
        po = res.get('po', '-')
        batch = res.get('batch', '-')
        total = res.get('total_target', 0)
        ok = res.get('total_pass', res.get('total_ok', 0))
        ng = res.get('total_failed', res.get('total_fail', res.get('total_ng', 0)))
        unused = res.get('total_unused', 0)
        report_path = res.get('report_path', '')
        is_petani_api = bool(res.get('is_petani_api', False))
        records = list(res.get('records', []) or [])

        dlg = tk.Toplevel(self.root)
        dlg.title(tr("msg_recovery_dialog_title"))
        dlg_h = 410 if (is_petani_api and records) else 340
        dlg.geometry(f"560x{dlg_h}")
        dlg.resizable(False, False)
        dlg.configure(bg="#ffffff")
        dlg.transient(self.root)
        try:
            dlg.grab_set()
        except Exception:
            pass

        try:
            dlg.update_idletasks()
            x = self.root.winfo_x() + (self.root.winfo_width() // 2) - 280
            y = self.root.winfo_y() + (self.root.winfo_height() // 2) - (dlg_h // 2)
            dlg.geometry(f"+{x}+{y}")
        except Exception:
            pass

        # 1. Header Gelap (Dark Banner, flat industrial)
        f_hdr = tk.Frame(dlg, bg="#0f172a", padx=18, pady=12)
        f_hdr.pack(fill=tk.X)
        lbl_hdr = tk.Label(
            f_hdr, text=tr("msg_recovery_dialog_title"),
            font=("Segoe UI", 11, "bold"), fg="#ffffff", bg="#0f172a"
        )
        lbl_hdr.pack(anchor="w")
        sub_meta = f"PO: {po}   |   Batch: {batch}   |   Total Target: {total}"
        if is_petani_api:
            sub_meta += "   |   API Petani App"
        lbl_subhdr = tk.Label(
            f_hdr, text=sub_meta,
            font=("Segoe UI", 8), fg="#94a3b8", bg="#0f172a"
        )
        lbl_subhdr.pack(anchor="w", pady=(2, 0))

        # 2. Body Area
        f_body = tk.Frame(dlg, bg="#ffffff", padx=18, pady=12)
        f_body.pack(fill=tk.BOTH, expand=True)

        lbl_desc = tk.Label(
            f_body,
            text=tr("msg_recovery_desc"),
            font=("Segoe UI", 9), fg="#334155", bg="#ffffff",
            justify="left", anchor="w", wraplength=510
        )
        lbl_desc.pack(fill=tk.X, pady=(0, 10))

        # Metrics 3-Card Grid
        f_cards = tk.Frame(f_body, bg="#ffffff")
        f_cards.pack(fill=tk.X, pady=(0, 10))

        # Card PASS
        c_ok = tk.Frame(f_cards, bg="#f0fdf4", padx=12, pady=8, highlightthickness=1, highlightbackground="#bbf7d0")
        c_ok.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 6))
        tk.Label(c_ok, text="TOTAL PASS", font=("Segoe UI", 8, "bold"), fg="#166534", bg="#f0fdf4").pack()
        tk.Label(c_ok, text=str(ok), font=("Segoe UI", 18, "bold"), fg="#16a34a", bg="#f0fdf4").pack()

        # Card FAILED
        c_ng = tk.Frame(f_cards, bg="#fef2f2", padx=12, pady=8, highlightthickness=1, highlightbackground="#fecaca")
        c_ng.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=3)
        tk.Label(c_ng, text="TOTAL FAILED", font=("Segoe UI", 8, "bold"), fg="#991b1b", bg="#fef2f2").pack()
        tk.Label(c_ng, text=str(ng), font=("Segoe UI", 18, "bold"), fg="#dc2626", bg="#fef2f2").pack()

        # Card UNUSED
        c_un = tk.Frame(f_cards, bg="#fffbeb", padx=12, pady=8, highlightthickness=1, highlightbackground="#fde68a")
        c_un.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(6, 0))
        tk.Label(c_un, text="TOTAL UNUSED", font=("Segoe UI", 8, "bold"), fg="#b45309", bg="#fffbeb").pack()
        tk.Label(c_un, text=str(unused), font=("Segoe UI", 18, "bold"), fg="#d97706", bg="#fffbeb").pack()

        lbl_saved = tk.Label(
            f_body, text=tr("msg_recovery_saved"),
            font=("Segoe UI", 8, "italic"), fg="#64748b", bg="#ffffff",
            justify="left", anchor="w", wraplength=510
        )
        lbl_saved.pack(fill=tk.X, pady=(2, 0))

        petani_sync_state = {"failed_records": []}
        btn_retry_petani = None
        if is_petani_api and records:
            f_petani_sync = tk.Frame(
                f_body, bg="#fff7ed", relief="flat",
                highlightthickness=1, highlightbackground="#fdba74", padx=10, pady=6
            )
            f_petani_sync.pack(fill=tk.X, pady=(8, 0))
            lbl_petani_sync = tk.Label(
                f_petani_sync,
                text=f"API Petani App: Mengirim 0/{len(records)} hasil kupon...",
                font=("Segoe UI", 8, "bold"), fg="#9a3412", bg="#fff7ed",
                anchor="w", justify="left", wraplength=495
            )
            lbl_petani_sync.pack(fill=tk.X)
            dlg.lbl_petani_sync = lbl_petani_sync

        # 3. Baris Tombol Aksi
        f_btns = tk.Frame(dlg, bg="#f8fafc", padx=16, pady=10, highlightthickness=1, highlightbackground="#e2e8f0")
        f_btns.pack(fill=tk.X, side=tk.BOTTOM)

        def _do_open_excel():
            if report_path and os.path.exists(report_path):
                try:
                    os.startfile(report_path)
                except Exception as e_open:
                    messagebox.showerror("Error", f"Gagal membuka file:\n{e_open}", parent=dlg)
            else:
                messagebox.showinfo("Laporan", f"Path laporan:\n{report_path}", parent=dlg)

        def _do_close():
            if not self.require_admin_authorization("Konfirmasi Pemulihan Sesi Terhenti (Auto-Stop)", parent=dlg):
                return
            try:
                dlg.grab_release()
            except Exception:
                pass
            try:
                dlg.destroy()
            except Exception:
                pass

        dlg.protocol("WM_DELETE_WINDOW", _do_close)

        btn_open = tk.Button(
            f_btns, text="Buka Laporan Excel",
            font=("Segoe UI", 9, "bold"), fg="#ffffff", bg="#0284c7", activebackground="#0369a1", activeforeground="#ffffff",
            relief="flat", padx=14, pady=5, cursor="hand2", command=_do_open_excel
        )
        btn_open.pack(side=tk.LEFT, padx=(0, 6))

        if is_petani_api and records:
            def _run_rec_petani_sync(target_recs):
                if not target_recs:
                    return
                if btn_retry_petani and btn_retry_petani.winfo_exists():
                    btn_retry_petani.config(state="disabled")
                if dlg.winfo_exists():
                    f_petani_sync.config(bg="#fff7ed", highlightbackground="#fdba74")
                    lbl_petani_sync.config(
                        text=f"API Petani App: Mengirim 0/{len(target_recs)} hasil kupon...",
                        fg="#9a3412", bg="#fff7ed"
                    )

                def _on_prog(done_c, tot_c, ok_c, fail_c):
                    if dlg.winfo_exists():
                        lbl_petani_sync.config(
                            text=f"API Petani App: Mengirim {done_c}/{tot_c} kupon (Berhasil: {ok_c}, Gagal: {fail_c})..."
                        )

                def _on_sync_done(sync_res):
                    petani_sync_state["failed_records"] = list(sync_res.get("failed_records", []))
                    if not dlg.winfo_exists():
                        return
                    tot_c = sync_res.get("total", 0)
                    ok_new = sync_res.get("sent_ok", 0)
                    dup_c = sync_res.get("duplicate", 0)
                    f_cnt = sync_res.get("failed_count", 0)
                    if f_cnt == 0:
                        f_petani_sync.config(bg="#f0fdf4", highlightbackground="#86efac")
                        lbl_petani_sync.config(
                            text=f"API Petani App: {ok_new + dup_c}/{tot_c} kupon berhasil terkirim (OK: {ok_new}, Duplikat: {dup_c}).",
                            fg="#15803d", bg="#f0fdf4"
                        )
                        if btn_retry_petani and btn_retry_petani.winfo_exists():
                            btn_retry_petani.config(state="disabled")
                    else:
                        sample_err = sync_res.get("errors_sample", [])
                        err_hint = f" ({sample_err[0]})" if sample_err else ""
                        f_petani_sync.config(bg="#fef2f2", highlightbackground="#fca5a5")
                        lbl_petani_sync.config(
                            text=f"API Petani App: {ok_new + dup_c}/{tot_c} terkirim, {f_cnt} gagal{err_hint}",
                            fg="#b91c1c", bg="#fef2f2"
                        )
                        if btn_retry_petani and btn_retry_petani.winfo_exists():
                            btn_retry_petani.config(state="normal")

                self._dispatch_petani_result_sync(target_recs, batch, on_progress=_on_prog, on_done=_on_sync_done)

            btn_retry_petani = tk.Button(
                f_btns,
                text=tr("btn_retry_petani_sync"),
                font=("Segoe UI", 8, "bold"),
                bg="#ea580c", fg="#ffffff",
                activebackground="#c2410c", activeforeground="#ffffff",
                relief="flat", bd=0, padx=10, pady=5, cursor="hand2",
                state="disabled",
                command=lambda: _run_rec_petani_sync(petani_sync_state["failed_records"] or records)
            )
            btn_retry_petani.pack(side=tk.LEFT, padx=(0, 6))
            dlg.btn_retry_petani = btn_retry_petani
            _run_rec_petani_sync(records)

        btn_close = tk.Button(
            f_btns, text="Mengerti / Tutup",
            font=("Segoe UI", 9, "bold"), fg="#ffffff", bg="#334155", activebackground="#1e293b", activeforeground="#ffffff",
            relief="flat", padx=16, pady=5, cursor="hand2", command=_do_close
        )
        btn_close.pack(side=tk.RIGHT)

        dlg.btn_close = btn_close
        dlg.btn_open = btn_open
        self._last_recovery_dlg = dlg

    def reset_print_screen(self):
        """Membersihkan layar Tab Print QR ke kondisi siap setelah batch selesai atau dibatalkan"""
        self.cancel_warmup_lock()
        self.df = None
        self.current_filename = ""
        self.current_work_order_id = ""
        self.selected_po = ""
        self.selected_batch = ""
        self.current_batch_is_petani_api = False
        self._resumed_start_index = 0
        self.total_load_data = 0
        self.total_valid_print_data = 0
        self.expected_total_judgments = 0
        self.raw_master_batch_data = []
        self.active_batch_items = []
        self.batch_item_keys = []
        self._live_print_items = []
        self._live_appended_pos = set()
        self.consecutive_ng_count = 0
        self.consecutive_ng_has_mismatch = False
        self._pending_finalize_after_cascade = False
        self.is_resyncing_printer = False
        self.printer_cstatus_offset = 0
        self._spool_idx = 0
        self.history_records.clear()
        self.waiting_queue = deque()
        self.table_items_data.clear()

        if hasattr(self, 'tree'):
            for item in self.tree.get_children():
                self.tree.delete(item)

        # Reset Card Sedang Diproses
        self.update_active_coupon_display(
            coupon="-",
            order=0,
            total=0,
            batch="-",
            sku="-",
            material="-",
            status=tr("status_waiting"),
            r1="-",
            r2="-"
        )

        # Reset counters & gauge
        self.count_ok = 0
        self.count_ng = 0
        self.preloaded_coupon_qr = None
        self.current_judgments = 0
        self.stat_ok.set("0")
        self.stat_ng.set("0")
        self.stat_total.set("0")
        if hasattr(self, 'draw_progress_gauge'):
            self.draw_progress_gauge(0, 0, 0)

        # Pulihkan selektor PO & Batch (set status non-running lebih dulu sebelum populate)
        self.is_printing = False
        self.is_spooling = False
        self.batch_initialized = False
        self.stop_requested = False
        self.pause_requested = False
        self.batch_completed = True
        self.set_system_status("READY")

        if hasattr(self, 'cb_active_po'):
            self.cb_active_po.config(state="readonly")
        if hasattr(self, 'cb_active_batch'):
            self.cb_active_batch.config(state="normal")
        if hasattr(self, 'btn_refresh_po_batch'):
            self.btn_refresh_po_batch.config(state="normal")
        if hasattr(self, 'btn_init_batch'):
            self.btn_init_batch.config(state="disabled")
        if hasattr(self, 'btn_batch_print'):
            self.btn_batch_print.config(state="disabled")
        if hasattr(self, 'btn_stop_print'):
            self.btn_stop_print.config(state="disabled")
        if hasattr(self, 'btn_pause_print'):
            self.btn_pause_print.config(text=tr("btn_pause"), state="disabled")

        if hasattr(self, 'lbl_batch_info_chip'):
            self.lbl_batch_info_chip.config(text=self._format_chip_text(tr("lbl_prompt_select_batch")))

        self.populate_po_batch_selectors()
        if hasattr(self, 'refresh_upload_table'):
            self.refresh_upload_table()
        self.log_msg("-> Layar Print QR dibersihkan dan siap untuk batch berikutnya.")

    def save_current_checkpoint(self):
        """Fitur checkpoint dinonaktifkan pada ver5.0"""
        return True

    def schedule_box_rejection(self, box_no):
        """Memicu penolakan kardus NG (DO 0) langsung setelah judgement (tanpa interlock sensor DI 1)"""
        try:
            delay_ms = int(self.pusher_delay_var.get().strip())
        except Exception:
            delay_ms = 0

        if delay_ms > 0:
            self.log_msg(f"-> Kardus No.{box_no} (FAIL): Terdaftar. Menghitung tunda dorong {delay_ms} ms...")
            try:
                self.root.after(delay_ms, self._execute_rejection_pusher)
            except Exception:
                self._execute_rejection_pusher()
        else:
            self.log_msg(f"-> Kardus No.{box_no} (FAIL): Memicu sinyal pusher DO 0 seketika setelah judgement.")
            self._execute_rejection_pusher()

    def trigger_rejector(self):
        """Memicu penolakan langsung (kompatibilitas & manual)"""
        self._execute_rejection_pusher()

    def _execute_rejection_pusher(self):
        """Mengeksekusi silinder pneumatik pusher (DO 0) saat kardus tiba tepat di rejector (hanya memicu DO 0, tanpa DO 1)"""
        slave = self.slave_id.get()
        try:
            pulse_sec = float(self.pusher_pulse_var.get().strip()) / 1000.0
        except Exception:
            pulse_sec = 0.5

        # Visual feedback langsung di GUI LED (DO 0 NG Signal saja)
        if hasattr(self, 'do_leds') and len(self.do_leds) >= 1:
            self.do_leds[0].config(bg="#ef4444")
            try:
                self.root.after(int(pulse_sec * 1000) if pulse_sec > 0.5 else 600, lambda: [
                    self.do_leds[0].config(bg="grey")
                ])
            except Exception:
                pass

        mode = self.modbus_mode.get()
        is_server = (mode == "TCP" and hasattr(self, 'modbus_role') and self.modbus_role.get().startswith("Server"))
        is_sim = self.check_is_simulation()
        tag_str = "[SIMULASI] " if is_sim else "[AKTUAL] "
        self.log_msg(f"-> {tag_str}PUSHER STROKE ({mode}{' Server' if is_server else ''})! Memicu Solenoid Pusher DO 0 ({pulse_sec}s)...")
        def _on_pusher_done(ok, msg):
            if not ok:
                self.log_msg(f"[PERINGATAN PUSHER] Gagal memicu Solenoid Pusher DO 0! ({msg})")

        try:
            if is_server:
                self.modbus.server_pulse_do(address=0, duration=pulse_sec, on_complete=_on_pusher_done)
            elif mode == "TCP":
                ip = self.modbus_ip.get()
                port = self.modbus_port.get()
                self.modbus.pulse_coil_tcp(ip, port, address=0, duration=pulse_sec, slave_id=slave, on_complete=_on_pusher_done)
            else:
                com = self.modbus_com.get()
                baud = self.modbus_baud.get()
                parity = self.modbus_parity.get()
                stopbits = self.modbus_stopbits.get()
                databits = self.modbus_databits.get()
                self.modbus.pulse_coil_rtu(com, baud, parity, stopbits, databits, address=0, duration=pulse_sec, slave_id=slave, on_complete=_on_pusher_done)
        except Exception as e:
            self.log_msg(f"ERROR saat memicu rejector: {e}")

    def trigger_pass_signal(self, box_no):
        """Memicu sinyal pulsa PASS di Modbus DO 6 (O6 / 00007) seketika tanpa pusher_delay (ver8.5)."""
        self.log_msg(f"-> Kardus No.{box_no} (PASS): Memicu sinyal PASS DO 6 seketika setelah judgement.")
        self._execute_pass_signal()

    def _execute_pass_signal(self):
        """Mengirim pulsa PASS Signal ke Modbus DO 6 (Coil 6 / 00007) sesuai durasi PASS Pulse (default 800 ms, tanpa delay)."""
        slave = self._safe_get_int_var(self.slave_id, default=1)
        try:
            pulse_sec = float(self.pass_pulse_var.get().strip()) / 1000.0
            if pulse_sec <= 0:
                pulse_sec = 0.8
        except Exception:
            pulse_sec = 0.8

        # Visual feedback langsung di GUI LED (DO 6 PASS Signal - Hijau)
        if hasattr(self, 'do_leds') and len(self.do_leds) >= 7:
            self.do_leds[6].config(bg="#16a34a")
            try:
                self.root.after(int(pulse_sec * 1000) if pulse_sec > 0.5 else 600, lambda: [
                    self.do_leds[6].config(bg="grey")
                ])
            except Exception:
                pass

        mode = self.modbus_mode.get()
        is_server = (mode == "TCP" and hasattr(self, 'modbus_role') and self.modbus_role.get().startswith("Server"))
        is_sim = self.check_is_simulation()
        tag_str = "[SIMULASI] " if is_sim else "[AKTUAL] "
        self.log_msg(f"-> {tag_str}PASS SIGNAL ({mode}{' Server' if is_server else ''})! Memicu Modbus DO 6 ({pulse_sec}s)...")

        def _on_pass_done(ok, msg):
            if not ok:
                self.log_msg(f"[PERINGATAN PASS SIGNAL] Gagal memicu Modbus DO 6 (O6)! ({msg})")

        try:
            if is_server:
                self.modbus.server_pulse_do(address=6, duration=pulse_sec, on_complete=_on_pass_done)
            elif mode == "TCP":
                ip = self.modbus_ip.get()
                port = self.modbus_port.get()
                self.modbus.pulse_coil_tcp(ip, port, address=6, duration=pulse_sec, slave_id=slave, on_complete=_on_pass_done)
            else:
                com = self.modbus_com.get()
                baud = self.modbus_baud.get()
                parity = self.modbus_parity.get()
                stopbits = self.modbus_stopbits.get()
                databits = self.modbus_databits.get()
                self.modbus.pulse_coil_rtu(com, baud, parity, stopbits, databits, address=6, duration=pulse_sec, slave_id=slave, on_complete=_on_pass_done)
        except Exception as e:
            self.log_msg(f"ERROR saat memicu PASS Signal (DO 6): {e}")

    def manual_test_pass_signal(self):
        """Tombol uji coba manual PASS Signal (DO 6 / O6 / 00007) langsung ke Modbus (ver8.5)."""
        mode = self.modbus_mode.get()
        slave = self._safe_get_int_var(self.slave_id, default=1)
        is_server = (mode == "TCP" and hasattr(self, 'modbus_role') and self.modbus_role.get().startswith("Server"))
        try:
            pulse_sec = float(self.pass_pulse_var.get().strip()) / 1000.0
            if pulse_sec <= 0:
                pulse_sec = 0.8
        except Exception:
            pulse_sec = 0.8
        self.log_msg(f"-> [TEST MANUAL] Menguji pulsa Coil Modbus (DO 6 PASS Signal, {pulse_sec}s) ke mode {mode}{' Server' if is_server else ''}...")

        if hasattr(self, 'do_leds') and len(self.do_leds) >= 7:
            self.do_leds[6].config(bg="#16a34a")
            try:
                self.root.after(int(pulse_sec * 1000) if pulse_sec > 0.5 else 600, lambda: self.do_leds[6].config(bg="grey"))
            except Exception:
                pass

        success = False
        msg = ""
        try:
            if is_server:
                if not self.modbus.is_tcp_server_running():
                    port = self.modbus_port.get()
                    ok_srv, msg_srv = self.modbus.start_tcp_server(port)
                    if not ok_srv:
                        messagebox.showerror("Gagal", f"Server Modbus gagal berjalan: {msg_srv}", parent=self.root)
                        return
                self.modbus.server_pulse_do(address=6, duration=pulse_sec)
                success = True
                msg = f"Pulsa Coil 6 (O6 / 00007 PASS Signal, {int(pulse_sec*1000)} ms) diset aktif di Server lokal port {self.modbus_port.get()}!"
            elif mode == "TCP":
                ip = self.modbus_ip.get()
                port = self.modbus_port.get()
                ok6, msg6 = self.modbus.write_coil_tcp(ip, port, address=6, value=True, slave_id=slave)
                def _turn_off_6():
                    time.sleep(pulse_sec)
                    self.modbus.write_coil_tcp(ip, port, address=6, value=False, slave_id=slave)
                threading.Thread(target=_turn_off_6, daemon=True).start()
                success = ok6
                msg = msg6 if not ok6 else f"Pulsa Coil 6 (O6 / 00007 PASS Signal, {int(pulse_sec*1000)} ms) berhasil dikirim!"
            else:
                com = self.modbus_com.get()
                baud = self.modbus_baud.get()
                parity = self.modbus_parity.get()
                stopbits = self.modbus_stopbits.get()
                databits = self.modbus_databits.get()
                ok6, msg6 = self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=6, value=True, slave_id=slave)
                def _turn_off_rtu_6():
                    time.sleep(pulse_sec)
                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=6, value=False, slave_id=slave)
                threading.Thread(target=_turn_off_rtu_6, daemon=True).start()
                success = ok6
                msg = msg6 if not ok6 else f"Pulsa Coil 6 (O6 / 00007 PASS Signal, {int(pulse_sec*1000)} ms) berhasil dikirim via RTU!"
        except Exception as e:
            success = False
            msg = str(e)

        if success:
            self.log_msg(f"   [OK] {msg}")
            messagebox.showinfo("Test PASS Signal (O6)", msg, parent=self.root)
        else:
            self.log_msg(f"   [GAGAL] {msg}")
            messagebox.showerror("Gagal Test PASS Signal (O6)", f"Gagal mengirim pulsa DO 6: {msg}", parent=self.root)

    def manual_test_rejector(self):
        """Tombol uji coba manual FAIL Signal (DO 0) langsung ke Modbus"""
        mode = self.modbus_mode.get()
        slave = self.slave_id.get()
        is_server = (mode == "TCP" and hasattr(self, 'modbus_role') and self.modbus_role.get().startswith("Server"))
        self.log_msg(f"-> [TEST MANUAL] Menguji pulsa Coil Modbus (DO 0 FAIL Signal) ke mode {mode}{' Server' if is_server else ''}...")

        # Visual feedback langsung di GUI LED (DO 0 saja)
        if hasattr(self, 'do_leds') and len(self.do_leds) >= 1:
            self.do_leds[0].config(bg="#ef4444")
            self.root.after(800, lambda: self.do_leds[0].config(bg="grey"))

        success = False
        msg = ""

        try:
            if is_server:
                self.modbus.server_pulse_do(address=0, duration=0.6)
                success = True
                msg = f"Pulsa Coil 0 (FAIL Signal) diset aktif di Server lokal port {self.modbus_port.get()}!"
            elif mode == "TCP":
                ip = self.modbus_ip.get()
                port = self.modbus_port.get()
                # Test tulis Coil 0 (FAIL Signal)
                ok0, msg0 = self.modbus.write_coil_tcp(ip, port, address=0, value=True, slave_id=slave)
                
                # Kembalikan ke OFF setelah jeda sebentar
                def _turn_off():
                    time.sleep(0.6)
                    self.modbus.write_coil_tcp(ip, port, address=0, value=False, slave_id=slave)
                threading.Thread(target=_turn_off, daemon=True).start()
                
                success = ok0
                msg = msg0 if not ok0 else "Pulsa Coil 0 (FAIL Signal) berhasil dikirim!"
            else:
                com = self.modbus_com.get()
                baud = self.modbus_baud.get()
                parity = self.modbus_parity.get()
                stopbits = self.modbus_stopbits.get()
                databits = self.modbus_databits.get()
                ok0, msg0 = self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=0, value=True, slave_id=slave)
                
                def _turn_off_rtu():
                    time.sleep(0.6)
                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=0, value=False, slave_id=slave)
                threading.Thread(target=_turn_off_rtu, daemon=True).start()

                success = ok0
                msg = msg0 if not ok0 else "Pulsa Coil 0 RTU berhasil dikirim!"

            if success:
                self.log_msg(f"[OK] Uji Modbus DO Berhasil: {msg}")
                messagebox.showinfo(
                    "Test FAIL Signal Berhasil",
                    f"{msg}\n\n"
                    "[CATATAN PENTING MODBUS]:\n"
                    "Status Coil 0 (FAIL Signal) telah aktif dan siap dibaca oleh PLC via TCPMDR."
                )
            else:
                self.log_msg(f"[GAGAL] Uji Modbus DO Gagal: {msg}")
                messagebox.showerror("Test FAIL Signal Gagal", f"Gagal mengirim sinyal ke Modbus:\n{msg}")

        except Exception as e:
            self.log_msg(f"[GAGAL] Kesalahan Uji Rejector: {e}")
            messagebox.showerror("Error", f"Terjadi kesalahan:\n{e}")

    def manual_test_alarm(self):
        """Tombol uji coba manual Fault Signal (DO 1)"""
        mode = self.modbus_mode.get()
        slave = self.slave_id.get()
        is_server = (mode == "TCP" and hasattr(self, 'modbus_role') and self.modbus_role.get().startswith("Server"))
        self.log_msg(f"-> [TEST MANUAL] Menguji pulsa Fault Signal (DO 1) ke mode {mode}{' Server' if is_server else ''}...")

        # Visual feedback di GUI
        if hasattr(self, 'do_leds') and len(self.do_leds) >= 2:
            self.do_leds[1].config(bg="#dc2626")
            self.root.after(1000, lambda: self.do_leds[1].config(bg="grey"))

        try:
            if is_server:
                self.modbus.server_pulse_do(address=1, duration=1.0)
            elif mode == "TCP":
                ip = self.modbus_ip.get()
                port = self.modbus_port.get()
                self.modbus.pulse_coil_tcp(ip, port, address=1, duration=1.0, slave_id=slave)
            else:
                com = self.modbus_com.get()
                baud = self.modbus_baud.get()
                parity = self.modbus_parity.get()
                stopbits = self.modbus_stopbits.get()
                databits = self.modbus_databits.get()
                self.modbus.pulse_coil_rtu(com, baud, parity, stopbits, databits, address=1, duration=1.0, slave_id=slave)

            self.log_msg("[OK] Pulsa Fault Signal (DO 1) berhasil dikirim (durasi 1.0 detik).")
            messagebox.showinfo("Test Fault Signal", "Sinyal pulsa Fault Signal (DO 1) berhasil dikirim ke Modbus!")
        except Exception as e:
            self.log_msg(f"[GAGAL] Error uji alarm: {e}")
            messagebox.showerror("Error", f"Gagal mengirim sinyal alarm:\n{e}")

    # ==========================================
    # 8. LIVE STATUS DASHBOARD
    # ==========================================
    
    def reset_stats(self):
        self.count_ok = 0
        self.count_ng = 0
        self.print_cycle = 1
        self.current_judgments = 0
        self.expected_total_judgments = getattr(self, 'total_valid_print_data', getattr(self, 'total_load_data', 0))
        self.stat_ok.set("0")
        self.stat_ng.set("0")
        self.stat_progress.set("0 %")
        if hasattr(self, 'lbl_batch_progress'):
            self.lbl_batch_progress.config(text=tr("lbl_batch_progress"))
        if hasattr(self, 'draw_progress_gauge'):
            self.draw_progress_gauge(0, getattr(self, 'total_load_data', 0), 0)

    def update_live_stats(self):
        def _upd():
            if getattr(self, 'print_cycle', 1) > 1 and getattr(self, 'expected_total_judgments', 0) > 0:
                target_total = self.expected_total_judgments
                processed = getattr(self, 'current_judgments', 0)
            else:
                target_total = getattr(self, 'total_valid_print_data', self.total_load_data)
                processed = self.count_ok + self.count_ng
            total = target_total if target_total > 0 else 1
            percent = min(100, int((processed / total) * 100)) if target_total > 0 else 0
            self.stat_ok.set(str(self.count_ok))
            self.stat_ng.set(str(self.count_ng))
            self.stat_progress.set(f"{percent} %")
            if hasattr(self, 'lbl_batch_progress'):
                if getattr(self, 'print_cycle', 1) > 1:
                    self.lbl_batch_progress.config(text=f"{tr('lbl_batch_progress')} (Reprint #{self.print_cycle - 1})")
                else:
                    self.lbl_batch_progress.config(text=tr("lbl_batch_progress"))
            if hasattr(self, 'draw_progress_gauge'):
                self.draw_progress_gauge(processed, target_total, percent)
        if threading.current_thread() is threading.main_thread():
            _upd()
        else:
            self.root.after(0, _upd)
        
    #=========================
    # 9. MODBUS AREA
    #=========================
    def on_modbus_mode_change(self, event):
        """ Logika untuk mengganti tampilan setting Modbus (TCP vs RTU) """
        for widget in self.modbus_settings_container.winfo_children():
            widget.destroy()

        mode = self.modbus_mode.get()
        
        if mode == "TCP":
            f = ttk.Frame(self.modbus_settings_container)
            f.pack(fill=tk.X)
            ttk.Label(f, text=tr("lbl_modbus_ip")).pack(side=tk.LEFT)
            ttk.Entry(f, textvariable=self.modbus_ip, width=15).pack(side=tk.LEFT, padx=5)
            ttk.Label(f, text=tr("lbl_port")).pack(side=tk.LEFT)
            ttk.Entry(f, textvariable=self.modbus_port, width=7).pack(side=tk.LEFT, padx=5)
            ttk.Button(f, text=tr("btn_test_modbus_tcp"), command=self.test_modbus_connection).pack(side=tk.LEFT, padx=10)
        
        else: # MODE RTU (SERIAL SETTINGS)
            # Frame utama Serial Settings
            s_frame = ttk.LabelFrame(self.modbus_settings_container, text=tr("lbl_serial_settings"), padding="10")
            s_frame.pack(fill=tk.X, pady=5)

            # Baris 1: COM Port
            ttk.Combobox(s_frame, textvariable=self.modbus_com, 
                         values=["COM1", "COM2", "COM3", "COM4", "COM5"], width=40).grid(row=0, column=0, columnspan=3, sticky=tk.W, pady=5)

            # Baris 2: Baudrate & Mode
            ttk.Combobox(s_frame, textvariable=self.modbus_baud, 
                         values=["4800", "9600", "19200", "38400", "115200"], width=15).grid(row=1, column=0, sticky=tk.W, pady=2)
            
            m_frame = ttk.LabelFrame(s_frame, text=tr("lbl_serial_mode"))
            m_frame.grid(row=1, column=1, rowspan=2, padx=10, sticky=tk.NW)
            ttk.Radiobutton(m_frame, text="RTU", variable=self.modbus_serial_mode, value="RTU").pack(side=tk.LEFT, padx=5)
            ttk.Radiobutton(m_frame, text="ASCII", variable=self.modbus_serial_mode, value="ASCII").pack(side=tk.LEFT, padx=5)

            # Baris 3: Data Bits
            ttk.Combobox(s_frame, textvariable=self.modbus_databits, 
                         values=["7", "8"], width=15).grid(row=2, column=0, sticky=tk.W, pady=2)

            # Baris 4: Parity
            ttk.Combobox(s_frame, textvariable=self.modbus_parity, 
                         values=["None", "Even", "Odd", "Mark", "Space"], width=15).grid(row=3, column=0, sticky=tk.W, pady=2)

            # Baris 5: Stop Bits & Button
            ttk.Combobox(s_frame, textvariable=self.modbus_stopbits, 
                         values=["1", "1.5", "2"], width=15).grid(row=4, column=0, sticky=tk.W, pady=2)
            
            ttk.Button(s_frame, text=tr("btn_test_modbus_rtu"), command=self.test_modbus_rtu).grid(row=4, column=1, padx=10, sticky=tk.E)

    def test_modbus_connection(self):
        """Mencoba koneksi ke Modbus Slave Simulator atau status Modbus Server secara non-blocking"""
        ip = self.modbus_ip.get().strip()
        port = self.modbus_port.get().strip()
        slave = self.slave_id.get()
        is_server = (hasattr(self, 'modbus_role') and self.modbus_role.get().startswith("Server"))
        if is_server:
            if self.modbus.is_tcp_server_running():
                self.log_msg(f"[MODBUS SERVER] Server Opsi B AKTIF di port {port}. Siap dihubungi PLC via TCPMDR/W.")
                messagebox.showinfo("Modbus TCP Server (Opsi B)",
                                    f"Modbus TCP Server lokal sudah AKTIF di port {port}.\n\n"
                                    f"PLC Haiwell dapat langsung terhubung ke IP PC ini via TCPMDR & TCPMDW.")
            else:
                ok, msg = self.modbus.start_tcp_server(host='0.0.0.0', port=port)
                if ok:
                    self.log_msg(f"[MODBUS SERVER] {msg}")
                    messagebox.showinfo("Modbus TCP Server (Opsi B)",
                                        f"Modbus TCP Server Opsi B BERHASIL diaktifkan di port {port}!\n\n"
                                        f"PLC Haiwell siap terhubung ke IP PC ini via TCPMDR (Read DO) & TCPMDW (Write DI).")
                else:
                    self.log_msg(f"[MODBUS SERVER ERROR] {msg}")
                    messagebox.showerror("Modbus TCP Server Error", f"Gagal menjalankan Server Modbus TCP di port {port}:\n{msg}")
            return

        self.log_msg(f"Mencoba koneksi Modbus ke {ip}:{port}...")
        def _worker_mb():
            success, msg = self.modbus.test_tcp(ip, port, slave)
            def _on_done():
                if success:
                    self.log_msg(f"Modbus Berhasil! {msg}")
                    messagebox.showinfo("Modbus Success", msg, parent=self.root)
                else:
                    self.log_msg(msg)
                    messagebox.showerror("Modbus Error", msg, parent=self.root)
            try:
                self.root.after(0, _on_done)
            except Exception:
                pass
        threading.Thread(target=_worker_mb, daemon=True).start()
            
    def test_modbus_rtu(self):
        """Mencoba koneksi RTU secara non-blocking di worker thread (S2)"""
        com = self.modbus_com.get()
        baud = self.modbus_baud.get()
        parity = self.modbus_parity.get()
        stopbits = self.modbus_stopbits.get()
        databits = self.modbus_databits.get()
        slave = self.slave_id.get()
        self.log_msg(f"Mencoba koneksi RTU via {com}...")
        def _worker_rtu():
            success, msg = self.modbus.test_rtu(com, baud, parity, stopbits, databits, slave)
            def _on_done():
                if success:
                    self.log_msg(f"RTU OK! {msg}")
                    messagebox.showinfo("RTU OK", msg, parent=self.root)
                else:
                    self.log_msg(msg)
                    messagebox.showerror("RTU Error", msg, parent=self.root)
            try:
                self.root.after(0, _on_done)
            except Exception:
                pass
        threading.Thread(target=_worker_rtu, daemon=True).start()
               
#------------------- modbus DI DO & INTERLOCK
    def evaluate_conveyor_permissive(self):
        """
        Menentukan apakah konveyor diizinkan berjalan (Permissive Run DO 4).
        """
        # Dalam mode simulasi, interlock hardware tidak berlaku sama sekali
        if self.check_is_simulation():
            return getattr(self, 'is_printing', False) and not getattr(self, 'pause_requested', False) and not getattr(self, 'stop_requested', False)

        if not getattr(self, 'is_printing', False):
            return False
        if getattr(self, 'pause_requested', False) or getattr(self, 'stop_requested', False):
            return False
        if getattr(self, 'interlock_alarm_active', False):
            return False
        if getattr(self, 'modbus_alarm_active', False):
            return False
        if getattr(self, 'cascade_warning_active', False):
            return False
        if hasattr(self, '_active_alarm_dialogs') and self._active_alarm_dialogs:
            return False
        if not getattr(self, 'printer_connected', False):
            return False
        if not (getattr(self, 'is_listening1', False) or getattr(self, 'is_listening2', False)):
            return False
        return True

    def _sync_conveyor_permissive(self):
        """Menulis status sinyal interlock (DO 1 Fault, DO 2 Pause, DO 3 Good, DO 5 3x FAILED) ke Modbus secara asynchronous"""
        desired = self.evaluate_conveyor_permissive()
        self._last_conveyor_permissive = desired
        if desired:
            self._conveyor_permissive_start_time = time.time()
        else:
            self._conveyor_permissive_start_time = 0

        mode = self.modbus_mode.get() if hasattr(self, 'modbus_mode') else "TCP"
        slave = self.slave_id.get() if hasattr(self, 'slave_id') else 1
        is_server = (mode == "TCP" and hasattr(self, 'modbus_role') and self.modbus_role.get().startswith("Server"))

        is_ng3x = bool(
            getattr(self, 'cascade_warning_active', False) or
            getattr(self, 'consecutive_ng_count', 0) >= 3
        )

        if self.check_is_simulation():
            is_fault = bool(
                getattr(self, 'interlock_alarm_active', False)
            )
            is_paused = bool(
                getattr(self, 'pause_requested', False) or
                getattr(self, 'interlock_alarm_active', False) or
                getattr(self, 'active_sys_status', '') in ('PAUSED', 'DIJEDA', 'ALARM')
            )
            is_good = bool(not is_fault and not is_ng3x and not is_paused and desired)
        else:
            is_sim = False
            try:
                is_sim = bool(self.is_simulation.get())
            except Exception:
                is_sim = getattr(self, '_mb_cfg_snapshot', {}).get("is_simulation", False)

            hw_disconnected = (not is_sim) and (
                not getattr(self, 'printer_connected', False) or
                not (getattr(self, 'is_listening1', False) or getattr(self, 'is_listening2', False))
            )

            is_fault = bool(
                getattr(self, 'modbus_alarm_active', False) or
                getattr(self, 'interlock_alarm_active', False) or
                getattr(self, '_conveyor_feedback_alarm_active', False) or
                hw_disconnected
            )
            is_paused = bool(
                getattr(self, 'pause_requested', False) or
                getattr(self, 'is_paused', False) or
                getattr(self, 'interlock_alarm_active', False) or
                getattr(self, 'active_sys_status', '') in ('PAUSED', 'DIJEDA', 'ALARM')
            )
            is_good = bool(
                not is_fault and not is_ng3x and not is_paused and desired
            )

        def _do_write():
            try:
                if is_server:
                    self.modbus.server_set_coil(1, is_fault)
                    self.modbus.server_set_coil(2, is_paused)
                    self.modbus.server_set_coil(3, is_good)
                    self.modbus.server_set_coil(5, is_ng3x)
                elif mode == "TCP":
                    ip = self.modbus_ip.get().strip()
                    port = self.modbus_port.get().strip()
                    self.modbus.write_coil_tcp(ip, port, address=1, value=is_fault, slave_id=slave)
                    self.modbus.write_coil_tcp(ip, port, address=2, value=is_paused, slave_id=slave)
                    self.modbus.write_coil_tcp(ip, port, address=3, value=is_good, slave_id=slave)
                    self.modbus.write_coil_tcp(ip, port, address=5, value=is_ng3x, slave_id=slave)
                else:
                    com = self.modbus_com.get().strip()
                    baud = self.modbus_baud.get().strip()
                    parity = self.modbus_parity.get().strip()
                    stopbits = self.modbus_stopbits.get().strip()
                    databits = self.modbus_databits.get().strip()
                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=1, value=is_fault, slave_id=slave)
                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=2, value=is_paused, slave_id=slave)
                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=3, value=is_good, slave_id=slave)
                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=5, value=is_ng3x, slave_id=slave)
                try:
                    self.log_msg(f"-> [INTERLOCK MODBUS] Sinyal Diperbarui (Fault={int(is_fault)}, Pause={int(is_paused)}, Good={int(is_good)}, 3xFAILED={int(is_ng3x)})")
                except Exception:
                    pass
            except Exception:
                pass

        threading.Thread(target=_do_write, daemon=True).start()

    def toggle_io_monitoring(self):
        """Aktifkan/Matikan pemantauan I/O"""
        if not hasattr(self, 'is_io_running'): self.is_io_running = False
        
        mode = self.modbus_mode.get() if hasattr(self, 'modbus_mode') else "TCP"
        role = self.modbus_role.get() if hasattr(self, 'modbus_role') else "Server"
        is_server = (mode == "TCP" and role.startswith("Server"))
        slave = self.slave_id.get() if hasattr(self, 'slave_id') else 1
        port = self.modbus_port.get().strip() if hasattr(self, 'modbus_port') else "502"
        ip = self.modbus_ip.get().strip() if hasattr(self, 'modbus_ip') else "127.0.0.1"
        com = self.modbus_com.get().strip() if hasattr(self, 'modbus_com') else "COM1"
        baud = self.modbus_baud.get().strip() if hasattr(self, 'modbus_baud') else "9600"
        parity = self.modbus_parity.get().strip() if hasattr(self, 'modbus_parity') else "Even"
        stopbits = self.modbus_stopbits.get().strip() if hasattr(self, 'modbus_stopbits') else "1"
        databits = self.modbus_databits.get().strip() if hasattr(self, 'modbus_databits') else "8"
        is_sim = bool(self.is_simulation.get()) if hasattr(self, 'is_simulation') else False

        if not self.is_io_running:
            if is_server:
                ok, msg = self.modbus.start_tcp_server(host='0.0.0.0', port=port)
                if not ok:
                    self.log_msg(f"[MODBUS SERVER ERROR] {msg}")
                    messagebox.showerror("Error Modbus TCP Server", f"Gagal menjalankan server Modbus TCP di port {port}:\n{msg}")
                    return
                self.log_msg(f"[MODBUS SERVER] {msg} (Siap menerima koneksi PLC)")

            cfg_snapshot = {
                "mode": mode,
                "role": role,
                "slave": slave,
                "ip": ip,
                "port": port,
                "com": com,
                "baud": baud,
                "parity": parity,
                "stopbits": stopbits,
                "databits": databits,
                "is_simulation": is_sim,
            }
            self._mb_cfg_snapshot = cfg_snapshot

            self._manual_disconnect_modbus = False
            self.is_io_running = True
            self.btn_io_connect.config(text=tr("btn_stop_io"))
            threading.Thread(target=self.io_monitor_loop, args=(cfg_snapshot,), daemon=True).start()
        else:
            self._manual_disconnect_modbus = True
            self.is_io_running = False
            self.btn_io_connect.config(text=tr("btn_start_io"))
            # Matikan izin jalan konveyor saat I/O dimatikan
            self._last_conveyor_permissive = False
            try:
                if is_server:
                    for c_idx in range(6):
                        self.modbus.server_set_coil(c_idx, False)
                    self.modbus.stop_tcp_server()
                elif mode == "TCP":
                    for c_idx in (1, 2, 3, 4, 5):
                        self.modbus.write_coil_tcp(ip, port, address=c_idx, value=False, slave_id=slave)
                else:
                    for c_idx in (1, 2, 3, 4, 5):
                        self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=c_idx, value=False, slave_id=slave)
            except Exception:
                pass
            # Tutup koneksi persistent Modbus agar port dilepas
            self.modbus.close_all()
            self.modbus_connected = False
            self.modbus_alarm_active = False
            self._dismiss_alarm_popup("modbus")
            self.update_hardware_indicators()

    def io_monitor_loop(self, cfg_snapshot=None):
        """Looping I/O yang meminta data bersih dari modbus_io.py (Thread-safe snapshot - S1)"""
        if not cfg_snapshot:
            cfg_snapshot = getattr(self, '_mb_cfg_snapshot', {})
        
        mode = cfg_snapshot.get("mode", "TCP")
        role = cfg_snapshot.get("role", "Server")
        slave = cfg_snapshot.get("slave", 1)
        ip = cfg_snapshot.get("ip", "127.0.0.1")
        port = cfg_snapshot.get("port", "502")
        com = cfg_snapshot.get("com", "COM1")
        baud = cfg_snapshot.get("baud", "9600")
        parity = cfg_snapshot.get("parity", "Even")
        stopbits = cfg_snapshot.get("stopbits", "1")
        databits = cfg_snapshot.get("databits", "8")
        is_server = (mode == "TCP" and role.startswith("Server"))
        self.log_msg(f"Monitoring I/O started ({mode}{' Server (Opsi B)' if is_server else ''})...")
        
        while self.is_io_running:
            try:
                if is_server:
                    # OPSI B: PC adalah Modbus TCP Server
                    if not self.modbus.is_tcp_server_running():
                        self.modbus.start_tcp_server(host='0.0.0.0', port=port)

                    # 1. Update Heartbeat Watchdog (DO 4 - Life-Bit toggle tiap 500ms)
                    now = time.time()
                    if now - getattr(self, '_last_heartbeat_time', 0) >= 0.5:
                        self._last_heartbeat_time = now
                        self._heartbeat_state = not getattr(self, '_heartbeat_state', False)
                        self.modbus.server_set_coil(4, self._heartbeat_state)

                    # 2. Sinkronisasi status sinyal DO 1 (Fault), DO 2 (Pause), DO 3 (Good), DO 5 (3x FAILED)
                    desired_perm = self.evaluate_conveyor_permissive()
                    is_sim = False
                    try:
                        is_sim = bool(self.is_simulation.get())
                    except Exception:
                        is_sim = getattr(self, '_mb_cfg_snapshot', {}).get("is_simulation", False)

                    hw_disconnected = (not is_sim) and (
                        not getattr(self, 'printer_connected', False) or
                        not (getattr(self, 'is_listening1', False) or getattr(self, 'is_listening2', False))
                    )

                    is_ng3x = bool(
                        getattr(self, 'cascade_warning_active', False) or
                        getattr(self, 'consecutive_ng_count', 0) >= 3
                    )
                    is_fault = bool(
                        getattr(self, 'modbus_alarm_active', False) or
                        getattr(self, 'interlock_alarm_active', False) or
                        hw_disconnected
                    )
                    is_paused = bool(
                        getattr(self, 'pause_requested', False) or
                        getattr(self, 'is_paused', False) or
                        getattr(self, 'interlock_alarm_active', False) or
                        getattr(self, 'active_sys_status', '') in ('PAUSED', 'DIJEDA', 'ALARM')
                    )
                    is_good = bool(
                        not is_fault and not is_ng3x and not is_paused and desired_perm
                    )

                    if not self.modbus.is_coil_pulsing(1):
                        self.modbus.server_set_coil(1, is_fault)

                    self.modbus.server_set_coil(2, is_paused)
                    self.modbus.server_set_coil(3, is_good)
                    self.modbus.server_set_coil(5, is_ng3x)

                    # 3. Baca DI 0..5 dari coils 10..15 (yang ditulis oleh Haiwell TCPMDW)
                    ok_di, di_bits, err = self.modbus.server_get_di_coils(start_address=10, count=6)
                    if ok_di:
                        do_bits = [self.modbus.server_get_coil(i) for i in range(7)]
                    else:
                        do_bits = [False] * 7
                    # ver9.1: Di mode Server, cek apakah PLC benar-benar aktif mengirim polling (anti 'palsu hijau')
                    plc_timeout = float(getattr(self, '_modbus_server_plc_timeout', 5.0) or 5.0)
                    plc_active = True if is_sim else self.modbus.is_plc_client_active(timeout_sec=plc_timeout)
                    success = bool(ok_di and plc_active)
                    if ok_di and not plc_active:
                        err = f"Tidak ada aktivitas polling dari PLC ke Modbus TCP Server > {plc_timeout:.0f} dtk."
                elif mode == "TCP":
                    success, di_bits, do_bits, err = self.modbus.read_io_tcp(
                        ip, port, slave, di_count=6, do_count=7
                    )
                else:
                    success, di_bits, do_bits, err = self.modbus.read_io_rtu(
                        com, baud, parity, stopbits, databits, slave, di_count=6, do_count=7
                    )
                    
                if success:
                    was_mb_alarm = getattr(self, 'modbus_alarm_active', False)
                    self.modbus_connected = True
                    self._modbus_ever_connected = True
                    self.modbus_fail_count = 0
                    if was_mb_alarm:
                        self.modbus_alarm_active = False
                        self.log_msg("[MODBUS] Komunikasi PLC / Modbus I/O pulih kembali normal.")
                        self.schedule_gui_callback(lambda: self._dismiss_alarm_popup("modbus"))
                        if getattr(self, '_interlock_caused_by_modbus_disconnect', False):
                            self._interlock_caused_by_modbus_disconnect = False
                            is_estop_now = bool(di_bits[3]) if len(di_bits) > 3 else False
                            if not is_estop_now:
                                self.interlock_alarm_active = False
                                def _restore_after_mb_ok():
                                    if not getattr(self, 'is_printing', False):
                                        if getattr(self, 'active_sys_status', '') == "ALARM":
                                            self.set_system_status("READY")
                                        self._restore_print_buttons()
                                    else:
                                        self._sync_pause_button_ui()
                                    self._sync_conveyor_permissive()
                                self.schedule_gui_callback(_restore_after_mb_ok)
                    elif hasattr(self, '_active_alarm_dialogs') and "modbus" in self._active_alarm_dialogs:
                        self.schedule_gui_callback(lambda: self._dismiss_alarm_popup("modbus"))
                    self.schedule_gui_callback(self.update_hardware_indicators)

                    # Update LED di GUI (Harus via main thread / root.after)
                    try:
                        self.root.after(0, lambda d=di_bits, o=do_bits: self.update_led_ui(d, o))
                    except Exception:
                        pass

                    # Jika dalam mode Client / RTU, kirim DO 1..5 ke remote Slave
                    if not is_server:
                        # 1. Heartbeat Watchdog (DO 4 - Life-Bit berkedip tiap 500ms)
                        now = time.time()
                        if now - getattr(self, '_last_heartbeat_time', 0) >= 0.5:
                            self._last_heartbeat_time = now
                            self._heartbeat_state = not getattr(self, '_heartbeat_state', False)
                            try:
                                if mode == "TCP":
                                    self.modbus.write_coil_tcp(ip, port, address=4, value=self._heartbeat_state, slave_id=slave)
                                else:
                                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=4, value=self._heartbeat_state, slave_id=slave)
                            except Exception:
                                pass

                        # 2. Status Sinyal DO 1 (Fault), DO 2 (Pause), DO 3 (Good), DO 5 (3x FAILED)
                        desired_perm = self.evaluate_conveyor_permissive()
                        is_sim_cl = self.check_is_simulation()
                        hw_disc_cl = (not is_sim_cl) and (
                            not getattr(self, 'printer_connected', False) or
                            not (getattr(self, 'is_listening1', False) or getattr(self, 'is_listening2', False))
                        )
                        is_ng3x = bool(
                            getattr(self, 'cascade_warning_active', False) or
                            getattr(self, 'consecutive_ng_count', 0) >= 3
                        )
                        is_fault = bool(
                            getattr(self, 'modbus_alarm_active', False) or
                            getattr(self, 'interlock_alarm_active', False) or
                            hw_disc_cl
                        )
                        is_paused = bool(
                            getattr(self, 'pause_requested', False) or
                            getattr(self, 'is_paused', False) or
                            getattr(self, 'interlock_alarm_active', False) or
                            getattr(self, 'active_sys_status', '') in ('PAUSED', 'DIJEDA', 'ALARM')
                        )
                        is_good = bool(
                            not is_fault and not is_ng3x and not is_paused and desired_perm
                        )

                        if is_fault != getattr(self, '_last_fault_signal', None):
                            self._last_fault_signal = is_fault
                            try:
                                if mode == "TCP":
                                    self.modbus.write_coil_tcp(ip, port, address=1, value=is_fault, slave_id=slave)
                                else:
                                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=1, value=is_fault, slave_id=slave)
                            except Exception:
                                pass

                        if is_ng3x != getattr(self, '_last_ng3x_signal', None):
                            self._last_ng3x_signal = is_ng3x
                            try:
                                if mode == "TCP":
                                    self.modbus.write_coil_tcp(ip, port, address=5, value=is_ng3x, slave_id=slave)
                                else:
                                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=5, value=is_ng3x, slave_id=slave)
                            except Exception:
                                pass

                        if is_paused != getattr(self, '_last_pause_signal', None):
                            self._last_pause_signal = is_paused
                            try:
                                if mode == "TCP":
                                    self.modbus.write_coil_tcp(ip, port, address=2, value=is_paused, slave_id=slave)
                                else:
                                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=2, value=is_paused, slave_id=slave)
                            except Exception:
                                pass

                        if is_good != getattr(self, '_last_good_signal', None):
                            self._last_good_signal = is_good
                            try:
                                if mode == "TCP":
                                    self.modbus.write_coil_tcp(ip, port, address=3, value=is_good, slave_id=slave)
                                else:
                                    self.modbus.write_coil_rtu(com, baud, parity, stopbits, databits, address=3, value=is_good, slave_id=slave)
                            except Exception:
                                pass

                    # 3. Analisis Trailing Edge Sensor Scanner & Interlock Safety
                    self._process_di_signals(di_bits)
                else:
                    self.modbus_fail_count += 1
                    if self.modbus_fail_count >= 3:
                        was_connected = getattr(self, 'modbus_connected', False)
                        self.modbus_connected = False
                        self.schedule_gui_callback(self.update_hardware_indicators)
                        is_sim_fail = bool(cfg_snapshot.get('is_simulation', False))
                        if not is_sim_fail and not getattr(self, '_manual_disconnect_modbus', False):
                            # Fail-Safe (ver9.1): Respon setara Hardware Disconnect (Printer/Scanner)
                            if getattr(self, 'is_printing', False) and not getattr(self, 'panel_bypass_mode', False):
                                if not getattr(self, 'modbus_alarm_active', False):
                                    self.modbus_alarm_active = True
                                    self.interlock_alarm_active = True
                                    self._interlock_caused_by_modbus_disconnect = True
                                    self.pause_requested = True
                                    self._clear_pending_dual_scan()
                                    self.log_msg(f"[ALARM KRITIS MODBUS] Komunikasi PLC / Modbus I/O terputus {self.modbus_fail_count}x berturut-turut ({err})! Batch otomatis di-PAUSE & Konveyor STOP (Fail-Safe).")
                                    self.schedule_gui_callback(self._sync_pause_button_ui)
                                    self.schedule_gui_callback(self._sync_conveyor_permissive)
                                    self.schedule_gui_callback(lambda: self.show_hardware_alarm_popup("modbus"))
                            elif was_connected or getattr(self, '_modbus_ever_connected', False):
                                if not getattr(self, 'modbus_alarm_active', False):
                                    self.modbus_alarm_active = True
                                    self.log_msg(f"[ALARM MODBUS] Koneksi ke PLC / Modbus I/O Terputus! ({err})")
                                    self.schedule_gui_callback(lambda: self.show_hardware_alarm_popup("modbus"))
                    print(f"[MODBUS] {err}")
            except Exception as e:
                print(f"[MODBUS LOOP EXCEPTION] {e}")
                
            time.sleep(0.08) # Polling presisi tinggi untuk deteksi transisi sensor

    def _process_di_signals(self, di_bits):
        """Memproses sinyal digital input (Sensor Scanner, Safety Interlock, Conveyor Feedback, Bypass Panel, Debounce)"""
        # 1. Pengecekan Mode Bypass / Manual Panel PLC (DI 5)
        is_bypass = False
        if len(di_bits) > 5:
            is_bypass_active = bool(di_bits[5])
            prev_bypass = getattr(self, 'panel_bypass_mode', False)
            if is_bypass_active != prev_bypass:
                self.panel_bypass_mode = is_bypass_active
                if is_bypass_active:
                    self.log_msg("[PANEL FISIK PLC] Mode BYPASS / MANUAL AKTIF di panel! Interlock software dilepas.")
                else:
                    self.log_msg("-> [PANEL FISIK PLC] Mode AUTO aktif kembali di panel. Interlock software kembali aktif.")
            is_bypass = self.panel_bypass_mode

        # 2. Pengecekan Interlock Safety / Emergency Stop (DI 3)
        # Logika I/O: 1 = E-Stop Aktif (Emergency), 0 = Normal (Standby / Release)
        is_estop_active = bool(di_bits[3]) if len(di_bits) > 3 else False
        if is_estop_active and not is_bypass:
            if not getattr(self, 'interlock_alarm_active', False):
                self.interlock_alarm_active = True
                if getattr(self, 'is_printing', False):
                    self.log_msg("[ALARM INTERLOCK] E-Stop Aktif / Tekanan Angin Drop (DI 3 ON)! Batch di-PAUSE otomatis & Konveyor STOP.")
                    self.pause_requested = True
                    self._clear_pending_dual_scan()
                    self._sync_pause_button_ui()
                else:
                    self.log_msg("[ALARM INTERLOCK] E-Stop Aktif (DI 3 ON)! Status sistem ALARM & Tombol Mulai Cetak dikunci.")
                    self.set_system_status("ALARM")
                    if hasattr(self, 'btn_batch_print'):
                        self.btn_batch_print.config(state="disabled")
                self._sync_conveyor_permissive()
        elif not is_estop_active and getattr(self, 'interlock_alarm_active', False):
            self.interlock_alarm_active = False
            self.log_msg("[INTERLOCK PULIH] E-Stop kembali normal / Release (DI 3 OFF).")
            if not getattr(self, 'is_printing', False):
                if getattr(self, 'active_sys_status', '') == "ALARM":
                    self.set_system_status("READY")
                self._restore_print_buttons()
            else:
                self._sync_pause_button_ui()
            self._sync_conveyor_permissive()

        # 3. Pengecekan Stop Signal Fisik Panel PLC (DI 4)
        # Ketika operator menekan tombol STOP fisik pada panel PLC (DI 4 = 1 / HIGH) -> sistem di app PAUSE
        if len(di_bits) > 4:
            is_stop_btn_active = bool(di_bits[4])
            prev_stop_btn = getattr(self, 'last_stop_btn_state', False)
            if is_stop_btn_active and not prev_stop_btn:
                # Rising edge: tombol stop baru saja ditekan
                if getattr(self, 'is_printing', False):
                    if not getattr(self, 'pause_requested', False):
                        self.pause_requested = True
                        self._clear_pending_dual_scan()
                        self.log_msg("-> [PANEL FISIK PLC] Tombol STOP ditekan (DI 4 ON)! Sistem di-PAUSE otomatis & Konveyor STOP.")
                        self._sync_pause_button_ui()
                        self._sync_conveyor_permissive()
                    else:
                        self.log_msg("-> [PANEL FISIK PLC] Tombol STOP ditekan (Sistem sudah dalam kondisi PAUSE).")
                else:
                    self.log_msg("-> [PANEL FISIK PLC] Tombol STOP panel ditekan saat Standby (DI 4 ON). Tombol Mulai Cetak dikunci.")
                    if hasattr(self, 'btn_batch_print'):
                        self.btn_batch_print.config(state="disabled")
            elif not is_stop_btn_active and prev_stop_btn:
                # Falling edge: tombol stop dilepas
                if not getattr(self, 'is_printing', False) and not getattr(self, 'interlock_alarm_active', False):
                    self._restore_print_buttons()
            self.last_stop_btn_state = is_stop_btn_active

        # Dalam mode simulasi, abaikan trigger sensor fisik lintasan konveyor (DI 0, 1, 2)
        if self.check_is_simulation():
            return

        # 4. Deteksi Trailing Edge Sensor Scanner (DI 1: True -> False / "Sudah tidak terdeteksi")
        # Menandakan ekor kardus 60 cm baru saja lepas dari area scanner
        curr_scanner_sensor = di_bits[1]
        prev_scanner_sensor = getattr(self, 'last_scanner_sensor_state', False)
        now = time.time()

        # Deteksi transisi falling edge dengan debounce filter (min 200 ms)
        if prev_scanner_sensor and not curr_scanner_sensor:
            if (now - getattr(self, 'last_sensor_fall_time', 0)) > 0.2:
                self.last_sensor_fall_time = now
                self.log_msg("-> [SENSOR SCANNER] Ekor kardus lepas dari area scanner (sudah tidak terdeteksi).")

                # Watchdog Scanner (T2) dengan Interlock Scanner (ver8.5): Hanya aktif saat status RUNNING
                can_accept_wd, _ = self.is_accepting_qc_scan()
                if can_accept_wd and self.waiting_queue:
                    s1 = self.current_box_scans.get("side1")
                    s2 = self.current_box_scans.get("side2")
                    if s1 is None and s2 is None:
                        self.log_msg("[SCANNER WATCHDOG] Kardus terdeteksi lewat tapi kedua scanner TIDAK membaca barcode (No Read). Menilai FAIL otomatis.")
                        try:
                            self.root.after(0, lambda: self.simulate_judge(is_ok=False, side1_val="(No Read)", side2_val="(No Read)"))
                        except Exception as ex_w:
                            print(f"Error scanner watchdog simulate judge: {ex_w}")

        self.last_scanner_sensor_state = curr_scanner_sensor

    def update_led_ui(self, di_bits, do_bits):
        """Mengubah warna kotak LED di GUI berdasarkan status bit"""
        # DI LED (Discrete Inputs)
        for i in range(min(len(self.di_leds), len(di_bits))):
            if i == 5:
                # Bypass / Manual Mode: High=Kuning, Low=Abu-abu
                color = "#f59e0b" if di_bits[i] else "grey"
            elif i == 3:
                # Emergency: High (1) = Merah (E-Stop Aktif/Tertekan), Low (0) = Abu-abu (Standby/Normal)
                color = "#ef4444" if di_bits[i] else "grey"
            elif i == 4:
                # Stop Signal: High=Merah (Stop Ditekan), Low=Abu-abu (Standby/Normal)
                color = "#ef4444" if di_bits[i] else "grey"
            else:
                # Sensor: High=Hijau, Low=Abu-abu
                color = "#00ff00" if di_bits[i] else "grey"
            self.di_leds[i].config(bg=color)

        # DO LED (Coils)
        do_colors = [
            "#ef4444", # DO 0: FAILED Signal (Merah)
            "#dc2626", # DO 1: Fault Signal (Merah Tua)
            "#f59e0b", # DO 2: Pause Signal (Amber / Kuning)
            "#10b981", # DO 3: Good Signal (Hijau)
            "#ffcc00", # DO 4: Heartbeat Server/PC (Kuning Emas)
            "#ea580c", # DO 5: 3x FAILED Signal (Oranye Alarm)
            "#16a34a", # DO 6: PASS Signal (Hijau Terang - ver8.5)
        ]
        for i in range(min(len(self.do_leds), len(do_bits))):
            c_on = do_colors[i] if i < len(do_colors) else "#ffcc00"
            color = c_on if do_bits[i] else "grey"
            self.do_leds[i].config(bg=color)
    
    # ==================
    # WEB ANALITIK
    # ==================
    def open_web_analytics(self):
        """ Menjalankan Flask Server lewat modul terpisah """
        if not hasattr(self, 'flask_instance'):
            self.start_api_server()
            self.root.after(1500, lambda: [
                self.log_msg("Membuka Dashboard Analitik."),
                webbrowser.open("http://127.0.0.1:5022")
            ])
            return

        self.log_msg("Membuka Dashboard Analitik.")
        webbrowser.open("http://127.0.0.1:5022")

    # ==========================================
    # 6. EMBEDDED WEB ANALYTICS SERVER (PORT 5022)
    # ==========================================
    def start_api_server(self):
        """Menjalankan Embedded Web Analytics Server (Port 5022) di background thread"""
        try:
            if not hasattr(self, 'flask_instance'):
                self.flask_instance = AnalyticsServer(
                    history_log_file=self.history_log_file,
                    app_status_callback=self.get_system_status_dict,
                    work_order_callback=None
                )
                self.flask_thread = threading.Thread(
                    target=lambda: self.flask_instance.run(port=5022),
                    daemon=True
                )
                self.flask_thread.start()
                self.log_msg("[API SERVER] Embedded REST API & Analytics Server berjalan di http://0.0.0.0:5022")
        except Exception as e:
            self.log_msg(f"[API SERVER WARNING] Inisialisasi API server: {e}")

    def get_system_status_dict(self):
        """Data telemetri mesin real-time yang disajikan untuk Sistem Utama & Web Analytics via GET /api/v1/status"""
        try:
            is_sim = self.check_is_simulation()
            cycle_now = getattr(self, 'print_cycle', 1)
            if cycle_now > 1 and getattr(self, 'expected_total_judgments', 0) > 0:
                target_total = self.expected_total_judgments
                judged = getattr(self, 'current_judgments', 0)
            else:
                target_total = getattr(self, 'total_valid_print_data', getattr(self, 'total_load_data', 0))
                judged = getattr(self, 'current_judgments', 0)
            pct = round((judged / max(1, target_total)) * 100, 1) if target_total > 0 else 0.0
            queue_len = len(self.waiting_queue) if hasattr(self, 'waiting_queue') else 0
            sisa_box = max(0, target_total - judged)

            cur_sku = ""
            if hasattr(self, 'df') and self.df is not None and not self.df.empty:
                col_sku = getattr(self, 'sel_sku', None) and self.sel_sku.get()
                if col_sku and col_sku in self.df.columns:
                    cur_sku = str(self.df[col_sku].iloc[0]) if len(self.df) > 0 else ""

            return {
                "system_status": getattr(self, 'active_sys_status', 'READY'),
                "mode_simulasi": is_sim,
                "current_work_order": getattr(self, 'current_work_order_id', ''),
                "current_file": getattr(self, 'current_filename', ''),
                "current_sku": cur_sku,
                "batch_start_time": getattr(self, 'batch_start_time', '-'),
                "ink_levels": getattr(self, 'current_ink_levels', []),
                "ink_last_updated": getattr(self, 'ink_last_updated', None),
                "ink_is_online": getattr(self, 'ink_is_online', False),
                "progress": {
                    "print_cycle": cycle_now,
                    "total_target": target_total,
                    "judged": judged,
                    "sisa": sisa_box,
                    "count_pass": getattr(self, 'count_ok', 0),
                    "count_fail": getattr(self, 'count_ng', 0),
                    "count_ok": getattr(self, 'count_ok', 0),
                    "count_ng": getattr(self, 'count_ng', 0),
                    "progress_percent": pct,
                    "in_transit": queue_len
                },
                "hardware": {
                    "printer_online": is_sim or getattr(self, 'printer_connected', False),
                    "scanner1_online": getattr(self, 'is_listening1', False),
                    "scanner2_online": getattr(self, 'is_listening2', False),
                    "modbus_online": getattr(self, 'modbus_connected', False),
                    "upstream_api_online": getattr(self.api_manager, 'is_connected', False)
                },
                "operator": self.current_user.get("username", "Admin") if hasattr(self, 'current_user') and self.current_user else "Admin",
                "language": i18n.get_lang(),
                "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        except Exception as e:
            return {"error": str(e), "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

    # ==========================================
    # 8. PENGATURAN MASTER & MANAJEMEN PENGGUNA
    # ==========================================
    def build_master_tab(self):
        """Membangun tampilan Halaman Pengaturan Master (Manajemen Akun Pengguna, Bahasa, & Masa Simpan Riwayat)"""
        title_frame = ttk.Frame(self.tab_master, style="Surface.TFrame")
        title_frame.pack(fill=tk.X, pady=(0, 8))
        self.lbl_master_title = ttk.Label(title_frame, text=tr("master_title"), style="Surface.TLabel", font=("Segoe UI", 12, "bold"), foreground="#0f172a")
        self.lbl_master_title.pack(side=tk.LEFT)
        self.lbl_master_sub = ttk.Label(title_frame, text=tr("master_subtitle"), style="Surface.TLabel", font=("Segoe UI", 8, "italic"), foreground="#64748b")
        self.lbl_master_sub.pack(side=tk.LEFT, padx=10, pady=(2, 0))

        # --- CARD 0: PENGATURAN BAHASA SISTEM (IND / ENG) ---
        self.lf_master_lang = ttk.LabelFrame(self.tab_master, text=tr("master_lang_group"), padding="10")
        self.lf_master_lang.pack(fill=tk.X, pady=(0, 8))

        row_lang = ttk.Frame(self.lf_master_lang)
        row_lang.pack(fill=tk.X)

        self.lbl_master_lang_desc = ttk.Label(
            row_lang,
            text=tr("master_lang_desc"),
            font=("Segoe UI", 8),
            foreground="#475569"
        )
        self.lbl_master_lang_desc.pack(side=tk.LEFT)

        lang_btn_box = ttk.Frame(row_lang)
        lang_btn_box.pack(side=tk.RIGHT)

        self.lbl_master_select_lang = ttk.Label(lang_btn_box, text=tr("master_lang_lbl"), font=("Segoe UI", 9, "bold"))
        self.lbl_master_select_lang.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_master_lang_id = tk.Button(
            lang_btn_box, text=tr("btn_lang_id"), font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, highlightthickness=1, highlightbackground="#cbd5e1",
            padx=12, pady=4, cursor="hand2",
            command=lambda: i18n.set_lang("id")
        )
        self.btn_master_lang_id.pack(side=tk.LEFT, padx=3)

        self.btn_master_lang_en = tk.Button(
            lang_btn_box, text=tr("btn_lang_en"), font=("Segoe UI", 8, "bold"),
            relief="flat", bd=0, highlightthickness=1, highlightbackground="#cbd5e1",
            padx=12, pady=4, cursor="hand2",
            command=lambda: i18n.set_lang("en")
        )
        self.btn_master_lang_en.pack(side=tk.LEFT, padx=3)

        # --- CARD 1: MANAJEMEN AKUN PENGGUNA ---
        self.lf_users = ttk.LabelFrame(self.tab_master, text=tr("master_users_group"), padding="10")
        self.lf_users.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        # Toolbar Tombol Manajemen Pengguna
        tb_users = ttk.Frame(self.lf_users)
        tb_users.pack(fill=tk.X, pady=(0, 8))

        self.btn_master_add_user = ttk.Button(tb_users, text=tr("btn_add_user"), command=self.open_add_user_dialog)
        self.btn_master_add_user.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_master_edit_user = ttk.Button(tb_users, text=tr("btn_edit_user"), command=self.open_edit_user_dialog)
        self.btn_master_edit_user.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_master_del_user = ttk.Button(tb_users, text=tr("btn_del_user"), command=self.delete_selected_user)
        self.btn_master_del_user.pack(side=tk.LEFT, padx=(0, 5))

        self.btn_master_refresh_user = ttk.Button(tb_users, text=tr("btn_refresh_users"), command=self.load_users_table)
        self.btn_master_refresh_user.pack(side=tk.RIGHT)

        # Tabel Pengguna (Treeview) dalam border tipis
        user_table_box = tk.Frame(
            self.lf_users, bg="#ffffff", relief="flat", bd=0,
            highlightthickness=1, highlightbackground="#e2e8f0", highlightcolor="#e2e8f0"
        )
        user_table_box.pack(fill=tk.BOTH, expand=True)

        cols = ("username", "name", "role", "pages", "features")
        self.user_tree = ttk.Treeview(user_table_box, columns=cols, show='headings', height=5)
        self.user_tree.heading("username", text=tr("ucol_username"))
        self.user_tree.heading("name", text=tr("ucol_name"))
        self.user_tree.heading("role", text=tr("ucol_role"))
        self.user_tree.heading("pages", text=tr("ucol_pages"))
        self.user_tree.heading("features", text=tr("ucol_features"))

        self.user_tree.column("username", width=110, anchor=tk.W)
        self.user_tree.column("name", width=140, anchor=tk.W)
        self.user_tree.column("role", width=90, anchor=tk.CENTER)
        self.user_tree.column("pages", width=220, anchor=tk.W)
        self.user_tree.column("features", width=220, anchor=tk.W)

        self.user_tree.tag_configure("evenrow", background="#ffffff")
        self.user_tree.tag_configure("oddrow", background="#f8fafc")

        scr_u = ttk.Scrollbar(user_table_box, orient="vertical", command=self.user_tree.yview)
        self.user_tree.configure(yscrollcommand=scr_u.set)

        self.user_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scr_u.pack(side=tk.RIGHT, fill=tk.Y)

        self.user_tree.bind("<Double-1>", lambda e: self.open_edit_user_dialog())

        # --- CARD 2: PENGATURAN MASA SIMPAN RIWAYAT (RETENSI & OVERWRITE) ---
        self.lf_ret = ttk.LabelFrame(self.tab_master, text=tr("master_ret_group"), padding="10")
        self.lf_ret.pack(fill=tk.X, pady=(0, 4))

        self.lbl_ret_desc = ttk.Label(
            self.lf_ret,
            text=tr("master_ret_desc"),
            font=("Segoe UI", 8), foreground="#475569", justify=tk.LEFT
        )
        self.lbl_ret_desc.pack(anchor=tk.W, pady=(0, 8))

        row_input = ttk.Frame(self.lf_ret)
        row_input.pack(fill=tk.X, pady=(0, 6))

        self.lbl_ret_days = ttk.Label(row_input, text=tr("lbl_retention_days"), font=("Segoe UI", 9, "bold"))
        self.lbl_ret_days.pack(side=tk.LEFT, padx=(0, 8))

        self.spin_retention_days = ttk.Spinbox(
            row_input, from_=1, to=3650, textvariable=self.retention_days_var, width=8, font=("Segoe UI", 9)
        )
        self.spin_retention_days.pack(side=tk.LEFT, padx=(0, 12))

        self.lbl_quick_preset = ttk.Label(row_input, text=tr("lbl_quick_presets"), font=("Segoe UI", 8, "italic"), foreground="#64748b")
        self.lbl_quick_preset.pack(side=tk.LEFT, padx=(0, 6))

        preset_days = [7, 14, 30, 60, 90, 180, 365]
        self.preset_day_btns = []
        for d in preset_days:
            b = ttk.Button(row_input, text=f"{d}D" if i18n.get_lang() == "en" else f"{d}H", width=4, command=lambda val=d: self.retention_days_var.set(str(val)))
            b.pack(side=tk.LEFT, padx=2)
            self.preset_day_btns.append((b, d))

        self.btn_save_retention = ttk.Button(row_input, text=tr("btn_save_retention"), command=self.save_retention_setting)
        self.btn_save_retention.pack(side=tk.RIGHT, padx=5)

        # Baris Pemeliharaan & Ekspor Master Kupon
        row_maint = ttk.Frame(self.lf_ret)
        row_maint.pack(fill=tk.X, pady=(4, 0))

        self.lbl_maint_actions = ttk.Label(row_maint, text=tr("lbl_maint_actions"), font=("Segoe UI", 8, "bold"), foreground="#0f172a")
        self.lbl_maint_actions.pack(side=tk.LEFT, padx=(0, 10))

        self.btn_clean_logs = ttk.Button(row_maint, text=tr("btn_clean_logs"), command=self.run_manual_log_cleanup)
        self.btn_clean_logs.pack(side=tk.LEFT, padx=(0, 6))



        # Inisialisasi data tabel
        self.load_users_table()
        self.load_retention_setting_ui()
        self._refresh_lang_buttons_style()

    def _refresh_lang_buttons_style(self):
        """Memperbarui warna highlight tombol pilihan bahasa IND / ENG di Top Bar & Master Tab"""
        cur = i18n.get_lang()
        # Top bar buttons
        if hasattr(self, 'btn_top_lang_id') and hasattr(self, 'btn_top_lang_en'):
            if cur == "id":
                self.btn_top_lang_id.config(bg="#2563eb", fg="#ffffff")
                self.btn_top_lang_en.config(bg="#1e293b", fg="#94a3b8")
            else:
                self.btn_top_lang_en.config(bg="#2563eb", fg="#ffffff")
                self.btn_top_lang_id.config(bg="#1e293b", fg="#94a3b8")
        # Master tab buttons
        if hasattr(self, 'btn_master_lang_id') and hasattr(self, 'btn_master_lang_en'):
            if cur == "id":
                self.btn_master_lang_id.config(bg="#2563eb", fg="#ffffff", highlightbackground="#1d4ed8")
                self.btn_master_lang_en.config(bg="#f8fafc", fg="#334155", highlightbackground="#cbd5e1")
            else:
                self.btn_master_lang_en.config(bg="#2563eb", fg="#ffffff", highlightbackground="#1d4ed8")
                self.btn_master_lang_id.config(bg="#f8fafc", fg="#334155", highlightbackground="#cbd5e1")

    def _translate_tree_rows(self):
        """Menerjemahkan kolom status pada baris tabel secara in-place tanpa mereset progres antrean atau memunculkan popup"""
        if not hasattr(self, 'tree') or not hasattr(self, 'table_items_data'):
            return
        for item_id, rdata in self.table_items_data.items():
            st_key = rdata.get('status_key')
            st_args = rdata.get('status_args', {})
            if st_key:
                new_st = tr(st_key, **st_args)
                rdata['status'] = new_st
                try:
                    self.tree.set(item_id, "status", new_st)
                except Exception:
                    pass

    def apply_language(self, lang_code=None):
        """Mengganti bahasa aplikasi secara real-time (on-the-fly) antara Indonesia (id) dan English (en)"""
        if lang_code in ("id", "en") and i18n.get_lang() != lang_code:
            i18n.set_lang(lang_code)
            return
        self._refresh_lang_buttons_style()

        try:
            # Header & Footer
            self.root.title(tr("app_title_base"))
            if hasattr(self, 'lbl_header_sub'):
                self.lbl_header_sub.config(text=tr("header_subtitle"))
            if hasattr(self, 'btn_chg_pass'):
                self.btn_chg_pass.config(text=tr("btn_change_pass"))
            if hasattr(self, 'btn_logout'):
                self.btn_logout.config(text=tr("btn_switch_user"))
            if hasattr(self, 'lbl_footer_ready'):
                self.lbl_footer_ready.config(text=tr("footer_system_ready"))

            # Sidebar Navigation & Hardware Status
            nav_keys = {
                "upload": "nav_upload",
                "main": "nav_main",
                "history": "nav_history",
                "conn": "nav_conn",
                "logs": "nav_logs",
                "master": "nav_master"
            }
            if hasattr(self, 'nav_btns'):
                for k, btn in self.nav_btns.items():
                    if k in nav_keys:
                        btn.config(text=tr(nav_keys[k]))

            if hasattr(self, 'lbl_hw_hdr'): self.lbl_hw_hdr.config(text=tr("hw_status_header"))
            if hasattr(self, 'lbl_hw_txt_p'): self.lbl_hw_txt_p.config(text=tr("hw_printer"))
            if hasattr(self, 'lbl_hw_txt_s1'): self.lbl_hw_txt_s1.config(text=tr("hw_scanner_a"))
            if hasattr(self, 'lbl_hw_txt_s2'): self.lbl_hw_txt_s2.config(text=tr("hw_scanner_b"))
            if hasattr(self, 'lbl_hw_txt_m'): self.lbl_hw_txt_m.config(text=tr("hw_modbus"))
            if hasattr(self, 'lbl_hw_txt_api'): self.lbl_hw_txt_api.config(text=tr("hw_api"))

            self.apply_user_permissions()
            self.set_system_status(getattr(self, 'active_sys_status', 'READY'))
            self.update_hardware_indicators()

            # Tab Upload File
            if hasattr(self, 'lbl_upload_hdr'): self.lbl_upload_hdr.config(text=tr("lbl_upload_title"))
            if hasattr(self, 'lbl_upload_sub'): self.lbl_upload_sub.config(text=tr("lbl_upload_sub"))
            if hasattr(self, 'btn_upload_files'): self.btn_upload_files.config(text=tr("btn_select_files"))
            if hasattr(self, 'btn_upload_petani_api'): self.btn_upload_petani_api.config(text=tr("btn_upload_petani_api"))
            if hasattr(self, 'btn_upload_folder'): self.btn_upload_folder.config(text=tr("btn_choose_folder"))
            if hasattr(self, 'btn_upload_template'): self.btn_upload_template.config(text=tr("btn_download_template"))
            if hasattr(self, 'btn_rejected_history'): self.btn_rejected_history.config(text=tr("btn_rejected_history"))
            if hasattr(self, 'btn_clear_queue'): self.btn_clear_queue.config(text=tr("btn_clear_master"))
            if hasattr(self, 'lbl_retention_badge'):
                rd = self.data_manager.get_history_retention_days()
                txt = f"Duplicate Retention: {rd} Days" if i18n.get_lang() == "en" else f"Retensi Duplikat: {rd} Hari"
                self.lbl_retention_badge.config(text=txt)
            if hasattr(self, 'lbl_flt_po'): self.lbl_flt_po.config(text=tr("lbl_filter_po"))
            if hasattr(self, 'lbl_flt_batch'): self.lbl_flt_batch.config(text=tr("lbl_filter_batch"))
            if hasattr(self, 'lbl_flt_status'): self.lbl_flt_status.config(text=tr("lbl_filter_status"))

            all_txt = "ALL" if i18n.get_lang() == "en" else "SEMUA"
            if hasattr(self, 'cb_upload_filter_status'):
                cur_st = self.cb_upload_filter_status.get()
                self.cb_upload_filter_status['values'] = [all_txt, "READY", "PASS", "FAILED", "UNUSED"]
                if cur_st in ("SEMUA", "ALL"):
                    self.cb_upload_filter_status.set(all_txt)
                elif cur_st == "FAIL":
                    self.cb_upload_filter_status.set("FAILED")
            self.populate_upload_filter_combos()

            if hasattr(self, 'tree_master'):
                self.tree_master.heading("id", text=tr("col_upload_id"))
                self.tree_master.heading("time", text=tr("col_upload_time"))
                self.tree_master.heading("file", text=tr("col_upload_file"))
                self.tree_master.heading("sku", text=tr("col_upload_sku"))
                self.tree_master.heading("coupon", text=tr("col_upload_coupon"))
                self.tree_master.heading("matl", text=tr("col_upload_mat"))
                self.tree_master.heading("po", text=tr("col_upload_po"))
                self.tree_master.heading("batch", text=tr("col_upload_batch"))
                self.tree_master.heading("status", text=tr("col_upload_status"))

            # Tab 1: Main Production / Cetak QR
            if hasattr(self, 'lbl_po_selector'): self.lbl_po_selector.config(text=tr("lbl_po_selector"))
            if hasattr(self, 'lbl_batch_selector'): self.lbl_batch_selector.config(text=tr("lbl_batch_selector"))
            if hasattr(self, 'btn_refresh_upload'): self.btn_refresh_upload.config(text=tr("btn_refresh"))
            if hasattr(self, 'btn_refresh_po_batch'): self.btn_refresh_po_batch.config(text=tr("btn_refresh"))
            if hasattr(self, 'btn_init_batch'): self.btn_init_batch.config(text=tr("btn_init_batch"))
            if hasattr(self, 'lbl_proc_title'): self.lbl_proc_title.config(text="SEDANG DIPROSES" if i18n.get_lang() == "id" else "CURRENTLY PROCESSING")
            if hasattr(self, 'lbl_active_status_pill'):
                cur_pill = self.lbl_active_status_pill.cget("text")
                if cur_pill in ("MENUNGGU", "WAITING"):
                    self.lbl_active_status_pill.config(text=tr("status_waiting"))
                elif cur_pill in ("SEDANG CETAK", "PRINTING"):
                    self.lbl_active_status_pill.config(text=tr("status_printing"))
            if hasattr(self, 'lbl_table_terakhir'): self.lbl_table_terakhir.config(text="TERAKHIR (PRODUK SELESAI)" if i18n.get_lang() == "id" else "RECENT (FINISHED PRODUCTS)")
            if hasattr(self, 'btn_filter_all'): self.btn_filter_all.config(text=tr("btn_filter_all"))
            if hasattr(self, 'btn_filter_ok'): self.btn_filter_ok.config(text=tr("btn_filter_ok"))
            if hasattr(self, 'btn_filter_ng'): self.btn_filter_ng.config(text=tr("btn_filter_ng"))
            if hasattr(self, 'lbl_data_source'): self.lbl_data_source.config(text=tr("lbl_data_source"))
            if hasattr(self, 'btn_load'): self.btn_load.config(text=tr("btn_select_file"))
            if hasattr(self, 'lbl_file_chip'):
                if getattr(self, 'selected_po', '') and getattr(self, 'selected_batch', ''):
                    summary = self.data_manager.get_batch_summary(self.selected_po, self.selected_batch)
                    chip_txt = f"SKU: {summary['sku']} | Mat: {summary['material']} | PO: {self.selected_po} | Batch: {self.selected_batch} | Total: {summary.get('ready', 0)} Box"
                    self.lbl_file_chip.config(text=self._format_chip_text(chip_txt, max_len=55))
                elif not getattr(self, 'current_filename', ''):
                    self.lbl_file_chip.config(text=self._format_chip_text(tr("lbl_prompt_select_batch")))
            if hasattr(self, 'btn_apply_col'): self.btn_apply_col.config(text=tr("btn_apply"))
            if hasattr(self, 'btn_web_ana'): self.btn_web_ana.config(text=tr("btn_web_analytics"))
            if hasattr(self, 'lbl_ng_title'): self.lbl_ng_title.config(text=tr("card_last_ng"))
            if hasattr(self, 'lbl_ng_hint'): self.lbl_ng_hint.config(text=tr("ng_click_zoom"))
            if hasattr(self, 'lbl_ink_title'): self.lbl_ink_title.config(text=tr("card_ink_level"))

            if hasattr(self, 'tree'):
                self.tree.heading("no", text=tr("col_no"))
                self.tree.heading("sku", text=tr("col_sku"))
                self.tree.heading("kupon", text=tr("col_qr"))
                self.tree.heading("matl", text=tr("col_matl"))
                self.tree.heading("status", text=tr("col_status"))
                self._translate_tree_rows()

            if hasattr(self, 'lbl_batch_progress'): self.lbl_batch_progress.config(text=tr("lbl_batch_progress"))
            if hasattr(self, 'lbl_total_ok'): self.lbl_total_ok.config(text=tr("lbl_total_ok"))
            if hasattr(self, 'lbl_total_ng'): self.lbl_total_ng.config(text=tr("lbl_total_ng"))
            if hasattr(self, 'lbl_conveyor_queue'): self.lbl_conveyor_queue.config(text=tr("lbl_conveyor_queue"))
            if hasattr(self, '_last_gauge_state'):
                self.draw_progress_gauge(*self._last_gauge_state)
            self.update_queue_ui()

            if hasattr(self, 'btn_batch_print'): self.btn_batch_print.config(text=tr("btn_start_batch"))
            if hasattr(self, 'btn_pause_print'):
                self.btn_pause_print.config(text=tr("btn_resume") if getattr(self, 'is_paused', False) else tr("btn_pause"))
            if hasattr(self, 'btn_stop_print'): self.btn_stop_print.config(text=tr("btn_stop"))

            if hasattr(self, 'btn_toggle_sim'): self.btn_toggle_sim.config(text=tr("btn_sim_tools"))
            if hasattr(self, 'chk_simulation'): self.chk_simulation.config(text=tr("chk_sim_mode"))
            if hasattr(self, 'chk_auto_judge'): self.chk_auto_judge.config(text=tr("chk_auto_judge"))
            if hasattr(self, 'btn_resync_queue'): self.btn_resync_queue.config(text=tr("btn_resync_queue"))
            if hasattr(self, 'btn_judge_ok'): self.btn_judge_ok.config(text=tr("btn_judge_ok"))
            if hasattr(self, 'btn_judge_ng'): self.btn_judge_ng.config(text=tr("btn_judge_ng_noread"))
            if hasattr(self, 'btn_judge_ng_mismatch'): self.btn_judge_ng_mismatch.config(text=tr("btn_judge_ng_mismatch"))

            # Tab 2: History
            if hasattr(self, 'lbl_hist_title'): self.lbl_hist_title.config(text=tr("hist_title"))
            if hasattr(self, 'lf_hist_filter'): self.lf_hist_filter.config(text=tr("hist_filter_frame"))
            if hasattr(self, 'rb_hist_last20'): self.rb_hist_last20.config(text=tr("hist_last_20"))
            if hasattr(self, 'rb_hist_bydate'): self.rb_hist_bydate.config(text=tr("hist_by_date"))
            if hasattr(self, 'lbl_hist_date_to'): self.lbl_hist_date_to.config(text=tr("hist_date_to"))
            if hasattr(self, 'btn_hist_show'): self.btn_hist_show.config(text=tr("btn_show"))
            if hasattr(self, 'btn_export_history_csv'): self.btn_export_history_csv.config(text=tr("btn_export_raw_csv"))
            if hasattr(self, 'btn_open_excel_hist'): self.btn_open_excel_hist.config(text=tr("btn_open_excel"))
            if hasattr(self, 'hist_tree'):
                self.hist_tree.heading("waktu_mulai", text=tr("hcol_start"), anchor=tk.CENTER)
                self.hist_tree.heading("waktu_selesai", text=tr("hcol_end"), anchor=tk.CENTER)
                self.hist_tree.heading("durasi", text=tr("hcol_duration"), anchor=tk.CENTER)
                self.hist_tree.heading("file_src", text=tr("hcol_source"), anchor=tk.W)
                self.hist_tree.heading("load", text=tr("hcol_total_data"), anchor=tk.CENTER)
                self.hist_tree.heading("total_print", text=tr("hcol_total_print"), anchor=tk.CENTER)
                self.hist_tree.heading("total_ok", text=tr("hcol_total_ok"), anchor=tk.CENTER)
                self.hist_tree.heading("total_ng", text=tr("hcol_total_ng"), anchor=tk.CENTER)
                self.hist_tree.heading("unused", text=tr("hcol_unused"), anchor=tk.CENTER)
                self.hist_tree.heading("laporan", text=tr("hcol_report"), anchor=tk.CENTER)

            # Tab 3: Connectivity
            if hasattr(self, 'lf_conn_printer'): self.lf_conn_printer.config(text=tr("conn_printer_group"))
            if hasattr(self, 'btn_test_printer'): self.btn_test_printer.config(text=tr("btn_test_conn"))
            if hasattr(self, 'btn_save_printer_cfg'): self.btn_save_printer_cfg.config(text=tr("btn_save_cfg"))
            if hasattr(self, 'lbl_status_printer'):
                is_sim = self.check_is_simulation()
                is_p_conn = getattr(self, 'printer_connected', False)
                p_active = bool(is_p_conn or is_sim)
                self.lbl_status_printer.config(
                    text=tr("lbl_connected") if p_active else tr("lbl_disconnected"),
                    fg="#1e7e34" if p_active else "#dc2626"
                )

            if hasattr(self, 'lf_conn_scanner'): self.lf_conn_scanner.config(text=tr("conn_scanner_group"))
            if hasattr(self, 'lf_box_s1'): self.lf_box_s1.config(text=tr("conn_s1_box"))
            if hasattr(self, 'lf_box_s2'): self.lf_box_s2.config(text=tr("conn_s2_box"))
            if hasattr(self, 'btn_conn_s1'):
                self.btn_conn_s1.config(text=tr("btn_disconnect_s", id=1) if getattr(self, 'is_listening1', False) else tr("btn_connect_s", id=1))
            if hasattr(self, 'lbl_status_s1'):
                self.lbl_status_s1.config(text=tr("lbl_connected") if getattr(self, 'is_listening1', False) else tr("lbl_disconnected"))
            if hasattr(self, 'lbl_scan_res1'): self.lbl_scan_res1.config(text=tr("lbl_scan_result"))
            if hasattr(self, 'btn_conn_s2'):
                self.btn_conn_s2.config(text=tr("btn_disconnect_s", id=2) if getattr(self, 'is_listening2', False) else tr("btn_connect_s", id=2))
            if hasattr(self, 'lbl_status_s2'):
                self.lbl_status_s2.config(text=tr("lbl_connected") if getattr(self, 'is_listening2', False) else tr("lbl_disconnected"))
            if hasattr(self, 'lbl_scan_res2'): self.lbl_scan_res2.config(text=tr("lbl_scan_result"))
            if hasattr(self, 'btn_conn_both_s'): self.btn_conn_both_s.config(text=tr("btn_connect_both"))
            if hasattr(self, 'btn_disc_all_s'): self.btn_disc_all_s.config(text=tr("btn_disconnect_all"))
            if hasattr(self, 'lbl_pairing_timeout'): self.lbl_pairing_timeout.config(text=tr("lbl_pairing_timeout"))
            if hasattr(self, 'lbl_scanner_info'): self.lbl_scanner_info.config(text=tr("lbl_scanner_info"))

            if hasattr(self, 'io_frame'): self.io_frame.config(text=tr("conn_modbus_group"))
            if hasattr(self, 'modbus_settings_container'):
                self.on_modbus_mode_change(None)
            if hasattr(self, 'btn_io_connect'):
                self.btn_io_connect.config(text=tr("btn_stop_io") if getattr(self, 'is_io_running', False) else tr("btn_start_io"))
            if hasattr(self, 'btn_test_reject'): self.btn_test_reject.config(text=tr("btn_test_pusher"))
            if hasattr(self, 'btn_test_alarm'): self.btn_test_alarm.config(text=tr("btn_test_alarm"))
            if hasattr(self, 'btn_test_pass'): self.btn_test_pass.config(text=tr("btn_test_pass"))
            if hasattr(self, 'lbl_pusher_delay'): self.lbl_pusher_delay.config(text=tr("lbl_pusher_delay"))
            if hasattr(self, 'lbl_pusher_pulse'): self.lbl_pusher_pulse.config(text=tr("lbl_pusher_pulse"))
            if hasattr(self, 'lbl_pass_pulse'): self.lbl_pass_pulse.config(text=tr("lbl_pass_pulse"))
            if hasattr(self, 'lf_io_mapping'): self.lf_io_mapping.config(text=tr("conn_io_map_group"))
            if hasattr(self, 'lbl_io_input_hdr'): self.lbl_io_input_hdr.config(text=tr("lbl_io_input_hdr"))
            if hasattr(self, 'lbl_io_output_hdr'): self.lbl_io_output_hdr.config(text=tr("lbl_io_output_hdr"))
            if hasattr(self, 'di_label_pairs'):
                for lbl_t, lbl_d, t_key, d_key in self.di_label_pairs:
                    lbl_t.config(text=tr(t_key))
                    lbl_d.config(text=f" — {tr(d_key)}")
            if hasattr(self, 'do_label_pairs'):
                for lbl_t, lbl_d, t_key, d_key in self.do_label_pairs:
                    lbl_t.config(text=tr(t_key))
                    lbl_d.config(text=f" — {tr(d_key)}")

            if hasattr(self, 'petani_api_frame'): self.petani_api_frame.config(text=tr("conn_petani_api_group"))
            if hasattr(self, 'lbl_petani_base_url'): self.lbl_petani_base_url.config(text=tr("lbl_petani_base_url"))
            if hasattr(self, 'lbl_petani_key'): self.lbl_petani_key.config(text=tr("lbl_petani_key"))
            if hasattr(self, 'lbl_petani_secret'): self.lbl_petani_secret.config(text=tr("lbl_petani_secret"))
            if hasattr(self, 'btn_petani_sec_vis'):
                self.btn_petani_sec_vis.config(text=tr("btn_hide_key") if self.var_show_petani_secret.get() else tr("btn_show_key"))
            if hasattr(self, 'btn_test_petani_api'): self.btn_test_petani_api.config(text=tr("btn_test_petani_api"))
            if hasattr(self, 'btn_save_petani_api'): self.btn_save_petani_api.config(text=tr("btn_save_cfg"))
            if hasattr(self, 'btn_save_scanner_cfg'): self.btn_save_scanner_cfg.config(text=tr("btn_save_cfg"))
            if hasattr(self, 'btn_save_modbus_cfg'): self.btn_save_modbus_cfg.config(text=tr("btn_save_cfg"))
            if hasattr(self, 'btn_save_all_cfg'): self.btn_save_all_cfg.config(text=tr("btn_save_all_cfg"))
            if hasattr(self, 'lbl_cfg_sticky_hint'): self.lbl_cfg_sticky_hint.config(text=tr("cfg_sticky_hint"))
            self._update_config_save_badge()

            # Tab 5: Master Settings
            if hasattr(self, 'lbl_master_title'): self.lbl_master_title.config(text=tr("master_title"))
            if hasattr(self, 'lbl_master_sub'): self.lbl_master_sub.config(text=tr("master_subtitle"))
            if hasattr(self, 'lf_master_lang'): self.lf_master_lang.config(text=tr("master_lang_group"))
            if hasattr(self, 'lbl_master_lang_desc'): self.lbl_master_lang_desc.config(text=tr("master_lang_desc"))
            if hasattr(self, 'lbl_master_select_lang'): self.lbl_master_select_lang.config(text=tr("master_lang_lbl"))
            if hasattr(self, 'btn_master_lang_id'): self.btn_master_lang_id.config(text=tr("btn_lang_id"))
            if hasattr(self, 'btn_master_lang_en'): self.btn_master_lang_en.config(text=tr("btn_lang_en"))
            if hasattr(self, 'lf_users'): self.lf_users.config(text=tr("master_users_group"))
            if hasattr(self, 'btn_master_add_user'): self.btn_master_add_user.config(text=tr("btn_add_user"))
            if hasattr(self, 'btn_master_edit_user'): self.btn_master_edit_user.config(text=tr("btn_edit_user"))
            if hasattr(self, 'btn_master_del_user'): self.btn_master_del_user.config(text=tr("btn_del_user"))
            if hasattr(self, 'btn_master_refresh_user'): self.btn_master_refresh_user.config(text=tr("btn_refresh_users"))
            if hasattr(self, 'user_tree'):
                self.user_tree.heading("username", text=tr("ucol_username"))
                self.user_tree.heading("name", text=tr("ucol_name"))
                self.user_tree.heading("role", text=tr("ucol_role"))
                self.user_tree.heading("pages", text=tr("ucol_pages"))
                self.user_tree.heading("features", text=tr("ucol_features"))
                self.load_users_table()
            if hasattr(self, 'lf_ret'): self.lf_ret.config(text=tr("master_ret_group"))
            if hasattr(self, 'lbl_ret_desc'): self.lbl_ret_desc.config(text=tr("master_ret_desc"))
            if hasattr(self, 'lbl_ret_days'): self.lbl_ret_days.config(text=tr("lbl_retention_days"))
            if hasattr(self, 'lbl_quick_preset'): self.lbl_quick_preset.config(text=tr("lbl_quick_presets"))
            if hasattr(self, 'preset_day_btns'):
                suffix = "D" if i18n.get_lang() == "en" else "H"
                for btn_p, d_val in self.preset_day_btns:
                    btn_p.config(text=f"{d_val}{suffix}")
            if hasattr(self, 'btn_save_retention'): self.btn_save_retention.config(text=tr("btn_save_retention"))
            if hasattr(self, 'lbl_maint_actions'): self.lbl_maint_actions.config(text=tr("lbl_maint_actions"))
            if hasattr(self, 'btn_clean_logs'): self.btn_clean_logs.config(text=tr("btn_clean_logs"))
            if hasattr(self, 'btn_export_all_coupons') and self.btn_export_all_coupons.winfo_exists():
                self.btn_export_all_coupons.config(text=tr("btn_export_master_coupons"))
        except Exception as e:
            print(f"Error applying language: {e}")

    def load_users_table(self):
        """Memuat daftar seluruh pengguna dari AuthManager ke Treeview"""
        if not hasattr(self, 'user_tree'):
            return
        for item in self.user_tree.get_children():
            self.user_tree.delete(item)

        page_names = {
            "upload": tr("pname_upload"),
            "main": tr("pname_main"),
            "history": tr("pname_history"),
            "conn": tr("pname_conn"),
            "logs": tr("pname_logs"),
            "master": tr("pname_master")
        }
        feat_names = {
            "export_csv": tr("fname_export_csv"),
            "fetch_api": tr("fname_fetch_api"),
            "simulation_mode": tr("fname_simulation_mode"),
            "manage_users": tr("fname_manage_users")
        }

        try:
            users_list = self.auth_manager.get_all_users_details()
            for idx, u in enumerate(users_list):
                uname = u.get("username", "")
                name = u.get("name", "")
                role = u.get("role", "operator").upper()
                perms = u.get("permissions", {})
                
                pages_raw = perms.get("pages", [])
                pages_disp = ", ".join([page_names.get(p, p) for p in pages_raw]) if pages_raw else "-"

                feats_raw = perms.get("features", [])
                feats_disp = ", ".join([feat_names.get(f, f) for f in feats_raw]) if feats_raw else "-"

                row_tag = "evenrow" if idx % 2 == 0 else "oddrow"
                self.user_tree.insert("", tk.END, values=(uname, name, role, pages_disp, feats_disp), tags=(row_tag,))
        except Exception as e:
            print(f"Error loading users table: {e}")

    def open_add_user_dialog(self):
        """Membuka modal dialog formulir pendaftaran pengguna baru"""
        curr = self.current_user.get("username") if self.current_user else None
        UserManagementDialog(self.root, self.auth_manager, user_to_edit=None, current_username=curr, on_success=self.load_users_table)

    def open_edit_user_dialog(self):
        """Membuka modal dialog formulir ubah pengguna terpilih"""
        if not hasattr(self, 'user_tree'):
            return
        sel = self.user_tree.selection()
        if not sel:
            messagebox.showwarning("Peringatan", "Pilih salah satu pengguna pada tabel terlebih dahulu.", parent=self.root)
            return

        item = self.user_tree.item(sel[0])
        uname = str(item['values'][0]).strip().lower()

        u_details = self.auth_manager.get_user_details(uname)
        if not u_details:
            messagebox.showerror("Kesalahan", f"Data pengguna '{uname}' tidak ditemukan.", parent=self.root)
            return

        curr = self.current_user.get("username") if self.current_user else None
        UserManagementDialog(self.root, self.auth_manager, user_to_edit=u_details, current_username=curr, on_success=self._on_user_updated)

    def _on_user_updated(self):
        """Dipanggil setelah data pengguna berhasil diperbarui dari dialog"""
        self.load_users_table()
        if self.current_user:
            uname = self.current_user.get("username", "")
            updated_info = self.auth_manager.get_user_details(uname)
            if updated_info:
                self.current_user = updated_info
                self.apply_user_permissions()

    def delete_selected_user(self):
        """Menghapus akun pengguna yang dipilih di tabel"""
        if not hasattr(self, 'user_tree'):
            return
        sel = self.user_tree.selection()
        if not sel:
            messagebox.showwarning("Peringatan", "Pilih salah satu pengguna yang ingin dihapus pada tabel.", parent=self.root)
            return

        item = self.user_tree.item(sel[0])
        uname = str(item['values'][0]).strip().lower()

        if uname == "admin":
            messagebox.showwarning("Dilarang", "Akun Administrator utama ('admin') tidak dapat dihapus demi keamanan sistem.", parent=self.root)
            return

        curr = self.current_user.get("username") if self.current_user else ""
        if uname == curr.lower():
            messagebox.showwarning("Dilarang", "Tidak dapat menghapus akun yang sedang aktif digunakan saat ini.", parent=self.root)
            return

        if not messagebox.askyesno("Konfirmasi Hapus Pengguna", f"Apakah Anda yakin ingin menghapus akun pengguna '{uname}' secara permanen?", parent=self.root):
            return

        ok, msg = self.auth_manager.delete_user(uname, current_username=curr)
        if ok:
            messagebox.showinfo("Berhasil", msg, parent=self.root)
            self.log_msg(f"[MASTER] {msg}")
            self.load_users_table()
        else:
            messagebox.showerror("Gagal", msg, parent=self.root)

    def load_retention_setting_ui(self):
        """Memuat nilai masa simpan dari config ke widget antarmuka"""
        try:
            days = self.data_manager.get_history_retention_days()
            self.retention_days_var.set(str(days))
        except Exception:
            pass

    def save_retention_setting(self):
        """Menyimpan nilai masa simpan riwayat ke config.json"""
        raw_val = self.retention_days_var.get().strip()
        try:
            days = int(raw_val)
            if days < 1:
                raise ValueError("Harus minimal 1 hari")
        except ValueError:
            messagebox.showerror("Input Tidak Valid", "Masa simpan riwayat harus berupa bilangan bulat positif (minimal 1 hari).", parent=self.root)
            return

        ok = self.data_manager.set_history_retention_days(days)
        if ok:
            messagebox.showinfo("Pengaturan Disimpan", f"Masa simpan riwayat produksi berhasil diatur ke {days} hari.\nPengecekan duplikasi kupon kardus kini menggunakan batas waktu {days} hari.", parent=self.root)
            self.log_msg(f"[MASTER] Masa simpan riwayat (retensi duplikasi) diatur ke: {days} hari.")
            if hasattr(self, 'lbl_retention_badge'):
                txt = f"Duplicate Retention: {days} Days" if i18n.get_lang() == "en" else f"Retensi Duplikat: {days} Hari"
                self.lbl_retention_badge.config(text=txt)
            if self.df is not None:
                self.update_table()
        else:
            messagebox.showerror("Gagal Menyimpan", "Gagal menyimpan konfigurasi masa simpan ke file sistem.", parent=self.root)

    def run_manual_log_cleanup(self):
        """Menjalankan pembersihan berkas catatan log tua secara manual"""
        days = self.data_manager.get_history_retention_days()
        if not messagebox.askyesno("Konfirmasi Pembersihan Log", f"Sistem akan memeriksa dan menghapus file log teks lama (> {days} hari) serta gambar tangkapan FAIL lama (> 60 hari).\nLanjutkan pembersihan?", parent=self.root):
            return
        try:
            self.data_manager.cleanup_old_logs(days=days)
            del_imgs = 0
            if hasattr(self, 'ng_image_manager') and self.ng_image_manager:
                del_imgs = self.ng_image_manager.cleanup_old_captures(max_age_days=60)
            messagebox.showinfo("Pembersihan Selesai", f"Pembersihan catatan log lama (> {days} hari) dan {del_imgs} file arsip FAIL lama (> 60 hari) telah selesai dilaksanakan.", parent=self.root)
            self.log_msg(f"[MASTER] Pembersihan berkas log lama (> {days} hari) & arsip gambar FAIL (> 60 hari, {del_imgs} file) selesai dijalankan.")
        except Exception as e:
            messagebox.showerror("Kesalahan", f"Terjadi kesalahan saat pembersihan log: {e}", parent=self.root)

    def export_history_raw_csv(self):
        """Mengekspor data riwayat produksi ke berkas CSV mentah"""
        default_name = f"riwayat_produksi_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        file_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Simpan Ekspor Data Riwayat Produksi (CSV)",
            defaultextension=".csv",
            filetypes=[("Berkas CSV (*.csv)", "*.csv"), ("Semua Berkas (*.*)", "*.*")],
            initialfile=default_name
        )
        if not file_path:
            return

        f_val = self.history_filter.get()
        s_date = self.cal_start.get_date().strftime('%Y-%m-%d') if f_val == "by_date" else None
        e_date = self.cal_end.get_date().strftime('%Y-%m-%d') if f_val == "by_date" else None

        ok = self.data_manager.export_summary_csv(file_path, filter_val=f_val, start_date=s_date, end_date=e_date)
        if ok:
            self.log_msg(f"[EKSPOR] Data riwayat produksi berhasil diekspor ke CSV: {file_path}")
            if messagebox.askyesno("Ekspor Berhasil", f"Data riwayat produksi berhasil disimpan ke:\n{file_path}\n\nApakah Anda ingin membuka folder lokasi berkas?", parent=self.root):
                try:
                    folder = os.path.dirname(os.path.abspath(file_path))
                    os.startfile(folder)
                except Exception:
                    pass
        else:
            messagebox.showerror("Gagal Ekspor", "Terjadi kesalahan saat menulis berkas CSV riwayat produksi.", parent=self.root)

    def export_raw_coupons_csv_gui(self):
        """Mengekspor seluruh master database kupon tercetak ke berkas CSV"""
        default_name = f"master_kupon_tercetak_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        file_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Simpan Ekspor Seluruh Master Kupon (CSV)",
            defaultextension=".csv",
            filetypes=[("Berkas CSV (*.csv)", "*.csv"), ("Semua Berkas (*.*)", "*.*")],
            initialfile=default_name
        )
        if not file_path:
            return

        ok = self.data_manager.export_raw_coupons_csv(file_path)
        if ok:
            self.log_msg(f"[EKSPOR] Master kupon tercetak berhasil diekspor ke CSV: {file_path}")
            if messagebox.askyesno("Ekspor Berhasil", f"Seluruh data master kupon berhasil disimpan ke:\n{file_path}\n\nApakah Anda ingin membuka folder lokasi berkas?", parent=self.root):
                try:
                    folder = os.path.dirname(os.path.abspath(file_path))
                    os.startfile(folder)
                except Exception:
                    pass
        else:
            messagebox.showerror("Gagal Ekspor", "Terjadi kesalahan saat mengekspor database master kupon.", parent=self.root)

    def on_closing(self):
        """ Memastikan aplikasi tutup total, socket hardware diputus dengan aman, dan CMD kembali normal """
        if messagebox.askokcancel("Keluar", "Tutup Aplikasi dan Matikan Server?"):
            self.cancel_warmup_lock()
            try:
                saved_ok = self.save_hardware_config(show_msg=False)
                if not saved_ok:
                    self.log_msg("[CONFIG WARNING] Gagal menyimpan data/config.json saat menutup aplikasi.")
            except Exception as e_cls_cfg:
                self.log_msg(f"[CONFIG ERROR] Exception saat menyimpan konfigurasi saat keluar: {e_cls_cfg}")
            if getattr(self, 'current_judgments', 0) > 0 and not getattr(self, 'batch_completed', False):
                self.save_current_checkpoint()
            self.is_io_running = False
            self.is_listening = False
            self.is_listening1 = False
            self.is_listening2 = False
            try:
                self.printer.disconnect()
            except Exception: pass
            try:
                self.modbus.close_all()
            except Exception: pass
            try:
                if self.scanner1_socket:
                    self.scanner1_socket.close()
            except Exception: pass
            try:
                if self.scanner2_socket:
                    self.scanner2_socket.close()
            except Exception: pass
            self.root.destroy()
            sys.exit()

if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    app = OmegaBatchApp(root)
    root.mainloop()
