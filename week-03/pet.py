"""내 캐릭터 데스크톱 펫.

지금은 7단계까지:
- 펫을 화면 오른쪽 아래, 작업 표시줄 바로 위에 테두리 없는 투명 창으로 띄운다.
  늘 다른 창보다 위에 있다.
- 오른쪽 클릭 → `끄기` 메뉴로 끈다.
- 왼쪽 버튼으로 끌어서 옮긴다.
- 키를 누른 횟수만 세서 펫 아래에 `오늘 N번` 으로 보여 준다.
  어떤 키인지는 읽지 않는다. → keycount.py
- 오늘 날짜와 횟수 숫자만 pet-count.json 에 저장해서 껐다 켜도 이어진다.
  날짜가 바뀌면 0 부터 다시 센다.
- 반응 규칙 (그림 ① 웃음 ② 왼손 타자 ③ 오른손 타자 ④ 잠자기):
  - 치는 중: 키를 누를 때마다 ② ↔ ③
  - 멈춤: 마지막 키부터 1초 뒤 ①
  - 잠: 마지막 키부터 11초 뒤 ④ (처음 켰을 때도 ① 로 시작해서 11초 뒤 ④)
  - 깨어남: ④ 일 때 키를 누르면 ① 을 1초 보여 준 뒤, 계속 치고 있으면 ②③

실행: .venv\\Scripts\\python pet.py
"""

import json
import os
import signal
import sys
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QMenu, QVBoxLayout, QWidget

from keycount import KeyPressCounter

# pet.exe 로 켰을 때는 그림이 exe 가 풀어 놓은 임시 폴더(sys._MEIPASS)에 있다
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
FRAMES = HERE / "frames"
PET_SIZE = 150     # 펫 크기(픽셀). 가로 · 세로 중 긴 쪽이 이 크기가 된다.
EDGE_GAP = 8       # 화면 오른쪽 끝, 작업 표시줄과 띄울 간격(픽셀)

# 오늘 횟수를 저장할 파일. 프로그램 옆에 둔다.
#   pet.exe 로 켜면 dist/pet-count.json, pet.py 로 켜면 week-03/pet-count.json
# 날짜와 숫자만 들어 있다. 예: {"date": "2026-12-15", "count": 123}
# .gitignore 에 넣어서 공개 저장소에는 올라가지 않는다.
SAVE_DIR = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
COUNT_FILE = SAVE_DIR / "pet-count.json"
SAVE_EVERY = 5000      # 이만큼(밀리초)마다, 숫자가 바뀌었으면 저장

# 반응 규칙 시간(밀리초, 1000 = 1초)
STOP_AFTER = 1000      # 마지막 키부터 이만큼 지나면 '멈춤' → ①
SLEEP_AFTER = 11000    # 마지막 키부터 이만큼 지나면 '잠' → ④  (멈춤 1초 + 10초)
WAKE_SHOW = 1000       # 깨어날 때 ① 을 보여 주는 시간

# 그림 번호
SMILE, LEFT_TYPE, RIGHT_TYPE, SLEEP = 1, 2, 3, 4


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


def today():
    return date.today().isoformat()  # 예: "2026-12-15"


def load_today_count():
    """저장된 횟수가 오늘 것이면 그 숫자를, 아니면(어제 것 · 파일 없음 · 깨짐) 0 을 돌려준다."""
    try:
        data = json.loads(COUNT_FILE.read_text(encoding="utf-8"))
        if data.get("date") == today():
            return max(0, int(data.get("count", 0)))
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return 0


def save_today_count(day, count):
    """날짜와 숫자만 저장한다. 다 쓴 뒤에 바꿔 끼워서 쓰다 꺼져도 파일이 깨지지 않게 한다."""
    temp = COUNT_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps({"date": day, "count": count}), encoding="utf-8")
    os.replace(temp, COUNT_FILE)


class Pet(QWidget):
    def __init__(self):
        super().__init__()
        # 테두리 없음 + 늘 위 + 작업 표시줄에 버튼 안 생김
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint
                            | Qt.WindowType.WindowStaysOnTopHint
                            | Qt.WindowType.Tool)
        # 창 바탕을 투명하게 해서 그림만 보이게
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        # 그림 네 장을 미리 불러 둔다 (바꿀 때 빠르게)
        dpr = self.screen().devicePixelRatio()
        self.frames = {n: load_frame(n, dpr) for n in (SMILE, LEFT_TYPE, RIGHT_TYPE, SLEEP)}
        self.picture = QLabel()
        self.picture.setPixmap(self.frames[SMILE])  # 창 크기를 정하려면 먼저 그림이 있어야 함

        # 펫 아래 누른 횟수. 어떤 바탕 위에서도 보이게 반투명 검은 바탕에 흰 글자.
        self.day = today()
        self.count = load_today_count()  # 오늘 이미 친 횟수에서 이어서 센다
        self.unsaved = False             # 마지막 저장 뒤에 숫자가 바뀌었나
        self.count_label = QLabel()
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.count_label.setStyleSheet(
            "color: white; background: rgba(0, 0, 0, 150);"
            "border-radius: 8px; padding: 1px 8px; font-size: 12px;")
        self.show_count()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addWidget(self.picture)
        layout.addWidget(self.count_label, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.adjustSize()
        self.move_to_corner()

        self.drag_offset = None  # 끄는 중일 때: 펫 왼쪽 위에서 마우스까지 거리

        # ── 반응 규칙 상태 ──
        # mode: "idle"(멈춤, ①) / "type"(치는 중, ②③) / "sleep"(잠, ④) / "wake"(깨는 중, ①)
        self.mode = "idle"
        self.typing_frame = RIGHT_TYPE  # 다음 키에 ② 가 나오도록 ③ 에서 시작
        self.stop_timer = self.make_timer(self.on_stop)
        self.sleep_timer = self.make_timer(self.on_sleep)
        self.wake_timer = self.make_timer(self.on_wake_end)
        self.show_frame(SMILE)
        self.sleep_timer.start(SLEEP_AFTER)  # 켜고 아무것도 안 치면 11초 뒤 잠

        # 5초마다 저장 (숫자가 바뀌었을 때만)
        self.save_timer = QTimer(self)
        self.save_timer.timeout.connect(self.save_count)
        self.save_timer.start(SAVE_EVERY)

    def make_timer(self, callback):
        """한 번만 울리는 타이머. start() 를 다시 부르면 처음부터 다시 잰다."""
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(callback)
        return timer

    def show_frame(self, number):
        self.frame = number
        self.picture.setPixmap(self.frames[number])

    def move_to_corner(self):
        """작업 표시줄을 뺀 화면 영역의 오른쪽 아래로 옮긴다."""
        area = self.screen().availableGeometry()
        x = area.right() - self.width() - EDGE_GAP
        y = area.bottom() - self.height() - EDGE_GAP
        self.move(x, y)

    # ── 키를 누를 때 ──
    def on_key_press(self):
        """키가 한 번 눌릴 때마다 불린다. 숫자를 1 올리고 그림을 바꾼다."""
        self.check_new_day()
        self.count += 1
        self.unsaved = True
        self.show_count()

        # 마지막 키 시간이 바뀌었으니 '멈춤', '잠' 시간을 처음부터 다시 잰다
        self.stop_timer.start(STOP_AFTER)
        self.sleep_timer.start(SLEEP_AFTER)

        if self.mode == "sleep":        # 자다가 깸 → ① 을 1초 보여 줌
            self.mode = "wake"
            self.show_frame(SMILE)
            self.wake_timer.start(WAKE_SHOW)
        elif self.mode == "wake":       # 깨는 1초 동안은 ① 그대로
            pass
        else:                           # 치는 중 → ② ↔ ③
            self.mode = "type"
            self.typing_frame = LEFT_TYPE if self.typing_frame == RIGHT_TYPE else RIGHT_TYPE
            self.show_frame(self.typing_frame)

    # ── 시간이 지났을 때 ──
    def on_stop(self):
        """마지막 키부터 1초 → ① (깨는 중이면 깨기가 끝날 때 정함)"""
        if self.mode != "wake":
            self.mode = "idle"
            self.show_frame(SMILE)

    def on_sleep(self):
        """마지막 키부터 11초 → ④"""
        self.wake_timer.stop()
        self.mode = "sleep"
        self.show_frame(SLEEP)

    def on_wake_end(self):
        """깨어나서 1초 뒤: 아직 치고 있으면 ②③, 멈췄으면 ① 그대로"""
        if self.stop_timer.isActive():  # 마지막 키가 1초 안이면 아직 치는 중
            self.mode = "type"
            self.typing_frame = LEFT_TYPE if self.typing_frame == RIGHT_TYPE else RIGHT_TYPE
            self.show_frame(self.typing_frame)
        else:
            self.mode = "idle"
            self.show_frame(SMILE)

    def show_count(self):
        self.count_label.setText(f"오늘 {self.count}번")
        self.count_label.adjustSize()

    # ── 오늘 횟수 저장 ──
    def check_new_day(self):
        """자정이 지나 날짜가 바뀌었으면 0 부터 다시 센다."""
        if self.day != today():
            self.day = today()
            self.count = 0
            self.unsaved = True
            self.show_count()

    def save_count(self):
        """5초마다, 그리고 끌 때 불린다. 바뀐 게 있을 때만 파일에 쓴다."""
        self.check_new_day()
        if self.unsaved:
            try:
                save_today_count(self.day, self.count)
                self.unsaved = False
            except OSError:
                pass  # 저장이 안 돼도 펫은 계속 돌아가게 (다음 5초에 다시 시도)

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

    counter = KeyPressCounter(pet.on_key_press)
    counter.start()
    app.aboutToQuit.connect(counter.stop)
    app.aboutToQuit.connect(pet.save_count)  # 끌 때 마지막으로 저장

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
