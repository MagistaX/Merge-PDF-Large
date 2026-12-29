# SPDX-License-Identifier: GPL-3.0-only
import io
import os
import queue
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import pikepdf
from PIL import Image

import app
import engine
import preview


class Cases(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.inputs = []
        for n in (10, 2):
            file = self.folder / f"Photo Book № {n}.pdf"
            with pikepdf.Pdf.new() as doc:
                doc.add_blank_page(page_size=(200 + n, 300))
                doc.save(file)
            self.inputs.append(file)

    def test_order(self):
        self.assertEqual(sorted(self.inputs, key=app.natural), self.inputs[::-1])
        self.assertEqual(app.reorder(list("abcde"), [3, 1], 5), (list("acebd"), [3, 4]))
        self.assertEqual(app.reorder(list("abcde"), [4], 0), (list("eabcd"), [0]))
        self.assertEqual(app.reorder(list("abcde"), [0, 1], 2), (list("abcde"), [0, 1]))

    def test_preview(self):
        with Image.open(io.BytesIO(preview.render(self.inputs[0]))) as im:
            self.assertLessEqual(im.width, 84)
            self.assertLessEqual(im.height, 100)
            im.verify()

    def test_merge(self):
        dst = self.folder / "result.pdf"
        self.assertEqual(engine.merge(self.inputs, dst), 2)
        with pikepdf.open(dst) as doc:
            self.assertEqual([int(p.MediaBox[2]) for p in doc.pages], [210, 202])

    def test_collision(self):
        events = queue.Queue()
        old = self.inputs[0].read_bytes()
        app.run(self.inputs, self.inputs[0], 8, events, threading.Event())
        self.assertEqual(events.get_nowait()[0], "error")
        self.assertEqual(self.inputs[0].read_bytes(), old)

    @unittest.skipUnless(
        sys.platform == "win32" or os.getenv("DISPLAY"), "Desktop needed"
    )
    def test_window(self):
        r = app.tk.Tk()
        ui = app.App(r)
        self.addCleanup(r.destroy)
        self.addCleanup(ui.stop_preview)
        ui.files = self.inputs.copy()
        ui.refresh()
        r.update()
        self.assertTrue(ui.go.instate(["!disabled"]))
        for dims in [r.minsize(), (920, 600), (1350, 850)]:
            r.geometry("%dx%d" % dims)
            for toggle in [True, False]:
                ui.thumbs.set(toggle)
                ui.toggle()
                r.update()
                for b in [ui.go, ui.stop, ui.open, ui.check]:
                    self.assertTrue(b.winfo_ismapped())
                    self.assertLessEqual(
                        b.winfo_rooty() + b.winfo_height(),
                        r.winfo_rooty() + r.winfo_height(),
                    )
                    self.assertLessEqual(
                        b.winfo_rootx() + b.winfo_width(),
                        r.winfo_rootx() + r.winfo_width(),
                    )
        ui.thumbs.set(True)
        ui.toggle()
        end = time.monotonic() + 12
        while len(ui.cache) < 2 and time.monotonic() < end:
            r.update()
            time.sleep(0.03)
        self.assertEqual(len(ui.cache), 2)
        self.assertTrue(all(ui.cache.values()))
        ui.thumbs.set(False)
        ui.toggle()
        r.update()
        t = ui.tree
        y1 = t.bbox("0")[1] + 8
        y2 = t.bbox("1")[1] + t.bbox("1")[3] - 5
        t.event_generate("<ButtonPress-1>", x=90, y=y1)
        t.event_generate("<B1-Motion>", x=90, y=y2)
        t.event_generate("<ButtonRelease-1>", x=90, y=y2)
        r.update()
        self.assertEqual(ui.files, self.inputs[::-1])

    @unittest.skipUnless(sys.platform == "win32", "Windows Job Object")
    def test_worker(self):
        events = queue.Queue()
        app.run(self.inputs, self.folder / "merged.pdf", 8, events, threading.Event())
        last = list(events.queue)[-1]
        self.assertEqual(last[0], "done", last)
