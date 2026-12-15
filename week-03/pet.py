"""내 캐릭터 데스크톱 펫.

지금은 3단계까지:
- ① 그림을 화면 오른쪽 아래, 작업 표시줄 바로 위에 테두리 없는 투명 창으로 띄운다.
  늘 다른 창보다 위에 있다.
- 오른쪽 클릭 → `끄기` 메뉴로 끈다.
- 왼쪽 버튼으로 끌어서 옮긴다.

실행: .venv\\Scripts\\python pet.py
"""

import signal
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu

HERE = Path(__file__).parent
FRAMES = HERE / "frames"
PET_SIZE = 150     # 펫 크기(픽셀). 가로 · 세로 중 긴 쪽이 이 크기가 된다.
EDGE_GAP = 8       # 화면 오른쪽 끝, 작업 표시줄과 띄울 간격(픽셀)


def load_frame(number, dpr):
    """frames/번호.png 를 PET_SIZE 에 맞게 부드럽게 줄여서 돌려준다.

    dpr: 화면 배율(예: 125% 면 1.25). 배율만큼 더 크게 줄여 두어야 선명하다.
    """
    pixmap = QPixmap(str(FRAMES / f"{number}.png"))
    target = round(PET_SIZE * dpr)
    pixmap = pixmap.scaled(target, target,
                           Qt.AspectRatioMode.KeepAspectRatio,
                           Qt.TransformationMode.SmoothTransformation)
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


class Pet(QLabel):
    def __init__(self):
        super().__init__()
        # 테두리 없음 + 늘 위 + 작업 표시줄에 버튼 안 생김
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool)
        # 창 바탕을 투명하게 해서 그림만 보이게
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        dpr = self.screen().devicePixelRatio()
        self.setPixmap(load_frame(1, dpr))
        self.adjustSize()
        self.move_to_corner()

        self.drag_offset = None  # 끄는 중일 때: 펫 왼쪽 위에서 마우스까지 거리

    def move_to_corner(self):
        """작업 표시줄을 뺀 화면 영역의 오른쪽 아래로 옮긴다."""
        area = self.screen().availableGeometry()
        x = area.right() - self.width() - EDGE_GAP
        y = area.bottom() - self.height() - EDGE_GAP
        self.move(x, y)

    # ── 끌어서 옮기기 (왼쪽 버튼) ──
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_offset = None

    # ── 끄기 메뉴 (오른쪽 클릭) ──
    def contextMenuEvent(self, event):
        menu = QMenu(self)
        menu.addAction("끄기", QApplication.quit)
        menu.exec(event.globalPos())


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)  # Ctrl+C 로 끌 수 있게
    app = QApplication(sys.argv)
    pet = Pet()
    pet.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
