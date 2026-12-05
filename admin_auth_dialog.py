# admin_auth_dialog.py
import tkinter as tk
from tkinter import ttk
from i18n import i18n, tr

class AdminAuthDialog:
    """
    Modal dialog otorisasi bertingkat (Four-Eyes Principle / Supervisor Override).
    Meminta kredensial akun Administrator atau Developer sebelum mengeksekusi
    tindakan validasi / penutupan alarm anomali ketika user yang aktif adalah Operator.
    """
    def __init__(self, parent, auth_manager, action_name="Tindakan Sistem", title=None, prompt=None):
        self.parent = parent
        self.auth_manager = auth_manager
        self.action_name = action_name
        self.title_text = title or tr("dlg_auth_admin_title")
        self.prompt_text = prompt or tr("lbl_auth_admin_prompt")
        self.result = (False, "")

        self._create_dialog()

    def _create_dialog(self):
        target_parent = self.parent
        if target_parent is None:
            target_parent = getattr(tk, '_default_root', None)
        if target_parent is not None and hasattr(target_parent, 'root'):
            target_parent = target_parent.root

        self.dialog = tk.Toplevel(target_parent)
        self.dialog.withdraw()
        self.dialog.title(self.title_text)
        self.dialog.resizable(False, False)
        self.dialog.configure(bg="#ffffff")
        if target_parent and isinstance(target_parent, (tk.Tk, tk.Toplevel)):
            self.dialog.transient(target_parent)

        self._target_parent = target_parent
        self._build_ui()
        self._fit_geometry()

        self.dialog.protocol("WM_DELETE_WINDOW", self._on_cancel)
        self.dialog.bind("<Escape>", lambda e: self._on_cancel())
        self.dialog.bind("<Return>", lambda e: self._on_submit())

        try:
            self.dialog.grab_set()
        except Exception:
            pass

        self.dialog.deiconify()
        self.dialog.lift()
        self.ent_user.focus_set()

        self.dialog.wait_window()

    def _fit_geometry(self):
        """Sesuaikan ukuran dialog secara otomatis terhadap DPI scaling Windows agar footer tombol tidak terpotong (ver8.4)."""
        try:
            self.dialog.update_idletasks()
            dlg_w = max(460, self.dialog.winfo_reqwidth() + 8)
            dlg_h = max(380, self.dialog.winfo_reqheight() + 14)
            sw = self.dialog.winfo_screenwidth()
            sh = self.dialog.winfo_screenheight()
            dlg_w = min(dlg_w, max(360, sw - 40))
            dlg_h = min(dlg_h, max(280, sh - 60))
            target_parent = getattr(self, '_target_parent', None)
            if target_parent and target_parent.winfo_exists() and target_parent.winfo_width() > 100:
                rx = target_parent.winfo_rootx()
                ry = target_parent.winfo_rooty()
                rw = target_parent.winfo_width()
                rh = target_parent.winfo_height()
                x = max(0, rx + (rw - dlg_w) // 2)
                y = max(0, ry + (rh - dlg_h) // 2)
            else:
                x = max(0, (sw - dlg_w) // 2)
                y = max(0, (sh - dlg_h) // 2)
            x = min(x, max(0, sw - dlg_w))
            y = min(y, max(0, sh - dlg_h))
            self.dialog.geometry(f"{dlg_w}x{dlg_h}+{x}+{y}")
        except Exception:
            self.dialog.geometry("460x400")

    def _build_ui(self):
        # 1. Garis aksen 3px di bagian teratas
        bar_accent = tk.Frame(self.dialog, bg="#6366f1", height=3)
        bar_accent.pack(fill=tk.X, side=tk.TOP)

        # 2. Header Bar Gelap Minimalis (#1e293b)
        f_hdr = tk.Frame(self.dialog, bg="#1e293b", padx=18, pady=10)
        f_hdr.pack(fill=tk.X, side=tk.TOP)

        lbl_title = tk.Label(
            f_hdr, text=self.title_text.upper(),
            font=("Segoe UI", 10, "bold"), fg="#f8fafc", bg="#1e293b"
        )
        lbl_title.pack(anchor="w")

        # 3. Bottom Button Bar — WAJIB di-pack SEBELUM f_body agar tidak pernah tergencet pada Windows DPI 125%/150% (ver8.4)
        self.f_btn = tk.Frame(self.dialog, bg="#f8fafc", padx=16, pady=10, highlightthickness=1, highlightbackground="#e2e8f0")
        self.f_btn.pack(fill=tk.X, side=tk.BOTTOM)

        self.btn_cancel = tk.Button(
            self.f_btn, text=tr("btn_cancel_auth"),
            font=("Segoe UI", 9, "bold"),
            bg="#e2e8f0", fg="#334155", activebackground="#cbd5e1", activeforeground="#0f172a",
            relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            command=self._on_cancel
        )
        self.btn_cancel.pack(side=tk.RIGHT, padx=(8, 0))

        self.btn_ok = tk.Button(
            self.f_btn, text=tr("btn_authorize"),
            font=("Segoe UI", 9, "bold"),
            bg="#2563eb", fg="#ffffff", activebackground="#1d4ed8", activeforeground="#ffffff",
            relief="flat", bd=0, padx=16, pady=6, cursor="hand2",
            command=self._on_submit
        )
        self.btn_ok.pack(side=tk.RIGHT)

        # 4. Body Container
        f_body = tk.Frame(self.dialog, bg="#ffffff", padx=20, pady=14)
        f_body.pack(fill=tk.BOTH, expand=True)

        # Instruksi
        lbl_prompt = tk.Label(
            f_body, text=self.prompt_text,
            font=("Segoe UI", 9), fg="#334155", bg="#ffffff",
            justify="left", wraplength=410
        )
        lbl_prompt.pack(anchor="w", pady=(0, 8))

        # Badge / Card Tindakan yang Sedang Dicegat
        if self.action_name:
            f_action = tk.Frame(f_body, bg="#f1f5f9", padx=10, pady=6, highlightthickness=1, highlightbackground="#e2e8f0")
            f_action.pack(fill=tk.X, pady=(0, 12))
            lbl_act_lbl = tk.Label(f_action, text="Tindakan:" if i18n.get_lang() == "id" else "Action:", font=("Segoe UI", 8, "bold"), fg="#64748b", bg="#f1f5f9")
            lbl_act_lbl.pack(side=tk.LEFT)
            lbl_act_val = tk.Label(f_action, text=f" {self.action_name}", font=("Segoe UI", 9, "bold"), fg="#0f172a", bg="#f1f5f9", wraplength=330, justify="left")
            lbl_act_val.pack(side=tk.LEFT)

        # Input Username Admin
        tk.Label(f_body, text=tr("lbl_auth_username"), font=("Segoe UI", 9, "bold"), fg="#334155", bg="#ffffff").pack(anchor="w", pady=(0, 3))
        
        admin_users = []
        try:
            if hasattr(self.auth_manager, "get_all_users_details"):
                for u in self.auth_manager.get_all_users_details():
                    if u.get("role") in ("admin", "developer"):
                        admin_users.append(u.get("username"))
        except Exception:
            pass

        if not admin_users:
            admin_users = ["admin", "developer"]

        self.var_user = tk.StringVar(value=admin_users[0])
        self.ent_user = ttk.Combobox(f_body, textvariable=self.var_user, values=admin_users, font=("Segoe UI", 9), state="normal")
        self.ent_user.pack(fill=tk.X, pady=(0, 10))
        self.ent_user.bind("<<ComboboxSelected>>", lambda e: self.ent_pass.focus_set())

        # Input Password Admin
        tk.Label(f_body, text=tr("lbl_auth_password"), font=("Segoe UI", 9, "bold"), fg="#334155", bg="#ffffff").pack(anchor="w", pady=(0, 3))
        self.var_pass = tk.StringVar()
        self.ent_pass = ttk.Entry(f_body, textvariable=self.var_pass, show="*", font=("Segoe UI", 9))
        self.ent_pass.pack(fill=tk.X, pady=(0, 4))

        # Checkbox Tampilkan Password
        self.var_show_pass = tk.BooleanVar(value=False)
        def _toggle_pass():
            self.ent_pass.config(show="" if self.var_show_pass.get() else "*")
        chk_show = tk.Checkbutton(
            f_body, text=tr("login_chk_show"), variable=self.var_show_pass,
            command=_toggle_pass, bg="#ffffff", activebackground="#ffffff",
            font=("Segoe UI", 8), fg="#64748b"
        )
        chk_show.pack(anchor="w", pady=(0, 6))

        # Label Error
        self.lbl_err = tk.Label(f_body, text="", font=("Segoe UI", 8, "bold"), fg="#dc2626", bg="#ffffff", wraplength=410, justify="left")
        self.lbl_err.pack(anchor="w", pady=(0, 4))

    def _on_submit(self):
        username = self.var_user.get().strip().lower()
        password = self.var_pass.get().strip()

        if not username:
            self.lbl_err.config(text="Username tidak boleh kosong." if i18n.get_lang() == "id" else "Username cannot be empty.")
            self._fit_geometry()
            self.ent_user.focus_set()
            return

        if not password:
            self.lbl_err.config(text="Password tidak boleh kosong." if i18n.get_lang() == "id" else "Password cannot be empty.")
            self._fit_geometry()
            self.ent_pass.focus_set()
            return

        success, user_data, msg = self.auth_manager.authenticate(username, password)
        if not success:
            self.lbl_err.config(text=msg or tr("msg_auth_failed"))
            self._fit_geometry()
            self.var_pass.set("")
            self.ent_pass.focus_set()
            return

        role = str(user_data.get("role", "")).lower()
        if role not in ("admin", "developer"):
            self.lbl_err.config(text=tr("msg_auth_failed"))
            self._fit_geometry()
            self.var_pass.set("")
            self.ent_pass.focus_set()
            return

        # Otorisasi Berhasil!
        self.result = (True, username)
        try:
            self.dialog.grab_release()
        except Exception:
            pass
        self.dialog.destroy()

    def _on_cancel(self):
        self.result = (False, "")
        try:
            self.dialog.grab_release()
        except Exception:
            pass
        self.dialog.destroy()


def prompt_admin_authorization(parent, auth_manager, action_name="Tindakan Sistem", title=None, prompt=None) -> tuple:
    """
    Menampilkan dialog otorisasi admin modal secara synchronous.
    Mengembalikan: (is_authorized: bool, admin_username: str)
    """
    dlg = AdminAuthDialog(parent, auth_manager, action_name=action_name, title=title, prompt=prompt)
    return dlg.result
