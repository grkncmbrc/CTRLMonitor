"""CTRLMonitor - DDC/CI monitor control for Windows (dxva2.dll via ctypes, no dependencies)."""
from __future__ import annotations

import ctypes
import re
from ctypes import wintypes
from dataclasses import dataclass, field

user32 = ctypes.WinDLL("user32", use_last_error=True)
dxva2 = ctypes.WinDLL("dxva2", use_last_error=True)

# ---------------------------------------------------------------- Win32 types
class PHYSICAL_MONITOR(ctypes.Structure):
    _fields_ = [("hPhysicalMonitor", wintypes.HANDLE),
                ("szPhysicalMonitorDescription", wintypes.WCHAR * 128)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
                ("szDevice", wintypes.WCHAR * 32)]


MONITORENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                                     ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                                       MONITORENUMPROC, wintypes.LPARAM]
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFOEXW)]

dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, ctypes.POINTER(wintypes.DWORD)]
dxva2.GetPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, wintypes.DWORD, ctypes.POINTER(PHYSICAL_MONITOR)]
dxva2.DestroyPhysicalMonitor.argtypes = [wintypes.HANDLE]
dxva2.GetVCPFeatureAndVCPFeatureReply.argtypes = [wintypes.HANDLE, wintypes.BYTE, ctypes.POINTER(wintypes.DWORD),
                                                  ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.DWORD)]
dxva2.SetVCPFeature.argtypes = [wintypes.HANDLE, wintypes.BYTE, wintypes.DWORD]
dxva2.GetCapabilitiesStringLength.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
dxva2.CapabilitiesRequestAndCapabilitiesReply.argtypes = [wintypes.HANDLE, ctypes.c_char_p, wintypes.DWORD]
dxva2.SaveCurrentSettings.argtypes = [wintypes.HANDLE]


# ---------------------------------------------------------------- VCP metadata
VCP_NAMES = {
    0x02: "New Control Value", 0x04: "Restore Factory Defaults", 0x05: "Restore Brightness/Contrast",
    0x06: "Restore Geometry", 0x08: "Restore Color Defaults", 0x0B: "Color Temp Increment",
    0x0C: "Color Temperature", 0x10: "Brightness", 0x12: "Contrast", 0x14: "Color Preset",
    0x16: "Red Gain", 0x18: "Green Gain", 0x1A: "Blue Gain", 0x52: "Active Control",
    0x60: "Input Source", 0x62: "Volume", 0x6C: "Red Black Level", 0x6E: "Green Black Level",
    0x70: "Blue Black Level", 0x72: "Gamma", 0x87: "Sharpness", 0x8D: "Audio Mute",
    0xAA: "Screen Orientation", 0xAC: "Horizontal Frequency", 0xAE: "Vertical Frequency",
    0xB2: "Sub-pixel Layout", 0xB6: "Display Technology", 0xC0: "Usage Time (hours)",
    0xC6: "Application Enable Key", 0xC8: "Controller Type", 0xC9: "Firmware Level", 0xCA: "OSD",
    0xCC: "OSD Language", 0xD6: "Power Mode", 0xDC: "Display Mode", 0xDF: "VCP Version",
}

INPUT_SOURCES = {
    0x01: "VGA 1", 0x02: "VGA 2", 0x03: "DVI 1", 0x04: "DVI 2", 0x05: "Composite 1",
    0x06: "Composite 2", 0x07: "S-Video 1", 0x08: "S-Video 2", 0x09: "Tuner 1", 0x0C: "Component 1",
    0x0D: "Component 2", 0x0F: "DisplayPort 1", 0x10: "DisplayPort 2", 0x11: "HDMI 1",
    0x12: "HDMI 2", 0x1B: "USB-C",
}

COLOR_PRESETS = {
    0x01: "sRGB", 0x02: "Native", 0x03: "4000K", 0x04: "5000K", 0x05: "6500K",
    0x06: "7500K", 0x07: "8200K", 0x08: "9300K", 0x09: "10000K", 0x0A: "11500K",
    0x0B: "User 1", 0x0C: "User 2", 0x0D: "User 3",
}

POWER_MODES = {0x01: "On", 0x02: "Standby", 0x03: "Suspend", 0x04: "Off (soft)", 0x05: "Off (hard)"}

MUTE = {0x01: "Muted", 0x02: "Sound on"}

OSD_LANGUAGES = {
    0x01: "Chinese (Trad.)", 0x02: "English", 0x03: "French", 0x04: "German", 0x05: "Italian",
    0x06: "Japanese", 0x07: "Korean", 0x08: "Portuguese", 0x09: "Russian", 0x0A: "Spanish",
    0x0B: "Swedish", 0x0C: "Turkish", 0x0D: "Chinese (Simp.)", 0x0E: "Portuguese (BR)",
    0x0F: "Arabic", 0x10: "Bulgarian", 0x11: "Croatian", 0x12: "Czech", 0x13: "Danish",
    0x14: "Dutch", 0x15: "Estonian", 0x16: "Finnish", 0x17: "Greek", 0x18: "Hebrew",
    0x19: "Hindi", 0x1A: "Hungarian", 0x1B: "Latvian", 0x1C: "Lithuanian", 0x1D: "Norwegian",
    0x1E: "Polish", 0x1F: "Romanian", 0x20: "Serbian", 0x21: "Slovak", 0x22: "Slovenian",
    0x23: "Thai", 0x24: "Ukrainian", 0x25: "Vietnamese",
}

VALUE_NAMES = {0x60: INPUT_SOURCES, 0x14: COLOR_PRESETS, 0xD6: POWER_MODES, 0x8D: MUTE, 0xCC: OSD_LANGUAGES}


class DDCError(Exception):
    pass


@dataclass
class Monitor:
    handle: int
    description: str
    device: str
    index: int
    caps: str | None = None
    supported: dict[int, list[int]] = field(default_factory=dict)  # code -> allowed values

    @property
    def model(self) -> str:
        return (parse_model(self.caps) if self.caps else None) or self.description

    @property
    def title(self) -> str:
        return f"{self.index + 1}: {self.model}  ({self.device})"

    # --- read/write
    def get(self, code: int) -> tuple[int, int]:
        cur, mx, typ = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
        if not dxva2.GetVCPFeatureAndVCPFeatureReply(self.handle, code, ctypes.byref(typ),
                                                     ctypes.byref(cur), ctypes.byref(mx)):
            raise DDCError(f"Could not read VCP 0x{code:02X} (error {ctypes.get_last_error()})")
        return cur.value, mx.value

    def set(self, code: int, value: int) -> None:
        if not dxva2.SetVCPFeature(self.handle, code, value):
            raise DDCError(f"Could not write VCP 0x{code:02X} = {value} (error {ctypes.get_last_error()})")

    def save(self) -> None:
        dxva2.SaveCurrentSettings(self.handle)

    def load_caps(self) -> str | None:
        if self.caps is not None:
            return self.caps
        n = wintypes.DWORD()
        if dxva2.GetCapabilitiesStringLength(self.handle, ctypes.byref(n)) and n.value:
            buf = ctypes.create_string_buffer(n.value)
            if dxva2.CapabilitiesRequestAndCapabilitiesReply(self.handle, buf, n.value):
                self.caps = buf.value.decode("ascii", "replace")
                self.supported = parse_vcp(self.caps)
        return self.caps


# ---------------------------------------------------------------- capabilities string
def _section(caps: str, key: str) -> str | None:
    i = caps.lower().find(key + "(")
    if i < 0:
        return None
    i += len(key) + 1
    depth, start = 1, i
    while i < len(caps) and depth:
        depth += {"(": 1, ")": -1}.get(caps[i], 0)
        i += 1
    return caps[start:i - 1]


def parse_model(caps: str) -> str | None:
    s = _section(caps, "model")
    return s.strip() if s else None


def parse_vcp(caps: str) -> dict[int, list[int]]:
    s = _section(caps, "vcp")
    out: dict[int, list[int]] = {}
    if not s:
        return out
    for m in re.finditer(r"([0-9A-Fa-f]{2})\s*(?:\(([^()]*)\))?", s):
        out[int(m.group(1), 16)] = [int(v, 16) for v in re.findall(r"[0-9A-Fa-f]{2}", m.group(2) or "")]
    return out


# ---------------------------------------------------------------- enumeration
_open: list[Monitor] = []


def close_all() -> None:
    for m in _open:
        dxva2.DestroyPhysicalMonitor(m.handle)
    _open.clear()


def enumerate_monitors() -> list[Monitor]:
    close_all()
    hmons: list[int] = []

    def cb(hmon, _hdc, _rect, _lp):
        hmons.append(hmon)
        return True

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(cb), 0)

    for hmon in hmons:
        info = MONITORINFOEXW(cbSize=ctypes.sizeof(MONITORINFOEXW))
        user32.GetMonitorInfoW(hmon, ctypes.byref(info))
        device = info.szDevice.replace("\\\\.\\", "")
        count = wintypes.DWORD()
        if not dxva2.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(count)) or not count.value:
            continue
        arr = (PHYSICAL_MONITOR * count.value)()
        if not dxva2.GetPhysicalMonitorsFromHMONITOR(hmon, count.value, arr):
            continue
        for pm in arr:
            _open.append(Monitor(pm.hPhysicalMonitor, pm.szPhysicalMonitorDescription, device, len(_open)))
    return list(_open)


def describe_value(code: int, value: int) -> str:
    names = VALUE_NAMES.get(code)
    if names:
        v = value & 0xFF if code == 0x60 else value
        return names.get(v, f"0x{v:02X}")
    return str(value)
