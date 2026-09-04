from __future__ import annotations

import json
import queue
import subprocess
import sys
import threading
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from tkinterdnd2 import DND_FILES, TkinterDnD


VIDEO_TYPES = [("Video files", "*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.wmv"), ("All files", "*.*")]


def app_dir() -> Path:
    return Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def bundled_binary(name: str) -> str:
    unpacked = getattr(sys, "_MEIPASS", None)
    if unpacked and (Path(unpacked) / name).exists():
        return str(Path(unpacked) / name)
    candidate = app_dir() / name
    if candidate.exists():
        return str(candidate)
    return name


def hidden_subprocess_kwargs() -> dict:
    """Keep Windows helper processes from flashing a console window."""
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


def probe(path: str) -> dict:
    command = [bundled_binary("ffprobe.exe"), "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path]
    result = subprocess.run(command, capture_output=True, text=True, check=True, encoding="utf-8", errors="replace",
                            **hidden_subprocess_kwargs())
    data = json.loads(result.stdout)
    video = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video or not video.get("width") or not video.get("height"):
        raise ValueError(f"Could not find a usable video stream in {Path(path).name}.")
    duration = float(video.get("duration") or data.get("format", {}).get("duration") or 0)
    return {"width": int(video["width"]), "height": int(video["height"]), "duration": duration,
            "has_audio": any(s.get("codec_type") == "audio" for s in data.get("streams", []))}


def even(value: float) -> int:
    return max(2, int(round(value / 2.0) * 2))


def format_duration(seconds: float) -> str:
    total_seconds = max(0, int(round(seconds)))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def balanced_dimensions(a: dict, b: dict) -> tuple[tuple[int, int], tuple[int, int]]:
    # Give each source roughly the same pixel area while keeping very large output practical.
    target_area = 1280 * 720
    dimensions = []
    for info in (a, b):
        ratio = info["width"] / info["height"]
        scale = (target_area / (info["width"] * info["height"])) ** 0.5
        width, height = info["width"] * scale, info["height"] * scale
        longest = max(width, height)
        if longest > 1440:
            width *= 1440 / longest
            height *= 1440 / longest
        dimensions.append((even(width), even(height)))
    return dimensions[0], dimensions[1]


def target_dimensions(mode: str, a: dict, b: dict, custom_width: str, custom_height: str) -> tuple[int, int]:
    if mode == "a":
        return even(a["width"]), even(a["height"])
    if mode == "b":
        return even(b["width"]), even(b["height"])
    try:
        width, height = int(custom_width), int(custom_height)
    except ValueError as exc:
        raise ValueError("Custom output resolution must use whole-number width and height values.") from exc
    if width < 2 or height < 2:
        raise ValueError("Custom output resolution must be at least 2 x 2 pixels.")
    return even(width), even(height)


class VideoStacker(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("Video Stacker")
        self.geometry("940x780")
        self.minsize(820, 700)
        self.configure(bg="#0d1017")
        self._setup_styles()
        self.events: queue.Queue = queue.Queue()
        self.running = False
        self.a_path = tk.StringVar()
        self.b_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.operation_mode = tk.StringVar(value="stack")
        self.audio_mode = tk.StringVar(value="a")
        self.duration_mode = tk.StringVar(value="a")
        self.resolution_mode = tk.StringVar(value="a")
        self.custom_width = tk.StringVar(value="1920")
        self.custom_height = tk.StringVar(value="1080")
        self.status = tk.StringVar(value="Choose two videos to begin.")
        self.progress = tk.DoubleVar(value=0)
        self.progress_text = tk.StringVar(value="Ready")
        self.thumbnails: dict[str, tk.PhotoImage] = {}
        self.drop_cards: dict[str, tk.Label] = {}
        self.duration_text = {"a": tk.StringVar(value="Duration: —"), "b": tk.StringVar(value="Duration: —")}
        self._build_ui()
        self.after(100, self._poll_events)

    def _setup_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("App.TFrame", background="#0d1017")
        style.configure("Panel.TFrame", background="#151a24")
        style.configure("Card.TLabelframe", background="#151a24", bordercolor="#293142", relief="solid", borderwidth=1)
        style.configure("Card.TLabelframe.Label", background="#151a24", foreground="#f5f7fb", font=("Segoe UI", 10, "bold"))
        style.configure("Heading.TLabel", background="#0d1017", foreground="#f5f7fb", font=("Segoe UI", 24, "bold"))
        style.configure("Subheading.TLabel", background="#0d1017", foreground="#8f9bad", font=("Segoe UI", 10))
        style.configure("Section.TLabel", background="#151a24", foreground="#f5f7fb", font=("Segoe UI", 10, "bold"))
        style.configure("Muted.TLabel", background="#151a24", foreground="#8f9bad", font=("Segoe UI", 9))
        style.configure("Status.TLabel", background="#151a24", foreground="#aab4c5", font=("Segoe UI", 9))
        style.configure("Progress.TLabel", background="#151a24", foreground="#c9c2ff", font=("Segoe UI", 9, "bold"))
        style.configure("Merge.Horizontal.TProgressbar", troughcolor="#242b39", background="#7568ff",
                        bordercolor="#242b39", lightcolor="#7568ff", darkcolor="#7568ff", thickness=9)
        style.configure("TFrame", background="#151a24")
        style.configure("TLabel", background="#151a24", foreground="#dce2ed", font=("Segoe UI", 9))
        style.configure("TEntry", fieldbackground="#202735", foreground="#eef2f8", insertcolor="#ffffff",
                        bordercolor="#303949", lightcolor="#303949", darkcolor="#303949", padding=7)
        style.map("TEntry", bordercolor=[("focus", "#7568ff")], lightcolor=[("focus", "#7568ff")])
        style.configure("TRadiobutton", background="#151a24", foreground="#c5ccda", font=("Segoe UI", 9), padding=(0, 4))
        style.map("TRadiobutton", background=[("active", "#151a24")], foreground=[("selected", "#ffffff"), ("active", "#ffffff")])
        style.configure("TButton", background="#252d3b", foreground="#e8edf7", bordercolor="#384255",
                        font=("Segoe UI", 9, "bold"), padding=(12, 8), relief="flat")
        style.map("TButton", background=[("pressed", "#343e50"), ("active", "#303a4b")], bordercolor=[("active", "#4a5871")])
        style.configure("Accent.TButton", background="#7568ff", foreground="#ffffff", bordercolor="#7568ff",
                        font=("Segoe UI", 10, "bold"), padding=(18, 10), relief="flat")
        style.map("Accent.TButton", background=[("pressed", "#5b50d6"), ("active", "#887dff"), ("disabled", "#35394e")],
                  foreground=[("disabled", "#9298aa")])
        style.configure("TLabelframe", background="#151a24", bordercolor="#293142")
        style.configure("TLabelframe.Label", background="#151a24", foreground="#f5f7fb")

    def _build_ui(self):
        root = ttk.Frame(self, padding=(28, 24, 28, 22), style="App.TFrame")
        root.pack(fill="both", expand=True)
        header = ttk.Frame(root, style="App.TFrame")
        header.pack(fill="x", pady=(0, 20))
        ttk.Label(header, text="Video Stacker", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(header, text="Combine two clips into one polished MP4", style="Subheading.TLabel").pack(anchor="w", pady=(3, 0))
        operation = ttk.LabelFrame(root, text="  WORKFLOW  ", padding=(16, 10), style="Card.TLabelframe")
        operation.pack(fill="x", pady=(0, 14))
        ttk.Radiobutton(operation, text="Stack vertically (A above B)", variable=self.operation_mode,
                        value="stack", command=self._update_operation_ui).pack(side="left", padx=(0, 22))
        ttk.Radiobutton(operation, text="Stitch sequentially (A, then B)", variable=self.operation_mode,
                        value="stitch", command=self._update_operation_ui).pack(side="left")
        cards = ttk.Frame(root, style="App.TFrame")
        cards.pack(fill="x", pady=(0, 8))
        self._video_card(cards, "a", "Video A · Top", self.a_path, 0)
        self._video_card(cards, "b", "Video B · Bottom", self.b_path, 1)
        ttk.Button(root, text="↕  Swap Video A / Video B", command=self._swap_videos).pack(anchor="center", pady=(0, 14))
        self._file_row(root, "Output MP4", self.output_path, save=True)

        audio = ttk.LabelFrame(root, text="  AUDIO SOURCE  ", padding=(16, 10), style="Card.TLabelframe")
        audio.pack(fill="x", pady=(18, 12))
        self.audio_frame = audio
        for text, value in (("Video A", "a"), ("Video B", "b"), ("Composite mix A + B", "mix")):
            ttk.Radiobutton(audio, text=text, variable=self.audio_mode, value=value).pack(side="left", padx=(0, 22))

        duration = ttk.LabelFrame(root, text="  FINAL VIDEO LENGTH  ", padding=(16, 10), style="Card.TLabelframe")
        duration.pack(fill="x", pady=(0, 12))
        self.duration_frame = duration
        ttk.Radiobutton(duration, text="Use Video A duration", variable=self.duration_mode, value="a").pack(side="left", padx=(0, 22))
        ttk.Radiobutton(duration, text="Use Video B duration", variable=self.duration_mode, value="b").pack(side="left")

        resolution = ttk.LabelFrame(root, text="  STITCH OUTPUT RESOLUTION  ", padding=(16, 10), style="Card.TLabelframe")
        resolution.pack(fill="x", pady=(0, 12))
        self.resolution_frame = resolution
        ttk.Radiobutton(resolution, text="Video A", variable=self.resolution_mode, value="a").pack(side="left", padx=(0, 14))
        ttk.Radiobutton(resolution, text="Video B", variable=self.resolution_mode, value="b").pack(side="left", padx=(0, 14))
        ttk.Radiobutton(resolution, text="Custom", variable=self.resolution_mode, value="custom").pack(side="left")
        ttk.Entry(resolution, textvariable=self.custom_width, width=7).pack(side="left", padx=(12, 3))
        ttk.Label(resolution, text="×").pack(side="left")
        ttk.Entry(resolution, textvariable=self.custom_height, width=7).pack(side="left", padx=(3, 0))

        bottom = ttk.Frame(root)
        bottom.pack(fill="x", side="bottom")
        bottom.configure(style="Panel.TFrame", padding=(14, 12))
        progress_area = ttk.Frame(bottom, style="Panel.TFrame")
        progress_area.pack(side="left", fill="x", expand=True, padx=(0, 18))
        status_row = ttk.Frame(progress_area, style="Panel.TFrame")
        status_row.pack(fill="x", pady=(0, 6))
        ttk.Label(status_row, textvariable=self.status, style="Status.TLabel").pack(side="left", fill="x", expand=True)
        ttk.Label(status_row, textvariable=self.progress_text, style="Progress.TLabel").pack(side="right")
        self.progress_bar = ttk.Progressbar(progress_area, variable=self.progress, maximum=100,
                                            style="Merge.Horizontal.TProgressbar")
        self.progress_bar.pack(fill="x")
        self.start_button = ttk.Button(bottom, text="Create video  ›", command=self.start, style="Accent.TButton")
        self.start_button.pack(side="right")

        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._drop_on_window)
        self._update_operation_ui()

    def _update_operation_ui(self):
        stitching = self.operation_mode.get() == "stitch"
        self.resolution_frame.pack_forget()
        self.duration_frame.pack_forget()
        self.audio_frame.pack_forget()
        if stitching:
            self.resolution_frame.pack(fill="x", pady=(0, 12), before=self._bottom_frame)
        else:
            self.audio_frame.pack(fill="x", pady=(16, 12), before=self._bottom_frame)
            self.duration_frame.pack(fill="x", pady=(0, 12), before=self._bottom_frame)

    @property
    def _bottom_frame(self):
        return self.start_button.master

    def _video_card(self, parent, slot, title, variable, column):
        card = ttk.LabelFrame(parent, text=f"  {title.upper()}  ", padding=12, style="Card.TLabelframe")
        card.grid(row=0, column=column, sticky="nsew", padx=(0, 8) if column == 0 else (8, 0))
        card.configure(width=420, height=265)
        card.grid_propagate(False)
        parent.columnconfigure(column, weight=1)
        preview_frame = tk.Frame(card, width=390, height=190, bg="#0b0e14", highlightthickness=1, highlightbackground="#30394a")
        preview_frame.pack(fill="x", expand=False)
        preview_frame.pack_propagate(False)
        preview = tk.Label(preview_frame, text="Drop video here\n\n(or click to browse)", bg="#0b0e14", fg="#c5ccda", cursor="hand2", font=("Segoe UI", 10))
        preview.pack(fill="both", expand=True)
        self.drop_cards[slot] = preview
        preview.drop_target_register(DND_FILES)
        preview.dnd_bind("<<Drop>>", lambda event, s=slot: self._handle_drop(s, event.data))
        preview.bind("<Button-1>", lambda _event, v=variable: self._choose_file(v))
        controls = ttk.Frame(card)
        controls.pack(fill="x", pady=(8, 0))
        entry = ttk.Entry(controls, textvariable=variable)
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _event, s=slot, v=variable: self._set_video(s, v.get()))
        ttk.Button(controls, text="Remove", width=9, command=lambda s=slot: self._clear_video(s)).pack(side="right", padx=(8, 0))
        ttk.Label(card, textvariable=self.duration_text[slot], style="Muted.TLabel").pack(anchor="w", pady=(7, 0))

    def _file_row(self, parent, label, variable, save=False):
        row = ttk.Frame(parent, style="Panel.TFrame", padding=(12, 10))
        row.pack(fill="x", pady=(0, 2))
        ttk.Label(row, text=label.upper(), style="Section.TLabel", width=16).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True, padx=12)
        command = lambda: self._choose_save(variable) if save else self._choose_file(variable)
        ttk.Button(row, text="Browse…", command=command).pack(side="right")

    def _choose_file(self, variable):
        path = filedialog.askopenfilename(title="Choose video", filetypes=VIDEO_TYPES)
        if path:
            slot = "a" if variable is self.a_path else "b"
            self._set_video(slot, path)

    def _drop_on_window(self, event):
        paths = list(self.tk.splitlist(event.data))
        paths = [p for p in paths if Path(p).suffix.lower() in {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv"}]
        if paths:
            self._set_video("a" if not self.a_path.get() else "b", paths[0])
        if len(paths) > 1:
            self._set_video("b", paths[1])

    def _handle_drop(self, slot, data):
        paths = list(self.tk.splitlist(data))
        if paths:
            self._set_video(slot, paths[0])

    def _set_video(self, slot, path):
        path = str(Path(path.strip().strip('"')))
        if not Path(path).exists():
            return
        variable = self.a_path if slot == "a" else self.b_path
        variable.set(path)
        try:
            self.duration_text[slot].set(f"Duration: {format_duration(probe(path)['duration'])}")
        except Exception:
            self.duration_text[slot].set("Duration: unavailable")
        if not self.output_path.get() and self.a_path.get() and self.b_path.get():
            self.output_path.set(str(Path(self.a_path.get()).with_name("stacked_output.mp4")))
        try:
            thumb_dir = Path(tempfile.gettempdir()) / "VideoStacker"
            thumb_dir.mkdir(exist_ok=True)
            thumb_path = thumb_dir / f"thumbnail_{slot}.png"
            command = [bundled_binary("ffmpeg.exe"), "-y", "-ss", "1", "-i", path, "-frames:v", "1",
                       "-vf", "scale=390:190:force_original_aspect_ratio=decrease,pad=390:190:(ow-iw)/2:(oh-ih)/2:color=black", str(thumb_path)]
            subprocess.run(command, capture_output=True, check=True, **hidden_subprocess_kwargs())
            image = tk.PhotoImage(file=str(thumb_path))
            self.thumbnails[slot] = image
            self.drop_cards[slot].configure(image=image, text="")
        except Exception:
            self.drop_cards[slot].configure(image="", text="Video selected\n(thumbnail unavailable)")

    def _clear_video(self, slot):
        variable = self.a_path if slot == "a" else self.b_path
        variable.set("")
        self.duration_text[slot].set("Duration: —")
        self.thumbnails.pop(slot, None)
        self.drop_cards[slot].configure(image="", text="Drop video here\n\n(or click to browse)")

    def _swap_videos(self):
        a_path, b_path = self.a_path.get(), self.b_path.get()
        self.a_path.set(b_path)
        self.b_path.set(a_path)
        a_duration, b_duration = self.duration_text["a"].get(), self.duration_text["b"].get()
        self.duration_text["a"].set(b_duration)
        self.duration_text["b"].set(a_duration)
        self.thumbnails["a"], self.thumbnails["b"] = self.thumbnails.get("b"), self.thumbnails.get("a")
        for slot in ("a", "b"):
            image = self.thumbnails.get(slot)
            if image:
                self.drop_cards[slot].configure(image=image, text="")
            else:
                self.drop_cards[slot].configure(image="", text="Drop video here\n\n(or click to browse)")

    def _choose_save(self, variable):
        path = filedialog.asksaveasfilename(title="Save composite video", defaultextension=".mp4", filetypes=[("MP4 video", "*.mp4")])
        if path:
            variable.set(path)

    def start(self):
        if self.running:
            return
        paths = [self.a_path.get().strip(), self.b_path.get().strip(), self.output_path.get().strip()]
        if not paths[0] or not paths[1]:
            messagebox.showwarning("Missing video", "Please choose Video A and Video B.")
            return
        if not paths[2]:
            messagebox.showwarning("Missing output", "Please choose where to save the MP4.")
            return
        if not Path(paths[0]).exists() or not Path(paths[1]).exists():
            messagebox.showerror("File not found", "One of the selected input files no longer exists.")
            return
        if Path(paths[0]).resolve() == Path(paths[2]).resolve() or Path(paths[1]).resolve() == Path(paths[2]).resolve():
            messagebox.showerror("Invalid output", "The output must be a different file from the inputs.")
            return
        self.running = True
        self.start_button.configure(state="disabled")
        self.status.set("Analyzing videos...")
        self.progress.set(0)
        self.progress_text.set("0%")
        threading.Thread(target=self._worker, args=tuple(paths), daemon=True).start()

    def _worker(self, a_path, b_path, output_path):
        try:
            a, b = probe(a_path), probe(b_path)
            if self.operation_mode.get() == "stitch":
                self._worker_stitch(a_path, b_path, output_path, a, b)
                return
            (aw, ah), (bw, bh) = balanced_dimensions(a, b)
            gap = 32
            target_duration = a["duration"] if self.duration_mode.get() == "a" else b["duration"]
            a_pad = max(0.0, target_duration - a["duration"])
            b_pad = max(0.0, target_duration - b["duration"])
            # Padding with color creates the requested blank/black remainder.
            filter_complex = (
                f"[0:v]setpts=PTS-STARTPTS,scale={aw}:{ah}:force_original_aspect_ratio=decrease,"
                f"pad={max(aw,bw)}:{ah}:(ow-iw)/2:(oh-ih)/2:color=black,tpad=stop_mode=add:stop_duration={a_pad:.6f},"
                f"trim=duration={target_duration:.6f}[va];"
                f"[1:v]setpts=PTS-STARTPTS,scale={bw}:{bh}:force_original_aspect_ratio=decrease,"
                f"pad={max(aw,bw)}:{bh}:(ow-iw)/2:(oh-ih)/2:color=black,tpad=stop_mode=add:stop_duration={b_pad:.6f},"
                f"trim=duration={target_duration:.6f}[vb];"
                f"color=c=black:s={max(aw,bw)}x{gap}:d={target_duration:.6f}[gap];"
                f"[va][gap][vb]vstack=inputs=3,format=yuv420p[v]"
            )
            args = [bundled_binary("ffmpeg.exe"), "-y", "-hide_banner", "-loglevel", "error", "-i", a_path, "-i", b_path,
                    "-filter_complex", filter_complex, "-map", "[v]"]
            audio = self.audio_mode.get()
            audio_available = (a["has_audio"], b["has_audio"])
            if audio == "a" and audio_available[0]:
                args[args.index("-filter_complex") + 1] += f";[0:a:0]apad,atrim=duration={target_duration:.6f}[a]"
                args += ["-map", "[a]"]
            elif audio == "b" and audio_available[1]:
                args[args.index("-filter_complex") + 1] += f";[1:a:0]apad,atrim=duration={target_duration:.6f}[a]"
                args += ["-map", "[a]"]
            elif audio == "mix" and any(audio_available):
                inputs = sum(1 for present in audio_available if present)
                audio_inputs = []
                if audio_available[0]: audio_inputs.append("[0:a:0]")
                if audio_available[1]: audio_inputs.append("[1:a:0]")
                # Mix available tracks; a missing audio stream is simply omitted.
                args[args.index("-filter_complex") + 1] += ";" + "".join(audio_inputs) + f"amix=inputs={inputs}:duration=longest:dropout_transition=0,apad,atrim=duration={target_duration:.6f}[a]"
                args += ["-map", "[a]"]
            args += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-t", f"{target_duration:.6f}", output_path]
            self.events.put(("status", "Rendering composite video..."))
            self._run_ffmpeg(args, target_duration, "Rendering composite video")
            self.events.put(("done", output_path))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def _worker_stitch(self, a_path, b_path, output_path, a, b):
        width, height = target_dimensions(self.resolution_mode.get(), a, b,
                                          self.custom_width.get(), self.custom_height.get())
        durations = (max(0.001, a["duration"]), max(0.001, b["duration"]))
        # Both clips are converted to the same video/audio format before concat. The
        # scale+pad combination preserves aspect ratio without squeezing either clip.
        filters = []
        for index, (info, duration) in enumerate(zip((a, b), durations)):
            filters.append(
                f"[{index}:v]setpts=PTS-STARTPTS,scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps=30,"
                f"trim=duration={duration:.6f},setpts=PTS-STARTPTS[v{index}]"
            )
            if info["has_audio"]:
                filters.append(
                    f"[{index}:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                    f"apad,atrim=duration={duration:.6f},asetpts=PTS-STARTPTS[a{index}]"
                )
            else:
                filters.append(f"anullsrc=r=48000:cl=stereo:d={duration:.6f}[a{index}]")
        filters.append("[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
        args = [bundled_binary("ffmpeg.exe"), "-y", "-hide_banner", "-loglevel", "error",
                "-i", a_path, "-i", b_path, "-filter_complex", ";".join(filters),
                "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium",
                "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", output_path]
        self.events.put(("status", f"Stitching at {width} × {height}..."))
        self._run_ffmpeg(args, sum(durations), "Stitching videos")
        self.events.put(("done", output_path))

    def _run_ffmpeg(self, args, total_duration, action):
        """Run FFmpeg while translating its machine-readable timestamps into UI progress."""
        command = args[:-1] + ["-progress", "pipe:1", "-nostats", args[-1]]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   encoding="utf-8", errors="replace", bufsize=1, **hidden_subprocess_kwargs())
        last_percent = -1
        for line in process.stdout:
            key, separator, value = line.strip().partition("=")
            if not separator or key not in {"out_time_us", "out_time_ms"}:
                continue
            try:
                # FFmpeg's historic out_time_ms field is also expressed in microseconds.
                elapsed = int(value) / 1_000_000
                percent = min(99, max(0, int(elapsed / total_duration * 100)))
            except (TypeError, ValueError, ZeroDivisionError):
                continue
            if percent != last_percent:
                last_percent = percent
                self.events.put(("progress", (percent, f"{action}... {percent}%")))
        stderr = process.stderr.read()
        if process.wait() != 0:
            raise RuntimeError(stderr.strip() or "FFmpeg could not create the output.")

    def _poll_events(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == "status":
                    self.status.set(value)
                elif kind == "progress":
                    percent, status = value
                    self.progress.set(percent)
                    self.progress_text.set(f"{percent}%")
                    self.status.set(status)
                elif kind == "done":
                    self.running = False
                    self.start_button.configure(state="normal")
                    self.status.set("Finished successfully.")
                    self.progress.set(100)
                    self.progress_text.set("100%")
                    messagebox.showinfo("Video created", f"Composite saved to:\n{value}")
                elif kind == "error":
                    self.running = False
                    self.start_button.configure(state="normal")
                    self.status.set("Could not create the video.")
                    self.progress_text.set("Stopped")
                    messagebox.showerror("Video Stacker", value)
        except queue.Empty:
            pass
        self.after(100, self._poll_events)


if __name__ == "__main__":
    VideoStacker().mainloop()
