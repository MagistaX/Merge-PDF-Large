# SPDX-License-Identifier: GPL-3.0-only
"""One merge pass per process. The controller owns temporary files."""

import json
import os
import sys
from pathlib import Path


def report(percent, label):
    print(json.dumps([percent, label]), flush=True)


def memory_guard(gib):
    if os.name != "nt":
        return
    import ctypes as c
    from ctypes import wintypes as w

    class Basic(c.Structure):
        _fields_ = [
            ("processTime", c.c_int64),
            ("jobTime", c.c_int64),
            ("flags", w.DWORD),
            ("minWS", c.c_size_t),
            ("maxWS", c.c_size_t),
            ("active", w.DWORD),
            ("affinity", c.c_size_t),
            ("priority", w.DWORD),
            ("schedule", w.DWORD),
        ]

    class Limit(c.Structure):
        _fields_ = [
            ("basic", Basic),
            ("io", c.c_uint64 * 6),
            ("process", c.c_size_t),
            ("job", c.c_size_t),
            ("peak", c.c_size_t),
            ("peakJob", c.c_size_t),
        ]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateJobObjectW
    create.restype = w.HANDLE
    handle = create(None, None)
    limits = Limit()
    limits.basic.flags = 0x100
    limits.process = gib * (1 << 30)
    if not (
        handle
        and kernel.SetInformationJobObject(
            w.HANDLE(handle), 9, c.byref(limits), c.sizeof(limits)
        )
        and kernel.AssignProcessToJobObject(w.HANDLE(handle), w.HANDLE(-1))
    ):
        raise RuntimeError(
            "Windows could not apply the memory limit. "
            + str(c.WinError(c.get_last_error()))
        )
    # Keep the job handle open for the lifetime of this process.


def merge(files, target):
    import pikepdf as pdf

    options = dict(access_mode=pdf.AccessMode.stream, attempt_recovery=False)
    pages = 0
    for i, name in enumerate(files):
        label = Path(name).name
        report(15 * i / len(files), f"Checking {i + 1}/{len(files)}  •  {label}")
        try:
            with pdf.Pdf.open(name, **options) as src:
                if src.is_encrypted:
                    raise ValueError("Encrypted PDF. Unlock a copy first.")
                count = len(src.pages)
                if not count:
                    raise ValueError("No pages found.")
                pages += count
                if src.get_warnings():
                    raise ValueError("PDF structure warnings. Check this file first.")
        except Exception as exc:
            raise ValueError(f"{label} — {exc}") from exc
    report(15, f"Writing {pages:,} pages")
    # QPDFJob reads streams from disk on demand. Pdf.pages.extend can
    # retain copied streams in memory until the destination is saved.
    job = pdf.Job(
        dict(
            empty="",
            keepFilesOpen="n",
            streamData="preserve",
            suppressRecovery="",
            pages=[dict(file=str(f), range="1-z") for f in files],
            outputFile=str(target),
        )
    )
    job.run()
    if job.exit_code or job.has_warnings:
        raise ValueError("qpdf reported a warning or error. Check your input PDFs.")
    del job
    report(98, "Checking page count")
    with pdf.Pdf.open(target, **options) as check:
        if len(check.pages) != pages or check.get_warnings():
            raise ValueError("Output failed verification.")
    report(100, f"{pages:,} pages verified")
    return pages


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "packages"))
    try:
        job = json.load(sys.stdin)
        memory_guard(job["limit"])
        merge(job["files"], job["target"])
    except Exception as exc:
        report(-1, str(exc) or "Memory allocation failed.")
        sys.exit(1)
