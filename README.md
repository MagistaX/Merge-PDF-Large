<img src="assets/folio.png" align="left" width="72" alt="Folio logo">

# Folio — Merge large PDFs on Windows

**4,800 image pages. One 4.89 GiB PDF. About 84 MiB of peak merge-worker memory in a Linux stress test.**

Folio combines scans, photography portfolios and illustrated books on your own computer. The Windows portable release includes Python and its dependencies. Extract the ZIP and run `Start.bat`. No installer, uv, account or internet connection is required.

## Large-file results

| Input PDFs | Pages | Output | Peak worker RSS | JPEG streams identical |
| ---: | ---: | ---: | ---: | ---: |
| 24 | 2,400 | 2.44 GiB | ~55 MiB | 2,400 / 2,400 |
| 48 | 4,800 | 4.89 GiB | ~84 MiB | 4,800 / 4,800 |

**What was measured.** Each synthetic input contained 100 pages, with a separate JPEG stream on every page. Each file reused a random 1,100 × 1,100 RGB image with a unique trailing identifier per stream. The larger run used the same 24 files again under additional paths. The test compared each compressed image stream byte for byte in page order.

The measurements are Linux child-process peak resident memory using Python 3.12 and pikepdf 10.2.0. They exclude the desktop UI, preview workers and filesystem cache. The 4,800-page test was repeated for v1.1.0. Windows results and memory use for other document structures will vary. A PDF with many small objects can use more memory than a larger photo book.

## Quick start

See the [plain-text quick-start guide](QUICKSTART.txt) for offline instructions.

1. Choose **Code → Download ZIP** or download the Win64 release. Extract the whole folder to a writable local drive.
2. Open **Start.bat**. The launcher creates a private virtual environment inside the extracted folder.
3. Select **Add PDFs** or **Add folder**. Each batch is sorted naturally, so volume 2 comes before volume 10. Folders are scanned one level deep.
4. Enable **Show thumbnails** to check first-page covers. Drag rows to the green line to change the order. Ctrl or Shift selects multiple rows. Up and Down also work.
5. Choose **Merge & save** in the bottom-left corner. It becomes active after you add two files. Choose a new output name.
6. Wait for the page count to be verified, then select **Open folder**.

Keep the console open while Folio runs. To move the app, close it and move the entire folder. If the local environment needs resetting, remove only its `.venv` directory and reopen the launcher.

## How Folio keeps memory low

- **On-demand reads.** The qpdf job reads source streams from disk as it writes the destination. It preserves compressed image streams without rendering pages for the merge.
- **Optional previews.** Only visible rows request a first-page thumbnail. One short-lived PDFium worker runs at a time, with a 1 GiB allocation limit on Windows. Previews pause during merging. An unavailable preview displays N/A.
- **Separate merge worker.** The Windows memory setting limits the worker's committed memory. The default is 8 GiB. It does not preallocate that amount. Reaching the limit can stop a job.
- **Safe output.** Folio writes a temporary file next to the destination, reopens it and checks the page count before publishing. Existing files are protected. Cancel removes the temporary output during normal operation.

## Before merging a large collection

Use a local NTFS drive for outputs above 4 GiB. Allow the combined input size plus 10–20% spare disk space. Leave all input files unchanged until completion. The progress bar estimates work from bytes written.

Folio targets static pages. Encrypted PDFs are rejected. Bookmarks, interactive forms, attachments, document-level metadata, accessibility tags and internal links may be lost. Digital signatures do not carry over. Page-count verification cannot validate every page visually. Keep your originals.

## Offline startup from GitHub

Keep both ZIP files inside the `runtime` directory when uploading this repository. The first launch uses Windows PowerShell to verify their SHA-256 checksums and extract them locally. Leave the inner archives zipped. After setup, Folio launches from the extracted files. Use a fresh folder for each release.

Run `Start.bat --check` from Command Prompt to prepare the environment and check imports without opening a window. If the runtime folder is missing, download the complete repository or use the developer setup below.

## Run from source

The repository contains the application code and tests. For development in a clean checkout, use 64-bit Python 3.12 with Tk on Windows and run these commands from the repository root in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The Windows workflow checks control visibility at multiple window sizes, preview rendering, drag order, output protection and the merge worker. See [the tests](tests/test_folio.py).

## Build a portable release

Run `py -3.12 build.py` from a clean checkout with internet access. The builder downloads the pinned Windows runtime and wheels, checks SHA-256 digests and writes `dist/Folio-v1.1.3-Win64.zip`. Attach this archive to the GitHub release. GitHub source archives also work offline when both runtime archives are committed.

## License

Folio source is distributed under [GNU GPL version 3 only](LICENSE), without warranty. See [third-party notices](THIRD_PARTY_NOTICES.md) and the [changelog](CHANGELOG.md).
