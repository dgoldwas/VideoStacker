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


def probe(path: str) -> dict:
    command = [bundled_binary("ffprobe.exe"), "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path]
    result = subprocess.run(command, capture_output=True, text=True, check=True, encoding="utf-8", errors="replace")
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


class VideoStacker(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("Video Stacker")
        self.geometry("760x570")
        self.minsize(700, 520)
        self.configure(bg="#f2f2f2")
        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.running = False
        self.a_path = tk.StringVar()
        self.b_path = tk.StringVar()
        self.output_path = tk.StringVar()
        self.audio_mode = tk.StringVar(value="a")
        self.duration_mode = tk.StringVar(value="a")
        self.status = tk.StringVar(value="Choose two videos to begin.")
        self.thumbnails: dict[str, tk.PhotoImage] = {}
        self.drop_cards: dict[str, tk.Label] = {}
        self.duration_text = {"a": tk.StringVar(value="Duration: —"), "b": tk.StringVar(value="Duration: —")}
        self._build_ui()
        self.after(100, self._poll_events)

    def _build_ui(self):
        root = ttk.Frame(self, padding=20)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="Video Stacker", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(root, text="Drop two videos below, or click a panel to browse. Video A will appear on top.").pack(anchor="w", pady=(2, 14))
        cards = ttk.Frame(root)
        cards.pack(fill="x", pady=(0, 8))
        self._video_card(cards, "a", "Video A · Top", self.a_path, 0)
        self._video_card(cards, "b", "Video B · Bottom", self.b_path, 1)
        ttk.Button(root, text="↕  Swap Video A / Video B", command=self._swap_videos).pack(anchor="center", pady=(0, 10))
        self._file_row(root, "Output MP4", self.output_path, save=True)

        audio = ttk.LabelFrame(root, text="Audio", padding=(10, 6))
        audio.pack(fill="x", pady=(16, 12))
        for text, value in (("Video A", "a"), ("Video B", "b"), ("Composite mix A + B", "mix")):
            ttk.Radiobutton(audio, text=text, variable=self.audio_mode, value=value).pack(side="left", padx=(0, 22))

        duration = ttk.LabelFrame(root, text="Final video length", padding=(10, 6))
        duration.pack(fill="x", pady=(0, 12))
        ttk.Radiobutton(duration, text="Use Video A duration", variable=self.duration_mode, value="a").pack(side="left", padx=(0, 22))
        ttk.Radiobutton(duration, text="Use Video B duration", variable=self.duration_mode, value="b").pack(side="left")

        bottom = ttk.Frame(root)
        bottom.pack(fill="x", side="bottom")
        ttk.Label(bottom, textvariable=self.status).pack(side="left", fill="x", expand=True)
        self.start_button = ttk.Button(bottom, text="Create video", command=self.start)
        self.start_button.pack(side="right")

        self.drop_target_register(DND_FILES)
        self.dnd_bind("<<Drop>>", self._drop_on_window)

    def _video_card(self, parent, slot, title, variable, column):
        card = ttk.LabelFrame(parent, text=title, padding=8)
        card.grid(row=0, column=column, sticky="nsew", padx=(0, 8) if column == 0 else (8, 0))
        card.configure(width=350, height=235)
        card.grid_propagate(False)
        parent.columnconfigure(column, weight=1)
        preview_frame = tk.Frame(card, width=300, height=170, bg="#1f1f1f")
        preview_frame.pack(fill="x", expand=False)
        preview_frame.pack_propagate(False)
        preview = tk.Label(preview_frame, text="Drop video here\n\n(or click to browse)", bg="#1f1f1f", fg="white", cursor="hand2")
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
        ttk.Button(controls, text="Remove", width=9, command=lambda s=slot: self._clear_video(s)).pack(side="right", padx=(6, 0))
        ttk.Label(card, textvariable=self.duration_text[slot]).pack(anchor="w", pady=(5, 0))

    def _file_row(self, parent, label, variable, save=False):
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=5)
        ttk.Label(row, text=label, width=16).pack(side="left")
        ttk.Entry(row, textvariable=variable).pack(side="left", fill="x", expand=True, padx=8)
        command = lambda: self._choose_save(variable) if save else self._choose_file(variable)
        ttk.Button(row, text="Browse...", command=command).pack(side="right")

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
                       "-vf", "scale=300:170:force_original_aspect_ratio=decrease,pad=300:170:(ow-iw)/2:(oh-ih)/2:color=black", str(thumb_path)]
            subprocess.run(command, capture_output=True, check=True)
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
        threading.Thread(target=self._worker, args=tuple(paths), daemon=True).start()

    def _worker(self, a_path, b_path, output_path):
        try:
            a, b = probe(a_path), probe(b_path)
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
            result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if result.returncode != 0:
                raise RuntimeError(result.stderr.strip() or "FFmpeg could not create the output.")
            self.events.put(("done", output_path))
        except Exception as exc:
            self.events.put(("error", str(exc)))

    def _poll_events(self):
        try:
            kind, value = self.events.get_nowait()
            if kind == "status":
                self.status.set(value)
            elif kind == "done":
                self.running = False
                self.start_button.configure(state="normal")
                self.status.set("Finished successfully.")
                messagebox.showinfo("Video created", f"Composite saved to:\n{value}")
            elif kind == "error":
                self.running = False
                self.start_button.configure(state="normal")
                self.status.set("Could not create the video.")
                messagebox.showerror("Video Stacker", value)
        except queue.Empty:
            pass
        self.after(100, self._poll_events)


if __name__ == "__main__":
    VideoStacker().mainloop()
