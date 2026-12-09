"""CTRLMonitor — change your monitor's OSD settings from Windows over DDC/CI.

GUI:   py ctrlmonitor.py
CLI:   py ctrlmonitor.py --list
       py ctrlmonitor.py --get 10 [--monitor 1]
       py ctrlmonitor.py --set 10 60 [--monitor 1]     (codes are hex: 10 = brightness)
       py ctrlmonitor.py --profile "Night" [--monitor 1]
"""
from __future__ import annotations

import argparse
import ctypes
import json
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

import ddc
import i18n
from i18n import t

HERE = Path(__file__).resolve().parent
PROFILE_FILE = HERE / "profiles.json"
CONFIG_FILE = HERE / "config.json"

PICTURE = [0x10, 0x12, 0x87, 0x72]
RGB = [0x16, 0x18, 0x1A]
PROFILE_CODES = [0x10, 0x12, 0x87, 0x14, 0x16, 0x18, 0x1A, 0x62, 0x8D]
READ_CODES = PICTURE + RGB + [0x14, 0x60, 0x62, 0x8D, 0xD6, 0xCC]

# palette
BG, SIDE, CARD, BORDER = "#0f1115", "#161920", "#1c2029", "#2a303c"
BTN, BTN_HOVER = "#262b36", "#323949"
TEXT, MUTED, DIM = "#eef0f4", "#a9b1c0", "#6f7889"
ACCENT, ACCENT_HOVER, DANGER = "#4f8cff", "#6b9fff", "#e5534b"
TRACK = "#2e3442"
FONT = "Segoe UI"


def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def save_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- background worker
class Worker:
    """DDC calls are slow (~50 ms each) and must not overlap: run them on one thread."""

    def __init__(self, root: tk.Tk):
        self.root, self.jobs, self.results = root, queue.Queue(), queue.Queue()
        threading.Thread(target=self._run, daemon=True).start()
        self._poll()

    def submit(self, fn, done=None):
        self.jobs.put((fn, done))

    def _run(self):
        while True:
            fn, done = self.jobs.get()
            try:
                self.results.put((done, fn(), None))
            except Exception as e:  # noqa: BLE001
                self.results.put((None, None, e))

    def _poll(self):
        try:
            while True:
                cb, res, err = self.results.get_nowait()
                if err is not None:
                    self.root.show_error(err)
                elif cb:
                    cb(res)
        except queue.Empty:
            pass
        self.root.after(30, self._poll)


# ---------------------------------------------------------------- widgets
class Button(tk.Label):
    """Flat button with hover; tk.Button ignores colors in some Windows themes."""

    def __init__(self, master, text, command, kind="normal", **kw):
        self.colors = {"normal": (BTN, BTN_HOVER, TEXT), "accent": (ACCENT, ACCENT_HOVER, "#ffffff"),
                       "danger": (BTN, DANGER, "#ffb4ae"), "ghost": (master["bg"], BTN, MUTED)}[kind]
        bg, _, fg = self.colors
        super().__init__(master, text=text, bg=bg, fg=fg, font=(FONT, 10), cursor="hand2",
                         padx=kw.pop("padx", 12), pady=kw.pop("pady", 6), **kw)
        self.command = command
        self.bind("<Enter>", lambda _: self.configure(bg=self.colors[1],
                                                      fg="#ffffff" if kind == "danger" else self["fg"]))
        self.bind("<Leave>", lambda _: self.configure(bg=self.colors[0], fg=self.colors[2]))
        self.bind("<Button-1>", lambda _: self.command())


class Slider(tk.Canvas):
    def __init__(self, master, to, value, command, scale):
        self.s = scale
        super().__init__(master, height=int(26 * scale), bg=master["bg"], highlightthickness=0,
                         bd=0, cursor="hand2", takefocus=1)
        self.to, self.value, self.command = max(1, to), value, command
        self.bind("<Configure>", lambda _: self.draw())
        self.bind("<Button-1>", self._click)
        self.bind("<B1-Motion>", self._click)
        self.bind("<MouseWheel>", lambda e: self.set(self.value + (1 if e.delta > 0 else -1)))
        self.bind("<Left>", lambda _: self.set(self.value - 1))
        self.bind("<Right>", lambda _: self.set(self.value + 1))
        self.bind("<FocusIn>", lambda _: self.draw())
        self.bind("<FocusOut>", lambda _: self.draw())

    def _geom(self):
        pad = int(10 * self.s)
        return pad, max(pad + 1, self.winfo_width() - pad), int(13 * self.s)

    def _click(self, e):
        self.focus_set()
        x0, x1, _ = self._geom()
        self.set(round((e.x - x0) / (x1 - x0) * self.to))

    def set(self, v, notify=True):
        v = max(0, min(self.to, int(v)))
        if v == self.value:
            return
        self.value = v
        self.draw()
        if notify:
            self.command(v)

    def draw(self):
        self.delete("all")
        x0, x1, y = self._geom()
        x = x0 + (x1 - x0) * self.value / self.to
        w, r = int(6 * self.s), int(8 * self.s)
        self.create_line(x0, y, x1, y, fill=TRACK, width=w, capstyle="round")
        if self.value > 0:
            self.create_line(x0, y, x, y, fill=ACCENT, width=w, capstyle="round")
        ring = ACCENT_HOVER if self.focus_get() is self else ACCENT
        self.create_oval(x - r, y - r, x + r, y + r, fill="#ffffff", outline=ring, width=int(2 * self.s))


class Segmented(tk.Frame):
    """A row of pill buttons; one is selected."""

    def __init__(self, master, options, selected, command, per_row=6):
        super().__init__(master, bg=master["bg"])
        self.command, self.items, self.selected = command, {}, selected
        for i, (value, label) in enumerate(options):
            lbl = tk.Label(self, text=label, font=(FONT, 10), padx=12, pady=6, cursor="hand2")
            lbl.grid(row=i // per_row, column=i % per_row, padx=(0, 6), pady=(0, 6), sticky="ew")
            lbl.bind("<Button-1>", lambda _e, v=value: self._pick(v))
            lbl.bind("<Enter>", lambda _e, v=value, l=lbl: v != self.selected and l.configure(bg=BTN_HOVER))
            lbl.bind("<Leave>", lambda _e: self.paint())
            self.items[value] = lbl
        self.paint()

    def _pick(self, v):
        if self.command(v) is not False:
            self.selected = v
        self.paint()

    def paint(self):
        for v, lbl in self.items.items():
            on = v == self.selected
            lbl.configure(bg=ACCENT if on else BTN, fg="#ffffff" if on else TEXT,
                          font=(FONT, 10, "bold" if on else "normal"))


class Dropdown(tk.Menubutton):
    def __init__(self, master, options, selected, command):
        super().__init__(master, font=(FONT, 10), bg=BTN, fg=TEXT, activebackground=BTN_HOVER,
                         activeforeground=TEXT, relief="flat", bd=0, padx=12, pady=6, cursor="hand2",
                         anchor="w", direction="below")
        self.labels = dict(options)
        menu = tk.Menu(self, tearoff=0, bg=CARD, fg=TEXT, activebackground=ACCENT,
                       activeforeground="#ffffff", font=(FONT, 10), bd=0)
        for v, label in options:
            menu.add_command(label=label, command=lambda v=v: self._pick(v))
        self["menu"] = menu
        self.command = command
        self._show(selected)

    def _show(self, v):
        self.configure(text=f"{self.labels.get(v, '—')}   ▾")

    def _pick(self, v):
        self.command(v)
        self._show(v)


# ---------------------------------------------------------------- app
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.scale = self.winfo_fpixels("1i") / 96
        self.title("CTRLMonitor")
        self.configure(bg=BG)
        self.geometry(f"{int(1040 * self.scale)}x{int(760 * self.scale)}")
        self.minsize(int(900 * self.scale), int(660 * self.scale))
        self.option_add("*Font", (FONT, 10))
        self.config_data = load_json(CONFIG_FILE, {})
        i18n.LANG = self.config_data.get("lang", "en")
        self.worker = Worker(self)
        self.monitors: list[ddc.Monitor] = []
        self.mon: ddc.Monitor | None = None
        self.values: dict[int, tuple[int, int]] = {}
        self.pending: dict[int, int] = {}
        self.debounce: dict[int, str] = {}
        self.adv: tk.Toplevel | None = None
        self._ttk_style()
        self.build()
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh_monitors()

    # ------------------------------------------------------------ layout
    def _ttk_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT,
                    rowheight=int(26 * self.scale), borderwidth=0, font=(FONT, 10))
        s.configure("Treeview.Heading", background=BTN, foreground=TEXT, relief="flat", font=(FONT, 10, "bold"))
        s.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", "#ffffff")])
        s.map("Treeview.Heading", background=[("active", BTN_HOVER)])
        s.configure("Vertical.TScrollbar", background=BTN, troughcolor=CARD, bordercolor=CARD, arrowcolor=MUTED)

    def build(self):
        for w in self.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        self.status = tk.StringVar(value=t("ready"))

        side = tk.Frame(self, bg=SIDE, width=int(260 * self.scale))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo = tk.Frame(side, bg=SIDE)
        logo.pack(fill="x", padx=18, pady=(18, 22))
        tk.Label(logo, text="CTRL", bg=SIDE, fg=ACCENT, font=(FONT, 18, "bold")).pack(side="left")
        tk.Label(logo, text="Monitor", bg=SIDE, fg=TEXT, font=(FONT, 18)).pack(side="left")

        self._section(side, t("monitors"))
        self.mon_list = tk.Frame(side, bg=SIDE)
        self.mon_list.pack(fill="x", padx=12)
        Button(side, t("refresh"), self.refresh_monitors, "ghost", anchor="w").pack(fill="x", padx=12, pady=(4, 0))

        self._section(side, t("profiles"))
        self.prof_list = tk.Listbox(side, bg=CARD, fg=TEXT, selectbackground=ACCENT, selectforeground="#ffffff",
                                    highlightthickness=0, bd=0, activestyle="none", font=(FONT, 10), height=7)
        self.prof_list.pack(fill="x", padx=12)
        self.prof_list.bind("<Double-1>", lambda _: self.apply_profile())
        self.prof_hint = tk.Label(side, bg=SIDE, fg=DIM, font=(FONT, 9), justify="left",
                                  wraplength=int(230 * self.scale))
        pb = tk.Frame(side, bg=SIDE)
        pb.pack(fill="x", padx=12, pady=8)
        Button(pb, t("apply"), self.apply_profile, "accent").pack(side="left")
        Button(pb, t("save"), self.save_profile).pack(side="left", padx=6)
        Button(pb, "✕", self.delete_profile, "danger", padx=10).pack(side="left")
        self.prof_hint.pack(fill="x", padx=14)
        self.load_profiles()

        lang = tk.Frame(side, bg=SIDE)
        lang.pack(side="bottom", fill="x", padx=12, pady=14)
        tk.Label(lang, text=t("language"), bg=SIDE, fg=DIM, font=(FONT, 9, "bold")).pack(anchor="w", pady=(0, 6))
        Segmented(lang, [("en", "English"), ("tr", "Türkçe")], i18n.LANG, self.set_lang).pack(anchor="w")

        main = tk.Frame(self, bg=BG)
        main.pack(side="left", fill="both", expand=True)
        tk.Label(main, textvariable=self.status, bg=BG, fg=MUTED, font=(FONT, 9), anchor="w",
                 padx=24, pady=8).pack(side="bottom", fill="x")

        head = tk.Frame(main, bg=BG)
        head.pack(fill="x", padx=24, pady=(20, 10))
        self.head_title = tk.Label(head, text="—", bg=BG, fg=TEXT, font=(FONT, 20, "bold"), anchor="w")
        self.head_title.pack(side="left")
        self.head_sub = tk.Label(head, text="", bg=BG, fg=MUTED, font=(FONT, 10), anchor="w")
        self.head_sub.pack(side="left", padx=12, pady=(8, 0))
        Button(head, t("advanced"), self.open_advanced).pack(side="right")
        Button(head, "⟳  " + t("reload"), self.read_values).pack(side="right", padx=8)

        self.body = tk.Frame(main, bg=BG)
        self.body.pack(fill="both", expand=True, padx=24)
        self.render_monitors()
        self.render_controls()

    def _section(self, parent, text):
        tk.Label(parent, text=text, bg=parent["bg"], fg=DIM, font=(FONT, 9, "bold"),
                 anchor="w").pack(fill="x", padx=18, pady=(14, 6))

    def card(self, parent, title, **grid):
        outer = tk.Frame(parent, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        outer.grid(sticky="nsew", padx=(0, 12), pady=(0, 12), **grid)
        tk.Label(outer, text=title, bg=CARD, fg=TEXT, font=(FONT, 12, "bold"), anchor="w").pack(fill="x", padx=16, pady=(12, 6))
        inner = tk.Frame(outer, bg=CARD)
        inner.pack(fill="both", expand=True, padx=16, pady=(0, 12))
        inner.columnconfigure(1, weight=1)
        return inner

    def set_lang(self, lang):
        i18n.LANG = lang
        self.config_data["lang"] = lang
        save_json(CONFIG_FILE, self.config_data)
        if self.adv:
            self.adv.destroy()
            self.adv = None
        self.build()

    # ------------------------------------------------------------ monitors
    def refresh_monitors(self):
        self.status.set(t("searching"))

        def job():
            ms = ddc.enumerate_monitors()
            for m in ms:
                m.load_caps()
            return ms

        self.worker.submit(job, self._got_monitors)

    def _got_monitors(self, ms):
        self.monitors = ms
        if not ms:
            self.mon, self.values = None, {}
            self.status.set(t("no_monitor"))
            self.render_monitors()
            self.render_controls()
            return
        prev = self.config_data.get("last_monitor", 0)
        self.select_monitor(ms[prev] if prev < len(ms) else ms[0])

    def render_monitors(self):
        for w in self.mon_list.winfo_children():
            w.destroy()
        for m in self.monitors:
            on = m is self.mon
            bg = ACCENT if on else SIDE
            f = tk.Frame(self.mon_list, bg=bg, cursor="hand2")
            f.pack(fill="x", pady=2)
            a = tk.Label(f, text=f"🖥  {m.model}", bg=bg, fg="#ffffff" if on else TEXT,
                         font=(FONT, 10, "bold"), anchor="w")
            b = tk.Label(f, text=f"      {m.device}  ·  #{m.index + 1}", bg=bg,
                         fg="#dce6ff" if on else DIM, font=(FONT, 9), anchor="w")
            a.pack(fill="x", padx=10, pady=(7, 0))
            b.pack(fill="x", padx=10, pady=(0, 7))
            for w in (f, a, b):
                w.bind("<Button-1>", lambda _e, m=m: self.select_monitor(m))
                if not on:
                    w.bind("<Enter>", lambda _e, ws=(f, a, b): [x.configure(bg=BTN) for x in ws])
                    w.bind("<Leave>", lambda _e, ws=(f, a, b): [x.configure(bg=SIDE) for x in ws])

    def select_monitor(self, m: ddc.Monitor):
        self.mon, self.values = m, {}
        self.config_data["last_monitor"] = m.index
        save_json(CONFIG_FILE, self.config_data)
        self.render_monitors()
        self.render_controls()
        if self.adv:
            self.adv.destroy()
            self.adv = None
        self.read_values()

    def supports(self, code):
        return not self.mon.supported or code in self.mon.supported

    def read_values(self):
        mon = self.mon
        if not mon:
            return
        self.status.set(t("reading"))
        codes = [c for c in READ_CODES if self.supports(c)]

        def job():
            vals = {}
            for c in codes:
                try:
                    vals[c] = mon.get(c)
                except ddc.DDCError:
                    pass
            return vals

        def done(vals):
            if mon is self.mon:
                self.values = vals
                self.render_controls()
                self.status.set(t("read_n", len(vals)) if vals else t("no_values"))

        self.worker.submit(job, done)

    # ------------------------------------------------------------ controls
    def render_controls(self):
        for w in self.body.winfo_children():
            w.destroy()
        m = self.mon
        self.head_title.configure(text=m.model if m else "—")
        self.head_sub.configure(text=f"{m.device}  ·  DDC/CI" if m else "")
        if not m or not self.values:
            return
        v = self.values
        self.body.columnconfigure((0, 1), weight=1, uniform="c")

        # input source: full width
        if 0x60 in v:
            allowed = m.supported.get(0x60) or list(ddc.INPUT_SOURCES)
            c = self.card(self.body, t("input"), row=0, column=0, columnspan=2)
            Segmented(c, [(a, i18n.val(0x60, a)) for a in allowed], v[0x60][0] & 0xFF,
                      lambda a: self.write(0x60, a), per_row=8).grid(row=0, column=0, columnspan=3, sticky="w")
            tk.Label(c, text=t("input_hint"), bg=CARD, fg=DIM, font=(FONT, 9)).grid(row=1, column=0, columnspan=3, sticky="w")

        left, right = tk.Frame(self.body, bg=BG), tk.Frame(self.body, bg=BG)
        left.grid(row=1, column=0, sticky="nsew")
        right.grid(row=1, column=1, sticky="nsew")
        for col in (left, right):
            col.columnconfigure(0, weight=1)

        pic = [c for c in PICTURE if c in v and v[c][1] > 1]
        if pic:
            c = self.card(left, t("picture"), row=0, column=0)
            for r, code in enumerate(pic):
                self.slider_row(c, r, code)

        if 0x62 in v or 0x8D in v:
            c = self.card(left, t("audio"), row=1, column=0)
            r = 0
            if 0x62 in v and v[0x62][1] > 1:
                self.slider_row(c, r, 0x62)
                r += 1
            if 0x8D in v:
                Segmented(c, [(2, i18n.val(0x8D, 2)), (1, i18n.val(0x8D, 1))], v[0x8D][0],
                          lambda a: self.write(0x8D, a)).grid(row=r, column=0, columnspan=3, sticky="w", pady=(6, 0))

        col = [c for c in RGB if c in v]
        if 0x14 in v or col:
            c = self.card(right, t("color"), row=0, column=0)
            r = 0
            if 0x14 in v:
                allowed = m.supported.get(0x14) or list(ddc.COLOR_PRESETS)
                Segmented(c, [(a, i18n.val(0x14, a)) for a in allowed], v[0x14][0],
                          lambda a: self.write(0x14, a), per_row=4).grid(row=r, column=0, columnspan=3, sticky="w", pady=(0, 6))
                r += 1
            for code in col:
                self.slider_row(c, r, code)
                r += 1

        c = self.card(self.body, t("system"), row=2, column=0, columnspan=2)
        top = tk.Frame(c, bg=CARD)
        top.grid(row=0, column=0, columnspan=3, sticky="w")
        if 0xD6 in v:
            allowed = m.supported.get(0xD6) or [1, 4, 5]
            tk.Label(top, text=t("power"), bg=CARD, fg=MUTED).pack(side="left", padx=(0, 10))
            seg = Segmented(top, [(a, i18n.val(0xD6, a)) for a in allowed], v[0xD6][0], self.set_power, per_row=8)
            seg.pack(side="left", pady=(6, 0))
        if 0xCC in v:
            allowed = m.supported.get(0xCC) or list(ddc.OSD_LANGUAGES)
            tk.Label(top, text=t("osd_lang"), bg=CARD, fg=MUTED).pack(side="left", padx=(24, 10))
            Dropdown(top, [(a, i18n.val(0xCC, a)) for a in allowed], v[0xCC][0],
                     lambda a: self.write(0xCC, a)).pack(side="left")
        btns = tk.Frame(c, bg=CARD)
        btns.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))
        for code, key in ((0x05, "reset_bc"), (0x08, "reset_color"), (0x04, "reset_all")):
            if self.supports(code):
                Button(btns, t(key), lambda c=code, k=key: self.reset(c, t(k)),
                       "danger" if code == 0x04 else "normal").pack(side="left", padx=(0, 6))

    def slider_row(self, parent, row, code):
        cur, mx = self.values[code]
        tk.Label(parent, text=i18n.vcp(code), bg=CARD, fg=MUTED, width=12, anchor="w").grid(row=row, column=0, sticky="w")
        num = tk.Label(parent, text=str(cur), bg=CARD, fg=TEXT, font=(FONT, 11, "bold"), width=4, anchor="e")
        Slider(parent, mx, cur, lambda val, c=code, n=num: self.slide(c, val, n), self.scale).grid(
            row=row, column=1, sticky="ew", padx=8, pady=4)
        num.grid(row=row, column=2)

    def slide(self, code, value, label):
        label.configure(text=str(value))
        self.values[code] = (value, self.values[code][1])
        self.pending[code] = value
        if code in self.debounce:
            self.after_cancel(self.debounce[code])
        self.debounce[code] = self.after(120, lambda: self._flush(code))

    def _flush(self, code):
        self.debounce.pop(code, None)
        v = self.pending.pop(code, None)
        if v is not None:
            self.write(code, v)

    def write(self, code, value):
        mon = self.mon
        if not mon:
            return

        def done(_):
            if code in self.values:
                self.values[code] = (value, self.values[code][1])
            self.status.set(t("set_to", i18n.vcp(code), i18n.val(code, value)))

        self.worker.submit(lambda: mon.set(code, value), done)

    def set_power(self, value):
        if value != 1 and not messagebox.askyesno(t("confirm"), t("power_off_q"), parent=self):
            return False
        self.write(0xD6, value)

    def reset(self, code, text):
        if not messagebox.askyesno(t("confirm"), t("confirm_reset", text), parent=self):
            return
        mon = self.mon
        self.worker.submit(lambda: mon.set(code, 1), lambda _: self.after(1000, self.read_values))

    def show_error(self, err):
        self.status.set(f"⚠  {err}")

    # ------------------------------------------------------------ profiles
    def load_profiles(self):
        self.profiles = load_json(PROFILE_FILE, {})
        self.prof_list.delete(0, "end")
        for name in self.profiles:
            self.prof_list.insert("end", f"  {name}")
        self.prof_hint.configure(text="" if self.profiles else t("no_profiles"))

    def _selected_profile(self):
        sel = self.prof_list.curselection()
        return list(self.profiles)[sel[0]] if sel else None

    def save_profile(self):
        mon = self.mon
        if not mon:
            return
        name = simpledialog.askstring("CTRLMonitor", t("profile_name"), parent=self,
                                      initialvalue=self._selected_profile() or "")
        if not name:
            return

        def job():
            data = {}
            for c in PROFILE_CODES:
                if mon.supported and c not in mon.supported:
                    continue
                try:
                    data[f"{c:02X}"] = mon.get(c)[0]
                except ddc.DDCError:
                    pass
            return data

        def done(data):
            self.profiles[name.strip()] = data
            save_json(PROFILE_FILE, self.profiles)
            self.load_profiles()
            self.status.set(t("profile_saved", name))

        self.worker.submit(job, done)

    def apply_profile(self):
        name, mon = self._selected_profile(), self.mon
        if not name or not mon:
            return
        data = self.profiles[name]
        self.worker.submit(lambda: apply_profile(mon, data),
                           lambda _: (self.status.set(t("profile_applied", name)), self.read_values()))

    def delete_profile(self):
        name = self._selected_profile()
        if name and messagebox.askyesno(t("confirm"), t("delete_q", name), parent=self):
            del self.profiles[name]
            save_json(PROFILE_FILE, self.profiles)
            self.load_profiles()

    # ------------------------------------------------------------ advanced
    def open_advanced(self):
        mon = self.mon
        if not mon:
            return
        if self.adv:
            self.adv.lift()
            return
        w = self.adv = tk.Toplevel(self, bg=BG)
        w.title(f"CTRLMonitor — {t('advanced')} — {mon.model}")
        w.geometry(f"{int(760 * self.scale)}x{int(560 * self.scale)}")
        w.protocol("WM_DELETE_WINDOW", lambda: (w.destroy(), setattr(self, "adv", None)))

        bar = tk.Frame(w, bg=BG)
        bar.pack(side="bottom", fill="x", padx=16, pady=12)
        tk.Label(bar, text=t("new_value"), bg=BG, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(0, 6))
        entry = tk.Entry(bar, bg=CARD, fg=TEXT, insertbackground=TEXT, relief="flat", font=(FONT, 11), width=12,
                         highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT)
        entry.pack(side="left", ipady=5)
        Button(bar, t("write"), lambda: write_row(), "accent").pack(side="left", padx=8)
        Button(bar, t("scan"), lambda: scan()).pack(side="right")

        frame = tk.Frame(w, bg=BG)
        frame.pack(fill="both", expand=True, padx=16, pady=(16, 0))
        cols = ("code", "name", "value", "max", "allowed")
        tree = ttk.Treeview(frame, columns=cols, show="headings")
        for c, width in zip(cols, (70, 220, 140, 70, 220)):
            tree.heading(c, text=t(c), anchor="w")
            tree.column(c, width=int(width * self.scale), anchor="w")
        sb = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        def fill_entry(_e):
            sel = tree.selection()
            if sel:
                entry.delete(0, "end")
                raw = self._raw.get(int(sel[0]))
                entry.insert(0, str(raw) if raw is not None else "")
                entry.focus_set()

        tree.bind("<<TreeviewSelect>>", fill_entry)
        entry.bind("<Return>", lambda _: write_row())
        self._raw: dict[int, int] = {}

        def scan():
            tree.delete(*tree.get_children())
            codes = sorted(mon.supported) if mon.supported else range(0x100)
            self.status.set(t("scanning"))

            def job():
                rows = []
                for c in codes:
                    if c in (0x02, 0x04, 0x05, 0x06, 0x08):  # trigger-only codes
                        rows.append((c, None))
                        continue
                    try:
                        rows.append((c, mon.get(c)))
                    except ddc.DDCError:
                        if mon.supported:
                            rows.append((c, None))
                return rows

            def done(rows):
                if not w.winfo_exists():
                    return
                for c, val in rows:
                    self._raw[c] = val[0] if val else None
                    tree.insert("", "end", iid=str(c), values=(
                        f"0x{c:02X}", i18n.vcp(c), i18n.val(c, val[0]) if val else "—",
                        val[1] if val else "—", " ".join(f"{x:02X}" for x in mon.supported.get(c, []))))
                self.status.set(t("listed", len(rows)))

            self.worker.submit(job, done)

        def write_row():
            sel = tree.selection()
            if not sel:
                return
            code = int(sel[0])
            try:
                value = int(entry.get().strip(), 0)
            except ValueError:
                messagebox.showerror(t("error"), t("invalid"), parent=w)
                return

            def job():
                mon.set(code, value)
                try:
                    return mon.get(code)
                except ddc.DDCError:
                    return None

            def done(val):
                if val and w.winfo_exists() and tree.exists(str(code)):
                    self._raw[code] = val[0]
                    tree.set(str(code), "value", i18n.val(code, val[0]))
                self.status.set(t("set_to", i18n.vcp(code), value))
                if code in READ_CODES:
                    self.read_values()

            self.worker.submit(job, done)

        scan()

    def close(self):
        ddc.close_all()
        self.destroy()


def apply_profile(mon: ddc.Monitor, data: dict) -> None:
    for k, v in data.items():
        mon.set(int(k, 16), v)


# ---------------------------------------------------------------- command line
def cli(argv) -> int:
    p = argparse.ArgumentParser(prog="ctrlmonitor", description="CTRLMonitor - DDC/CI monitor control")
    p.add_argument("--list", action="store_true", help="list monitors")
    p.add_argument("--get", metavar="CODE", help="read a VCP code (hex)")
    p.add_argument("--set", nargs=2, metavar=("CODE", "VALUE"), help="write a VCP code (code hex, value dec or 0x..)")
    p.add_argument("--profile", metavar="NAME", help="apply a saved profile")
    p.add_argument("--monitor", type=int, default=1, help="monitor number (starting at 1)")
    a = p.parse_args(argv)
    ms = ddc.enumerate_monitors()
    try:
        if a.list:
            for m in ms:
                m.load_caps()
                print(m.title)
            return 0
        m = ms[a.monitor - 1]
        if a.get:
            c = int(a.get, 16)
            cur, mx = m.get(c)
            print(f"0x{c:02X} {ddc.VCP_NAMES.get(c, '')}: {ddc.describe_value(c, cur)} (max {mx})")
        if a.set:
            m.set(int(a.set[0], 16), int(a.set[1], 0))
            print("OK")
        if a.profile:
            apply_profile(m, load_json(PROFILE_FILE, {})[a.profile])
            print("OK")
        return 0
    except KeyError:
        print(f"Error: no profile named '{a.profile}'", file=sys.stderr)
        return 1
    except (IndexError, ddc.DDCError) as e:
        print(f"Error: {e or 'monitor not found'}", file=sys.stderr)
        return 1
    finally:
        ddc.close_all()


def main():
    if len(sys.argv) > 1:
        sys.exit(cli(sys.argv[1:]))
    try:  # crisp text on high-DPI screens
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    App().mainloop()


if __name__ == "__main__":
    main()
