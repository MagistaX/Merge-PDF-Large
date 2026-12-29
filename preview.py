# SPDX-License-Identifier: GPL-3.0-only
"""Render just the first page in a short-lived, isolated worker."""

import sys
from pathlib import Path


def render(path):
    import io

    import pypdfium2 as pdf

    with pdf.PdfDocument(str(path)) as document:
        page = document[0]
        try:
            width, height = page.get_size()
            scale = min(84 / width, 100 / height)
            bitmap = page.render(scale=scale)
            try:
                data = io.BytesIO()
                bitmap.to_pil().save(data, format="PNG")
                return data.getvalue()
            finally:
                bitmap.close()
        finally:
            page.close()


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    sys.path[:0] = [str(root), str(root / "packages")]
    from engine import memory_guard

    memory_guard(1)
    sys.stdout.buffer.write(render(sys.argv[1]))
