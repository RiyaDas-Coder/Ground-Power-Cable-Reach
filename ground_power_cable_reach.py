"""
Ground Power Cable Reach
========================
A standalone Tkinter application that simulates a 400 Hz Ground Power Unit
(GPU) placed on an airport apron.  The operator can drag the GPU around the
apron, adjust the cable-length slider, and instantly see whether the power
cable reaches the aircraft fuselage socket without tension or stretching.

Standard-library only: tkinter, math, os, datetime, tkinter.filedialog,
tkinter.messagebox.
"""

import math
import os
import datetime
import tkinter as tk
from tkinter import filedialog, messagebox

# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────

APP_TITLE       = "Ground Power Cable Reach"
CANVAS_W        = 900
CANVAS_H        = 620
APRON_COLOR     = "#9e9e88"   # concrete apron
MARKING_COLOR   = "#f0e060"   # apron markings
GRASS_COLOR     = "#6aaa4a"
SKY_COLOR       = "#c8dff0"

GPU_W, GPU_H    = 64, 48      # GPU bounding box (pixels)
SOCKET_R        = 10          # aircraft socket marker radius

# Cable scale: 1 meter ≈ 6 canvas pixels (apron perspective)
METERS_PER_PX   = 1 / 6.0
CABLE_MIN_M     = 5
CABLE_MAX_M     = 30
CABLE_DEFAULT_M = 15

# Reach thresholds (fraction of cable length)
EASY_REACH_FRAC  = 0.80   # ≤ 80 % → EASY REACH (green)
TENSION_FRAC     = 1.00   # ≤ 100 % → TENSION / TAUT (amber)
# > 100 % → OUT OF RANGE (red)

ARC_COLOR_EASY    = "#44bb44"
ARC_COLOR_TENSION = "#ffaa00"
ARC_COLOR_OOR     = "#dd3333"

STATUS_EASY    = "✔  EASY REACH"
STATUS_TENSION = "⚠  CABLE TAUT"
STATUS_OOR     = "✘  OUT OF RANGE"

# ──────────────────────────────────────────────────────────────────────────────
# Utility helpers
# ──────────────────────────────────────────────────────────────────────────────

def px_to_meters(px: float) -> float:
    return px * METERS_PER_PX


def meters_to_px(m: float) -> float:
    return m / METERS_PER_PX


def distance_px(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


# ──────────────────────────────────────────────────────────────────────────────
# GPU Icon painter  (drawn with canvas primitives — no external images)
# ──────────────────────────────────────────────────────────────────────────────

class GPUIcon:
    """Draws and manages the draggable 400 Hz GPU generator icon."""

    TAG = "gpu"

    def __init__(self, canvas: tk.Canvas, x: float, y: float):
        self._canvas = canvas
        self._cx = x   # centre x
        self._cy = y   # centre y
        self._drag_ox = 0.0
        self._drag_oy = 0.0
        self._on_move_callbacks: list = []
        self._items: list = []
        self._draw()
        self._bind_drag()

    # ── public ──────────────────────────────────────────────────────────────

    @property
    def cx(self) -> float:
        return self._cx

    @property
    def cy(self) -> float:
        return self._cy

    def move_to(self, x: float, y: float) -> None:
        dx = x - self._cx
        dy = y - self._cy
        self._canvas.move(self.TAG, dx, dy)
        self._cx = x
        self._cy = y
        self._fire_move()

    def on_move(self, callback) -> None:
        self._on_move_callbacks.append(callback)

    # ── drawing ─────────────────────────────────────────────────────────────

    def _draw(self) -> None:
        c = self._canvas
        x, y = self._cx, self._cy
        hw, hh = GPU_W / 2, GPU_H / 2
        t = self.TAG

        # Shadow
        self._items.append(
            c.create_rectangle(x - hw + 4, y - hh + 4,
                               x + hw + 4, y + hh + 4,
                               fill="#555555", outline="", tags=t))
        # Body
        self._items.append(
            c.create_rectangle(x - hw, y - hh, x + hw, y + hh,
                               fill="#2c5f8a", outline="#1a3d5c", width=2, tags=t))
        # Yellow warning stripe
        stripe_h = 8
        self._items.append(
            c.create_rectangle(x - hw, y + hh - stripe_h,
                               x + hw, y + hh,
                               fill="#f0c030", outline="", tags=t))
        # "400 Hz" label
        self._items.append(
            c.create_text(x, y - 4, text="400 Hz", fill="white",
                          font=("Helvetica", 9, "bold"), tags=t))
        # "GPU" sub-label
        self._items.append(
            c.create_text(x, y + 9, text="GPU", fill="#ccddee",
                          font=("Helvetica", 7), tags=t))
        # Power connector stub (right side)
        self._items.append(
            c.create_rectangle(x + hw, y - 5, x + hw + 8, y + 5,
                               fill="#ffcc00", outline="#aa8800", width=1, tags=t))
        # Wheels
        wheel_r = 5
        for wx in (x - hw + 10, x + hw - 10):
            self._items.append(
                c.create_oval(wx - wheel_r, y + hh - wheel_r,
                              wx + wheel_r, y + hh + wheel_r,
                              fill="#333333", outline="#111111", tags=t))

    # ── drag ────────────────────────────────────────────────────────────────

    def _bind_drag(self) -> None:
        c = self._canvas
        c.tag_bind(self.TAG, "<ButtonPress-1>",   self._on_press)
        c.tag_bind(self.TAG, "<B1-Motion>",        self._on_drag)
        c.tag_bind(self.TAG, "<ButtonRelease-1>",  self._on_release)
        c.tag_bind(self.TAG, "<Enter>",
                   lambda e: c.config(cursor="fleur"))
        c.tag_bind(self.TAG, "<Leave>",
                   lambda e: c.config(cursor=""))

    def _on_press(self, event) -> None:
        self._drag_ox = event.x - self._cx
        self._drag_oy = event.y - self._cy

    def _on_drag(self, event) -> None:
        nx = event.x - self._drag_ox
        ny = event.y - self._drag_oy
        # Clamp within canvas
        hw, hh = GPU_W / 2, GPU_H / 2 + 8
        nx = max(hw, min(CANVAS_W - hw, nx))
        ny = max(hh, min(CANVAS_H - hh, ny))
        dx = nx - self._cx
        dy = ny - self._cy
        self._canvas.move(self.TAG, dx, dy)
        self._cx = nx
        self._cy = ny
        self._fire_move()

    def _on_release(self, _event) -> None:
        self._canvas.config(cursor="")

    def _fire_move(self) -> None:
        for cb in self._on_move_callbacks:
            cb(self._cx, self._cy)


# ──────────────────────────────────────────────────────────────────────────────
# Aircraft silhouette & socket marker
# ──────────────────────────────────────────────────────────────────────────────

class AircraftFixture:
    """
    Draws a simplified top-down aircraft silhouette (narrow-body jet).
    The fuselage power socket is on the forward lower belly — rendered as a
    bright marker on the canvas.
    """

    TAG_BODY   = "aircraft_body"
    TAG_SOCKET = "aircraft_socket"

    def __init__(self, canvas: tk.Canvas, cx: float, cy: float):
        self._canvas = canvas
        self._cx = cx
        self._cy = cy
        self._draw()

    @property
    def socket_x(self) -> float:
        """Canvas X of the power socket."""
        return self._cx - 10   # slightly forward of centre

    @property
    def socket_y(self) -> float:
        """Canvas Y of the power socket."""
        return self._cy + 30   # belly of the fuselage

    def _draw(self) -> None:
        c = self._canvas
        cx, cy = self._cx, self._cy

        # Fuselage (vertical ellipse — top-down view)
        c.create_oval(cx - 18, cy - 100, cx + 18, cy + 80,
                      fill="#d8d8d8", outline="#888888", width=2,
                      tags=self.TAG_BODY)
        # Nose cone
        c.create_polygon(cx - 18, cy - 100, cx + 18, cy - 100, cx, cy - 130,
                         fill="#cccccc", outline="#888888", width=1,
                         tags=self.TAG_BODY)
        # Left wing
        c.create_polygon(cx - 18, cy - 20,
                         cx - 18, cy + 10,
                         cx - 110, cy + 30,
                         cx - 110, cy + 15,
                         fill="#c0c0c0", outline="#888888", width=1,
                         tags=self.TAG_BODY)
        # Right wing
        c.create_polygon(cx + 18, cy - 20,
                         cx + 18, cy + 10,
                         cx + 110, cy + 30,
                         cx + 110, cy + 15,
                         fill="#c0c0c0", outline="#888888", width=1,
                         tags=self.TAG_BODY)
        # Horizontal stabilizers
        c.create_polygon(cx - 18, cy + 60,
                         cx - 18, cy + 75,
                         cx - 55, cy + 85,
                         cx - 55, cy + 72,
                         fill="#b8b8b8", outline="#888888", width=1,
                         tags=self.TAG_BODY)
        c.create_polygon(cx + 18, cy + 60,
                         cx + 18, cy + 75,
                         cx + 55, cy + 85,
                         cx + 55, cy + 72,
                         fill="#b8b8b8", outline="#888888", width=1,
                         tags=self.TAG_BODY)

        # Socket marker
        sx, sy = self.socket_x, self.socket_y
        c.create_oval(sx - SOCKET_R, sy - SOCKET_R,
                      sx + SOCKET_R, sy + SOCKET_R,
                      fill="#ffdd00", outline="#aa6600", width=2,
                      tags=self.TAG_SOCKET)
        c.create_text(sx, sy, text="⚡", font=("Helvetica", 9),
                      fill="#333300", tags=self.TAG_SOCKET)
        # Label
        c.create_text(sx + 18, sy - 14, text="400 Hz\nSocket",
                      font=("Helvetica", 7), fill="#555533", justify="left",
                      tags=self.TAG_SOCKET)


# ──────────────────────────────────────────────────────────────────────────────
# Cable reach arc
# ──────────────────────────────────────────────────────────────────────────────

class CableReachArc:
    """
    Renders a semi-transparent reach arc (circle segment) centred on the GPU,
    and a straight cable line from the GPU connector stub to the aircraft socket.
    """

    TAG_ARC   = "reach_arc"
    TAG_LINE  = "cable_line"

    def __init__(self, canvas: tk.Canvas):
        self._canvas = canvas
        self._arc_id: int  = 0
        self._line_id: int = 0
        self._label_id: int = 0

    def update(self,
               gpu_x: float, gpu_y: float,
               socket_x: float, socket_y: float,
               cable_px: float,
               color: str) -> None:
        c = self._canvas

        # Remove previous items
        c.delete(self.TAG_ARC)
        c.delete(self.TAG_LINE)

        # ── Reach arc (full circle, stippled for transparency effect) ──────
        r = cable_px
        c.create_oval(gpu_x - r, gpu_y - r,
                      gpu_x + r, gpu_y + r,
                      outline=color, width=2,
                      dash=(6, 4),
                      tags=self.TAG_ARC)
        # Filled arc overlay (stipple simulates transparency)
        c.create_oval(gpu_x - r, gpu_y - r,
                      gpu_x + r, gpu_y + r,
                      fill=color, outline="",
                      stipple="gray25",
                      tags=self.TAG_ARC)

        # ── Cable line ────────────────────────────────────────────────────
        c.create_line(gpu_x, gpu_y, socket_x, socket_y,
                      fill=color, width=3,
                      dash=(8, 4) if color != ARC_COLOR_EASY else (),
                      tags=self.TAG_LINE)

        # Distance label on the cable midpoint
        mx = (gpu_x + socket_x) / 2
        my = (gpu_y + socket_y) / 2
        dist_m = px_to_meters(distance_px(gpu_x, gpu_y, socket_x, socket_y))
        c.create_text(mx, my - 12,
                      text=f"{dist_m:.1f} m",
                      fill=color,
                      font=("Helvetica", 9, "bold"),
                      tags=self.TAG_LINE)


# ──────────────────────────────────────────────────────────────────────────────
# Validation indicator badge
# ──────────────────────────────────────────────────────────────────────────────

class ValidationBadge:
    """Top-right status badge rendered directly on the canvas."""

    TAG = "validation_badge"
    PAD = 10

    def __init__(self, canvas: tk.Canvas):
        self._canvas = canvas

    def update(self, status: str, color: str) -> None:
        c = self._canvas
        c.delete(self.TAG)
        bx = CANVAS_W - self.PAD
        by = self.PAD
        bw, bh = 180, 36
        # Badge background
        c.create_rectangle(bx - bw, by, bx, by + bh,
                           fill=color, outline="#ffffff", width=2,
                           tags=self.TAG)
        c.create_text(bx - bw / 2, by + bh / 2,
                      text=status,
                      fill="white",
                      font=("Helvetica", 11, "bold"),
                      tags=self.TAG)


# ──────────────────────────────────────────────────────────────────────────────
# Apron canvas scene
# ──────────────────────────────────────────────────────────────────────────────

class ApronCanvas(tk.Canvas):
    """
    The main drawing surface.  Manages the apron background, aircraft,
    GPU icon, cable arc, and validation badge as a cohesive scene.
    """

    def __init__(self, parent, **kwargs):
        super().__init__(parent,
                         width=CANVAS_W, height=CANVAS_H,
                         bg=APRON_COLOR,
                         highlightthickness=1,
                         highlightbackground="#555555",
                         **kwargs)
        self._cable_m: float = CABLE_DEFAULT_M

        self._draw_background()

        # Aircraft parked nose-up, centred right of canvas
        self._aircraft = AircraftFixture(self, cx=CANVAS_W * 0.62, cy=CANVAS_H * 0.42)

        # Cable arc and validation badge (drawn above aircraft)
        self._arc     = CableReachArc(self)
        self._badge   = ValidationBadge(self)

        # GPU unit parked beside the aircraft belly socket (port side),
        # so the default state shows an easy reach — realistic GPU stand position.
        sx = self._aircraft.socket_x
        sy = self._aircraft.socket_y
        self._gpu = GPUIcon(self,
                            x=sx - 30,
                            y=sy + 40)
        self._gpu.on_move(self._on_gpu_moved)

        self._refresh_scene(self._gpu.cx, self._gpu.cy)

    # ── public API ───────────────────────────────────────────────────────────

    def set_cable_length(self, meters: float) -> None:
        self._cable_m = meters
        self._refresh_scene(self._gpu.cx, self._gpu.cy)

    def reset_gpu(self) -> None:
        sx = self._aircraft.socket_x
        sy = self._aircraft.socket_y
        self._gpu.move_to(sx - 30, sy + 40)

    def get_spec(self) -> dict:
        sx, sy = self._aircraft.socket_x, self._aircraft.socket_y
        dist_px = distance_px(self._gpu.cx, self._gpu.cy, sx, sy)
        dist_m  = px_to_meters(dist_px)
        status, _ = self._evaluate(dist_m)
        return {
            "gpu_position_px":   (round(self._gpu.cx, 1), round(self._gpu.cy, 1)),
            "socket_position_px":(round(sx, 1), round(sy, 1)),
            "cable_length_m":    round(self._cable_m, 1),
            "distance_gpu_to_socket_m": round(dist_m, 1),
            "utilisation_pct":   round(dist_m / self._cable_m * 100, 1),
            "status":            status,
        }

    # ── private ──────────────────────────────────────────────────────────────

    def _on_gpu_moved(self, x: float, y: float) -> None:
        self._refresh_scene(x, y)

    def _evaluate(self, dist_m: float):
        ratio = dist_m / self._cable_m
        if ratio <= EASY_REACH_FRAC:
            return STATUS_EASY, ARC_COLOR_EASY
        if ratio <= TENSION_FRAC:
            return STATUS_TENSION, ARC_COLOR_TENSION
        return STATUS_OOR, ARC_COLOR_OOR

    def _refresh_scene(self, gpu_x: float, gpu_y: float) -> None:
        sx, sy = self._aircraft.socket_x, self._aircraft.socket_y
        dist_px = distance_px(gpu_x, gpu_y, sx, sy)
        dist_m  = px_to_meters(dist_px)
        status, color = self._evaluate(dist_m)

        cable_px = meters_to_px(self._cable_m)
        self._arc.update(gpu_x, gpu_y, sx, sy, cable_px, color)
        self._badge.update(status, color)

    def _draw_background(self) -> None:
        """Draws sky, grass, apron, and apron markings."""
        # Sky strip at top
        self.create_rectangle(0, 0, CANVAS_W, 80,
                              fill=SKY_COLOR, outline="")
        # Grass
        self.create_rectangle(0, 80, CANVAS_W, 130,
                              fill=GRASS_COLOR, outline="")
        # Apron surface
        self.create_rectangle(0, 130, CANVAS_W, CANVAS_H,
                              fill=APRON_COLOR, outline="")

        # Taxiway centre-line
        for x in range(0, CANVAS_W, 30):
            self.create_rectangle(x, 140, x + 18, 148,
                                  fill=MARKING_COLOR, outline="")

        # Aircraft stand markings  (lead-in lines)
        cx = int(CANVAS_W * 0.62)
        for offset in (-40, 40):
            self.create_line(cx + offset, 148, cx + offset, CANVAS_H,
                             fill=MARKING_COLOR, width=2, dash=(12, 8))
        self.create_line(cx, 148, cx, CANVAS_H,
                         fill=MARKING_COLOR, width=2, dash=(12, 8))

        # Stop bar
        self.create_line(cx - 120, 200, cx + 120, 200,
                         fill="#ff4444", width=3)
        self.create_text(cx + 130, 200, text="STOP BAR",
                         fill="#ff4444", font=("Helvetica", 7), anchor="w")

        # Ground power pit labels
        self.create_rectangle(30, CANVAS_H - 40, 130, CANVAS_H - 10,
                              fill="#3a3a3a", outline="#888888")
        self.create_text(80, CANVAS_H - 25, text="400 Hz GND PWR PIT",
                         fill="#aaaaaa", font=("Helvetica", 7))

        # Scale bar (bottom-right)
        scale_px = meters_to_px(10)
        bx = CANVAS_W - 20
        by = CANVAS_H - 20
        self.create_line(bx - scale_px, by, bx, by, fill="white", width=2)
        self.create_line(bx - scale_px, by - 5, bx - scale_px, by + 5, fill="white", width=2)
        self.create_line(bx, by - 5, bx, by + 5, fill="white", width=2)
        self.create_text(bx - scale_px / 2, by - 10, text="10 m",
                         fill="white", font=("Helvetica", 8))


# ──────────────────────────────────────────────────────────────────────────────
# Control Panel
# ──────────────────────────────────────────────────────────────────────────────

class ControlPanel(tk.Frame):
    """
    Left-side panel hosting the cable-length slider, opacity hint, action
    buttons, and live readout labels.
    """

    def __init__(self, parent, scene: ApronCanvas, **kwargs):
        super().__init__(parent, bg="#1e2a38", padx=12, pady=12, **kwargs)
        self._scene = scene
        self._build()

    def _build(self) -> None:
        s = self._scene

        # ── Title ────────────────────────────────────────────────────────
        tk.Label(self, text="⚡  GPU Cable Setup",
                 bg="#1e2a38", fg="#aacce0",
                 font=("Helvetica", 13, "bold")).pack(pady=(0, 16))

        # ── Cable Length Slider ───────────────────────────────────────────
        tk.Label(self, text="Cable Length (metres)",
                 bg="#1e2a38", fg="#ccddee",
                 font=("Helvetica", 10)).pack(anchor="w")

        self._cable_var = tk.DoubleVar(value=CABLE_DEFAULT_M)
        self._cable_label = tk.Label(self,
                                     text=f"{CABLE_DEFAULT_M:.1f} m",
                                     bg="#1e2a38", fg="#ffdd88",
                                     font=("Helvetica", 12, "bold"))
        self._cable_label.pack(anchor="w")

        cable_slider = tk.Scale(self,
                                variable=self._cable_var,
                                from_=CABLE_MIN_M, to=CABLE_MAX_M,
                                resolution=0.5,
                                orient=tk.HORIZONTAL,
                                length=200,
                                showvalue=False,
                                bg="#2c3e50", fg="#ccddee",
                                troughcolor="#0d1a27",
                                highlightthickness=0,
                                command=self._on_cable_change)
        cable_slider.pack(fill="x", pady=(2, 14))

        # ── Info readout ──────────────────────────────────────────────────
        tk.Label(self, text="Live Readout",
                 bg="#1e2a38", fg="#ccddee",
                 font=("Helvetica", 10, "bold")).pack(anchor="w", pady=(8, 2))

        self._readout_frame = tk.Frame(self, bg="#0d1a27",
                                       relief="sunken", bd=1)
        self._readout_frame.pack(fill="x", pady=(0, 14))

        self._lbl_dist  = self._make_readout("Distance:", "-- m")
        self._lbl_util  = self._make_readout("Utilisation:", "-- %")
        self._lbl_slack = self._make_readout("Free Slack:", "-- m")

        # ── Separator ────────────────────────────────────────────────────
        tk.Frame(self, bg="#3a4a5a", height=1).pack(fill="x", pady=10)

        # ── Action buttons ───────────────────────────────────────────────
        btn_cfg = dict(font=("Helvetica", 10, "bold"),
                       relief="flat", padx=8, pady=6,
                       cursor="hand2")

        tk.Button(self, text="⟳  Reset GPU Position",
                  bg="#2c5f8a", fg="white",
                  activebackground="#3a7ab8",
                  command=self._reset_gpu,
                  **btn_cfg).pack(fill="x", pady=4)

        tk.Button(self, text="⤢  Reset Cable Length",
                  bg="#2c5f8a", fg="white",
                  activebackground="#3a7ab8",
                  command=self._reset_cable,
                  **btn_cfg).pack(fill="x", pady=4)

        tk.Button(self, text="💾  Export Power Setup Spec",
                  bg="#1a6b3a", fg="white",
                  activebackground="#238a4e",
                  command=self._export_spec,
                  **btn_cfg).pack(fill="x", pady=(10, 4))

        # ── Legend ────────────────────────────────────────────────────────
        tk.Frame(self, bg="#3a4a5a", height=1).pack(fill="x", pady=10)
        tk.Label(self, text="Reach Legend",
                 bg="#1e2a38", fg="#ccddee",
                 font=("Helvetica", 9, "bold")).pack(anchor="w")
        self._legend()

        # Initial readout
        self._update_readout()

        # Poll readout every 200 ms (GPU drag does not call panel directly)
        self._poll_readout()

    def _make_readout(self, label: str, initial: str):
        row = tk.Frame(self._readout_frame, bg="#0d1a27")
        row.pack(fill="x", padx=6, pady=2)
        tk.Label(row, text=label, bg="#0d1a27", fg="#8899aa",
                 font=("Helvetica", 9), width=12, anchor="w").pack(side="left")
        val_lbl = tk.Label(row, text=initial, bg="#0d1a27", fg="#eef4ff",
                           font=("Helvetica", 9, "bold"))
        val_lbl.pack(side="left")
        return val_lbl

    def _legend(self) -> None:
        items = [
            (ARC_COLOR_EASY,    "≤ 80%  Easy Reach"),
            (ARC_COLOR_TENSION, "≤ 100%  Cable Taut"),
            (ARC_COLOR_OOR,     "> 100%  Out of Range"),
        ]
        for color, text in items:
            row = tk.Frame(self, bg="#1e2a38")
            row.pack(anchor="w", pady=1)
            tk.Canvas(row, width=14, height=14,
                      bg="#1e2a38", highlightthickness=0).pack(side="left")
            swatch = tk.Canvas(row, width=14, height=14,
                               bg=color, highlightthickness=0)
            swatch.pack(side="left", padx=(0, 6))
            tk.Label(row, text=text, bg="#1e2a38", fg="#bbccdd",
                     font=("Helvetica", 8)).pack(side="left")

    # ── Callbacks ────────────────────────────────────────────────────────────

    def _on_cable_change(self, _val) -> None:
        m = self._cable_var.get()
        self._cable_label.config(text=f"{m:.1f} m")
        self._scene.set_cable_length(m)
        self._update_readout()

    def _reset_gpu(self) -> None:
        self._scene.reset_gpu()
        self._update_readout()

    def _reset_cable(self) -> None:
        self._cable_var.set(CABLE_DEFAULT_M)
        self._cable_label.config(text=f"{CABLE_DEFAULT_M:.1f} m")
        self._scene.set_cable_length(CABLE_DEFAULT_M)
        self._update_readout()

    def _export_spec(self) -> None:
        spec = self._scene.get_spec()
        now  = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"gpu_power_spec_{now}.txt"

        path = filedialog.asksaveasfilename(
            title="Export Power Setup Spec",
            defaultextension=".txt",
            initialfile=default_name,
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return

        lines = [
            "=" * 54,
            "  GROUND POWER CABLE REACH — POWER SETUP SPECIFICATION",
            "=" * 54,
            f"  Generated : {datetime.datetime.now().strftime('%Y-%m-%d  %H:%M:%S')}",
            "",
            "  AIRCRAFT SETUP",
            f"  Socket Position (canvas px) : {spec['socket_position_px']}",
            "",
            "  GPU POSITION",
            f"  GPU Centre (canvas px)      : {spec['gpu_position_px']}",
            "",
            "  CABLE CONFIGURATION",
            f"  Rated Cable Length          : {spec['cable_length_m']} m",
            f"  GPU → Socket Distance       : {spec['distance_gpu_to_socket_m']} m",
            f"  Cable Utilisation           : {spec['utilisation_pct']} %",
            f"  Free Slack                  : "
            f"{round(spec['cable_length_m'] - spec['distance_gpu_to_socket_m'], 1)} m",
            "",
            "  VALIDATION STATUS",
            f"  ► {spec['status']}",
            "",
            "=" * 54,
            "  Scale: 6 canvas pixels = 1 metre",
            "=" * 54,
        ]

        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))

        messagebox.showinfo("Export Complete",
                            f"Power setup spec saved to:\n{os.path.basename(path)}")

    def _update_readout(self) -> None:
        spec = self._scene.get_spec()
        dist  = spec["distance_gpu_to_socket_m"]
        util  = spec["utilisation_pct"]
        slack = round(spec["cable_length_m"] - dist, 1)
        self._lbl_dist.config(text=f"{dist:.1f} m")
        self._lbl_util.config(text=f"{util:.1f} %")
        self._lbl_slack.config(text=f"{slack:.1f} m")

    def _poll_readout(self) -> None:
        """Refresh live readout even during GPU drag (drag bypasses slider cb)."""
        self._update_readout()
        self.after(150, self._poll_readout)


# ──────────────────────────────────────────────────────────────────────────────
# Application root
# ──────────────────────────────────────────────────────────────────────────────

class GroundPowerApp(tk.Tk):

    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.resizable(False, False)
        self.configure(bg="#1e2a38")

        self._build_menu()
        self._build_ui()
        self._centre_window()

    # ── Layout ───────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        container = tk.Frame(self, bg="#1e2a38")
        container.pack(fill="both", expand=True, padx=6, pady=6)

        # Canvas (left) — scene
        self._scene = ApronCanvas(container)
        self._scene.pack(side="left", fill="both", expand=True)

        # Control panel (right)
        self._panel = ControlPanel(container, scene=self._scene)
        self._panel.pack(side="left", fill="y", padx=(6, 0))

    def _build_menu(self) -> None:
        menubar = tk.Menu(self)
        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Export Power Setup Spec…",
                              command=lambda: self._panel_export())
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)
        self.config(menu=menubar)

    # ── Helpers ──────────────────────────────────────────────────────────────

    def _panel_export(self) -> None:
        # Delegate to panel after it is built
        if hasattr(self, "_panel"):
            self._panel._export_spec()

    def _centre_window(self) -> None:
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"+{(sw - w) // 2}+{(sh - h) // 2}")

    def _show_about(self) -> None:
        messagebox.showinfo(
            "About — Ground Power Cable Reach",
            "Ground Power Cable Reach\n"
            "Version 1.0\n\n"
            "Simulates a 400 Hz Ground Power Unit (GPU) on an airport apron.\n"
            "Drag the GPU icon to reposition it.\n"
            "Adjust the cable-length slider to change the rated cable reach.\n\n"
            "Colour coding:\n"
            "  Green  — easy reach (≤ 80 % of cable)\n"
            "  Amber  — cable taut (≤ 100 % of cable)\n"
            "  Red    — out of range (> 100 % of cable)\n\n"
            "Standard Library only: tkinter, math."
        )


# ──────────────────────────────────────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = GroundPowerApp()
    app.mainloop()
