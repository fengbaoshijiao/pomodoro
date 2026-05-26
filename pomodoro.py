#!/usr/bin/env python3
"""桌面番茄钟 — 基于 PyQt5 的原生桌面计时器。"""

import sys
from PyQt5.QtCore import Qt, QTimer, QRectF, pyqtSignal
from PyQt5.QtGui import (
    QPainter, QPen, QFont, QColor, QPainterPath, QIcon,
)
from PyQt5.QtWidgets import (
    QApplication, QWidget, QPushButton, QVBoxLayout, QHBoxLayout,
    QLabel, QSystemTrayIcon, QMenu, QAction,
)

# ── 常量 ────────────────────────────────────────────
WORK_SEC       = 25 * 60
SHORT_BREAK    = 5 * 60
LONG_BREAK     = 15 * 60
RING_RADIUS    = 120
RING_WIDTH     = 10

COLOR_BG       = QColor(26, 26, 46)
COLOR_SURFACE  = QColor(22, 33, 62)
COLOR_WORK     = QColor(233, 69, 96)
COLOR_BREAK    = QColor(78, 204, 163)
COLOR_TEXT     = QColor(238, 238, 238)
COLOR_MUTED    = QColor(153, 153, 153)


class RingTimer(QWidget):
    """圆形进度环 + 中央倒计时。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(300, 300)
        self.progress = 0.0       # 0..1
        self.time_text = "25:00"
        self.label_text = "准备开始"
        self.ring_color = COLOR_WORK

    def set_state(self, progress, time_text, label_text, ring_color):
        self.progress = progress
        self.time_text = time_text
        self.label_text = label_text
        self.ring_color = ring_color
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        center = self.rect().center()
        r = RING_RADIUS
        w = RING_WIDTH

        # 背景圆环
        pen = QPen(COLOR_SURFACE, w, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.drawEllipse(center, r, r)

        # 进度弧
        if self.progress > 0:
            pen.setColor(self.ring_color)
            p.setPen(pen)
            span = int(self.progress * 360 * 16)  # Qt 用 1/16 度
            p.drawArc(QRectF(center.x() - r, center.y() - r, r * 2, r * 2),
                      90 * 16, -span)

        # 中央时间
        font = QFont("Helvetica", 40, QFont.Bold)
        p.setFont(font)
        p.setPen(COLOR_TEXT)
        p.drawText(self.rect().adjusted(0, -16, 0, -16), Qt.AlignCenter, self.time_text)

        # 下方标签
        font2 = QFont("Helvetica", 12)
        p.setFont(font2)
        p.setPen(COLOR_MUTED)
        p.drawText(self.rect().adjusted(0, 40, 0, 40), Qt.AlignCenter, self.label_text)

        p.end()


class ModeButton(QPushButton):
    """模式切换按钮。"""

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setFixedHeight(36)
        self.setCursor(Qt.PointingHandCursor)
        self._update_style(False)

    def _update_style(self, checked):
        if checked:
            self.setStyleSheet("""
                QPushButton {
                    background: #e94560; color: #fff; border: none;
                    border-radius: 9px; font-size: 13px; font-weight: bold;
                    padding: 0 10px;
                }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background: transparent; color: #999; border: none;
                    border-radius: 9px; font-size: 13px; padding: 0 10px;
                }
                QPushButton:hover { color: #eee; }
            """)


class ActionButton(QPushButton):
    """主操作按钮（开始/暂停、重置）。"""

    def __init__(self, text, accent=False, parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(100)
        self.setFixedHeight(42)
        if accent:
            self.setStyleSheet("""
                QPushButton {
                    background: #e94560; color: #fff; border: none;
                    border-radius: 10px; font-size: 15px; font-weight: bold;
                }
                QPushButton:hover { background: #ff5a7a; }
                QPushButton:pressed { background: #c03950; }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background: #16213e; color: #eee; border: none;
                    border-radius: 10px; font-size: 15px; font-weight: bold;
                }
                QPushButton:hover { background: #1e3050; }
                QPushButton:pressed { background: #0f1a30; }
            """)


class PomodoroApp(QWidget):
    """主应用窗口。"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("番茄钟")
        self.setFixedSize(380, 520)
        self.setStyleSheet(f"background-color: {COLOR_BG.name()};")

        # 状态
        self.mode = "work"
        self.total_sec = WORK_SEC
        self.remaining = WORK_SEC
        self.sessions = 0
        self.running = False
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

        self._build_ui()
        self._build_tray()
        self._update_display()

    # ── UI 构建 ──────────────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 24, 30, 24)
        layout.setSpacing(16)

        # 标题
        title = QLabel("番茄钟")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("color: #999; font-size: 18px; font-weight: 600;")
        layout.addWidget(title)

        # 模式按钮组
        mode_layout = QHBoxLayout()
        mode_layout.setSpacing(6)
        self.btn_work = ModeButton("专注 25 分")
        self.btn_short = ModeButton("短休 5 分")
        self.btn_long = ModeButton("长休 15 分")
        self.btn_work.setChecked(True)
        self.btn_work.clicked.connect(lambda: self._switch_mode("work"))
        self.btn_short.clicked.connect(lambda: self._switch_mode("short"))
        self.btn_long.clicked.connect(lambda: self._switch_mode("long"))
        mode_layout.addWidget(self.btn_work)
        mode_layout.addWidget(self.btn_short)
        mode_layout.addWidget(self.btn_long)

        # 模式按钮容器需要背景
        mode_widget = QWidget()
        mode_widget.setStyleSheet(f"background: {COLOR_SURFACE.name()}; border-radius: 12px;")
        mode_widget.setLayout(mode_layout)
        layout.addWidget(mode_widget)

        # 圆形进度环
        self.ring = RingTimer()
        layout.addWidget(self.ring, alignment=Qt.AlignCenter)

        # 操作按钮
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        self.btn_start = ActionButton("开始", accent=True)
        self.btn_reset = ActionButton("重置")
        self.btn_start.clicked.connect(self._toggle_run)
        self.btn_reset.clicked.connect(self._reset)
        btn_layout.addStretch()
        btn_layout.addWidget(self.btn_start)
        btn_layout.addWidget(self.btn_reset)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # 会话计数
        self.session_label = QLabel("已完成 0 个番茄")
        self.session_label.setAlignment(Qt.AlignCenter)
        self.session_label.setStyleSheet("color: #999; font-size: 13px;")
        layout.addWidget(self.session_label)

        layout.addStretch()

    # ── 系统托盘 ────────────────────────────────

    def _build_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = None
            return

        self.tray = QSystemTrayIcon(self)
        # 简易图标：用 16x16 的番茄色方块
        pixmap = QIcon.fromTheme("appointment-new")
        if pixmap.isNull():
            from PyQt5.QtGui import QPixmap
            pm = QPixmap(16, 16)
            pm.fill(COLOR_WORK)
            pixmap = QIcon(pm)
        self.tray.setIcon(pixmap)
        self.tray.setToolTip("番茄钟")

        menu = QMenu()
        menu.addAction("显示窗口", self.show_and_raise)
        menu.addAction("退出", self._quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_and_raise()

    def show_and_raise(self):
        self.show()
        self.raise_()
        self.activateWindow()

    def _quit(self):
        self.timer.stop()
        if self.tray:
            self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event):
        # 关闭窗口 = 最小化到托盘
        if self.tray and self.tray.isVisible():
            self.hide()
            event.ignore()
        else:
            self._quit()

    # ── 核心逻辑 ────────────────────────────────

    def _switch_mode(self, mode):
        self._stop_timer()
        self.mode = mode
        if mode == "work":
            self.total_sec = WORK_SEC
        elif mode == "short":
            self.total_sec = SHORT_BREAK
        else:
            self.total_sec = LONG_BREAK
        self.remaining = self.total_sec

        self.btn_work.setChecked(mode == "work")
        self.btn_short.setChecked(mode == "short")
        self.btn_long.setChecked(mode == "long")

        self.btn_start.setText("开始")
        self._update_display()

    def _toggle_run(self):
        if self.running:
            self._stop_timer()
            self.btn_start.setText("继续")
        else:
            if self.remaining <= 0:
                self.remaining = self.total_sec
            self._start_timer()

    def _start_timer(self):
        self.running = True
        self.timer.start(1000)
        self.btn_start.setText("暂停")

    def _stop_timer(self):
        self.running = False
        self.timer.stop()

    def _reset(self):
        self._stop_timer()
        self.remaining = self.total_sec
        self.btn_start.setText("开始")
        self._update_display()

    def _tick(self):
        self.remaining -= 1
        self._update_display()

        if self.remaining <= 0:
            self._stop_timer()
            self.btn_start.setText("开始")

            if self.mode == "work":
                self.sessions += 1
                self.session_label.setText(f"已完成 {self.sessions} 个番茄")

            self._notify()
            self._play_sound()

    def _update_display(self):
        progress = 1 - (self.remaining / self.total_sec) if self.total_sec else 0
        m, s = divmod(self.remaining, 60)
        time_str = f"{m:02d}:{s:02d}"

        label = "准备开始"
        if self.running:
            label = "专注中…" if self.mode == "work" else "休息中…"
        elif self.remaining < self.total_sec:
            label = "已暂停"
        elif self.remaining <= 0 and self.mode == "work":
            label = "完成！"

        color = COLOR_WORK if self.mode == "work" else COLOR_BREAK
        self.ring.set_state(progress, time_str, label, color)

    # ── 通知 & 声音 ──────────────────────────────

    def _notify(self):
        if self.tray and self.tray.supportsMessages():
            if self.mode == "work":
                self.tray.showMessage("番茄钟完成！", "太棒了，休息一下吧。",
                                      QSystemTrayIcon.Information, 5000)
            else:
                self.tray.showMessage("休息结束", "准备开始下一个番茄！",
                                      QSystemTrayIcon.Information, 5000)

    def _play_sound(self):
        """用 QApplication.beep() 发出提示音。"""
        QApplication.beep()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("番茄钟")

    window = PomodoroApp()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
