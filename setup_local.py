# SPDX-License-Identifier: GPL-3.0-only
import sys
import venv
from pathlib import Path

root = Path(__file__).resolve().parent
env = root / ".venv"
exe = env / "Scripts/python.exe"
if (
    not (env / "Lib/site-packages/folio.pth").exists()
    or not exe.is_file()
    or not (env / "pyvenv.cfg").exists()
    or (env / "pyvenv.cfg").read_text(encoding="utf8").splitlines()[0]
    != "home = " + str(Path(sys.executable).parent)
):
    venv.EnvBuilder(with_pip=False).create(env)
    (env / "Lib/site-packages/folio.pth").write_text(
        "../../../packages\n", encoding="ascii"
    )
