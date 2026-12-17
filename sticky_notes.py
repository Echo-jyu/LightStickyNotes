#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
轻量桌面便笺 (Light Sticky Notes)
类似 Microsoft 便笺的轻量级桌面备忘录应用，基于 Python 标准库 tkinter（零第三方依赖）。

主要特性：
- 多便笺支持，位置、大小、内容与样式自动持久化保存
- 字体、字号、文字颜色、背景颜色均支持预设快捷切换与完全自定义
- 支持「正常窗口」与「桌面置顶」两种模式一键切换（按钮或 Ctrl+T）
- 支持窗口透明度调节、右键菜单、快捷键缩放字号及 Windows 高分屏适配
"""

import ctypes
import json
import os
import sys
import uuid
import tkinter as tk
from tkinter import colorchooser, font as tkfont, messagebox, ttk

DATA_FILE = os.path.join(os.path.expanduser("~"), ".light_sticky_notes.json")

# 经典便笺背景色预设 (名称, 背景色 Hex)
BG_PRESETS = [
    ("经典黄", "#FFF7B2"),
    ("薄荷绿", "#D5F5E3"),
    ("天空蓝", "#D6EAF8"),
    ("樱花粉", "#FADBD8"),
    ("薰衣草", "#E8DAEF"),
    ("暖灰白", "#F4F6F7"),
    ("暗夜黑", "#2C2C2E"),
]

# 常用文字颜色预设 (名称, 文字色 Hex)
FG_PRESETS = [
    ("深炭黑", "#222222"),
    ("纯黑色", "#000000"),
    ("深海蓝", "#1B4F72"),
    ("森林绿", "#145A32"),
    ("砖红色", "#922B21"),
    ("中性灰", "#555555"),
    ("象牙白", "#F2F2F7"),
]

PREFERRED_FONTS = [
    "Microsoft YaHei UI",
    "Microsoft YaHei",
    "PingFang SC",
    "Noto Sans CJK SC",
    "SimHei",
    "SimSun",
    "KaiTi",
    "FangSong",
    "Segoe UI",
    "Consolas",
    "Calibri",
    "Arial",
    "Georgia",
    "Times New Roman",
]

DEFAULT_NOTE = {
    "content": "",
    "bg_color": "#FFF7B2",
    "fg_color": "#222222",
    "font_family": "Microsoft YaHei UI",
    "font_size": 12,
    "topmost": False,
    "alpha": 1.0,
    "geometry": "320x340+120+120",
}


def enable_windows_dpi_awareness() -> None:
    """在 Windows 上启用高分屏感知，避免界面字体模糊。"""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def normalize_hex(color: str, fallback: str = "#FFF7B2") -> str:
    """校验并规范化十六进制颜色值。"""
    if not isinstance(color, str):
        return fallback
    c = color.strip()
    if len(c) == 7 and c.startswith("#"):
        try:
            int(c[1:], 16)
            return c.upper()
        except ValueError:
            pass
    return fallback


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    c = normalize_hex(hex_color)
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    r = max(0, min(255, int(r)))
    g = max(0, min(255, int(g)))
    b = max(0, min(255, int(b)))
    return f"#{r:02X}{g:02X}{b:02X}"


def adjust_color(hex_color: str, factor: float) -> str:
    """按比例调亮 (>1) 或调暗 (<1) 颜色，用于标题栏和按钮悬停态。"""
    r, g, b = hex_to_rgb(hex_color)
    if factor < 1.0:
        return rgb_to_hex(r * factor, g * factor, b * factor)
    return rgb_to_hex(
        r + (255 - r) * (factor - 1.0),
        g + (255 - g) * (factor - 1.0),
        b + (255 - b) * (factor - 1.0),
    )


def is_dark_color(hex_color: str) -> bool:
    """根据感知亮度判断颜色是否为深色。"""
    r, g, b = hex_to_rgb(hex_color)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return luminance < 140


def get_available_fonts() -> list[str]:
    """获取系统已安装字体列表，并将常用中英文字体排在前面。"""
    installed = sorted(
        {f for f in tkfont.families() if f and not f.startswith("@")},
        key=lambda s: s.lower(),
    )
    installed_set = set(installed)
    ordered = [f for f in PREFERRED_FONTS if f in installed_set]
    ordered_set = set(ordered)
    ordered.extend(f for f in installed if f not in ordered_set)
    return ordered or ["TkDefaultFont"]


def pick_default_font(available_fonts: list[str]) -> str:
    for candidate in PREFERRED_FONTS:
        if candidate in available_fonts:
            return candidate
    return available_fonts[0] if available_fonts else "TkDefaultFont"


class SettingsDialog(tk.Toplevel):
    """便笺外观与模式设置弹窗，支持实时预览。"""

    def __init__(self, note: "StickyNoteWindow", available_fonts: list[str]):
        super().__init__(note)
        self.note = note
        self.available_fonts = available_fonts

        self.title("便笺外观与模式设置")
        self.resizable(False, False)
        self.transient(note)
        self.attributes("-topmost", True)
        self.configure(bg="#FAFAFA")

        self.mode_var = tk.BooleanVar(value=self.note.data["topmost"])
        self.font_var = tk.StringVar(value=self.note.data["font_family"])
        self.size_var = tk.IntVar(value=self.note.data["font_size"])
        self.alpha_var = tk.DoubleVar(value=round(self.note.data.get("alpha", 1.0) * 100))

        self._build_ui()
        self._position_near_parent()
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _position_near_parent(self) -> None:
        self.update_idletasks()
        pw = self.note.winfo_width()
        px = self.note.winfo_rootx()
        py = self.note.winfo_rooty()
        dw = self.winfo_reqwidth()
        dh = self.winfo_reqheight()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()

        x = px + pw + 10
        if x + dw > sw - 16:
            x = max(16, px - dw - 10)
        y = max(16, min(py, sh - dh - 48))
        self.geometry(f"+{x}+{y}")

    def _build_ui(self) -> None:
        pad = {"padx": 14, "pady": 6}
        container = tk.Frame(self, bg="#FAFAFA")
        container.pack(fill="both", expand=True, padx=4, pady=8)

        # 1. 窗口模式切换
        mode_frame = tk.LabelFrame(container, text="窗口模式", bg="#FAFAFA", padx=10, pady=8)
        mode_frame.pack(fill="x", **pad)
        tk.Radiobutton(
            mode_frame,
            text="正常窗口（随普通窗口层级切换）",
            variable=self.mode_var,
            value=False,
            bg="#FAFAFA",
            command=self._on_mode_change,
        ).pack(anchor="w")
        tk.Radiobutton(
            mode_frame,
            text="桌面置顶（始终悬浮于其他窗口上方）",
            variable=self.mode_var,
            value=True,
            bg="#FAFAFA",
            command=self._on_mode_change,
        ).pack(anchor="w", pady=(2, 0))

        # 2. 背景颜色
        bg_frame = tk.LabelFrame(container, text="背景颜色", bg="#FAFAFA", padx=10, pady=8)
        bg_frame.pack(fill="x", **pad)

        bg_swatches = tk.Frame(bg_frame, bg="#FAFAFA")
        bg_swatches.pack(fill="x")
        for name, color in BG_PRESETS:
            btn = tk.Button(
                bg_swatches,
                bg=color,
                activebackground=color,
                width=3,
                height=1,
                relief="solid",
                bd=1,
                cursor="hand2",
                command=lambda c=color: self._set_bg(c),
            )
            btn.pack(side="left", padx=3, pady=2)
            self._bind_tooltip(btn, name)

        bg_custom_row = tk.Frame(bg_frame, bg="#FAFAFA")
        bg_custom_row.pack(fill="x", pady=(6, 0))
        self.bg_hex_label = tk.Label(
            bg_custom_row,
            text=f"当前: {self.note.data['bg_color']}",
            bg="#FAFAFA",
            fg="#555555",
        )
        self.bg_hex_label.pack(side="left")
        ttk.Button(
            bg_custom_row,
            text="自定义背景色...",
            command=self._pick_custom_bg,
        ).pack(side="right")

        # 3. 文字颜色
        fg_frame = tk.LabelFrame(container, text="文字颜色", bg="#FAFAFA", padx=10, pady=8)
        fg_frame.pack(fill="x", **pad)

        fg_swatches = tk.Frame(fg_frame, bg="#FAFAFA")
        fg_swatches.pack(fill="x")
        for name, color in FG_PRESETS:
            btn = tk.Button(
                fg_swatches,
                bg=color,
                activebackground=color,
                width=3,
                height=1,
                relief="solid",
                bd=1,
                cursor="hand2",
                command=lambda c=color: self._set_fg(c),
            )
            btn.pack(side="left", padx=3, pady=2)
            self._bind_tooltip(btn, name)

        fg_custom_row = tk.Frame(fg_frame, bg="#FAFAFA")
        fg_custom_row.pack(fill="x", pady=(6, 0))
        self.fg_hex_label = tk.Label(
            fg_custom_row,
            text=f"当前: {self.note.data['fg_color']}",
            bg="#FAFAFA",
            fg="#555555",
        )
        self.fg_hex_label.pack(side="left")
        ttk.Button(
            fg_custom_row,
            text="自定义文字色...",
            command=self._pick_custom_fg,
        ).pack(side="right")

        # 4. 字体与字号
        font_frame = tk.LabelFrame(container, text="字体与大小", bg="#FAFAFA", padx=10, pady=8)
        font_frame.pack(fill="x", **pad)

        row1 = tk.Frame(font_frame, bg="#FAFAFA")
        row1.pack(fill="x", pady=(0, 6))
        tk.Label(row1, text="字体：", bg="#FAFAFA").pack(side="left")
        self.font_combo = ttk.Combobox(
            row1,
            textvariable=self.font_var,
            values=self.available_fonts,
            state="readonly",
            width=24,
        )
        self.font_combo.pack(side="left", fill="x", expand=True)
        self.font_combo.bind("<<ComboboxSelected>>", lambda _e: self._on_font_change())

        row2 = tk.Frame(font_frame, bg="#FAFAFA")
        row2.pack(fill="x")
        tk.Label(row2, text="字号：", bg="#FAFAFA").pack(side="left")
        ttk.Button(row2, text="A-", width=4, command=lambda: self._step_size(-1)).pack(
            side="left", padx=(0, 4)
        )
        self.size_spin = ttk.Spinbox(
            row2,
            from_=8,
            to=72,
            textvariable=self.size_var,
            width=6,
            command=self._on_size_change,
        )
        self.size_spin.pack(side="left")
        self.size_spin.bind("<Return>", lambda _e: self._on_size_change())
        self.size_spin.bind("<FocusOut>", lambda _e: self._on_size_change())
        ttk.Button(row2, text="A+", width=4, command=lambda: self._step_size(1)).pack(
            side="left", padx=(4, 8)
        )
        tk.Label(row2, text="(8 - 72 pt)", bg="#FAFAFA", fg="#777777").pack(side="left")

        # 5. 窗口透明度
        alpha_frame = tk.LabelFrame(container, text="窗口不透明度", bg="#FAFAFA", padx=10, pady=6)
        alpha_frame.pack(fill="x", **pad)
        alpha_row = tk.Frame(alpha_frame, bg="#FAFAFA")
        alpha_row.pack(fill="x")
        self.alpha_label = tk.Label(
            alpha_row,
            text=f"{int(self.alpha_var.get())}%",
            bg="#FAFAFA",
            width=5,
        )
        self.alpha_label.pack(side="right")
        ttk.Scale(
            alpha_row,
            from_=50,
            to=100,
            variable=self.alpha_var,
            command=self._on_alpha_change,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        # 底部关闭按钮
        bottom = tk.Frame(container, bg="#FAFAFA")
        bottom.pack(fill="x", padx=14, pady=(6, 4))
        ttk.Button(bottom, text="完成", command=self._close).pack(side="right")

    @staticmethod
    def _bind_tooltip(widget: tk.Widget, text: str) -> None:
        tip = None

        def show(_event):
            nonlocal tip
            tip = tk.Toplevel(widget)
            tip.wm_overrideredirect(True)
            tip.attributes("-topmost", True)
            x = widget.winfo_rootx() + 8
            y = widget.winfo_rooty() + widget.winfo_height() + 4
            tip.wm_geometry(f"+{x}+{y}")
            tk.Label(
                tip,
                text=text,
                bg="#333333",
                fg="#FFFFFF",
                padx=6,
                pady=2,
                font=("Microsoft YaHei UI", 9),
            ).pack()

        def hide(_event):
            nonlocal tip
            if tip is not None:
                tip.destroy()
                tip = None

        widget.bind("<Enter>", show)
        widget.bind("<Leave>", hide)

    def _on_mode_change(self) -> None:
        self.note.set_topmost(self.mode_var.get())

    def _set_bg(self, color: str) -> None:
        # 切换预设暗色/亮色背景时自动优化文字可读性（仍可手动覆盖）
        was_dark = is_dark_color(self.note.data["bg_color"])
        now_dark = is_dark_color(color)
        self.note.set_bg_color(color)
        if now_dark and not was_dark and is_dark_color(self.note.data["fg_color"]):
            self.note.set_fg_color("#F2F2F7")
            self.fg_hex_label.config(text=f"当前: {self.note.data['fg_color']}")
        elif not now_dark and was_dark and not is_dark_color(self.note.data["fg_color"]):
            self.note.set_fg_color("#222222")
            self.fg_hex_label.config(text=f"当前: {self.note.data['fg_color']}")
        self.bg_hex_label.config(text=f"当前: {self.note.data['bg_color']}")

    def _pick_custom_bg(self) -> None:
        _, hex_val = colorchooser.askcolor(
            color=self.note.data["bg_color"],
            title="选择自定义背景颜色",
            parent=self,
        )
        if hex_val:
            self._set_bg(hex_val.upper())

    def _set_fg(self, color: str) -> None:
        self.note.set_fg_color(color)
        self.fg_hex_label.config(text=f"当前: {self.note.data['fg_color']}")

    def _pick_custom_fg(self) -> None:
        _, hex_val = colorchooser.askcolor(
            color=self.note.data["fg_color"],
            title="选择自定义文字颜色",
            parent=self,
        )
        if hex_val:
            self._set_fg(hex_val.upper())

    def _on_font_change(self) -> None:
        self.note.set_font_family(self.font_var.get())

    def _on_size_change(self) -> None:
        try:
            size = int(self.size_var.get())
        except (ValueError, tk.TclError):
            size = self.note.data["font_size"]
        size = max(8, min(72, size))
        self.size_var.set(size)
        self.note.set_font_size(size)

    def _step_size(self, delta: int) -> None:
        try:
            cur = int(self.size_var.get())
        except (ValueError, tk.TclError):
            cur = self.note.data["font_size"]
        new_size = max(8, min(72, cur + delta))
        self.size_var.set(new_size)
        self.note.set_font_size(new_size)

    def _on_alpha_change(self, _val: str) -> None:
        pct = int(round(self.alpha_var.get()))
        self.alpha_label.config(text=f"{pct}%")
        self.note.set_alpha(pct / 100.0)

    def sync_from_note(self) -> None:
        """当外部通过快捷键或主工具栏修改状态时，同步设置窗口。"""
        self.mode_var.set(self.note.data["topmost"])
        self.font_var.set(self.note.data["font_family"])
        self.size_var.set(self.note.data["font_size"])
        self.bg_hex_label.config(text=f"当前: {self.note.data['bg_color']}")
        self.fg_hex_label.config(text=f"当前: {self.note.data['fg_color']}")

    def _close(self) -> None:
        self.note.settings_dialog = None
        self.destroy()


class StickyNoteWindow(tk.Toplevel):
    """单个桌面便笺窗口。"""

    def __init__(self, app: "StickyNotesApp", note_data: dict):
        super().__init__(app.root)
        self.app = app
        self.data = note_data
        self.settings_dialog: SettingsDialog | None = None
        self._save_job: str | None = None

        self.minsize(230, 190)
        self.geometry(self.data.get("geometry", DEFAULT_NOTE["geometry"]))

        self._build_ui()
        self._build_context_menu()
        self._bind_events()
        self._apply_all_styles()

        # 载入已有内容
        if self.data.get("content"):
            self.text.insert("1.0", self.data["content"])
            self.text.edit_reset()

        self.protocol("WM_DELETE_WINDOW", self._on_window_close)

    def _build_ui(self) -> None:
        # 顶部功能工具栏
        self.toolbar = tk.Frame(self, height=34, bd=0, highlightthickness=0)
        self.toolbar.pack(side="top", fill="x")
        self.toolbar.pack_propagate(False)

        btn_opts = {
            "relief": "flat",
            "bd": 0,
            "highlightthickness": 0,
            "cursor": "hand2",
            "padx": 8,
            "pady": 2,
            "font": ("Microsoft YaHei UI", 10),
        }

        self.new_btn = tk.Button(
            self.toolbar,
            text="＋ 新建",
            command=self.app.create_new_note,
            **btn_opts,
        )
        self.new_btn.pack(side="left", padx=(4, 2), pady=3)

        self.del_btn = tk.Button(
            self.toolbar,
            text="删除",
            command=self._delete_self,
            **btn_opts,
        )
        self.del_btn.pack(side="right", padx=(2, 4), pady=3)

        self.style_btn = tk.Button(
            self.toolbar,
            text="Aa 外观",
            command=self.open_settings,
            **btn_opts,
        )
        self.style_btn.pack(side="right", padx=2, pady=3)

        self.pin_btn = tk.Button(
            self.toolbar,
            text="",
            command=self.toggle_topmost,
            **btn_opts,
        )
        self.pin_btn.pack(side="right", padx=2, pady=3)

        # 快捷背景色小圆点条（底部极简状态栏，点击即换色）
        self.body_frame = tk.Frame(self, bd=0, highlightthickness=0)
        self.body_frame.pack(side="top", fill="both", expand=True)

        self.scrollbar = ttk.Scrollbar(self.body_frame, orient="vertical")
        self.text = tk.Text(
            self.body_frame,
            wrap="word",
            undo=True,
            maxundo=-1,
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=10,
            spacing2=2,
            yscrollcommand=self.scrollbar.set,
        )
        self.scrollbar.config(command=self.text.yview)
        self.scrollbar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

        # 底部轻量化快捷栏：快捷换色 + 快捷调字号
        self.footer = tk.Frame(self, height=24, bd=0, highlightthickness=0)
        self.footer.pack(side="bottom", fill="x")
        self.footer.pack_propagate(False)

        self.quick_color_frame = tk.Frame(self.footer, bd=0, highlightthickness=0)
        self.quick_color_frame.pack(side="left", padx=8)
        for _name, color in BG_PRESETS:
            dot = tk.Button(
                self.quick_color_frame,
                bg=color,
                activebackground=color,
                width=1,
                height=1,
                relief="solid",
                bd=1,
                cursor="hand2",
                command=lambda c=color: self._quick_switch_bg(c),
            )
            dot.pack(side="left", padx=2, pady=4)

        self.size_label = tk.Label(
            self.footer,
            text="",
            font=("Microsoft YaHei UI", 8),
            padx=8,
        )
        self.size_label.pack(side="right")

        self._toolbar_buttons = [self.new_btn, self.pin_btn, self.style_btn, self.del_btn]

    def _build_context_menu(self) -> None:
        self.menu = tk.Menu(self, tearoff=0)
        self.menu.add_command(label="剪切", command=lambda: self.text.event_generate("<<Cut>>"))
        self.menu.add_command(label="复制", command=lambda: self.text.event_generate("<<Copy>>"))
        self.menu.add_command(label="粘贴", command=lambda: self.text.event_generate("<<Paste>>"))
        self.menu.add_command(
            label="全选", command=lambda: self.text.tag_add("sel", "1.0", "end-1c")
        )
        self.menu.add_separator()
        self.menu.add_command(label="切换 置顶 / 正常窗口 (Ctrl+T)", command=self.toggle_topmost)
        self.menu.add_command(label="外观与字体设置...", command=self.open_settings)
        self.menu.add_command(label="新建便笺 (Ctrl+N)", command=self.app.create_new_note)
        self.menu.add_separator()
        self.menu.add_command(label="保存并退出全部便笺", command=self.app.quit_all)

    def _bind_events(self) -> None:
        self.text.bind("<KeyRelease>", self._schedule_save)
        self.text.bind("<Button-3>", self._show_context_menu)
        self.bind("<Configure>", self._on_configure)

        # 快捷键
        self.bind("<Control-n>", lambda _e: self.app.create_new_note())
        self.bind("<Control-N>", lambda _e: self.app.create_new_note())
        self.bind("<Control-t>", lambda _e: self.toggle_topmost())
        self.bind("<Control-T>", lambda _e: self.toggle_topmost())
        self.bind("<Control-s>", lambda _e: self._save_immediately())
        self.bind("<Control-S>", lambda _e: self._save_immediately())
        self.bind("<Control-equal>", lambda _e: self._change_font_size(1))
        self.bind("<Control-plus>", lambda _e: self._change_font_size(1))
        self.bind("<Control-minus>", lambda _e: self._change_font_size(-1))
        self.text.bind("<Control-MouseWheel>", self._on_ctrl_wheel)

    def _show_context_menu(self, event: tk.Event) -> None:
        try:
            self.menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.menu.grab_release()

    def _on_ctrl_wheel(self, event: tk.Event) -> str:
        delta = 1 if event.delta > 0 else -1
        self._change_font_size(delta)
        return "break"

    def _change_font_size(self, delta: int) -> None:
        new_size = max(8, min(72, self.data["font_size"] + delta))
        self.set_font_size(new_size)
        if self.settings_dialog is not None:
            self.settings_dialog.sync_from_note()

    def _quick_switch_bg(self, color: str) -> None:
        was_dark = is_dark_color(self.data["bg_color"])
        now_dark = is_dark_color(color)
        self.set_bg_color(color)
        if now_dark and not was_dark and is_dark_color(self.data["fg_color"]):
            self.set_fg_color("#F2F2F7")
        elif not now_dark and was_dark and not is_dark_color(self.data["fg_color"]):
            self.set_fg_color("#222222")
        if self.settings_dialog is not None:
            self.settings_dialog.sync_from_note()

    def _apply_all_styles(self) -> None:
        bg = normalize_hex(self.data.get("bg_color", DEFAULT_NOTE["bg_color"]))
        fg = normalize_hex(self.data.get("fg_color", DEFAULT_NOTE["fg_color"]), "#222222")
        self.data["bg_color"] = bg
        self.data["fg_color"] = fg

        dark_bg = is_dark_color(bg)
        bar_bg = adjust_color(bg, 1.12 if dark_bg else 0.93)
        hover_bg = adjust_color(bg, 1.22 if dark_bg else 0.86)
        bar_fg = "#F2F2F7" if dark_bg else "#2C2C2C"
        pin_active_bg = "#3A6EA5" if dark_bg else "#E6B800"
        pin_active_fg = "#FFFFFF" if dark_bg else "#1F1F1F"

        self.configure(bg=bg)
        self.toolbar.configure(bg=bar_bg)
        self.body_frame.configure(bg=bg)
        self.footer.configure(bg=bar_bg)
        self.quick_color_frame.configure(bg=bar_bg)
        self.size_label.configure(
            bg=bar_bg,
            fg=bar_fg,
            text=f"{self.data['font_family']} · {self.data['font_size']}pt",
        )

        # 文本区样式
        self.text.configure(
            bg=bg,
            fg=fg,
            insertbackground=fg,
            selectbackground="#4A90D9" if dark_bg else "#B8D8F8",
            selectforeground="#FFFFFF" if dark_bg else "#111111",
            font=(self.data["font_family"], self.data["font_size"]),
        )

        # 工具栏按钮配色
        for btn in self._toolbar_buttons:
            btn.configure(
                bg=bar_bg,
                fg=bar_fg,
                activebackground=hover_bg,
                activeforeground=bar_fg,
            )

        # 置顶状态与按钮高亮
        topmost = bool(self.data.get("topmost", False))
        self.attributes("-topmost", topmost)
        if topmost:
            self.title("📌 [置顶] 桌面便笺")
            self.pin_btn.configure(
                text="📌 置顶中",
                bg=pin_active_bg,
                fg=pin_active_fg,
                activebackground=pin_active_bg,
                activeforeground=pin_active_fg,
            )
        else:
            self.title("桌面便笺")
            self.pin_btn.configure(text="正常窗口")

        # 透明度
        alpha = max(0.5, min(1.0, float(self.data.get("alpha", 1.0))))
        self.data["alpha"] = alpha
        self.attributes("-alpha", alpha)

    def toggle_topmost(self) -> None:
        self.set_topmost(not self.data.get("topmost", False))
        if self.settings_dialog is not None:
            self.settings_dialog.sync_from_note()

    def set_topmost(self, value: bool) -> None:
        self.data["topmost"] = bool(value)
        self._apply_all_styles()
        self.app.save_all()

    def set_bg_color(self, color: str) -> None:
        self.data["bg_color"] = normalize_hex(color, self.data["bg_color"])
        self._apply_all_styles()
        self.app.save_all()

    def set_fg_color(self, color: str) -> None:
        self.data["fg_color"] = normalize_hex(color, self.data["fg_color"])
        self._apply_all_styles()
        self.app.save_all()

    def set_font_family(self, family: str) -> None:
        self.data["font_family"] = family
        self._apply_all_styles()
        self.app.save_all()

    def set_font_size(self, size: int) -> None:
        self.data["font_size"] = max(8, min(72, int(size)))
        self._apply_all_styles()
        self.app.save_all()

    def set_alpha(self, alpha: float) -> None:
        self.data["alpha"] = max(0.5, min(1.0, float(alpha)))
        self._apply_all_styles()
        self.app.save_all()

    def open_settings(self) -> None:
        if self.settings_dialog is not None and self.settings_dialog.winfo_exists():
            self.settings_dialog.lift()
            self.settings_dialog.focus_force()
            return
        self.settings_dialog = SettingsDialog(self, self.app.available_fonts)

    def sync_state_to_data(self) -> None:
        """将当前文本与窗口几何位置写入内存数据。"""
        if self.winfo_exists():
            self.data["content"] = self.text.get("1.0", "end-1c")
            self.data["geometry"] = self.geometry()

    def _on_configure(self, _event: tk.Event) -> None:
        self._schedule_save()

    def _schedule_save(self, _event=None) -> None:
        if self._save_job is not None:
            self.after_cancel(self._save_job)
        self._save_job = self.after(400, self._flush_save)

    def _flush_save(self) -> None:
        self._save_job = None
        self.sync_state_to_data()
        self.app.save_all()

    def _save_immediately(self) -> None:
        self._flush_save()
        original_title = self.title()
        self.title(f"{original_title} (已保存)")
        self.after(900, lambda: self.winfo_exists() and self._apply_all_styles())

    def _delete_self(self) -> None:
        content = self.text.get("1.0", "end-1c").strip()
        if content:
            ok = messagebox.askyesno(
                "删除便笺",
                "确定要永久删除这张便笺吗？删除后无法恢复。",
                parent=self,
            )
            if not ok:
                return
        self.app.delete_note(self)

    def _on_window_close(self) -> None:
        self.sync_state_to_data()
        self.app.close_window(self)


class StickyNotesApp:
    """便笺主控制器，管理所有便笺窗口与本地 JSON 存储。"""

    def __init__(self, data_file: str = DATA_FILE):
        self.data_file = data_file
        self.root = tk.Tk()
        self.root.withdraw()

        self.available_fonts = get_available_fonts()
        self.default_font = pick_default_font(self.available_fonts)
        self.notes_data: list[dict] = []
        self.windows: dict[str, StickyNoteWindow] = {}

        self._load_notes()
        if not self.notes_data:
            self.create_new_note()
        else:
            for item in self.notes_data:
                self._spawn_window(item)

    def _load_notes(self) -> None:
        if not os.path.exists(self.data_file):
            return
        try:
            with open(self.data_file, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, list):
                for entry in raw:
                    if isinstance(entry, dict):
                        note = dict(DEFAULT_NOTE)
                        note["font_family"] = self.default_font
                        note.update(entry)
                        if not note.get("id"):
                            note["id"] = str(uuid.uuid4())
                        self.notes_data.append(note)
        except Exception:
            self.notes_data = []

    def save_all(self) -> None:
        for win in list(self.windows.values()):
            win.sync_state_to_data()
        tmp_path = f"{self.data_file}.tmp"
        try:
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self.notes_data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, self.data_file)
        except Exception:
            pass

    def _spawn_window(self, note_data: dict) -> StickyNoteWindow:
        win = StickyNoteWindow(self, note_data)
        self.windows[note_data["id"]] = win
        return win

    def create_new_note(self) -> StickyNoteWindow:
        offset = (len(self.windows) % 8) * 32
        note = dict(DEFAULT_NOTE)
        note["id"] = str(uuid.uuid4())
        note["font_family"] = self.default_font
        note["geometry"] = f"320x340+{120 + offset}+{120 + offset}"
        self.notes_data.append(note)
        win = self._spawn_window(note)
        self.save_all()
        return win

    def delete_note(self, win: StickyNoteWindow) -> None:
        note_id = win.data["id"]
        self.notes_data = [n for n in self.notes_data if n["id"] != note_id]
        self.windows.pop(note_id, None)
        if win.settings_dialog is not None and win.settings_dialog.winfo_exists():
            win.settings_dialog.destroy()
        win.destroy()
        self.save_all()
        if not self.windows:
            self.root.destroy()

    def close_window(self, win: StickyNoteWindow) -> None:
        """关闭窗口时保留便笺数据，下次启动自动恢复；全部关闭时退出程序。"""
        note_id = win.data["id"]
        self.save_all()
        self.windows.pop(note_id, None)
        if win.settings_dialog is not None and win.settings_dialog.winfo_exists():
            win.settings_dialog.destroy()
        win.destroy()
        if not self.windows:
            self.root.destroy()

    def quit_all(self) -> None:
        self.save_all()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    enable_windows_dpi_awareness()
    app = StickyNotesApp()
    app.run()


if __name__ == "__main__":
    main()