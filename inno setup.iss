[Setup]
; AppId ini penting untuk update versi di masa depan agar tidak tumpang tindih
AppId={{SMARTEK-OMEGA-MX-V6-2026}}

; 1. HAK ADMIN (UAC Prompt akan muncul saat installer dibuka)
PrivilegesRequired=admin

; 2. LICENSE & README
LicenseFile=license.txt
InfoBeforeFile=readme.txt

; 3. MENGAKTIFKAN HALAMAN SERIAL NUMBER & USER INFO
UserInfoPage=yes

; Identitas Software
AppName=Omega MX Batch & QC System
AppVersion=8.5
AppPublisher=PT SMARTEK SISTEM INOVASI
AppPublisherURL=http://www.smartek.co.id/
; Install di Program Files 64-bit
DefaultDirName={autopf}\Omega_MX_System
DefaultGroupName=PT SMARTEK

; Ikon & Output Installer
SetupIconFile=assets\setup_icon.ico
OutputDir=installer_output
OutputBaseFilename=Omega_MX_Setup_v8.5
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64

[Registry]
; Memaksa Windows untuk selalu menjalankan file .exe ini sebagai Administrator (RUNASADMIN)
Root: HKLM; Subkey: "SOFTWARE\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers"; ValueType: string; ValueName: "{app}\Omega_MX_System.exe"; ValueData: "~ RUNASADMIN"; Flags: uninsdeletevalue

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Dirs]
; Izin modifikasi folder agar penyimpanan riwayat (history), data, captures, dan log sistem berjalan lancar tanpa terhalang proteksi Program Files
Name: "{app}"; Permissions: users-modify
Name: "{app}\history"; Permissions: users-modify
Name: "{app}\history\checkpoints"; Permissions: users-modify
Name: "{app}\logs"; Permissions: users-modify
Name: "{app}\data"; Permissions: users-modify
Name: "{app}\data\ng_captures"; Permissions: users-modify
Name: "{app}\assets"; Permissions: users-modify

[Files]
; 1. Eksekutabel utama & dependensi bawaan PyInstaller
Source: "dist\Omega_MX_System\Omega_MX_System.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\Omega_MX_System\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "dist\Omega_MX_System\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs

; 2. Data konfigurasi bawaan (HANYA jika belum ada & tidak pernah dihapus saat uninstall agar settingan & akun user aman saat update/install ulang)
Source: "data\config.json"; DestDir: "{app}\data"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "data\users.json"; DestDir: "{app}\data"; Flags: onlyifdoesntexist uninsneveruninstall

; 3. Berkas Dokumentasi & Lisensi
Source: "readme.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "license.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Omega MX System"; Filename: "{app}\Omega_MX_System.exe"; WorkingDir: "{app}"; IconFilename: "{app}\assets\omega_icon.ico"
Name: "{group}\Web Analytics Dashboard"; Filename: "http://localhost:5022"; IconFilename: "{app}\assets\setup_icon.ico"
Name: "{group}\{cm:UninstallProgram,Omega MX System}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Omega MX System"; Filename: "{app}\Omega_MX_System.exe"; WorkingDir: "{app}"; Tasks: desktopicon; IconFilename: "{app}\assets\omega_icon.ico"

[Run]
Filename: "{app}\Omega_MX_System.exe"; Description: "{cm:LaunchProgram,Omega MX System}"; Flags: nowait postinstall skipifsilent

[Code]
// LOGIKA VALIDASI SERIAL NUMBER (PASCAL SCRIPT)
function CheckSerial(Serial: String): Boolean;
begin
  // Serial Resmi PT SMARTEK SISTEM INOVASI untuk Omega MX V5
  if Trim(Uppercase(Serial)) = 'SMARTEK-2026-OMEGA' then
    Result := True
  else
    Result := False;
end;