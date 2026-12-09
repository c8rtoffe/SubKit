"""Cross-platform native file picker helper for selecting local MKV/SRT files."""

import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
from typing import Optional

from utils.errors import SubtitleAppError

_DIALOG_LOCK = threading.Lock()

_COINIT_APARTMENTTHREADED = 0x2
_CLSCTX_INPROC_SERVER = 0x1
_FOS_FORCEFILESYSTEM = 0x00000040
_FOS_FILEMUSTEXIST = 0x00001000
_SIGDN_FILESYSPATH = 0x80058000
_HRESULT_CANCELLED = -2147023673  # 0x800704C7

if os.name == "nt":
    from ctypes import wintypes

    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

        @classmethod
        def from_string(cls, guid_str: str) -> "_GUID":
            cleaned = guid_str.strip("{}")
            parts = cleaned.split("-")
            d4 = bytes.fromhex(parts[3] + parts[4])
            return cls(
                int(parts[0], 16),
                int(parts[1], 16),
                int(parts[2], 16),
                (ctypes.c_ubyte * 8)(*d4),
            )

    class _COMDLG_FILTERSPEC(ctypes.Structure):
        _fields_ = [
            ("pszName", wintypes.LPCWSTR),
            ("pszSpec", wintypes.LPCWSTR),
        ]

    _CLSID_FILE_OPEN_DIALOG = _GUID.from_string("{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}")
    _IID_IFILE_OPEN_DIALOG = _GUID.from_string("{D57C7288-D4AD-4768-BE02-9D969532D960}")


def _enable_windows_dpi_awareness() -> None:
    """Enable DPI awareness on Windows so the native dialog renders sharply."""
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def _vtable_method(com_ptr: ctypes.c_void_p, index: int, restype, *argtypes):
    """Bind a COM interface method by vtable index."""
    vtable = ctypes.cast(
        ctypes.cast(com_ptr, ctypes.POINTER(ctypes.c_void_p))[0],
        ctypes.POINTER(ctypes.c_void_p),
    )
    func_type = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return func_type(vtable[index])


def _pick_via_ifileopendialog() -> Optional[str]:
    """Open the modern Windows Explorer IFileOpenDialog and return the selected path."""
    ole32 = ctypes.windll.ole32
    hr_init = ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
    should_uninit = hr_init in (0, 1)

    dialog_ptr = ctypes.c_void_p()
    shell_item_ptr = ctypes.c_void_p()
    path_ptr = wintypes.LPWSTR()

    try:
        hr = ole32.CoCreateInstance(
            ctypes.byref(_CLSID_FILE_OPEN_DIALOG),
            None,
            _CLSCTX_INPROC_SERVER,
            ctypes.byref(_IID_IFILE_OPEN_DIALOG),
            ctypes.byref(dialog_ptr),
        )
        if hr != 0 or not dialog_ptr.value:
            raise OSError(f"CoCreateInstance(FileOpenDialog) failed with HRESULT 0x{hr & 0xFFFFFFFF:08X}")

        set_title = _vtable_method(dialog_ptr, 17, ctypes.c_long, wintypes.LPCWSTR)
        set_title(dialog_ptr, "Select an MKV or SRT file")

        get_options = _vtable_method(dialog_ptr, 10, ctypes.c_long, ctypes.POINTER(wintypes.DWORD))
        set_options = _vtable_method(dialog_ptr, 9, ctypes.c_long, wintypes.DWORD)
        options = wintypes.DWORD()
        if get_options(dialog_ptr, ctypes.byref(options)) == 0:
            set_options(dialog_ptr, options.value | _FOS_FORCEFILESYSTEM | _FOS_FILEMUSTEXIST)

        filters = (_COMDLG_FILTERSPEC * 4)(
            _COMDLG_FILTERSPEC("MKV & SRT files (*.mkv;*.srt)", "*.mkv;*.srt"),
            _COMDLG_FILTERSPEC("Matroska Video (*.mkv)", "*.mkv"),
            _COMDLG_FILTERSPEC("SubRip Subtitles (*.srt)", "*.srt"),
            _COMDLG_FILTERSPEC("All files (*.*)", "*.*"),
        )
        set_file_types = _vtable_method(
            dialog_ptr, 4, ctypes.c_long, wintypes.UINT, ctypes.POINTER(_COMDLG_FILTERSPEC)
        )
        set_file_types(dialog_ptr, 4, filters)

        hwnd_owner = ctypes.windll.user32.GetForegroundWindow() or None
        show = _vtable_method(dialog_ptr, 3, ctypes.c_long, wintypes.HWND)
        hr_show = show(dialog_ptr, hwnd_owner)
        if hr_show == _HRESULT_CANCELLED:
            return None
        if hr_show != 0:
            raise OSError(f"IFileOpenDialog::Show failed with HRESULT 0x{hr_show & 0xFFFFFFFF:08X}")

        get_result = _vtable_method(dialog_ptr, 20, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p))
        hr_res = get_result(dialog_ptr, ctypes.byref(shell_item_ptr))
        if hr_res != 0 or not shell_item_ptr.value:
            raise OSError(f"IFileOpenDialog::GetResult failed with HRESULT 0x{hr_res & 0xFFFFFFFF:08X}")

        get_display_name = _vtable_method(
            shell_item_ptr, 5, ctypes.c_long, wintypes.DWORD, ctypes.POINTER(wintypes.LPWSTR)
        )
        hr_name = get_display_name(shell_item_ptr, _SIGDN_FILESYSPATH, ctypes.byref(path_ptr))
        if hr_name != 0 or not path_ptr.value:
            raise OSError(f"IShellItem::GetDisplayName failed with HRESULT 0x{hr_name & 0xFFFFFFFF:08X}")

        return str(Path(path_ptr.value))
    finally:
        if path_ptr.value:
            ole32.CoTaskMemFree(path_ptr)
        if shell_item_ptr.value:
            release_item = _vtable_method(shell_item_ptr, 2, ctypes.c_ulong)
            release_item(shell_item_ptr)
        if dialog_ptr.value:
            release_dialog = _vtable_method(dialog_ptr, 2, ctypes.c_ulong)
            release_dialog(dialog_ptr)
        if should_uninit:
            ole32.CoUninitialize()


def _pick_via_macos() -> Optional[str]:
    """Open macOS Finder file chooser via osascript."""
    script = (
        'POSIX path of (choose file with prompt "Select an MKV or SRT file" '
        'of type {"mkv", "srt"})'
    )
    proc = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        stderr = (proc.stderr or "").lower()
        if "user canceled" in stderr or "-128" in stderr:
            return None
        raise OSError(proc.stderr or "macOS file picker failed")
    selected = proc.stdout.strip()
    return selected or None


def _pick_via_linux() -> Optional[str]:
    """Open Linux file dialog via zenity, kdialog, or Tkinter if available."""
    if shutil.which("zenity"):
        proc = subprocess.run(
            [
                "zenity",
                "--file-selection",
                "--title=Select an MKV or SRT file",
                "--file-filter=MKV & SRT files | *.mkv *.srt",
                "--file-filter=All files | *",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip() or None
        if proc.returncode == 1:
            return None

    if shutil.which("kdialog"):
        proc = subprocess.run(
            [
                "kdialog",
                "--getopenfilename",
                str(Path.home()),
                "*.mkv *.srt | MKV & SRT files",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode == 0:
            return proc.stdout.strip() or None
        if proc.returncode == 1:
            return None

    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        selected = filedialog.askopenfilename(
            title="Select an MKV or SRT file",
            filetypes=[
                ("MKV & SRT files", "*.mkv *.srt"),
                ("Matroska Video", "*.mkv"),
                ("SubRip Subtitles", "*.srt"),
                ("All files", "*.*"),
            ],
        )
        root.destroy()
        return selected or None
    except Exception as exc:
        raise OSError("No desktop file picker available") from exc


def pick_mkv_file() -> Optional[str]:
    """Open a native file dialog on the local machine and return the selected path."""
    with _DIALOG_LOCK:
        try:
            if os.name == "nt":
                _enable_windows_dpi_awareness()
                return _pick_via_ifileopendialog()
            if sys.platform == "darwin":
                return _pick_via_macos()
            return _pick_via_linux()
        except OSError as exc:
            raise SubtitleAppError(
                "Could not open the native file picker dialog on this system.",
                status_code=500,
                error_code="file_picker_unavailable",
            ) from exc
