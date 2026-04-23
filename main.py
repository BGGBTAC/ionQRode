"""ionQRode — QR Generator for ETISCAN.

Tkinter GUI that drives qr_generator to produce A6 labels (PDF/PNG) with a
GS1 /F99 encoded QR code and human-readable text below.

Uses classic tk widgets (not ttk) because ttk on older macOS Tk ignores
style-based color overrides under dark mode.
"""

from __future__ import annotations

import datetime as dt
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from qr_generator import (
    GS1_PREFIX,
    LabelJob,
    format_number,
    generate_labels,
    human_text,
    qr_payload,
)

APP_TITLE = "ionQRode — QR Generator for ETISCAN"

BG = "#ffffff"
FG = "#111111"
MUTED = "#555555"
ENTRY_BG = "#ffffff"
PREVIEW_BG = "#f3f5f8"
BORDER = "#d0d7de"
BUTTON_BG = "#f6f8fa"
ACCENT = "#1f6feb"
ACCENT_FG = "#ffffff"


def _today_iso_like() -> str:
    today = dt.date.today()
    return f"{today.day}-{today.month}-{today.year}"


def _label(parent, text: str, *, muted: bool = False, bold: bool = False, size: int = 12):
    font = ("Helvetica", size, "bold" if bold else "normal")
    return tk.Label(
        parent,
        text=text,
        bg=BG,
        fg=MUTED if muted else FG,
        font=font,
        anchor="w",
        justify="left",
    )


def _entry(parent, textvariable, width: int = 32) -> tk.Entry:
    return tk.Entry(
        parent,
        textvariable=textvariable,
        width=width,
        bg=ENTRY_BG,
        fg=FG,
        insertbackground=FG,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=ACCENT,
        relief="flat",
        font=("Helvetica", 12),
    )


def _spinbox(parent, textvariable, from_: int, to: int, width: int = 10) -> tk.Spinbox:
    return tk.Spinbox(
        parent,
        from_=from_,
        to=to,
        textvariable=textvariable,
        width=width,
        bg=ENTRY_BG,
        fg=FG,
        buttonbackground=BUTTON_BG,
        insertbackground=FG,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=ACCENT,
        relief="flat",
        font=("Helvetica", 12),
    )


def _button(parent, text: str, command, *, accent: bool = False) -> tk.Button:
    bg = ACCENT if accent else BUTTON_BG
    fg = ACCENT_FG if accent else FG
    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=bg,
        activeforeground=fg,
        highlightthickness=1,
        highlightbackground=BORDER,
        relief="flat",
        padx=14,
        pady=6,
        font=("Helvetica", 12, "bold" if accent else "normal"),
        cursor="hand2",
    )


def _radio(parent, text: str, value: str, variable) -> tk.Radiobutton:
    return tk.Radiobutton(
        parent,
        text=text,
        value=value,
        variable=variable,
        bg=BG,
        fg=FG,
        activebackground=BG,
        activeforeground=FG,
        selectcolor=BG,
        highlightthickness=0,
        font=("Helvetica", 12),
    )


class App:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title(APP_TITLE)
        root.geometry("680x680")
        root.minsize(620, 640)
        root.configure(bg=BG)

        self.prefix = tk.StringVar(value="Keuco Pallet")
        self.start = tk.IntVar(value=1)
        self.end = tk.IntVar(value=10)
        self.date_text = tk.StringVar(value=_today_iso_like())
        self.output_dir = tk.StringVar(value=str(Path.home() / "Desktop"))
        self.output_format = tk.StringVar(value="pdf")
        self.pad_width = tk.IntVar(value=0)
        self.preview_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="Ready.")

        self._queue: queue.Queue = queue.Queue()
        self._worker: threading.Thread | None = None

        self._build_ui()
        self._bind_updates()
        self._update_preview()
        self.root.after(100, self._drain_queue)

    def _build_ui(self) -> None:
        outer = tk.Frame(self.root, bg=BG, padx=20, pady=20)
        outer.pack(fill="both", expand=True)

        title = _label(outer, APP_TITLE, bold=True, size=15)
        title.grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 16))

        def row(r, label_text, widget):
            _label(outer, label_text).grid(row=r, column=0, sticky="w", pady=6, padx=(0, 12))
            widget.grid(row=r, column=1, columnspan=2, sticky="we", pady=6)

        row(1, "Prefix name:", _entry(outer, self.prefix, width=40))
        row(2, "Start value:", _spinbox(outer, self.start, 0, 10_000_000, width=12))
        row(3, "End value:", _spinbox(outer, self.end, 0, 10_000_000, width=12))
        row(4, "Zero padding (0=off):", _spinbox(outer, self.pad_width, 0, 10, width=12))
        row(5, "Date (D-M-YYYY):", _entry(outer, self.date_text, width=20))

        _label(outer, "Format:").grid(row=6, column=0, sticky="w", pady=6, padx=(0, 12))
        fmt_frame = tk.Frame(outer, bg=BG)
        fmt_frame.grid(row=6, column=1, columnspan=2, sticky="w", pady=6)
        _radio(fmt_frame, "PDF", "pdf", self.output_format).pack(side="left", padx=(0, 16))
        _radio(fmt_frame, "PNG", "png", self.output_format).pack(side="left")

        _label(outer, "Output folder:").grid(row=7, column=0, sticky="w", pady=6, padx=(0, 12))
        dir_frame = tk.Frame(outer, bg=BG)
        dir_frame.grid(row=7, column=1, columnspan=2, sticky="we", pady=6)
        _entry(dir_frame, self.output_dir).pack(side="left", fill="x", expand=True)
        _button(dir_frame, "Browse…", self._choose_dir).pack(side="left", padx=(8, 0))

        preview_frame = tk.Frame(
            outer,
            bg=PREVIEW_BG,
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        preview_frame.grid(row=8, column=0, columnspan=3, sticky="we", pady=(16, 8))
        tk.Label(
            preview_frame,
            text="Preview",
            bg=PREVIEW_BG,
            fg=MUTED,
            font=("Helvetica", 10, "bold"),
            anchor="w",
        ).pack(anchor="w", padx=12, pady=(8, 2))
        tk.Label(
            preview_frame,
            textvariable=self.preview_var,
            bg=PREVIEW_BG,
            fg=FG,
            font=("Menlo", 11),
            justify="left",
            anchor="w",
        ).pack(anchor="w", fill="x", padx=12, pady=(0, 10))

        action_frame = tk.Frame(outer, bg=BG)
        action_frame.grid(row=9, column=0, columnspan=3, sticky="we", pady=(10, 6))
        self.generate_btn = _button(
            action_frame, "Generate QR codes", self._on_generate, accent=True
        )
        self.generate_btn.pack(side="left")
        _button(action_frame, "Quit", self.root.destroy).pack(side="right")

        self.progress = ttk.Progressbar(
            outer, orient="horizontal", mode="determinate"
        )
        self.progress.grid(row=10, column=0, columnspan=3, sticky="we", pady=(10, 4))

        tk.Label(
            outer,
            textvariable=self.status_var,
            bg=BG,
            fg=MUTED,
            font=("Helvetica", 11),
            anchor="w",
        ).grid(row=11, column=0, columnspan=3, sticky="w", pady=(4, 0))

        outer.columnconfigure(1, weight=1)
        outer.columnconfigure(2, weight=1)

    def _bind_updates(self) -> None:
        for var in (
            self.prefix,
            self.start,
            self.end,
            self.date_text,
            self.pad_width,
        ):
            var.trace_add("write", lambda *_: self._update_preview())

    def _choose_dir(self) -> None:
        chosen = filedialog.askdirectory(
            initialdir=self.output_dir.get() or str(Path.home()),
            title="Choose output folder",
        )
        if chosen:
            self.output_dir.set(chosen)

    def _validated_job(self) -> LabelJob | None:
        prefix = self.prefix.get().strip()
        if not prefix:
            messagebox.showerror("Input", "Please enter a prefix name.")
            return None
        try:
            start = int(self.start.get())
            end = int(self.end.get())
            pad = max(0, int(self.pad_width.get()))
        except (TypeError, ValueError, tk.TclError):
            messagebox.showerror("Input", "Start/end/padding must be integers.")
            return None
        if end < start:
            messagebox.showerror(
                "Input", "End value must not be less than start value."
            )
            return None
        if end - start + 1 > 5000:
            if not messagebox.askyesno(
                "Many files",
                f"This will generate {end - start + 1} files. Continue?",
            ):
                return None
        date_text = self.date_text.get().strip()
        out_dir = Path(self.output_dir.get()).expanduser()
        if not self.output_dir.get():
            messagebox.showerror("Input", "Please choose an output folder.")
            return None
        return LabelJob(
            prefix=prefix,
            start=start,
            end=end,
            date_text=date_text,
            output_dir=out_dir,
            output_format=self.output_format.get(),
            pad_width=pad,
        )

    def _update_preview(self) -> None:
        try:
            start = int(self.start.get())
            end = int(self.end.get())
            pad = max(0, int(self.pad_width.get()))
        except (TypeError, ValueError, tk.TclError):
            self.preview_var.set("(invalid numbers)")
            return
        prefix = self.prefix.get().strip()
        date_text = self.date_text.get().strip()
        if not prefix or end < start:
            self.preview_var.set("(check inputs)")
            return

        first_num = format_number(start, pad)
        last_num = format_number(end, pad)
        first_human = human_text(prefix, first_num, date_text)
        last_human = human_text(prefix, last_num, date_text)

        count = end - start + 1
        lines = [
            f"File count   : {count}",
            f"QR payload 1 : {qr_payload(first_human)}",
            f"Label 1      : {first_human}",
            f"QR payload N : {qr_payload(last_human)}",
            f"Label N      : {last_human}",
            f"GS1 prefix   : '{GS1_PREFIX.rstrip()}' + space",
        ]
        self.preview_var.set("\n".join(lines))

    def _on_generate(self) -> None:
        if self._worker and self._worker.is_alive():
            return
        job = self._validated_job()
        if job is None:
            return

        total = job.item_count()
        self.progress.configure(maximum=total, value=0)
        self.generate_btn.configure(state="disabled")
        self.status_var.set(f"Generating {total} files…")

        def _report(idx: int, total_: int, path: Path) -> None:
            self._queue.put(("progress", idx, total_, path))

        def _run() -> None:
            try:
                produced = generate_labels(job, progress=_report)
                self._queue.put(("done", produced, job.output_dir))
            except Exception as exc:  # noqa: BLE001
                self._queue.put(("error", exc))

        self._worker = threading.Thread(target=_run, daemon=True)
        self._worker.start()

    def _drain_queue(self) -> None:
        try:
            while True:
                msg = self._queue.get_nowait()
                kind = msg[0]
                if kind == "progress":
                    _, idx, total_, path = msg
                    self.progress.configure(value=idx)
                    self.status_var.set(f"[{idx}/{total_}] {path.name}")
                elif kind == "done":
                    _, produced, out_dir = msg
                    self.generate_btn.configure(state="normal")
                    self.status_var.set(
                        f"Done — {len(produced)} files in {out_dir}"
                    )
                    messagebox.showinfo(
                        "Done",
                        f"{len(produced)} files created in:\n{out_dir}",
                    )
                elif kind == "error":
                    _, exc = msg
                    self.generate_btn.configure(state="normal")
                    self.status_var.set(f"Error: {exc}")
                    messagebox.showerror("Error", str(exc))
        except queue.Empty:
            pass
        finally:
            self.root.after(100, self._drain_queue)


def main() -> None:
    root = tk.Tk()
    root.configure(bg=BG)
    try:
        root.tk.call("tk", "scaling", 1.25)
    except tk.TclError:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
