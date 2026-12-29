# Third-party notices

Folio's own source is licensed under GPL-3.0-only. The portable ZIP also distributes the following separate components under their respective licenses. The repository also includes these components in runtime/python.zip and runtime/packages.zip, alongside dependency pins and build instructions. The paths below refer to the extracted portable build.

| Component | Version | License and notices in the portable build |
| --- | --- | --- |
| [CPython](https://www.python.org/) via [python-build-standalone](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) | 3.12.16 | PSF license and bundled notices in `python/LICENSE.txt`. Additional notices in `python/tcl/` and `python/Lib/site-packages/`. |
| [pikepdf source](https://github.com/pikepdf/pikepdf/tree/v10.2.0) | 10.2.0 | MPL-2.0. Original source distribution available from [PyPI](https://pypi.org/project/pikepdf/10.2.0/#files). See `packages/pikepdf-10.2.0.dist-info/licenses/`. |
| [qpdf](https://github.com/qpdf/qpdf) and runtime libraries | Supplied with pikepdf | Apache-2.0 for qpdf. See `licenses-for-wheels.txt` alongside pikepdf's license for additional notices, including Microsoft runtime terms. |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) and PDFium | 5.13.0 / 153.0.7999.0 | Apache-2.0 or BSD-3-Clause for the wrapper. See `packages/pypdfium2-5.13.0.dist-info/licenses/` including `data/windows_x64/BUILD_LICENSES/` for PDFium and its dependencies. |
| [Pillow](https://python-pillow.org/) | 13.0.0 | MIT-CMU and bundled library notices |
| [lxml](https://lxml.de/) | 6.2.1 | BSD-3-Clause and bundled library notices |
| [Deprecated](https://pypi.org/project/Deprecated/) | 3.0.1 | MIT |
| [packaging](https://github.com/pypa/packaging) | 26.4 | Apache-2.0 or BSD-2-Clause |
| [wrapt](https://github.com/GrahamDumpleton/wrapt) | 2.5.2 | BSD-2-Clause |

The full wheel notices for the last five entries are in each respective `packages/<name>-<version>.dist-info/licenses/` directory. Keep these directories with the distributed binaries. The Folio icon was generated for this project using OpenAI image generation.
