# SPDX-License-Identifier: GPL-3.0-only
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from collections import OrderedDict
from pathlib import Path
from tkinter import filedialog as dialog
from tkinter import messagebox as msg
from tkinter import ttk

ROOT = Path(__file__).resolve().parent


def interpreter():
    return sys._base_executable if (ROOT / "packages").is_dir() else sys.executable


def reorder(items, selected, slot):
    group = set(selected)
    moving = [item for i, item in enumerate(items) if i in group]
    rest = [item for i, item in enumerate(items) if i not in group]
    start = slot - sum(i < slot for i in group)
    return rest[:start] + moving + rest[start:], list(range(start, start + len(moving)))


def size(n):
    return f"{n / 2**30:,.2f} GiB" if n >= 2**30 else f"{n / 2**20:,.1f} MiB"


def natural(p):
    return [int(x) if x.isdigit() else x.casefold() for x in re.split(r"(\d+)", p.name)]


def run(files, out, limit, events, cancel):
    tmp = None
    result = ("error", "Unexpected error")
    try:
        if out.exists() or out.is_symlink():
            raise ValueError("Choose a new filename. Existing files are protected.")
        before = [(p.stat().st_size, p.stat().st_mtime_ns) for p in files]
        total = sum(a for a, b in before)
        if shutil.disk_usage(out.parent).free < total + 64 * 2**20:
            raise ValueError(
                "Insufficient free space. Allow at least "
                + size(total + 64 * 2**20)
                + "."
            )
        fd, name = tempfile.mkstemp(dir=out.parent, prefix=".folio-", suffix=".part")
        os.close(fd)
        tmp = Path(name)
        job = dict(files=list(map(str, files)), target=name, limit=limit)
        engine = Path(__file__).resolve().with_name("engine.py")
        with tempfile.TemporaryFile() as log, tempfile.TemporaryFile() as request:
            request.write(json.dumps(job).encode("ascii"))
            request.seek(0)
            # Start the base interpreter directly to avoid a venv redirector
            # process surviving a cancellation on Windows.
            with subprocess.Popen(
                [interpreter(), "-I", "-B", str(engine)],
                stdin=request,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ) as proc:
                events.put(("file", tmp, total))
                while proc.poll() is None:
                    if cancel.wait(0.15):
                        proc.kill()
                        proc.wait()
                        raise InterruptedError
                log.seek(0)
                lines = log.read().decode("utf8", "replace").splitlines()
                status = ""
                for line in lines:
                    try:
                        percent, status = json.loads(line)
                    except (ValueError, TypeError):
                        continue
                    if percent == -1:
                        raise ValueError(status)
                if proc.returncode or not status.endswith("pages verified"):
                    raise RuntimeError(
                        f"Merge stopped (code {proc.returncode}). Check the PDF files, free space and memory limit.\n"
                        + "\n".join(lines[-2:])[:500]
                    )
        if cancel.is_set():
            raise InterruptedError
        if before != [(p.stat().st_size, p.stat().st_mtime_ns) for p in files]:
            raise ValueError("An input changed during the merge. Please retry.")
        if os.name == "nt":
            tmp.rename(out)
        else:
            os.link(tmp, out)
        result = ("done", status + "  •  " + size(out.stat().st_size), out)
    except InterruptedError:
        result = ("cancel", "Cancelled. Original files are unchanged.")
    except Exception as e:
        result = ("error", str(e))
    finally:
        if tmp:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                result = ("error", f"{result[1]}\nCould not remove {tmp}")
        events.put(result)


class App:
    def __init__(self, r):
        self.r = r
        self.files = []
        self.events = queue.Queue()
        self.busy = self.closing = False
        self.last = None
        r.title("Folio 1.1.3   /   PDF Merger")
        self.logo = tk.PhotoImage(file=str(ROOT / "assets/folio.png"))
        self.small = tk.PhotoImage(file=str(ROOT / "assets/header.png"))
        if sys.platform == "win32":
            try:
                r.iconbitmap(default=str(ROOT / "assets/folio.ico"))
            except tk.TclError:
                r.iconphoto(True, self.logo)
        else:
            r.iconphoto(True, self.logo)
        self.cache = OrderedDict()
        self.worker = self.drag = self.scroll_job = None
        self.thumbs = tk.BooleanVar(value=False)
        r.geometry("920x600")
        r.minsize(740, 450)
        r.configure(bg="#f4f5f7")
        r.protocol("WM_DELETE_WINDOW", self.close)
        s = self.style = ttk.Style()
        s.theme_use("clam")
        s.configure(
            ".", font=("Segoe UI", 10), background="#f4f5f7", foreground="#192934"
        )
        s.configure(
            "TButton", padding=(10, 6), background="white", bordercolor="#d2d8dd"
        )
        s.map("TButton", background=[("active", "#e3e9ec")])
        s.configure("Go.TButton", background="#116954", foreground="white")
        s.map("Go.TButton", background=[("disabled", "#a6b8b2"), ("active", "#0e5143")])
        s.configure(
            "Treeview", rowheight=32, fieldbackground="white", background="white"
        )
        s.map(
            "Treeview",
            background=[("selected", "#cce8df")],
            foreground=[("selected", "#143e33")],
        )
        s.configure(
            "Horizontal.TProgressbar", background="#116954", troughcolor="#dbe2e5"
        )
        base = ttk.Frame(r, padding=16)
        base.pack(fill="both", expand=True)
        base.columnconfigure(0, weight=1)
        base.rowconfigure(2, weight=1, minsize=0)

        def row(index):
            frame = ttk.Frame(base)
            frame.grid(row=index, column=0, sticky="ew", pady=4)
            return frame

        top = row(0)
        ttk.Label(top, image=self.small).pack(side="left", padx=(0, 10))
        ttk.Label(top, text="Folio", font=("Segoe UI Semibold", 19)).pack(side="left")
        self.summary = ttk.Label(top)
        self.summary.pack(side="right")
        bar = row(1)
        self.controls = []

        def button(parent, text, fn, style="TButton"):
            b = ttk.Button(parent, text=text, command=fn, style=style, width=0)
            b.pack(side="left", padx=(0, 6))
            self.controls.append(b)
            return b

        button(bar, "Add PDFs", self.add, "Go.TButton")
        button(bar, "Add folder", lambda: self.add(True))
        button(bar, "Sort A–Z", self.sort)
        button(bar, "Up", lambda: self.move(-1))
        button(bar, "Down", lambda: self.move(1))
        button(bar, "Remove", self.remove)
        button(bar, "Clear", self.clear)
        panel = ttk.Frame(base)
        panel.grid(row=2, column=0, sticky="nsew", pady=5)
        t = self.tree = ttk.Treeview(
            panel, columns=("order", "name", "folder", "size"), show="headings"
        )
        t.column("#0", width=110, stretch=False, anchor="center")
        t.heading("#0", text="Preview")
        self.normal_height = max(32, int(r.winfo_fpixels("1i") * 0.24))
        s.configure("Treeview", rowheight=self.normal_height)
        self.line = tk.Frame(t, bg="#0a936c")
        t.bind("<ButtonPress-1>", self.press)
        t.bind("<B1-Motion>", self.motion)
        t.bind("<ButtonRelease-1>", self.drop)
        t.bind("<Escape>", lambda e: self.reset_drag())
        scroll = ttk.Scrollbar(panel, command=t.yview)
        scroll.pack(side="right", fill="y")
        t.configure(yscrollcommand=scroll.set)
        for c, title, w in zip(
            t["columns"], ["#", "PDF file", "Folder", "Size"], [55, 300, 220, 110]
        ):
            t.heading(c, text=title, anchor="w")
            t.column(c, width=w, stretch=c in ("name", "folder"))
        t.pack(fill="both", expand=True)
        t.bind("<Delete>", lambda e: self.remove())
        settings = row(3)
        ttk.Label(settings, text="Worker memory limit").pack(side="left")
        self.limit = ttk.Combobox(
            settings,
            values=["2 GiB", "4 GiB", "8 GiB", "12 GiB", "16 GiB"],
            state="readonly",
            width=9,
        )
        self.limit.current(2)
        self.limit.pack(side="left", padx=9)
        self.check = ttk.Checkbutton(
            settings, text="Show thumbnails", variable=self.thumbs, command=self.toggle
        )
        self.check.pack(side="right")
        self.controls.append(self.check)
        self.progress = ttk.Progressbar(base, maximum=100)
        self.progress.grid(row=4, column=0, sticky="ew", pady=5)
        self.status = ttk.Label(
            base,
            text="Add at least two PDFs. Drag rows to change the merge order.",
            wraplength=695,
        )
        self.status.grid(row=5, column=0, sticky="w")
        foot = row(6)
        self.go = button(foot, "Merge & save", self.start, "Go.TButton")
        self.stop = ttk.Button(
            foot, text="Cancel", command=self.abort, state="disabled"
        )
        self.stop.pack(side="left")
        self.open = ttk.Button(
            foot,
            text="Open folder",
            command=lambda: os.startfile(self.last.parent),
            state="disabled",
        )
        self.open.pack(side="right")
        self.refresh()
        r.update_idletasks()
        r.minsize(
            max(740, bar.winfo_reqwidth() + 36, foot.winfo_reqwidth() + 36),
            max(450, base.winfo_reqheight() - panel.winfo_reqheight() + 145),
        )
        r.after(150, self.previews)

    def toggle(self):
        on = self.thumbs.get()
        self.tree.configure(show="tree headings" if on else "headings")
        self.style.configure("Treeview", rowheight=110 if on else self.normal_height)
        if not on:
            self.stop_preview()
            for key in self.cache:
                if self.tree.exists(key):
                    self.tree.item(key, image="", text="")
            self.cache.clear()

    def stop_preview(self):
        if self.worker:
            proc, stream, _, _ = self.worker
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            stream.close()
            self.worker = None

    def previews(self):
        # Keep only a small working set, even with thousands of input files.
        self.r.after(120, self.previews)
        if self.busy or self.drag or not self.thumbs.get() or not self.files:
            return
        t = self.tree
        if self.worker:
            proc, stream, key, start = self.worker
            if proc.poll() is None and time.monotonic() - start < 15:
                return
            image = None
            try:
                if proc.returncode == 0:
                    stream.seek(0)
                    image = tk.PhotoImage(data=stream.read(131072))
            except (tk.TclError, OSError):
                pass
            finally:
                self.stop_preview()
            self.cache[key] = image
            t.item(key, image=image or "", text="" if image else "N/A")
        visible = list(
            dict.fromkeys(t.identify_row(y) for y in range(0, t.winfo_height(), 12))
        )
        for key in visible:
            if key and key in self.cache:
                self.cache.move_to_end(key)
        for key in visible:
            if not key or key in self.cache:
                continue
            if len(self.cache) >= max(40, len(visible)):
                old, _ = self.cache.popitem(last=False)
                t.item(old, image="", text="")
            stream = tempfile.TemporaryFile()
            try:
                proc = subprocess.Popen(
                    [
                        interpreter(),
                        "-I",
                        "-B",
                        str(ROOT / "preview.py"),
                        str(self.files[int(key)]),
                    ],
                    stdout=stream,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
            except OSError:
                stream.close()
                self.cache[key] = None
                t.item(key, text="N/A")
                return
            self.worker = (proc, stream, key, time.monotonic())
            break

    def press(self, e):
        self.drag = None
        if self.busy or e.state & 5:
            return
        key = self.tree.identify_row(e.y)
        if key and self.tree.identify_region(e.x, e.y) in ("tree", "cell"):
            self.drag = (key, e.y, None)
            if key in self.tree.selection() and len(self.tree.selection()) > 1:
                self.tree.focus_set()
                return "break"

    def motion(self, e):
        if self.busy or self.drag is None:
            return
        _key, y, slot = self.drag
        if slot is None and abs(e.y - y) < 5:
            return "break"
        self.pointer_y = e.y
        if slot is None and self.scroll_job is None:
            self.auto_scroll()
        self.mark()
        return "break"

    def auto_scroll(self):
        self.scroll_job = None
        if not self.drag:
            return
        t = self.tree
        if self.pointer_y < 34:
            t.yview_scroll(-1, "units")
        elif self.pointer_y > t.winfo_height() - 20:
            t.yview_scroll(1, "units")
        self.mark()
        self.scroll_job = self.r.after(110, self.auto_scroll)

    def mark(self):
        t = self.tree
        h = t.winfo_height()
        y = max(0, min(h - 2, self.pointer_y))
        target = t.identify_row(y)
        if not target:
            target = next(
                (
                    t.identify_row(i)
                    for i in (range(h - 2, 0, -5) if y > h / 2 else range(0, h, 5))
                    if t.identify_row(i)
                ),
                None,
            )
        if not target:
            return
        box = t.bbox(target)
        if not box:
            return
        after = int(y >= box[1] + box[3] / 2)
        self.drag = (*self.drag[:2], int(target) + after)
        self.line.place(
            x=0, y=min(h - 3, max(0, box[1] + after * box[3] - 1)), relwidth=1, height=3
        )
        t.config(cursor="fleur")

    def reset_drag(self):
        if self.scroll_job is not None:
            self.r.after_cancel(self.scroll_job)
        self.scroll_job = self.drag = None
        self.line.place_forget()
        self.tree.config(cursor="")

    def drop(self, e):
        drag = self.drag
        self.reset_drag()
        if self.busy or not drag:
            return
        key, _, slot = drag
        t = self.tree
        if slot is None:
            t.selection_set(key)
            return
        if 0 <= e.x < t.winfo_width():
            selected = (
                list(map(int, t.selection())) if key in t.selection() else [int(key)]
            )
            self.files, indices = reorder(self.files, selected, slot)
            self.refresh(indices)
        return "break"

    def refresh(self, selected=()):
        t = self.tree
        self.reset_drag()
        self.stop_preview()
        self.cache.clear()
        t.delete(*t.get_children())
        total = 0
        for i, p in enumerate(self.files):
            try:
                n = p.stat().st_size
                total += n
                label = size(n)
            except OSError:
                label = "Missing"
            t.insert(
                "", "end", iid=str(i), values=(i + 1, p.name, str(p.parent), label)
            )
        if selected:
            t.selection_set([str(i) for i in selected])
            t.see(str(min(selected)))
        self.summary.config(text=f"{len(self.files):,} files    /    {size(total)}")
        self.go.config(state="normal" if len(self.files) >= 2 else "disabled")

    def add(self, folder=False):
        if folder:
            d = dialog.askdirectory(title="Select a folder containing PDFs")
            if not d:
                return
            paths = [
                p
                for p in Path(d).iterdir()
                if p.is_file() and p.suffix.lower() == ".pdf"
            ]
        else:
            paths = list(
                map(
                    Path,
                    dialog.askopenfilenames(
                        title="Select PDFs to merge", filetypes=[("PDF files", "*.pdf")]
                    ),
                )
            )
        self.files = list(dict.fromkeys(self.files + sorted(paths, key=natural)))
        self.refresh()

    def sort(self):
        self.files.sort(key=natural)
        self.refresh()

    def move(self, delta):
        sel = set(map(int, self.tree.selection()))
        for i in sorted(sel, reverse=delta > 0):
            j = i + delta
            if j not in sel and 0 <= j < len(self.files):
                self.files[i], self.files[j] = self.files[j], self.files[i]
                sel.remove(i)
                sel.add(j)
        self.refresh(sel)

    def remove(self):
        if self.busy:
            return
        for i in sorted(map(int, self.tree.selection()), reverse=True):
            self.files.pop(i)
        self.refresh()

    def clear(self):
        self.files.clear()
        self.refresh()

    def start(self):
        path = dialog.asksaveasfilename(
            title="Save merged PDF",
            initialfile="Merged.pdf",
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf")],
            confirmoverwrite=False,
        )
        if not path:
            return
        if Path(path).suffix.lower() != ".pdf":
            return msg.showerror("Output", "Choose a .pdf filename.")
        self.stop_preview()
        self.reset_drag()
        self.busy = True
        self.temp = None
        self.cancel = threading.Event()
        for b in self.controls + [self.limit, self.open]:
            b.config(state="disabled")
        self.stop.config(state="normal")
        self.progress["value"] = 0
        self.status.config(text="Checking PDFs…")
        threading.Thread(
            target=run,
            args=(
                self.files.copy(),
                Path(path),
                int(self.limit.get().split()[0]),
                self.events,
                self.cancel,
            ),
        ).start()
        self.poll()

    def poll(self):
        while not self.events.empty():
            kind, label, *extra = self.events.get()
            if kind == "file":
                self.temp = label
                self.total = extra[0]
                continue
            self.busy = False
            if self.closing:
                return self.r.destroy()
            for b in self.controls:
                b.config(state="normal")
            self.limit.config(state="readonly")
            self.stop.config(state="disabled")
            self.progress["value"] = 100 if kind == "done" else 0
            self.status.config(text=label if kind != "error" else "Merge stopped.")
            if kind == "done":
                self.last = extra[0]
                self.open.config(state="normal")
            if kind == "error":
                msg.showerror("Merge stopped", label)
            return
        if self.temp and not self.cancel.is_set():
            try:
                n = self.temp.stat().st_size
                if n:
                    self.progress["value"] = min(99, 100 * n / max(1, self.total))
                    self.status.config(
                        text=f"Writing PDF  •  {size(n)} written  /  {size(self.total)} input"
                    )
            except OSError:
                pass
        self.r.after(160, self.poll)

    def abort(self):
        self.cancel.set()
        self.stop.config(state="disabled")
        self.status.config(text="Cancelling…")

    def close(self):
        self.stop_preview()
        if self.busy:
            self.closing = True
            self.abort()
        else:
            self.r.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
