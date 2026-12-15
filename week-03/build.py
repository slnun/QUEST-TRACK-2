"""pet.py 와 frames 그림을 dist/pet.exe 하나로 묶는다.

실행: week-03 폴더에서  .venv\Scripts\python build.py
build, dist 폴더는 .gitignore 로 커밋되지 않는다.
"""

import os
from pathlib import Path

HERE = Path(__file__).parent

# PyInstaller 가 쓰는 임시 파일도 week-03/build 안에만 두게 한다 (import 보다 먼저)
os.environ["PYINSTALLER_CONFIG_DIR"] = str(HERE / "build" / "pyinstaller-config")

import PyInstaller.__main__  # noqa: E402

PyInstaller.__main__.run([
    "--noconfirm", "--clean",
    "--onefile",           # exe 파일 하나로
    "--windowed",          # 검은 명령 창 없이
    "--name", "pet",
    "--add-data", f"{HERE / 'frames'};frames",   # 그림 네 장을 exe 안에 넣기
    "--workpath", str(HERE / "build"),
    "--distpath", str(HERE / "dist"),
    "--specpath", str(HERE / "build"),
    str(HERE / "pet.py"),
])
