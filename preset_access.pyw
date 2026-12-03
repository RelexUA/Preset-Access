import sys
sys.coinit_flags = 0  # нужно, чтобы pywinauto работал из фоновых потоков

import ctypes
import ctypes.wintypes as wt
import os
import queue
import threading
import time
import tkinter as tk
import winreg

import comtypes
import pystray
from PIL import Image, ImageDraw
from pywinauto import Desktop

PRESETS = ["Game", "Movie", "Music", "Voice", "Custom 1", "Custom 2", "Custom 3"]
APP_ID = r"shell:appsFolder\DolbyLaboratories.DolbyAccess_rz1tebttyb220!App"
FROZEN = getattr(sys, "frozen", False)  # запущено из exe
APP_PATH = sys.executable if FROZEN else os.path.abspath(__file__)
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.dirname(APP_PATH)), "Preset Access")
os.makedirs(DATA_DIR, exist_ok=True)
LOG = os.path.join(DATA_DIR, "dolby_log.txt")

current = None
busy = threading.Lock()
events = queue.Queue()
popup = None
user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass
HIDDEN = (-32000, -32000)  # за пределами экрана


def find_window():
    for w in Desktop(backend="uia").windows():
        if w.window_text() == "Dolby Access":
            return w
    return None


class PLACEMENT(ctypes.Structure):
    _fields_ = [("length", wt.UINT), ("flags", wt.UINT), ("showCmd", wt.UINT),
                ("ptMin", wt.POINT), ("ptMax", wt.POINT), ("rect", wt.RECT)]


def set_alpha(hwnd, alpha):
    """Делает окно прозрачным (0) или обычным (255)."""
    style = user32.GetWindowLongW(hwnd, -20)
    user32.SetWindowLongW(hwnd, -20, style | 0x80000)
    user32.SetLayeredWindowAttributes(hwnd, 0, alpha, 2)


def dolby_hwnd():
    return user32.FindWindowW("ApplicationFrameWindow", "Dolby Access")


def hide_early(stop):
    """Прячет окно сразу при появлении, пока оно ещё запускается."""
    while not stop.is_set():
        hwnd = dolby_hwnd()
        if hwnd:
            set_alpha(hwnd, 0)
            user32.SetWindowPos(hwnd, 0, *HIDDEN, 0, 0, 0x0001 | 0x0004 | 0x0010)
        time.sleep(0.002)


def move_window(hwnd, x, y):
    """Показывает окно в точке (x, y), не отдавая ему фокус."""
    hidden = (x, y) == HIDDEN
    if hidden:
        set_alpha(hwnd, 0)
    p = PLACEMENT()
    p.length = ctypes.sizeof(p)
    user32.GetWindowPlacement(hwnd, ctypes.byref(p))
    w, h = p.rect.right - p.rect.left, p.rect.bottom - p.rect.top
    p.rect = wt.RECT(x, y, x + w, y + h)
    p.flags = 0
    p.showCmd = 4  # SW_SHOWNOACTIVATE
    user32.SetWindowPlacement(hwnd, ctypes.byref(p))
    user32.SetWindowPos(hwnd, 1, x, y, 0, 0, 0x0001 | 0x0010)
    if not hidden:
        set_alpha(hwnd, 255)


def press(win, name):
    """Нажимает кнопку средствами Windows, без мыши."""
    for el in win.descendants():
        try:
            if el.window_text().strip().lower() != name.lower():
                continue
        except Exception:
            continue
        for _ in range(3):
            for action in ("select", "invoke"):
                try:
                    if action == "select":
                        el.iface_selection_item.Select()
                    else:
                        el.iface_invoke.Invoke()
                    return True
                except Exception:
                    pass
            el = el.parent()
            if el is None or el.handle == win.handle:
                break
    return False


def apply_preset(name):
    global current
    if not busy.acquire(blocking=False):
        return
    comtypes.CoInitialize()
    win = None
    previous = user32.GetForegroundWindow()
    stop = threading.Event()
    try:
        win = find_window()
        launched = win is None
        if launched:
            run(hide_early, stop)
            os.startfile(APP_ID)
        deadline = time.time() + 40
        while time.time() < deadline:
            try:
                win = find_window()
                if win:
                    move_window(win.handle, *HIDDEN)
                    if launched:
                        user32.SetForegroundWindow(previous)
                    if press(win, name):
                        current = name
                        events.put("redraw")
                        return
                    press(win, "SETTINGS")
            except Exception as e:
                log(repr(e))
            time.sleep(0.3)
        log(f"Preset not found: {name}")
        if win:
            for el in win.descendants():
                log(f"{el.element_info.control_type}: {el.window_text()}")
        icon.notify(tr("fail"), tr("title"))
    except Exception as e:
        log(repr(e))
        icon.notify(tr("error"), tr("title"))
    finally:
        stop.set()
        comtypes.CoUninitialize()
        busy.release()


def log(text):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(text + "\n")


def show_dolby():
    os.startfile(APP_ID)
    comtypes.CoInitialize()
    try:
        for _ in range(60):
            win = find_window()
            if win:
                move_window(win.handle, 100, 100)
                user32.SetForegroundWindow(win.handle)
                return
            time.sleep(0.3)
    finally:
        comtypes.CoUninitialize()


def make_icon():
    """Звуковая волна с градиентом на прозрачном фоне."""
    size = 256
    ramp = Image.new("RGBA", (size, size))
    d = ImageDraw.Draw(ramp)
    left, right = (45, 225, 195), (135, 90, 255)
    for x in range(size):
        t = x / (size - 1)
        d.line((x, 0, x, size), fill=tuple(int(a + (b - a) * t) for a, b in zip(left, right)) + (255,))
    mask = Image.new("L", (size, size), 0)
    m = ImageDraw.Draw(mask)
    for x, h in zip((10, 61, 112, 163, 214), (80, 160, 236, 160, 80)):
        m.rounded_rectangle((x, 128 - h // 2, x + 32, 128 + h // 2), 16, fill=255)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.paste(ramp, (0, 0), mask)
    return img.resize((64, 64), Image.LANCZOS)


APP_KEY = r"Software\PresetAccess"
TEXT = {
    "en": {"title": "Dolby presets", "open": "Open Dolby Access", "auto": "Run at startup",
           "lang": "Русский язык", "exit": "Exit",
           "fail": "Failed. See dolby_log.txt", "error": "Error. See dolby_log.txt"},
    "ru": {"title": "Dolby пресеты", "open": "Открыть Dolby Access", "auto": "Автозапуск",
           "lang": "English", "exit": "Выход",
           "fail": "Не получилось. Подробности в dolby_log.txt",
           "error": "Ошибка. Подробности в dolby_log.txt"},
}


def load_language():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APP_KEY) as key:
            value = winreg.QueryValueEx(key, "Language")[0]
        return value if value in TEXT else "en"
    except OSError:
        return "en"


language = load_language()


def tr(name):
    return TEXT[language][name]


def toggle_language():
    global language
    language = "ru" if language == "en" else "en"
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APP_KEY) as key:
            winreg.SetValueEx(key, "Language", 0, winreg.REG_SZ, language)
    except OSError as e:
        log(repr(e))
    icon.title = tr("title")


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "PresetAccess"


def autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, RUN_NAME)
        return True
    except OSError:
        return False


def toggle_autostart():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if autostart_enabled():
                winreg.DeleteValue(key, RUN_NAME)
            else:
                pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                command = f'"{APP_PATH}"' if FROZEN else f'"{pythonw}" "{APP_PATH}"'
                winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, command)
    except OSError as e:
        log(repr(e))


BG, HOVER, FG, DIM, ACCENT = "#202020", "#333333", "#f2f2f2", "#9a9a9a", "#1b96b2"


def close_menu():
    global popup
    if popup:
        popup.destroy()
        popup = None


def add_row(box, text, command, active=False, color=FG):
    k = root.winfo_fpixels("1i") / 96
    row = tk.Frame(box, bg=BG, cursor="hand2")
    row.pack(fill="x", padx=4)
    mark = tk.Frame(row, bg=ACCENT if active else BG, width=int(3 * k), height=int(14 * k))
    mark.pack(side="left")
    label = tk.Label(row, text=text, bg=BG, fg=color, anchor="w",
                     font=("Segoe UI Semibold" if active else "Segoe UI", 9),
                     padx=int(8 * k), pady=int(1 * k), width=17)
    label.pack(side="left", fill="x", expand=True)

    def paint(c):
        row.config(bg=c)
        label.config(bg=c)
        mark.config(bg=ACCENT if active else c)

    row.bind("<Enter>", lambda e: paint(HOVER))
    row.bind("<Leave>", lambda e: paint(BG))
    for w in (row, label, mark):
        w.bind("<ButtonRelease-1>", lambda e: (close_menu(), command()))


def run(func, *args):
    threading.Thread(target=func, args=args, daemon=True).start()


def quit_app():
    try:
        hwnd = dolby_hwnd()
        if hwnd:
            move_window(hwnd, 100, 100)  # возвращаем Dolby на экран
            user32.ShowWindow(hwnd, 6)  # и сворачиваем
    except Exception as e:
        log(repr(e))
    finally:
        icon.stop()
        root.destroy()
        os._exit(0)


def open_menu():
    global popup
    close_menu()
    pos = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pos))
    popup = tk.Toplevel(root, bg=BG)
    popup.withdraw()
    popup.overrideredirect(True)
    popup.attributes("-topmost", True)
    tk.Label(popup, text=tr("title"), bg=BG, fg=DIM, anchor="w",
             font=("Segoe UI", 8)).pack(fill="x", padx=14, pady=(5, 1))
    for n in PRESETS:
        add_row(popup, n, lambda n=n: run(apply_preset, n), n == current)
    tk.Frame(popup, bg=HOVER, height=1).pack(fill="x", padx=10, pady=3)
    add_row(popup, tr("open"), lambda: run(show_dolby), color=DIM)
    add_row(popup, tr("lang"), toggle_language, color=DIM)
    add_row(popup, tr("auto"), toggle_autostart, autostart_enabled(), color=DIM)
    add_row(popup, tr("exit"), quit_app, color=DIM)
    tk.Frame(popup, bg=BG, height=4).pack()
    popup.update_idletasks()
    w, h = popup.winfo_reqwidth(), popup.winfo_reqheight()
    popup.geometry(f"{w}x{h}+{pos.x - w // 2}+{pos.y - h - 20}")
    popup.deiconify()
    popup.update_idletasks()
    hwnd = user32.GetParent(popup.winfo_id()) or popup.winfo_id()
    corner = ctypes.c_int(2)  # скруглённые углы (Windows 11)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), 4)
    user32.SetForegroundWindow(hwnd)
    popup.focus_force()
    popup.bind("<Escape>", lambda e: close_menu())
    popup.bind("<FocusOut>", lambda e: root.after(100, check_focus))


def check_focus():
    if popup and popup.focus_displayof() is None:
        close_menu()


def poll():
    while not events.empty():
        event = events.get()
        if event == "menu":
            open_menu()
        elif event == "redraw" and popup:
            close_menu()
    root.after(50, poll)


class TrayIcon(pystray.Icon):
    def _on_notify(self, wparam, lparam):
        if lparam in (0x0202, 0x0205):  # левый или правый клик
            events.put("menu")


root = tk.Tk()
root.withdraw()
icon = TrayIcon("preset_access", make_icon(), tr("title"))
icon.run_detached()
poll()
root.mainloop()
