import sys
import os
import glob
import win32gui
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QPixmap, QTransform
from PySide6.QtWidgets import QApplication, QLabel, QWidget, QMenu


def resource_path(relative_path):
    """PyInstaller 단일 exe 실행 시 임시 폴더(_MEIPASS) 경로 반환"""
    base_path = getattr(sys, '_MEIPASS', os.path.abspath("."))
    return os.path.join(base_path, relative_path)


class SantaKarinaPet(QWidget):
    def __init__(self, frames_dir="frames_rgba", fps=30):
        super().__init__()
        # 프레임리스 + 항상 위 + 투명 배경 + 작업표시줄 숨김
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.label = QLabel(self)
        self.frames = self.load_frames(resource_path(frames_dir))
        if not self.frames:
            raise FileNotFoundError(f"'{frames_dir}' 폴더에 PNG 파일이 없습니다.")

        self.current_frame = 0
        self.facing_left = True  # 활성 창이 왼쪽에 있으면 캐릭터가 왼쪽을 바라봄

        w, h = self.frames[0].width(), self.frames[0].height()
        self.resize(w, h)
        self.label.resize(w, h)

        self.curr_x = 100.0
        self.curr_y = 100.0
        self.target_x = 100.0
        self.target_y = 100.0
        self.dragging = False
        self.drag_offset = QPoint()

        # 1. 애니메이션 재생 타이머
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self.next_frame)
        self.anim_timer.start(int(1000 / fps))

        # 2. 액티브 윈도우 추적 및 스르륵 이동 타이머 (60Hz)
        self.track_timer = QTimer(self)
        self.track_timer.timeout.connect(self.update_peek_position)
        self.track_timer.start(16)

    def load_frames(self, folder):
        files = sorted(glob.glob(os.path.join(folder, "*.png")))
        return [QPixmap(f) for f in files]

    def next_frame(self):
        pix = self.frames[self.current_frame]
        if not self.facing_left:
            pix = pix.transformed(QTransform().scale(-1, 1))
        self.label.setPixmap(pix)
        self.resize(pix.width(), pix.height())
        self.label.resize(pix.width(), pix.height())
        self.current_frame = (self.current_frame + 1) % len(self.frames)

    def get_active_window_rect(self):
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd or hwnd == int(self.winId()) or win32gui.IsIconic(hwnd):
            return None
        if win32gui.GetClassName(hwnd) in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return None
        try:
            return win32gui.GetWindowRect(hwnd)
        except Exception:
            return None

    def update_peek_position(self):
        if self.dragging:
            return
        rect = self.get_active_window_rect()
        screen_geo = QApplication.primaryScreen().availableGeometry()
        char_w, char_h = self.width(), self.height()

        if rect:
            left, top, right, bottom = rect
            # 창 테두리 바깥쪽 옆에 붙어서 살짝 안쪽을 들여다보는 오프셋
            peek_overlap = int(char_w * 0.28)
            if right + (char_w - peek_overlap) <= screen_geo.right():
                self.target_x = right - peek_overlap
                self.facing_left = True
            elif left - (char_w - peek_overlap) >= screen_geo.left():
                self.target_x = left - char_w + peek_overlap
                self.facing_left = False
            else:
                self.target_x = screen_geo.right() - char_w
                self.facing_left = True

            desired_y = top + min(120, max(0, (bottom - top - char_h) // 2))
            self.target_y = max(screen_geo.top(), min(desired_y, screen_geo.bottom() - char_h))
        else:
            self.target_x = screen_geo.right() - char_w - 20
            self.target_y = screen_geo.bottom() - char_h
            self.facing_left = True

        # 부드럽게 따라오는 선형 보간 (Lerp)
        self.curr_x += (self.target_x - self.curr_x) * 0.12
        self.curr_y += (self.target_y - self.curr_y) * 0.12
        self.move(int(self.curr_x), int(self.curr_y))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = True
            self.drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        elif event.button() == Qt.RightButton:
            menu = QMenu(self)
            quit_action = menu.addAction("산타 카리나 퇴근시키기 (종료)")
            if menu.exec(event.globalPosition().toPoint()) == quit_action:
                QApplication.quit()

    def mouseMoveEvent(self, event):
        if self.dragging:
            pos = event.globalPosition().toPoint() - self.drag_offset
            self.curr_x, self.curr_y = float(pos.x()), float(pos.y())
            self.move(pos)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.dragging = False


if __name__ == "__main__":
    app = QApplication(sys.argv)
    pet = SantaKarinaPet(frames_dir="frames_rgba", fps=30)
    pet.show()
    sys.exit(app.exec())
