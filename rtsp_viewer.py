import os
import sys
import time
import queue
import threading
import datetime
import random
import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk

# Try to import psutil for real CPU usage, fallback to simulation if not present
try:
    import psutil
except ImportError:
    psutil = None

# Set FFmpeg transport to TCP and set a connection timeout of 5 seconds
# This prevents cv2.VideoCapture from hanging indefinitely on unreachable networks
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|timeout;5000000"

class StreamConnect:
    def __init__(self, root):
        self.root = root
        self.root.title("StreamConnect | RTSP Dashboard")
        self.root.geometry("1150x760")
        self.root.minsize(900, 650)
        self.root.configure(bg="#0b1326")

        # Application States: "IDLE", "CONNECTING", "LIVE"
        self.app_state = "IDLE"
        
        # Threading and stream control variables
        self.running = False
        self.capture_thread = None
        self.frame_queue = queue.Queue(maxsize=1)
        self.thread_error = None
        self.thread_connected = False
        
        # Statistics
        self.fps_list = []
        self.bitrate_list = []
        self.current_fps = 0
        self.current_bitrate = 0.0  # in KB/s
        self.last_frame_time = 0
        self.total_frames_received = 0
        
        # UI animation variables
        self.spin_angle = 0
        self.pulse_val = 0
        self.pulse_dir = 1
        
        # Style Definitions
        self.colors = {
            "bg": "#0b1326",
            "surface": "#131b2e",
            "surface_container": "#171f33",
            "surface_lowest": "#060e20",
            "surface_variant": "#2d3449",
            "primary": "#adc6ff",
            "primary_active": "#3B82F6",
            "on_surface": "#dae2fd",
            "on_surface_variant": "#c2c6d6",
            "outline": "#424754",
            "success": "#4edea3",
            "error": "#ffb4ab",
            "timeline_bg": "#131b2e"
        }
        
        self.fonts = {
            "title": ("Segoe UI", 14, "bold"),
            "display": ("Segoe UI", 22, "bold"),
            "header": ("Segoe UI", 12, "bold"),
            "body": ("Segoe UI", 10),
            "body_bold": ("Segoe UI", 10, "bold"),
            "mono": ("Consolas", 9),
            "mono_bold": ("Consolas", 9, "bold"),
            "mono_large": ("Consolas", 12, "bold")
        }

        # Initialize UI layout
        self.setup_ui()
        
        # Bind window close event
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Start periodic GUI update loop (~30 FPS)
        self.update_loop()
        
        # Log initial state
        self.log_event("System initialized. Awaiting RTSP signal.", "info")

    def setup_ui(self):
        # ----------------------------------------------------
        # 1. HEADER BAR
        # ----------------------------------------------------
        self.header_frame = tk.Frame(self.root, bg=self.colors["surface"], height=64, bd=0, highlightthickness=0)
        self.header_frame.pack(side=tk.TOP, fill=tk.X)
        self.header_frame.pack_propagate(False)
        
        # Border under header
        self.header_border = tk.Frame(self.root, bg=self.colors["outline"], height=1)
        self.header_border.pack(side=tk.TOP, fill=tk.X)
        
        # Logo text
        self.logo_label = tk.Label(
            self.header_frame, 
            text="StreamConnect", 
            fg=self.colors["primary"], 
            bg=self.colors["surface"], 
            font=self.fonts["title"]
        )
        self.logo_label.pack(side=tk.LEFT, padx=20)
        
        # URL entry panel
        self.url_container = tk.Frame(
            self.header_frame, 
            bg=self.colors["surface_lowest"], 
            highlightbackground=self.colors["outline"], 
            highlightcolor=self.colors["primary_active"], 
            highlightthickness=1, 
            bd=0
        )
        self.url_container.pack(side=tk.LEFT, padx=30, pady=12, fill=tk.X, expand=True)
        
        self.url_icon = tk.Label(
            self.url_container, 
            text=" 🔗 ", 
            fg=self.colors["on_surface_variant"], 
            bg=self.colors["surface_lowest"], 
            font=self.fonts["body"]
        )
        self.url_icon.pack(side=tk.LEFT, padx=5)
        
        self.url_var = tk.StringVar(value="rtsp://192.168.1.1:8554/live")
        self.url_entry = tk.Entry(
            self.url_container, 
            textvariable=self.url_var, 
            bg=self.colors["surface_lowest"], 
            fg=self.colors["on_surface"], 
            insertbackground=self.colors["on_surface"], 
            bd=0, 
            font=self.fonts["mono"], 
            relief=tk.FLAT
        )
        self.url_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, ipady=4)
        
        # Focus effects on URL entry
        self.url_entry.bind("<FocusIn>", lambda e: self.url_container.config(highlightbackground=self.colors["primary_active"]))
        self.url_entry.bind("<FocusOut>", lambda e: self.url_container.config(highlightbackground=self.colors["outline"]))
        
        # Connect Button
        self.connect_btn = tk.Button(
            self.header_frame, 
            text="Connect", 
            command=self.toggle_connection, 
            bg=self.colors["primary_active"], 
            fg="#ffffff", 
            activebackground="#2563EB", 
            activeforeground="#ffffff", 
            bd=0, 
            relief=tk.FLAT, 
            font=self.fonts["body_bold"], 
            padx=20, 
            cursor="hand2"
        )
        self.connect_btn.pack(side=tk.LEFT, padx=(0, 20), pady=12, fill=tk.Y)
        self.bind_hover(self.connect_btn, "#2563EB", self.colors["primary_active"])
        
        # ----------------------------------------------------
        # 2. MAIN SPLIT (SIDEBAR & VIEWPORT STAGE)
        # ----------------------------------------------------
        self.main_split = tk.Frame(self.root, bg=self.colors["bg"])
        self.main_split.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        
        # 2.1 Sidebar Frame
        self.sidebar = tk.Frame(self.main_split, bg=self.colors["surface"], width=260, bd=0)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)
        
        # Border separating sidebar and stage
        self.sidebar_border = tk.Frame(self.main_split, bg=self.colors["outline"], width=1)
        self.sidebar_border.pack(side=tk.LEFT, fill=tk.Y)
        
        # Sidebar User Node Profile
        self.profile_frame = tk.Frame(self.sidebar, bg=self.colors["surface"], pady=15, padx=15)
        self.profile_frame.pack(side=tk.TOP, fill=tk.X)
        
        self.avatar_canvas = tk.Canvas(self.profile_frame, width=40, height=40, bg=self.colors["surface"], highlightthickness=0)
        self.avatar_canvas.pack(side=tk.LEFT)
        self.draw_avatar()
        
        self.profile_info = tk.Frame(self.profile_frame, bg=self.colors["surface"])
        self.profile_info.pack(side=tk.LEFT, padx=10)
        
        tk.Label(self.profile_info, text="Stream Manager", fg=self.colors["on_surface"], bg=self.colors["surface"], font=self.fonts["body_bold"]).pack(anchor=tk.W)
        tk.Label(self.profile_info, text="Vigilant Node 01", fg=self.colors["on_surface_variant"], bg=self.colors["surface"], font=self.fonts["mono"]).pack(anchor=tk.W)
        
        # Sidebar Separator
        tk.Frame(self.sidebar, bg=self.colors["outline"], height=1).pack(side=tk.TOP, fill=tk.X, padx=15, pady=5)
        
        # Sidebar Navigation emulation
        self.create_nav_item("Cameras", active=True)
        self.create_nav_item("History", active=False)
        self.create_nav_item("Analytics", active=False)
        self.create_nav_item("System Configuration", active=False)
        
        # Sidebar Analytics Section
        tk.Frame(self.sidebar, bg=self.colors["outline"], height=1).pack(side=tk.TOP, fill=tk.X, padx=15, pady=10)
        
        self.stats_title = tk.Label(self.sidebar, text="BITRATE STABILITY", fg=self.colors["on_surface_variant"], bg=self.colors["surface"], font=self.fonts["mono_bold"])
        self.stats_title.pack(anchor=tk.W, padx=15, pady=(5, 2))
        
        # Sparkline Graph Canvas
        self.sparkline_canvas = tk.Canvas(self.sidebar, bg=self.colors["surface_lowest"], height=60, highlightthickness=1, highlightbackground=self.colors["outline"])
        self.sparkline_canvas.pack(fill=tk.X, padx=15, pady=5)
        
        # Latency Panel
        self.latency_frame = tk.Frame(self.sidebar, bg=self.colors["surface_lowest"], bd=0, highlightthickness=1, highlightbackground=self.colors["outline"])
        self.latency_frame.pack(fill=tk.X, padx=15, pady=5)
        
        tk.Label(self.latency_frame, text="FRAME BUFFER LATENCY", fg=self.colors["on_surface_variant"], bg=self.colors["surface_lowest"], font=self.fonts["mono"]).pack(anchor=tk.W, padx=10, pady=(5, 0))
        self.latency_val_lbl = tk.Label(self.latency_frame, text="0.0 ms", fg=self.colors["on_surface"], bg=self.colors["surface_lowest"], font=self.fonts["mono_large"])
        self.latency_val_lbl.pack(anchor=tk.W, padx=10, pady=(0, 5))
        
        # Event Logs Section
        tk.Frame(self.sidebar, bg=self.colors["outline"], height=1).pack(side=tk.TOP, fill=tk.X, padx=15, pady=10)
        tk.Label(self.sidebar, text="EVENT LOG", fg=self.colors["on_surface_variant"], bg=self.colors["surface"], font=self.fonts["mono_bold"]).pack(anchor=tk.W, padx=15, pady=(0, 5))
        
        self.log_text = tk.Text(
            self.sidebar, 
            bg=self.colors["surface_lowest"], 
            fg=self.colors["on_surface_variant"], 
            font=self.fonts["mono"], 
            bd=0, 
            highlightthickness=1, 
            highlightbackground=self.colors["outline"], 
            state=tk.DISABLED,
            wrap=tk.WORD
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 15))
        
        # Custom Tags for Log Coloring
        self.log_text.tag_config("info", foreground=self.colors["primary"])
        self.log_text.tag_config("success", foreground=self.colors["success"])
        self.log_text.tag_config("error", foreground=self.colors["error"])
        
        # 2.2 Viewport Stage Frame
        self.stage = tk.Frame(self.main_split, bg=self.colors["surface_lowest"])
        self.stage.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Stage Header info
        self.stage_header = tk.Frame(self.stage, bg=self.colors["surface_lowest"], pady=12, padx=20)
        self.stage_header.pack(side=tk.TOP, fill=tk.X)
        
        self.stage_title_frame = tk.Frame(self.stage_header, bg=self.colors["surface_lowest"])
        self.stage_title_frame.pack(side=tk.LEFT)
        
        tk.Label(self.stage_title_frame, text="Vigilant Primary", fg=self.colors["on_surface"], bg=self.colors["surface_lowest"], font=self.fonts["display"]).pack(anchor=tk.W)
        self.handshake_lbl = tk.Label(
            self.stage_title_frame, 
            text="RTSP Protocol Handshake: Awaiting Signal", 
            fg=self.colors["on_surface_variant"], 
            bg=self.colors["surface_lowest"], 
            font=self.fonts["body"]
        )
        self.handshake_lbl.pack(anchor=tk.W)
        
        # Stage Control Buttons (Capture Snapshot)
        self.stage_ctrl_frame = tk.Frame(self.stage_header, bg=self.colors["surface_lowest"])
        self.stage_ctrl_frame.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.snapshot_btn = tk.Button(
            self.stage_ctrl_frame, 
            text="📸 Capture Snapshot", 
            command=self.capture_snapshot, 
            bg=self.colors["surface"], 
            fg=self.colors["on_surface"], 
            activebackground=self.colors["surface_variant"], 
            activeforeground=self.colors["on_surface"], 
            bd=1, 
            relief=tk.FLAT, 
            font=self.fonts["body_bold"], 
            padx=12, 
            pady=4,
            cursor="hand2"
        )
        self.snapshot_btn.pack(side=tk.RIGHT, padx=5)
        self.bind_hover(self.snapshot_btn, self.colors["surface_variant"], self.colors["surface"])
        
        # Viewport Video Frame Container
        self.video_container = tk.Frame(self.stage, bg=self.colors["bg"], bd=0, highlightthickness=1, highlightbackground=self.colors["outline"])
        self.video_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 10))
        
        # Viewport Video Canvas
        self.video_canvas = tk.Canvas(self.video_container, bg="#060e20", highlightthickness=0)
        self.video_canvas.pack(fill=tk.BOTH, expand=True)
        
        # Setup Floating Overlays on Video Canvas using `place`
        # 1. Status Capsule
        self.status_badge = tk.Frame(self.video_canvas, bg="black", bd=0)
        self.status_badge.place(x=15, y=15)
        
        self.status_indicator_pip = tk.Canvas(self.status_badge, width=10, height=10, bg="black", highlightthickness=0)
        self.status_indicator_pip.pack(side=tk.LEFT, padx=(8, 4))
        self.draw_status_pip("gray")
        
        self.status_badge_lbl = tk.Label(
            self.status_badge, 
            text="Idle", 
            fg=self.colors["on_surface"], 
            bg="black", 
            font=self.fonts["mono_bold"]
        )
        self.status_badge_lbl.pack(side=tk.LEFT, padx=(0, 8), pady=4)
        
        # 2. Node identifier overlay
        self.node_badge = tk.Label(
            self.video_canvas, 
            text="V-NODE-01", 
            fg=self.colors["on_surface_variant"], 
            bg="black", 
            font=self.fonts["mono_bold"], 
            padx=10, 
            pady=4
        )
        self.node_badge.place(x=105, y=15)
        
        # 3. Timestamp overlay
        self.timestamp_overlay = tk.Label(
            self.video_canvas, 
            text="", 
            fg=self.colors["on_surface"], 
            bg="black", 
            font=self.fonts["mono_large"], 
            padx=10, 
            pady=4
        )
        self.timestamp_overlay.place(relx=1.0, x=-15, y=15, anchor="ne")
        
        # 4. Viewport Timeline / Playback bar packed below video container
        self.timeline_bar = tk.Frame(self.stage, bg=self.colors["timeline_bg"], height=45, bd=0, highlightthickness=0)
        self.timeline_bar.pack(fill=tk.X, padx=20, pady=(0, 20))
        self.timeline_bar.pack_propagate(False)
        
        self.play_btn = tk.Label(self.timeline_bar, text="▶", fg=self.colors["on_surface_variant"], bg=self.colors["timeline_bg"], font=self.fonts["header"], cursor="hand2")
        self.play_btn.pack(side=tk.LEFT, padx=(15, 10))
        
        self.stop_btn = tk.Label(self.timeline_bar, text="■", fg=self.colors["on_surface_variant"], bg=self.colors["timeline_bg"], font=self.fonts["header"], cursor="hand2")
        self.stop_btn.pack(side=tk.LEFT, padx=10)
        
        tk.Frame(self.timeline_bar, bg=self.colors["outline"], width=1).pack(side=tk.LEFT, fill=tk.Y, pady=10, padx=5)
        
        self.time_lbl = tk.Label(self.timeline_bar, text="00:00:00 / 00:00:00", fg=self.colors["on_surface_variant"], bg=self.colors["timeline_bg"], font=self.fonts["mono"])
        self.time_lbl.pack(side=tk.LEFT, padx=10)
        
        # Playback track simulation
        self.track_bg = tk.Frame(self.timeline_bar, bg=self.colors["surface_lowest"], height=4)
        self.track_bg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=20)
        
        self.track_fg = tk.Frame(self.track_bg, bg=self.colors["primary_active"], height=4, width=0)
        self.track_fg.pack(side=tk.LEFT)
        
        self.mute_btn = tk.Label(self.timeline_bar, text="🔇", fg=self.colors["on_surface_variant"], bg=self.colors["timeline_bg"], font=self.fonts["body"], cursor="hand2")
        self.mute_btn.pack(side=tk.RIGHT, padx=10)
        
        self.fullscreen_btn = tk.Label(self.timeline_bar, text="⛶", fg=self.colors["on_surface_variant"], bg=self.colors["timeline_bg"], font=self.fonts["header"], cursor="hand2")
        self.fullscreen_btn.pack(side=tk.RIGHT, padx=(10, 15))
        self.fullscreen_btn.bind("<Button-1>", lambda e: self.toggle_fullscreen())
        
        # ----------------------------------------------------
        # 3. SYSTEM STATUS BAR FOOTER
        # ----------------------------------------------------
        self.footer = tk.Frame(self.root, bg=self.colors["surface_lowest"], height=32, bd=0)
        self.footer.pack(side=tk.BOTTOM, fill=tk.X)
        self.footer.pack_propagate(False)
        
        # Border above footer
        self.footer_border = tk.Frame(self.root, bg=self.colors["outline"], height=1)
        self.footer_border.pack(side=tk.BOTTOM, fill=tk.X)
        
        # Copyright
        self.copyright_lbl = tk.Label(
            self.footer, 
            text="© 2026 Obsidian Surveillance Systems", 
            fg=self.colors["on_surface_variant"], 
            bg=self.colors["surface_lowest"], 
            font=self.fonts["mono"]
        )
        self.copyright_lbl.pack(side=tk.LEFT, padx=20)
        
        # System health chip
        self.health_chip = tk.Frame(self.footer, bg="#10b981", padx=8, pady=2)
        # Using low-opacity background simulation
        self.health_chip.pack(side=tk.RIGHT, padx=20, pady=4)
        
        self.health_dot = tk.Canvas(self.health_chip, width=6, height=6, bg="#10b981", highlightthickness=0)
        self.health_dot.pack(side=tk.LEFT, padx=(0, 4))
        self.health_dot.create_oval(0, 0, 5, 5, fill="#00311f", outline="")
        
        self.health_lbl = tk.Label(
            self.health_chip, 
            text="SYSTEM NOMINAL", 
            fg="#00311f", 
            bg="#10b981", 
            font=self.fonts["mono_bold"]
        )
        self.health_lbl.pack(side=tk.LEFT)
        
        # Metrics readouts
        self.cpu_metrics = tk.Label(self.footer, text="CPU: --", fg=self.colors["on_surface_variant"], bg=self.colors["surface_lowest"], font=self.fonts["mono"])
        self.cpu_metrics.pack(side=tk.RIGHT, padx=15)
        
        self.fps_metrics = tk.Label(self.footer, text="FPS: 0", fg=self.colors["on_surface_variant"], bg=self.colors["surface_lowest"], font=self.fonts["mono"])
        self.fps_metrics.pack(side=tk.RIGHT, padx=15)
        
        self.net_metrics = tk.Label(self.footer, text="Network: 0 KB/s", fg=self.colors["on_surface_variant"], bg=self.colors["surface_lowest"], font=self.fonts["mono"])
        self.net_metrics.pack(side=tk.RIGHT, padx=15)

    def bind_hover(self, widget, hover_bg, normal_bg):
        widget.bind("<Enter>", lambda e: widget.config(bg=hover_bg))
        widget.bind("<Leave>", lambda e: widget.config(bg=normal_bg))

    def create_nav_item(self, text, active=False):
        # Emulates navigation list with highlights
        frame = tk.Frame(self.sidebar, bg=self.colors["surface"], height=36)
        frame.pack(side=tk.TOP, fill=tk.X)
        frame.pack_propagate(False)
        
        if active:
            left_indicator = tk.Frame(frame, bg=self.colors["primary_active"], width=4)
            left_indicator.pack(side=tk.LEFT, fill=tk.Y)
            lbl = tk.Label(frame, text="  " + text, fg=self.colors["primary"], bg="#17233f", font=self.fonts["body_bold"], anchor=tk.W)
            lbl.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            frame.config(bg="#17233f")
        else:
            lbl = tk.Label(frame, text="    " + text, fg=self.colors["on_surface_variant"], bg=self.colors["surface"], font=self.fonts["body"], anchor=tk.W)
            lbl.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self.bind_hover(frame, "#1d2438", self.colors["surface"])
            self.bind_hover(lbl, "#1d2438", self.colors["surface"])

    def draw_avatar(self):
        # Draws a technical circle operator avatar
        self.avatar_canvas.create_oval(2, 2, 38, 38, outline=self.colors["outline"], width=1, fill=self.colors["surface_variant"])
        # Inner technical details
        self.avatar_canvas.create_line(10, 20, 30, 20, fill=self.colors["primary"])
        self.avatar_canvas.create_oval(15, 10, 25, 18, fill=self.colors["primary"], outline="")

    def draw_status_pip(self, color_name):
        self.status_indicator_pip.delete("all")
        color_hex = "#9ca3af" # Gray
        if color_name == "green":
            color_hex = "#10b981"
        elif color_name == "orange":
            color_hex = "#f59e0b"
        elif color_name == "red":
            color_hex = "#ef4444"
            
        self.status_indicator_pip.create_oval(1, 1, 9, 9, fill=color_hex, outline="")

    # ----------------------------------------------------
    # WORKFLOW LOGIC: THREADING & CONNECTION
    # ----------------------------------------------------
    def toggle_connection(self):
        if self.app_state == "IDLE":
            url = self.url_var.get().strip()
            if not url:
                messagebox.showerror("Error", "Please enter a valid RTSP URL.")
                return
            
            # Transition to connecting
            self.set_state("CONNECTING")
            self.log_event(f"Connection requested. Stream: {url}", "info")
            self.log_event("Performing network handshake...", "info")
            
            # Start background capture thread
            self.running = True
            self.thread_connected = False
            self.thread_error = None
            self.total_frames_received = 0
            
            self.capture_thread = threading.Thread(
                target=self._capture_thread_run, 
                args=(url,), 
                daemon=True
            )
            self.capture_thread.start()
            
        elif self.app_state in ("CONNECTING", "LIVE"):
            # Request connection stop
            self.log_event("Disconnecting from stream...", "info")
            self.stop_capture_thread()
            self.set_state("IDLE")
            self.log_event("Signal disconnected by operator.", "info")

    def _capture_thread_run(self, url):
        # Open video capture with OpenCV
        cap = cv2.VideoCapture(url)
        
        if not cap.isOpened():
            self.thread_error = "Connection failed. Check network availability, server port, or stream path."
            self.running = False
            return
            
        self.thread_connected = True
        
        # Calculate stats variables
        last_time = time.time()
        
        while self.running:
            # Grab frame
            ret, frame = cap.read()
            if not ret:
                self.thread_error = "Signal lost. The remote stream source went offline."
                break
                
            # OpenCV captures BGR, convert to RGB
            frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # Estimate raw byte size of the frame
            h, w, c = frame.shape
            frame_bytes = h * w * c
            
            # Keep only the newest frame in the queue to maintain live rendering
            while not self.frame_queue.empty():
                try:
                    self.frame_queue.get_nowait()
                except queue.Empty:
                    break
                    
            self.frame_queue.put((frame_rgb, time.time(), frame_bytes))
            
            # Small sleep to prevent CPU starvation in case of high speed streams
            time.sleep(0.002)
            
        cap.release()
        self.thread_connected = False

    def stop_capture_thread(self):
        self.running = False
        if self.capture_thread and self.capture_thread.is_alive():
            # Wait for thread to finish releasing resources
            self.capture_thread.join(timeout=2.0)
        
        # Clean out frame queue
        while not self.frame_queue.empty():
            try:
                self.frame_queue.get_nowait()
            except queue.Empty:
                break

    def disconnect_with_error(self, error_msg):
        self.stop_capture_thread()
        self.set_state("IDLE")
        self.log_event(error_msg, "error")
        messagebox.showerror("Stream Error", error_msg)

    # ----------------------------------------------------
    # UI STATE TRANSITIONS & RENDER
    # ----------------------------------------------------
    def set_state(self, state):
        self.app_state = state
        
        if state == "IDLE":
            self.connect_btn.config(text="Connect", bg=self.colors["primary_active"])
            self.bind_hover(self.connect_btn, "#2563EB", self.colors["primary_active"])
            self.url_entry.config(state=tk.NORMAL)
            self.handshake_lbl.config(text="RTSP Protocol Handshake: Awaiting Signal", fg=self.colors["on_surface_variant"])
            self.status_badge_lbl.config(text="Idle", fg=self.colors["on_surface"])
            self.draw_status_pip("gray")
            
            # Clear UI statistics
            self.latency_val_lbl.config(text="0.0 ms")
            self.fps_metrics.config(text="FPS: 0")
            self.net_metrics.config(text="Network: 0 KB/s")
            self.current_fps = 0
            self.current_bitrate = 0
            self.last_frame_time = 0
            self.track_fg.config(width=0)
            self.play_btn.config(text="▶", fg=self.colors["on_surface_variant"])
            
        elif state == "CONNECTING":
            self.connect_btn.config(text="Connecting...", bg="#d97706") # Amber/Orange
            self.bind_hover(self.connect_btn, "#b45309", "#d97706")
            self.url_entry.config(state=tk.DISABLED)
            self.handshake_lbl.config(text="RTSP Protocol Handshake: Handshake Requested...", fg="#f59e0b")
            self.status_badge_lbl.config(text="Connecting", fg="#f59e0b")
            self.draw_status_pip("orange")
            
        elif state == "LIVE":
            self.last_frame_time = time.time()
            self.connect_btn.config(text="Disconnect", bg=self.colors["error"])
            self.bind_hover(self.connect_btn, "#e11d48", self.colors["error"])
            self.url_entry.config(state=tk.DISABLED)
            self.handshake_lbl.config(text="RTSP Protocol Handshake: SIGNAL ESTABLISHED", fg=self.colors["success"])
            self.status_badge_lbl.config(text="Live", fg=self.colors["success"])
            self.draw_status_pip("green")
            self.play_btn.config(text="⏸", fg=self.colors["success"])
            
            self.log_event("Live feed decoder online. Displaying stream.", "success")

    def update_loop(self):
        # 1. Check for thread errors
        if self.thread_error:
            err = self.thread_error
            self.thread_error = None
            self.disconnect_with_error(err)
            
        # 2. Transition from CONNECTING to LIVE if thread connected
        if self.app_state == "CONNECTING" and self.thread_connected:
            self.set_state("LIVE")
            
        # 3. Pull frame from queue
        frame_found = False
        try:
            frame_rgb, frame_time, frame_bytes = self.frame_queue.get_nowait()
            self.last_frame_time = frame_time
            self.total_frames_received += 1
            
            # Display live frame
            self.display_frame(frame_rgb)
            
            # Compute real-time metrics
            self.calculate_fps(frame_time)
            self.calculate_network(frame_bytes, frame_time)
            
            # Simulated decode latency
            processing_latency = (time.time() - frame_time) * 1000.0
            self.latency_val_lbl.config(text=f"{processing_latency:.1f} ms")
            
            frame_found = True
        except queue.Empty:
            pass
            
        # 4. Check for feed timeout in LIVE state (no frame for > 5 seconds)
        if self.app_state == "LIVE" and not frame_found:
            if self.last_frame_time > 0 and time.time() - self.last_frame_time > 5.0:
                self.disconnect_with_error("Stream connection timed out. No frames received for 5 seconds.")
                
        # 5. Draw placeholders if not live
        if self.app_state == "IDLE":
            self.draw_idle_placeholder()
        elif self.app_state == "CONNECTING":
            self.draw_connecting_placeholder()
            
        # 6. Update running status items
        self.update_overlays()
        
        # 7. Update Sparkline graph
        self.draw_sparkline()
        
        # Schedule next tick (~30 FPS)
        self.root.after(33, self.update_loop)

    def display_frame(self, frame_rgb):
        # Get canvas size
        canvas_w = self.video_canvas.winfo_width()
        canvas_h = self.video_canvas.winfo_height()
        
        if canvas_w < 10 or canvas_h < 10:
            return
            
        # Compute aspect ratios
        img_h, img_w, _ = frame_rgb.shape
        img_aspect = img_w / img_h
        canvas_aspect = canvas_w / canvas_h
        
        # Determine scale size maintaining aspect ratio
        if canvas_aspect > img_aspect:
            new_h = canvas_h
            new_w = int(canvas_h * img_aspect)
        else:
            new_w = canvas_w
            new_h = int(canvas_w / img_aspect)
            
        new_w = max(1, new_w)
        new_h = max(1, new_h)
        
        # Resize using OpenCV (much faster than PIL)
        frame_resized = cv2.resize(frame_rgb, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        
        # Center in a black background matching canvas size
        full_canvas_frame = np.zeros((canvas_h, canvas_w, 3), dtype=np.uint8)
        
        y_offset = (canvas_h - new_h) // 2
        x_offset = (canvas_w - new_w) // 2
        
        full_canvas_frame[y_offset:y_offset+new_h, x_offset:x_offset+new_w] = frame_resized
        
        # Convert to PIL Image & ImageTk
        img_pil = Image.fromarray(full_canvas_frame)
        self.photo = ImageTk.PhotoImage(image=img_pil)
        
        # Render onto Canvas
        self.video_canvas.delete("placeholder") # Clear placeholder drawings
        
        # Update or create canvas image item
        if hasattr(self, 'canvas_image_id') and self.canvas_image_id is not None:
            self.video_canvas.itemconfig(self.canvas_image_id, image=self.photo)
            self.video_canvas.coords(self.canvas_image_id, canvas_w // 2, canvas_h // 2)
        else:
            self.canvas_image_id = self.video_canvas.create_image(
                canvas_w // 2, 
                canvas_h // 2, 
                anchor=tk.CENTER, 
                image=self.photo
            )
            
        # Send video image to back so overlays stay visible
        self.video_canvas.tag_lower(self.canvas_image_id)

    # ----------------------------------------------------
    # DRAW PLACEHOLDERS & ANIMATIONS
    # ----------------------------------------------------
    def draw_idle_placeholder(self):
        self.video_canvas.delete("placeholder")
        if hasattr(self, 'canvas_image_id') and self.canvas_image_id is not None:
            self.video_canvas.delete(self.canvas_image_id)
            self.canvas_image_id = None
            
        canvas_w = self.video_canvas.winfo_width()
        canvas_h = self.video_canvas.winfo_height()
        if canvas_w < 10 or canvas_h < 10:
            return
            
        # Draw background grid
        grid_spacing = 40
        for x in range(0, canvas_w, grid_spacing):
            self.video_canvas.create_line(x, 0, x, canvas_h, fill="#0d1b35", tags="placeholder")
        for y in range(0, canvas_h, grid_spacing):
            self.video_canvas.create_line(0, y, canvas_w, y, fill="#0d1b35", tags="placeholder")
            
        # Draw tech corner bracket markings
        margin = 30
        bracket_len = 20
        # TL
        self.video_canvas.create_line(margin, margin, margin + bracket_len, margin, fill=self.colors["outline"], width=2, tags="placeholder")
        self.video_canvas.create_line(margin, margin, margin, margin + bracket_len, fill=self.colors["outline"], width=2, tags="placeholder")
        # TR
        self.video_canvas.create_line(canvas_w - margin, margin, canvas_w - margin - bracket_len, margin, fill=self.colors["outline"], width=2, tags="placeholder")
        self.video_canvas.create_line(canvas_w - margin, margin, canvas_w - margin, margin + bracket_len, fill=self.colors["outline"], width=2, tags="placeholder")
        # BL
        self.video_canvas.create_line(margin, canvas_h - margin, margin + bracket_len, canvas_h - margin, fill=self.colors["outline"], width=2, tags="placeholder")
        self.video_canvas.create_line(margin, canvas_h - margin, margin, canvas_h - margin - bracket_len, fill=self.colors["outline"], width=2, tags="placeholder")
        # BR
        self.video_canvas.create_line(canvas_w - margin, canvas_h - margin, canvas_w - margin - bracket_len, canvas_h - margin, fill=self.colors["outline"], width=2, tags="placeholder")
        self.video_canvas.create_line(canvas_w - margin, canvas_h - margin, canvas_w - margin, canvas_h - margin - bracket_len, fill=self.colors["outline"], width=2, tags="placeholder")
        
        # Pulsing calculations
        self.pulse_val += self.pulse_dir * 4
        if self.pulse_val >= 100 or self.pulse_val <= 0:
            self.pulse_dir *= -1
        
        # Color interpolation for pulse text/circle
        pulse_color = f"#{int(66 + self.pulse_val * 1.5):02x}{int(71 + self.pulse_val * 1.5):02x}{int(84 + self.pulse_val * 1.5):02x}"
        
        # Draw central offline icon
        cx, cy = canvas_w // 2, canvas_h // 2
        self.video_canvas.create_oval(cx - 40, cy - 60, cx + 40, cy + 20, outline=pulse_color, width=2, tags="placeholder")
        self.video_canvas.create_line(cx - 30, cy - 50, cx + 30, cy + 10, fill=pulse_color, width=3, tags="placeholder")
        
        # Text
        self.video_canvas.create_text(
            cx, cy + 50, 
            text="SIGNAL LOST", 
            fill=self.colors["error"], 
            font=("Consolas", 11, "bold"), 
            tags="placeholder"
        )
        self.video_canvas.create_text(
            cx, cy + 75, 
            text="NO SIGNAL DETECTED", 
            fill=self.colors["on_surface_variant"], 
            font=("Segoe UI", 16, "bold"), 
            tags="placeholder"
        )
        self.video_canvas.create_text(
            cx, cy + 100, 
            text="AWAITING HANDSHAKE OVER RTSP PROTOCOL", 
            fill=self.colors["outline"], 
            font=("Consolas", 8), 
            tags="placeholder"
        )

    def draw_connecting_placeholder(self):
        self.video_canvas.delete("placeholder")
        if hasattr(self, 'canvas_image_id') and self.canvas_image_id is not None:
            self.video_canvas.delete(self.canvas_image_id)
            self.canvas_image_id = None
            
        canvas_w = self.video_canvas.winfo_width()
        canvas_h = self.video_canvas.winfo_height()
        if canvas_w < 10 or canvas_h < 10:
            return
            
        cx, cy = canvas_w // 2, canvas_h // 2
        
        # Draw circular rotating spinner
        self.spin_angle = (self.spin_angle + 10) % 360
        self.video_canvas.create_arc(
            cx - 30, cy - 50, cx + 30, cy + 10, 
            start=self.spin_angle, extent=80, 
            outline=self.colors["primary_active"], 
            width=4, style=tk.ARC, tags="placeholder"
        )
        self.video_canvas.create_oval(
            cx - 30, cy - 50, cx + 30, cy + 10, 
            outline=self.colors["surface_variant"], 
            width=1, tags="placeholder"
        )
        
        # Connecting text
        self.video_canvas.create_text(
            cx, cy + 40, 
            text="ESTABLISHING HANDSHAKE", 
            fill="#f59e0b", 
            font=("Consolas", 11, "bold"), 
            tags="placeholder"
        )
        self.video_canvas.create_text(
            cx, cy + 65, 
            text="CONNECTING TO RTSP STREAM SOURCE...", 
            fill=self.colors["on_surface_variant"], 
            font=("Segoe UI", 12, "bold"), 
            tags="placeholder"
        )

    def update_overlays(self):
        # 1. Update clock overlay with high precision milliseconds
        now = datetime.datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")
        ms_str = f"{now.microsecond // 1000:03d}"
        self.timestamp_overlay.config(text=f"{date_str} {time_str}.{ms_str}")
        
        # 2. Update timeline progress bar simulation
        if self.app_state == "LIVE":
            # Simulate a moving timeline track based on active stream time
            self.track_fg.config(width=self.track_bg.winfo_width())
            duration_sec = self.total_frames_received // 30
            hours = duration_sec // 3600
            minutes = (duration_sec % 3600) // 60
            seconds = duration_sec % 60
            self.time_lbl.config(text=f"{hours:02d}:{minutes:02d}:{seconds:02d} / ACTIVE STREAM")
        else:
            self.track_fg.config(width=0)
            self.time_lbl.config(text="00:00:00 / 00:00:00")
            
        # 3. Update Footer Metrics
        self.fps_metrics.config(text=f"FPS: {self.current_fps}")
        self.net_metrics.config(text=f"Network: {self.current_bitrate:.1f} KB/s")
        
        # Update CPU load
        if psutil:
            self.cpu_metrics.config(text=f"CPU: {psutil.cpu_percent()}%")
        else:
            # Simulated metrics matching load
            val = random.randint(2, 5) if self.app_state != "LIVE" else random.randint(8, 14)
            self.cpu_metrics.config(text=f"CPU: {val}%")

    def draw_sparkline(self):
        self.sparkline_canvas.delete("all")
        
        w = self.sparkline_canvas.winfo_width()
        h = self.sparkline_canvas.winfo_height()
        
        if w < 10 or h < 10:
            return
            
        # Append latest metric to history lists (keep max 40 data points)
        metric = self.current_bitrate if self.app_state == "LIVE" else 0.0
        self.bitrate_list.append(metric)
        if len(self.bitrate_list) > 40:
            self.bitrate_list.pop(0)
            
        # Draw background subtle grid lines
        for y_grid in (15, 30, 45):
            self.sparkline_canvas.create_line(0, y_grid, w, y_grid, fill="#1c2438")
            
        # Plot data points
        points = len(self.bitrate_list)
        if points < 2:
            # Draw idle straight line
            self.sparkline_canvas.create_line(0, h - 5, w, h - 5, fill=self.colors["outline"], width=1.5)
            return
            
        max_val = max(self.bitrate_list)
        if max_val <= 0:
            max_val = 1.0 # Avoid division by zero
            
        x_step = w / (points - 1)
        coords = []
        
        for i, val in enumerate(self.bitrate_list):
            x = i * x_step
            # Normalize to fit inside canvas height with padding
            y = h - 5 - ((val / max_val) * (h - 10))
            coords.append((x, y))
            
        # Draw area under sparkline line using a polygon (low opacity simulated by color)
        poly_coords = [(0, h), *coords, (coords[-1][0], h)]
        self.sparkline_canvas.create_polygon(poly_coords, fill="#113333", outline="")
        
        # Draw main sparkline line
        for i in range(points - 1):
            self.sparkline_canvas.create_line(
                coords[i][0], coords[i][1], 
                coords[i+1][0], coords[i+1][1], 
                fill=self.colors["success"], 
                width=1.5
            )
            
        # Draw a small indicator pip at the end
        last_x, last_y = coords[-1]
        self.sparkline_canvas.create_oval(last_x - 3, last_y - 3, last_x + 3, last_y + 3, fill=self.colors["success"], outline="")

    # ----------------------------------------------------
    # METRICS CALCULATORS
    # ----------------------------------------------------
    def calculate_fps(self, frame_time):
        self.fps_list.append(frame_time)
        
        # Keep list items within last 1.0 second
        now = time.time()
        self.fps_list = [t for t in self.fps_list if now - t <= 1.0]
        
        self.current_fps = len(self.fps_list)

    def calculate_network(self, frame_bytes, frame_time):
        self.bitrate_list.append(frame_bytes / 1024.0) # KB size
        
        # Calculate size received in the last 1.0 second
        now = time.time()
        # Keep record of frame sizes within the last 1.0 second
        # Using a list of tuples (time, size)
        if not hasattr(self, "_net_history"):
            self._net_history = []
            
        self._net_history.append((frame_time, frame_bytes))
        self._net_history = [item for item in self._net_history if now - item[0] <= 1.0]
        
        total_bytes = sum(item[1] for item in self._net_history)
        self.current_bitrate = total_bytes / 1024.0 # KB/s

    # ----------------------------------------------------
    # EVENT LOGGER & SNAPSHOTS
    # ----------------------------------------------------
    def log_event(self, message, category="info"):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}\n"
        
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, log_entry, category)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def capture_snapshot(self):
        if self.app_state != "LIVE":
            messagebox.showwarning("Warning", "Cannot capture snapshot. No live video feed active.")
            return
            
        # Get frame from queue
        try:
            # Read whatever frame is inside the queue
            # (non-destructive check if possible, or just grab the latest frame in queue)
            # Since the queue holds one item, we pop it, make a copy, and put it back to avoid stutter
            if not self.frame_queue.empty():
                frame_rgb, timestamp, _ = self.frame_queue.get_nowait()
                # Put it back so display loop can still see it
                self.frame_queue.put((frame_rgb, timestamp, 0))
                
                # Convert back to BGR for OpenCV write
                frame_bgr = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR)
                
                # Save path
                filename = f"snapshot_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                filepath = os.path.join(os.getcwd(), filename)
                
                cv2.imwrite(filepath, frame_bgr)
                self.log_event(f"Snapshot saved: {filename}", "success")
                messagebox.showinfo("Snapshot Saved", f"Successfully saved snapshot to:\n{filepath}")
            else:
                self.log_event("Snapshot failed. Queue empty.", "error")
        except Exception as e:
            self.log_event(f"Failed to save snapshot: {str(e)}", "error")
            messagebox.showerror("Error", f"Failed to save snapshot:\n{str(e)}")

    def toggle_fullscreen(self):
        is_fullscreen = self.root.attributes("-fullscreen")
        self.root.attributes("-fullscreen", not is_fullscreen)
        self.log_event(f"Fullscreen toggled: {not is_fullscreen}", "info")

    # ----------------------------------------------------
    # RESOURCES CLEANUP ON CLOSING
    # ----------------------------------------------------
    def on_closing(self):
        self.log_event("Application shutdown sequence initiated.", "info")
        self.stop_capture_thread()
        self.root.destroy()
        sys.exit(0)

if __name__ == "__main__":
    root = tk.Tk()
    app = StreamConnect(root)
    root.mainloop()
