# build_release.py
"""
Build & Packaging Automation Script for Omega MX System v6.8
1. Compiles main.py to standalone executable via PyInstaller using Omega_MX_System.spec.
2. Synchronizes runtime assets, default configurations, and folder structures into dist/Omega_MX_System/.
3. Compiles the official Windows installer using Inno Setup 6 (ISCC.exe).
4. Generates a production release summary with checksums and verification checks.
"""

import os
import sys
import shutil
import subprocess
import hashlib
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(BASE_DIR, "dist")
APP_DIST_DIR = os.path.join(DIST_DIR, "Omega_MX_System")
INSTALLER_OUTPUT_DIR = os.path.join(BASE_DIR, "installer_output")
SPEC_FILE = os.path.join(BASE_DIR, "Omega_MX_System.spec")
ISS_FILE = os.path.join(BASE_DIR, "inno setup.iss")

ISCC_LOCATIONS = [
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
    shutil.which("ISCC.exe") or ""
]

def get_iscc_path():
    for loc in ISCC_LOCATIONS:
        if loc and os.path.exists(loc):
            return loc
    return None

def compute_checksum(file_path):
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            sha256.update(chunk)
    return sha256.hexdigest()

def format_size(bytes_num):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_num < 1024.0:
            return f"{bytes_num:.2f} {unit}"
        bytes_num /= 1024.0
    return f"{bytes_num:.2f} TB"

def step_clean_previous_builds():
    print("[1/5] Memeriksa dan membersihkan sisa build sebelumnya...")
    build_dir = os.path.join(BASE_DIR, "build")
    if os.path.exists(build_dir):
        try:
            shutil.rmtree(build_dir)
            print("  -> Folder build/ dibersihkan.")
        except Exception as e:
            print(f"  -> Catatan: Gagal menghapus seluruh folder build/ ({e}), melanjutkan.")

def step_run_pyinstaller():
    print("[2/5] Mengompilasi aplikasi dengan PyInstaller (Omega_MX_System.spec)...")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", SPEC_FILE]
    result = subprocess.run(cmd, cwd=BASE_DIR)
    if result.returncode != 0:
        raise RuntimeError(f"PyInstaller gagal dengan return code {result.returncode}")
    
    exe_path = os.path.join(APP_DIST_DIR, "Omega_MX_System.exe")
    if not os.path.exists(exe_path):
        raise FileNotFoundError(f"File eksekutabel {exe_path} tidak ditemukan setelah build!")
    print(f"  -> Kompilasi berhasil: {exe_path} ({format_size(os.path.getsize(exe_path))})")

def step_prepare_dist_assets():
    print("[3/5] Memverifikasi integritas folder runtime di dist/Omega_MX_System...")
    
    # Folder assets
    dest_assets = os.path.join(APP_DIST_DIR, "assets")
    src_assets = os.path.join(BASE_DIR, "assets")
    if os.path.exists(src_assets):
        shutil.copytree(src_assets, dest_assets, dirs_exist_ok=True)
        print(f"  -> Folder assets/ disinkronkan ({len(os.listdir(dest_assets))} berkas).")

    # Folder data bawaan
    dest_data = os.path.join(APP_DIST_DIR, "data")
    os.makedirs(dest_data, exist_ok=True)
    for cfg_name in ["config.json", "users.json"]:
        src_cfg = os.path.join(BASE_DIR, "data", cfg_name)
        dst_cfg = os.path.join(dest_data, cfg_name)
        if os.path.exists(src_cfg):
            shutil.copy2(src_cfg, dst_cfg)
    print("  -> Template konfigurasi awal data/ disiapkan.")

    # Folder kerja runtime (history, logs, data/ng_captures)
    for sub in [os.path.join(APP_DIST_DIR, "history"),
                os.path.join(APP_DIST_DIR, "history", "checkpoints"),
                os.path.join(APP_DIST_DIR, "logs"),
                os.path.join(APP_DIST_DIR, "data", "ng_captures")]:
        os.makedirs(sub, exist_ok=True)
    print("  -> Struktur direktori kerja runtime (history, logs, ng_captures) siap.")

def step_compile_inno_setup():
    print("[4/5] Mengompilasi Setup Windows Installer menggunakan Inno Setup 6...")
    iscc_path = get_iscc_path()
    if not iscc_path:
        raise FileNotFoundError("Inno Setup Compiler (ISCC.exe) tidak ditemukan di sistem!")
    
    os.makedirs(INSTALLER_OUTPUT_DIR, exist_ok=True)
    cmd = [iscc_path, ISS_FILE]
    print(f"  -> Menjalankan: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=BASE_DIR)
    if result.returncode != 0:
        raise RuntimeError(f"Inno Setup gagal mengompilasi installer (return code: {result.returncode})")
    
    installer_exe = os.path.join(INSTALLER_OUTPUT_DIR, "Omega_MX_Setup_v6.8.exe")
    if not os.path.exists(installer_exe):
        raise FileNotFoundError(f"File installer {installer_exe} tidak ditemukan setelah kompilasi!")
    return installer_exe

def step_generate_summary(installer_path):
    print("[5/5] Memvalidasi hasil akhir installer...")
    file_size = os.path.getsize(installer_path)
    sha256 = compute_checksum(installer_path)
    print("\n" + "="*70)
    print("  HASIL BUILD OMEGA MX BATCH & QC SYSTEM v6.8")
    print("="*70)
    print(f"  Berkas Installer : {installer_path}")
    print(f"  Ukuran Berkas    : {format_size(file_size)} ({file_size:,} bytes)")
    print(f"  SHA-256 Checksum : {sha256}")
    print(f"  Serial Number    : SMARTEK-2026-OMEGA")
    print(f"  Web Analytics    : Port 5022 (Shortcut disertakan di Start Menu)")
    print("="*70 + "\n")

def main():
    start_time = time.time()
    print("="*70)
    print("MEMULAI PROSES BUILD & PACKAGING RESMI OMEGA MX v6.8")
    print("="*70)
    try:
        step_clean_previous_builds()
        step_run_pyinstaller()
        step_prepare_dist_assets()
        installer_path = step_compile_inno_setup()
        step_generate_summary(installer_path)
        print(f"Seluruh proses build selesai dalam {time.time() - start_time:.2f} detik!\n")
    except Exception as e:
        print(f"\n[FATAL ERROR] Build gagal: {e}\n")
        sys.exit(1)

if __name__ == "__main__":
    main()
