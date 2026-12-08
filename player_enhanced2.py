
import ctypes
from functools import lru_cache
import json
import locale
import logging
import math
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit

try:
    from PySide6.QtOpenGLWidgets import QOpenGLWidget
except ImportError as exc:
    raise SystemExit("缺少 PySide6 或 Qt OpenGL 组件。请运行：python -m pip install -U PySide6") from exc

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import QByteArray, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QActionGroup,
    QColor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QPushButton,
    QSlider,
    QSplitter,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QToolButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)


BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
SETTINGS_FILE = BASE_DIR / "settings.json"
SCREENSHOT_DIR = BASE_DIR / "screenshots"

VIDEO_ONLY_EXT = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".ts", ".m2ts", ".m4v",
    ".mpg", ".mpeg", ".rm", ".rmvb", ".webm", ".vob", ".3gp", ".ogv", ".divx",
    ".mts", ".asf",
}
AUDIO_EXT = {
    ".mp3", ".flac", ".wav", ".aac", ".m4a", ".ogg", ".opus", ".wma",
    ".mka", ".aiff", ".ape",
}
VIDEO_EXT = VIDEO_ONLY_EXT | AUDIO_EXT
SUBTITLE_EXT = {".srt", ".ass", ".ssa", ".sub", ".vtt", ".idx", ".sup"}
URL_SCHEMES = ("http", "https", "rtsp", "rtmp", "rtmps", "ftp", "srt", "udp", "tcp")

RECENT_MAX = 15
ICON_COLOR = "#D8E2EF"
ACCENT = "#4C8DFF"
FULL_PATH_ROLE = Qt.UserRole
DIR_ROLE = int(Qt.UserRole) + 1
PLAYING_ROLE = int(Qt.UserRole) + 2

THEMES = {
    "jade": {
        "name": "海松翡翠",
        "bg": "#0B1213", "header": "#101B1C", "panel": "#111D1E",
        "panel_alt": "#182728", "panel_hover": "#203535", "video": "#050909",
        "border": "#294141", "border_soft": "#1D3030",
        "text": "#E6F2EF", "muted": "#91AAA5", "dim": "#657F79",
        "accent": "#39C9A9", "accent_hover": "#59DDBD", "accent_pressed": "#25A98D",
        "on_accent": "#06231D", "icon": "#B9D8D1", "selection": "#1D3C37",
        "toast": "#75DDB8", "slider_track": "#29403E",
    },
    "amber": {
        "name": "琥珀暖金",
        "bg": "#14110D", "header": "#1C1711", "panel": "#211A12",
        "panel_alt": "#302417", "panel_hover": "#3A2C1B", "video": "#080705",
        "border": "#4A3822", "border_soft": "#342819",
        "text": "#F5EBDD", "muted": "#B9A68D", "dim": "#87745D",
        "accent": "#F0B45B", "accent_hover": "#FFCA7C", "accent_pressed": "#D89438",
        "on_accent": "#2A1A08", "icon": "#E9D4B5", "selection": "#49351E",
        "toast": "#EAC17E", "slider_track": "#4B3A25",
    },
    "violet": {
        "name": "星云紫罗兰",
        "bg": "#100E18", "header": "#171321", "panel": "#1A1727",
        "panel_alt": "#262139", "panel_hover": "#302A46", "video": "#07060B",
        "border": "#3A3354", "border_soft": "#2A2540",
        "text": "#EEEAF8", "muted": "#A59BBF", "dim": "#756C8D",
        "accent": "#A78BFA", "accent_hover": "#BEA9FF", "accent_pressed": "#8B6BE5",
        "on_accent": "#1E143A", "icon": "#D4C9F6", "selection": "#352C50",
        "toast": "#C2AEFF", "slider_track": "#39314F",
    },
    "ocean": {
        "name": "深海晴蓝",
        "bg": "#0B1018", "header": "#101824", "panel": "#131C2A",
        "panel_alt": "#1B283B", "panel_hover": "#23344D", "video": "#05080D",
        "border": "#2B3E59", "border_soft": "#1E2C40",
        "text": "#EAF1FB", "muted": "#94A8C4", "dim": "#647894",
        "accent": "#58A6FF", "accent_hover": "#79B8FF", "accent_pressed": "#388BFD",
        "on_accent": "#061A33", "icon": "#C4D8F3", "selection": "#1F3654",
        "toast": "#85C1FF", "slider_track": "#273952",
    },
}


def build_stylesheet(c):
    """Build a high-contrast stylesheet from the selected color palette."""
    return f"""
QWidget {{ color:{c['text']}; font-family:"Microsoft YaHei UI","Microsoft YaHei","Segoe UI",sans-serif; font-size:13px; }}
QMainWindow, QWidget#root, QWidget#body {{ background:{c['bg']}; }}
QWidget#header {{ background:{c['header']}; border-bottom:1px solid {c['border']}; }}
QLabel#logoBox {{ background:{c['accent']}; border-radius:10px; }}
QLabel#appTitle {{ font-size:16px; font-weight:700; color:{c['text']}; }}
QLabel#appSub {{ color:{c['muted']}; font-size:11px; }}
QMenuBar {{ background:transparent; spacing:3px; }}
QMenuBar::item {{ padding:8px 12px; border-radius:7px; color:{c['muted']}; background:transparent; }}
QMenuBar::item:hover, QMenuBar::item:selected {{ background:{c['panel_hover']}; color:{c['text']}; }}
QMenu {{ background:{c['panel']}; color:{c['text']}; border:1px solid {c['border']}; border-radius:9px; padding:6px; }}
QMenu::item {{ padding:8px 30px 8px 26px; border-radius:6px; }}
QMenu::item:selected {{ background:{c['selection']}; color:{c['text']}; }}
QMenu::item:disabled {{ color:{c['dim']}; }}
QMenu::separator {{ height:1px; background:{c['border_soft']}; margin:5px 10px; }}
QSplitter::handle {{ background:{c['border_soft']}; width:1px; }}
QSplitter::handle:hover {{ background:{c['accent']}; }}
QWidget#videoCard {{ background:{c['video']}; border:none; border-radius:0px; }}
QWidget#videoCard[dragActive="true"] {{ border:2px dashed {c['accent']}; }}
QWidget#videoPane {{ background:{c['video']}; }}
QWidget#emptyState, QWidget#audioState {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {c['panel']}, stop:1 {c['bg']}); border:none; }}
QLabel#audioBadge {{ background:{c['panel_alt']}; border:1px solid {c['border']}; border-radius:46px; }}
QLabel#audioTitle {{ color:{c['text']}; font-size:19px; font-weight:700; }}
QLabel#audioMeta {{ color:{c['accent']}; font-size:12px; font-weight:600; }}
QWidget#playlistCard {{ background:{c['panel']}; border-left:1px solid {c['border']}; border-top:none; border-right:none; border-bottom:none; }}
QWidget#controlCard {{ background:{c['panel']}; border-top:1px solid {c['border']}; border-left:none; border-right:none; border-bottom:none; }}
QLabel#sectionTitle {{ font-size:14px; font-weight:700; color:{c['text']}; }}
QLabel#hint {{ color:{c['muted']}; font-size:12px; }}
QLabel#bigHint {{ color:{c['text']}; font-size:18px; font-weight:700; }}
QLabel#toast {{ color:{c['toast']}; font-size:12px; font-weight:600; }}
QLabel#timeLabel {{ color:{c['muted']}; font-family:"Consolas","Cascadia Mono",monospace; font-size:12px; }}
QPushButton#timeToggle {{ background:transparent; border:none; padding:0 2px; min-height:16px; color:{c['muted']}; font-family:"Consolas","Cascadia Mono",monospace; font-size:12px; text-align:right; }}
QPushButton#timeToggle:hover {{ color:{c['text']}; }}
QLabel#nowTitle {{ color:{c['text']}; font-size:13px; font-weight:600; }}
QLabel#nowInfo {{ color:{c['muted']}; font-size:11px; }}
QLabel#recentTitle {{ color:{c['muted']}; font-size:12px; font-weight:600; }}
QLabel#valueLabel {{ color:{c['accent']}; font-family:"Consolas","Cascadia Mono",monospace; font-size:12px; min-width:36px; }}
QPushButton {{ background:{c['panel_alt']}; color:{c['text']}; border:1px solid {c['border']}; border-radius:8px; padding:7px 14px; min-height:18px; }}
QPushButton:hover {{ background:{c['panel_hover']}; border-color:{c['accent']}; }}
QPushButton:pressed {{ background:{c['selection']}; }}
QPushButton:disabled {{ background:{c['panel']}; color:{c['dim']}; border-color:{c['border_soft']}; }}
QPushButton#primary {{ background:{c['accent']}; color:{c['on_accent']}; border:1px solid {c['accent']}; font-weight:700; }}
QPushButton#primary:hover {{ background:{c['accent_hover']}; border-color:{c['accent_hover']}; color:{c['on_accent']}; }}
QPushButton#primary:pressed {{ background:{c['accent_pressed']}; border-color:{c['accent_pressed']}; }}
QPushButton#primary:disabled {{ background:{c['panel_alt']}; color:{c['dim']}; border-color:{c['border_soft']}; }}
QPushButton#ghost {{ background:{c['panel_alt']}; color:{c['text']}; border:1px solid {c['border']}; }}
QPushButton#ghost:hover {{ background:{c['panel_hover']}; border-color:{c['accent']}; }}
QPushButton#chip {{ background:{c['panel_alt']}; color:{c['accent']}; border:1px solid {c['border']}; padding:5px 10px; min-height:24px; font-weight:700; }}
QPushButton#chip:hover {{ background:{c['selection']}; border-color:{c['accent']}; }}
QPushButton#abChip {{ background:{c['selection']}; color:{c['toast']}; border:1px solid {c['accent']}; padding:5px 10px; min-height:24px; font-weight:700; }}
QPushButton#abChip:hover {{ background:{c['panel_hover']}; }}
QPushButton#recentItem {{ background:transparent; border:1px solid transparent; color:{c['muted']}; padding:7px 12px; }}
QPushButton#recentItem:hover {{ background:{c['panel_hover']}; border-color:{c['border']}; color:{c['text']}; }}
QToolButton {{ background:{c['panel_alt']}; color:{c['icon']}; border:1px solid {c['border']}; border-radius:8px; padding:3px; }}
QToolButton:hover {{ background:{c['selection']}; border-color:{c['accent']}; }}
QToolButton:pressed {{ background:{c['accent_pressed']}; border-color:{c['accent_pressed']}; }}
QToolButton[activeMode="true"] {{ background:{c['selection']}; border-color:{c['accent']}; }}
QToolButton:disabled {{ background:transparent; border-color:{c['border_soft']}; }}
QToolButton#playButton {{ background:{c['accent']}; color:{c['on_accent']}; border:1px solid {c['accent']}; border-radius:22px; }}
QToolButton#playButton:hover {{ background:{c['accent_hover']}; border-color:{c['accent_hover']}; }}
QToolButton#playButton:pressed {{ background:{c['accent_pressed']}; }}
QToolButton::menu-indicator {{ width:0px; height:0px; }}
QLineEdit {{ background:{c['panel_alt']}; color:{c['text']}; border:1px solid {c['border']}; border-radius:8px; padding:7px 10px; selection-background-color:{c['accent']}; selection-color:{c['on_accent']}; }}
QLineEdit:focus {{ border:1px solid {c['accent']}; }}
QLineEdit:disabled {{ color:{c['dim']}; background:{c['panel']}; }}
QSlider::groove:horizontal {{ height:6px; background:{c['slider_track']}; border-radius:3px; }}
QSlider::sub-page:horizontal {{ background:{c['accent']}; border-radius:3px; }}
QSlider::add-page:horizontal {{ background:{c['slider_track']}; border-radius:3px; }}
QSlider::handle:horizontal {{ width:13px; height:13px; margin:-6px 0; border-radius:8px; background:{c['text']}; border:3px solid {c['accent']}; }}
QSlider::handle:horizontal:hover {{ border-color:{c['accent_hover']}; }}
QSlider:disabled::groove:horizontal {{ background:{c['border_soft']}; }}
QSlider#volumeSlider::groove:horizontal {{ height:4px; }}
QSlider#volumeSlider::handle:horizontal {{ width:9px; height:9px; margin:-5px 0; border:2px solid {c['accent']}; }}
QListWidget#playlist {{ background:transparent; border:none; outline:none; padding:3px 0; }}
QListWidget#playlist::item {{ border:none; padding:0; }}
QScrollBar:vertical {{ background:transparent; width:8px; margin:2px; }}
QScrollBar::handle:vertical {{ background:{c['border']}; border-radius:4px; min-height:30px; }}
QScrollBar::handle:vertical:hover {{ background:{c['accent']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background:transparent; }}
QDialog, QMessageBox {{ background:{c['panel']}; color:{c['text']}; }}
QMessageBox QLabel, QDialog QLabel {{ color:{c['text']}; }}
QDialogButtonBox QPushButton, QMessageBox QPushButton {{ min-width:82px; min-height:30px; padding:6px 16px; background:{c['panel_alt']}; color:{c['text']}; border:1px solid {c['border']}; border-radius:7px; }}
QDialogButtonBox QPushButton:hover, QMessageBox QPushButton:hover {{ background:{c['panel_hover']}; border-color:{c['accent']}; }}
QDialogButtonBox QPushButton:default, QMessageBox QPushButton:default {{ background:{c['accent']}; color:{c['on_accent']}; border-color:{c['accent']}; font-weight:700; }}
QToolTip {{ background:{c['panel_alt']}; color:{c['text']}; border:1px solid {c['border']}; padding:5px 7px; border-radius:6px; }}
"""


def fmt_time(seconds):
    if seconds is None or not math.isfinite(seconds) or seconds < 0:
        return "00:00"
    seconds = int(seconds)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


def is_url(path):
    if not path or not isinstance(path, str):
        return False
    try:
        parsed = urlsplit(path.strip())
        return parsed.scheme.lower() in URL_SCHEMES and bool(parsed.netloc)
    except ValueError:
        return False


def norm_path(path):
    text = str(path)
    if is_url(text):
        return text.strip()
    return os.path.normcase(os.path.abspath(text))


def is_video(path):
    return Path(path).suffix.lower() in VIDEO_EXT


def is_audio_only_ext(path):
    return not is_url(path) and Path(path).suffix.lower() in AUDIO_EXT


def is_subtitle(path):
    return Path(path).suffix.lower() in SUBTITLE_EXT


def apply_dark_titlebar(hwnd):
    if sys.platform != "win32":
        return
    try:
        dwm = ctypes.windll.dwmapi
        fn = dwm.DwmSetWindowAttribute
        fn.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
        fn.restype = ctypes.c_long
        value = ctypes.c_int(1)
        fn(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
    except Exception:
        pass


def reveal_in_file_manager(path):
    target = Path(path)
    if sys.platform == "win32" and target.exists():
        try:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(str(target))])
            return True
        except OSError:
            pass
    folder = target.parent if target.parent.exists() else BASE_DIR
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))


def menu_action(menu, icon_name, text, slot):
    action = menu.addAction(text)
    if icon_name:
        action.setIcon(make_icon(icon_name, ICON_COLOR, 18))
    action.triggered.connect(slot)
    return action


def sub_menu(menu, icon_name, text, registry=None):
    sub = menu.addMenu(text)
    if icon_name:
        sub.setIcon(make_icon(icon_name, ICON_COLOR, 18))
        if registry is not None:
            registry.append((sub.menuAction(), icon_name))
    return sub


class PlaylistDelegate(QStyledItemDelegate):
    """Two-line playlist rows with accurate font metrics and a playing indicator."""

    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme or THEMES["jade"]

    def sizeHint(self, option, index):
        return QtCore.QSize(option.rect.width(), 56)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = QtCore.QRectF(option.rect).adjusted(6, 3, -6, -3)
        playing = bool(index.data(PLAYING_ROLE))
        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)

        if selected or playing:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(self.theme["selection"]))
            painter.drawRoundedRect(rect, 9, 9)
        elif hovered:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(self.theme["panel_hover"]))
            painter.drawRoundedRect(rect, 9, 9)

        if playing:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(self.theme["accent"]))
            painter.drawRoundedRect(
                QtCore.QRectF(rect.left(), rect.top() + 8, 3, rect.height() - 16), 1.5, 1.5
            )
            bars_x = rect.right() - 24
            for offset, height in ((0, 8), (6, 14), (12, 6)):
                painter.drawRoundedRect(
                    QtCore.QRectF(bars_x + offset, rect.center().y() - height / 2, 3, height),
                    1.5,
                    1.5,
                )

        text_left = rect.left() + 14
        right_pad = 34 if playing else 12
        text_width = max(40.0, rect.width() - 14 - right_pad)

        title_font = QtGui.QFont(option.font)
        title_font.setPointSizeF(10.0)
        title_font.setBold(playing)
        painter.setFont(title_font)
        painter.setPen(
            QColor(self.theme["text"]) if (selected or playing) else QColor(self.theme["muted"])
        )
        title = str(index.data(Qt.DisplayRole) or "")
        title_metrics = QtGui.QFontMetricsF(title_font)
        painter.drawText(
            QtCore.QRectF(text_left, rect.top() + 7, text_width, 21),
            Qt.AlignVCenter | Qt.AlignLeft,
            title_metrics.elidedText(title, Qt.ElideMiddle, text_width),
        )

        sub_font = QtGui.QFont(option.font)
        sub_font.setPointSizeF(8.5)
        painter.setFont(sub_font)
        painter.setPen(QColor(self.theme["dim"]))
        subtitle = str(index.data(DIR_ROLE) or "")
        sub_metrics = QtGui.QFontMetricsF(sub_font)
        painter.drawText(
            QtCore.QRectF(text_left, rect.top() + 28, text_width, 16),
            Qt.AlignVCenter | Qt.AlignLeft,
            sub_metrics.elidedText(subtitle, Qt.ElideMiddle, text_width),
        )
        painter.restore()


class PlaylistListWidget(QListWidget):
    """Supports both internal row drag-reorder and external Explorer file drops."""

    externalFilesDropped = Signal(list)
    dragStateChanged = Signal(bool)

    def dragEnterEvent(self, event):
        if event.source() is self:
            super().dragEnterEvent(event)
            return
        if event.mimeData().hasUrls():
            self.dragStateChanged.emit(True)
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.source() is self:
            super().dragMoveEvent(event)
            return
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dragLeaveEvent(self, event):
        self.dragStateChanged.emit(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self.dragStateChanged.emit(False)
        if event.source() is not self and event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            if paths:
                self.externalFilesDropped.emit(paths)
                event.acceptProposedAction()
                return
        super().dropEvent(event)


PATHS = {
    "logo": '<path d="M3 5h18v14H3V5zm2 2v10h14V7H5zm3 1h8v2H8V8zm0 4h8v2H8v-2zm0 4h5v2H8v-2z"/>',
    "play": '<path d="M8 5v14l11-7L8 5z"/>',
    "pause": '<path d="M6 5h4v14H6V5zm8 0h4v14h-4V5z"/>',
    "stop": '<path d="M6 6h12v12H6V6z"/>',
    "previous": '<path d="M6 6h2v12H6V6zm3.5 6l8.5 6V6l-8.5 6z"/>',
    "next": '<path d="M16 6h2v12h-2V6zM6 6l8.5 6L6 18V6z"/>',
    "volume": '<path d="M3 9v6h4l5 5V4L7 9H3zm13.4 3a4.4 4.4 0 0 0-2.4-3.94v7.88A4.4 4.4 0 0 0 16.4 12zm-2.4-8.7v2.06a6.4 6.4 0 0 1 0 13.28v2.06a8.4 8.4 0 0 0 0-17.4z"/>',
    "muted": '<path d="M3 9v6h4l5 5V4L7 9H3zm12.6 3l2.2-2.2-1.4-1.4-2.2 2.2-2.2-2.2-1.4 1.4 2.2 2.2-2.2 2.2 1.4 1.4 2.2-2.2 2.2 2.2 1.4-1.4-2.2-2.2z"/>',
    "fullscreen": '<path d="M4 4h6v2H6v4H4V4zm10 0h6v6h-2V6h-4V4zM4 14h2v4h4v2H4v-6zm14 0h2v6h-6v-2h4v-4z"/>',
    "exit_fullscreen": '<path d="M10 4v2H6v4H4V4h6zm4 0h6v6h-2V6h-4V4zM4 14h2v4h4v2H4v-6zm14 0h2v6h-6v-2h4v-4z"/>',
    "playlist": '<path d="M3 5h18v2H3V5zm0 6h18v2H3v-2zm0 6h12v2H3v-2zm15-1l5 3-5 3v-6z"/>',
    "snapshot": '<path d="M4 7h3.2l1.6-2h6.4l1.6 2H20v12H4V7zm8 2.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9zm0 2a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5z"/>',
    "folder": '<path d="M3 5h6l2 2h10v12H3V5zm2 2v10h14V8h-8.83L9.83 7H5z"/>',
    "open": '<path d="M3 5h6l2 2h10v3h-2V8h-8.83L9.83 7H5v11h6v2H3V5zm9 5l6 4-6 4v-8z"/>',
    "subtitle": '<path d="M3 5h18v2H3V5zm0 4h18v2H3V9zm0 4h12v2H3v-2zm0 4h16v2H3v-2z"/>',
    "settings": '<path d="M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zm0 2a2 2 0 1 1 0 4 2 2 0 0 1 0-4zm-1-8h2l.4 2.3 1.7.7 1.9-1.3 1.4 1.4-1.3 1.9.7 1.7L22 11v2l-2.3.4-.7 1.7 1.3 1.9-1.4 1.4-1.9-1.3-1.7.7L14 20h-2l-.4-2.3-1.7-.7-1.9 1.3-1.4-1.4 1.3-1.9-.7-1.7L4 13v-2l2.3-.4.7-1.7-1.3-1.9 1.4-1.4 1.9 1.3 1.7-.7L11 2z"/>',
    "help": '<path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 2a8 8 0 1 1 0 16 8 8 0 0 1 0-16zm-1 11h2v2h-2v-2zm1-8a3 3 0 0 1 3 3h-2a1 1 0 0 0-2 0v2H9V8a3 3 0 0 1 3-3z"/>',
    "close": '<path d="M6.4 5L5 6.4 10.6 12 5 17.6 6.4 19 12 13.4 17.6 19 19 17.6 13.4 12 19 6.4 17.6 5 12 10.6 6.4 5z"/>',
    "check": '<path d="M9 16.2L4.8 12l-1.4 1.4L9 19 21 7l-1.4-1.4L9 16.2z"/>',
    "shuffle": '<path d="M14 4l5 4-5 4V9h-2.6l-2 2.6-1.6-2.1L10.6 6H14V4zm0 8l5 4-5 4v-3h-3.4l-1.6-2.1 2-2.6H14v-.3zM4 6h3.4l6.8 9H20v3h-5.8L7.4 9H4V6zm0 9h3.4l1.6-2.1 1.6 2.1L9 18H4v-3z"/>',
    "repeat": '<path d="M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4z"/>',
    "repeat_one": '<path d="M7 7h10v3l4-4-4-4v3H5v6h2V7zm10 10H7v-3l-4 4 4 4v-3h12v-6h-2v4zm-6-2h2V9h-2.5L9.5 10v1.2h1.5V15z"/>',
    "info": '<path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 2a8 8 0 1 1 0 16 8 8 0 0 1 0-16zm-1 3h2v2h-2V7zm0 4h2v6h-2v-6z"/>',
    "tune": '<path d="M3 17v2h6v-2H3zM3 5v2h10V5H3zm10 16v-2h8v-2h-8v-2h-2v6h2zM7 9v2H3v2h4v2h2V9H7zm14 4v-2H11v2h10zm-6-4h2V7h4V5h-4V3h-2v6z"/>',
    "link": '<path d="M3.9 12a3.1 3.1 0 0 1 3.1-3.1h4V7H7a5 5 0 0 0 0 10h4v-1.9H7A3.1 3.1 0 0 1 3.9 12zM8 13h8v-2H8v2zm9-6h-4v1.9h4a3.1 3.1 0 0 1 0 6.2h-4V17h4a5 5 0 0 0 0-10z"/>',
    "clock": '<path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm0 2a8 8 0 1 1 0 16 8 8 0 0 1 0-16zm-1 3v6l5 3 .9-1.6-4.4-2.6V7H11z"/>',
    "audio": '<path d="M12 3v10.6A4 4 0 1 0 14 17V7h4V3h-6z"/>',
    "recent": '<path d="M12 4a8 8 0 1 1-7.75 10h-2.1A10 10 0 1 0 12 2v2zm-1 3v6l4.5 2.7.8-1.3L13 12.2V7h-2z"/>',
    "more": '<path d="M6 10a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm6 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4zm6 0a2 2 0 1 0 0 4 2 2 0 0 0 0-4z"/>',
    "aspect": '<path d="M3 5h18v14H3V5zm2 2v10h14V7H5zm2 2h4v2H7V9zm0 4h6v2H7v-2z"/>',
    "step_back": '<path d="M6 5h2v14H6V5zm3.5 7l8.5 6V6l-8.5 6z"/>',
    "step_forward": '<path d="M16 5h2v14h-2V5zM6 6l8.5 6L6 18V6z"/>',
    "trash": '<path d="M9 3h6l1 2h4v2H4V5h4l1-2zM6 8h12l-1 13H7L6 8zm4 2v9h1.6v-9H10zm2.4 0v9H14v-9h-1.6z"/>',
    "add": '<path d="M11 5h2v6h6v2h-6v6h-2v-6H5v-2h6V5z"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18h1.1a2.4 2.4 0 0 0 1.7-4.1 1 1 0 0 1 .7-1.7H18a3 3 0 0 0 3-3c0-5.1-4-9.2-9-9.2zM7.5 12a1.4 1.4 0 1 1 0-2.8 1.4 1.4 0 0 1 0 2.8zm3-4a1.4 1.4 0 1 1 0-2.8 1.4 1.4 0 0 1 0 2.8zm4.2 0a1.4 1.4 0 1 1 0-2.8 1.4 1.4 0 0 1 0 2.8zm3 4a1.4 1.4 0 1 1 0-2.8 1.4 1.4 0 0 1 0 2.8z"/>',
    "sort": '<path d="M4 5h10v2H4V5zm0 6h7v2H4v-2zm0 6h4v2H4v-2zm13-12h2v12h-2V5zm-3 3 4-4 4 4h-3v6h-2V8h-3z"/>',
    "rotate": '<path d="M12 5V2L8 6l4 4V7c3.31 0 6 2.69 6 6 0 2.97-2.16 5.43-5 5.91v2.02c3.95-.49 7-3.85 7-7.93 0-4.42-3.58-8-8-8zm-6 8c0-1.65.67-3.15 1.76-4.24L6.34 7.34A8.014 8.014 0 0 0 4 13c0 4.08 3.05 7.44 7 7.93v-2.02c-2.84-.48-5-2.94-5-5.91z"/>',
    "copy": '<path d="M16 1H4c-1.1 0-2 .9-2 2v14h2V3h12V1zm3 4H8c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h11c1.1 0 2-.9 2-2V7c0-1.1-.9-2-2-2zm0 16H8V7h11v14z"/>',
}


@lru_cache(maxsize=512)
def _cached_icon(name: str, color: str, size: int, dpr_key: int) -> QIcon:
    dpr = max(1.0, dpr_key / 100.0)
    px = max(16, round(size * dpr))
    body = PATHS.get(name, PATHS["play"])
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'fill="{color}">{body}</svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pixmap = QPixmap(px, px)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


def make_icon(name: str, color: str = "#D8E2EF", size: int = 24) -> QIcon:
    """Build a crisp HiDPI-aware QIcon from inline SVG with LRU caching."""
    app = QApplication.instance()
    dpr = app.devicePixelRatio() if app else 1.0
    screen = app.primaryScreen() if app else None
    if screen:
        dpr = max(dpr, screen.devicePixelRatio())
    return _cached_icon(name, color, int(size), round(dpr * 100))


# Direct libmpv client/render ABI (client API 2.x), no python-mpv dependency.
class MpvError(RuntimeError):
    pass


class MpvNode(ctypes.Structure):
    pass


class MpvNodeList(ctypes.Structure):
    pass


class MpvNodeUnion(ctypes.Union):
    _fields_ = [
        ("string", ctypes.c_char_p),
        ("flag", ctypes.c_int),
        ("int64", ctypes.c_int64),
        ("double_", ctypes.c_double),
        ("list_", ctypes.POINTER(MpvNodeList)),
        ("ba", ctypes.c_void_p),
    ]


MpvNode._fields_ = [("u", MpvNodeUnion), ("format", ctypes.c_int)]
MpvNodeList._fields_ = [
    ("num", ctypes.c_int),
    ("values", ctypes.POINTER(MpvNode)),
    ("keys", ctypes.POINTER(ctypes.c_char_p)),
]


def decode_utf8(value):
    return value.decode("utf-8", errors="replace") if value else ""


def decode_node(node):
    kind, u = node.format, node.u
    if kind in (1, 2):
        return decode_utf8(u.string)
    if kind == 3:
        return bool(u.flag)
    if kind == 4:
        return u.int64
    if kind == 5:
        return u.double_
    if kind in (7, 8) and u.list_:
        items = u.list_.contents
        if kind == 7:
            return [decode_node(items.values[i]) for i in range(items.num)]
        return {decode_utf8(items.keys[i]): decode_node(items.values[i]) for i in range(items.num)}
    return None


class MpvEvent(ctypes.Structure):
    _fields_ = [
        ("event_id", ctypes.c_int),
        ("error", ctypes.c_int),
        ("reply_userdata", ctypes.c_uint64),
        ("data", ctypes.c_void_p),
    ]


class MpvEventProperty(ctypes.Structure):
    _fields_ = [("name", ctypes.c_char_p), ("format", ctypes.c_int), ("data", ctypes.c_void_p)]


class MpvStartFile(ctypes.Structure):
    _fields_ = [("playlist_entry_id", ctypes.c_int64)]


class MpvEndFile(ctypes.Structure):
    _fields_ = [
        ("reason", ctypes.c_int),
        ("error", ctypes.c_int),
        ("playlist_entry_id", ctypes.c_int64),
        ("playlist_insert_id", ctypes.c_int64),
        ("playlist_insert_num_entries", ctypes.c_int),
    ]


class RenderParam(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("data", ctypes.c_void_p)]


GLGetProc = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)
RenderUpdate = ctypes.CFUNCTYPE(None, ctypes.c_void_p)
WakeupCallback = ctypes.CFUNCTYPE(None, ctypes.c_void_p)


class GLInitParams(ctypes.Structure):
    _fields_ = [
        ("get_proc_address", GLGetProc),
        ("get_proc_address_ctx", ctypes.c_void_p),
        ("extra_exts", ctypes.c_char_p),
    ]


class GLFBO(ctypes.Structure):
    _fields_ = [
        ("fbo", ctypes.c_int),
        ("w", ctypes.c_int),
        ("h", ctypes.c_int),
        ("internal_format", ctypes.c_int),
    ]


def render_params(*pairs):
    return (RenderParam * (len(pairs) + 1))(
        *[RenderParam(k, ctypes.cast(v, ctypes.c_void_p)) for k, v in pairs],
        RenderParam(0, None),
    )


class DirectMpv:
    # Avoid observing estimated-frame-fps on every frame; query it on-demand instead.
    PROPERTIES = (
        "duration", "time-pos", "pause", "idle-active", "seekable", "paused-for-cache",
        "width", "height", "container-fps", "video-format", "audio-format",
        "track-list", "aid", "sid", "speed", "mute", "volume", "hwdec-current",
        "brightness", "contrast", "saturation", "gamma", "video-rotate",
        "path", "media-title", "mpv-version",
    )
    FILE_PROPERTIES = (
        "duration", "time-pos", "seekable", "paused-for-cache", "width", "height",
        "container-fps", "estimated-frame-fps", "video-format", "audio-format",
        "track-list", "aid", "sid", "path", "media-title", "hwdec-current",
    )

    def __init__(self, options, wakeup_handler=None):
        self.dll_dir = None
        self.handle = None
        self.cache = {}
        self.callbacks = {}
        self.property_requests = {}
        self.serial = 1000
        self._wakeup_cb = None
        self._has_wakeup_api = False

        dll_path = BASE_DIR / "libmpv-2.dll"
        if not dll_path.is_file():
            raise MpvError(f"未找到 DLL：\n{dll_path}\n请将 libmpv-2.dll 放在本程序旁边。")
        if sys.platform != "win32":
            raise MpvError("此版本使用 Windows DLL，请在 Windows 下运行。")
        try:
            if hasattr(os, "add_dll_directory"):
                self.dll_dir = os.add_dll_directory(str(BASE_DIR))
            self.dll = ctypes.CDLL(str(dll_path))
            self._bind()
            version = self.dll.mpv_client_api_version()
            if version >> 16 != 2:
                raise MpvError(f"不支持的 libmpv client API：{version >> 16}.{version & 65535}（需要 2.x）")
            self.handle = self.dll.mpv_create()
            if not self.handle:
                raise MpvError("mpv_create 返回空指针")
            for name, value in options.items():
                self.check(
                    self.dll.mpv_set_option_string(
                        self.handle, name.encode("utf-8"), str(value).encode("utf-8")
                    ),
                    f"设置 {name}",
                )
            self.check(self.dll.mpv_initialize(self.handle), "初始化 libmpv")
            for i, name in enumerate(self.PROPERTIES, 1):
                self.check(
                    self.dll.mpv_observe_property(self.handle, i, name.encode("utf-8"), 6),
                    f"监听 {name}",
                )
            if wakeup_handler is not None and self._has_wakeup_api:
                @WakeupCallback
                def _on_wakeup(_opaque):
                    try:
                        wakeup_handler()
                    except RuntimeError:
                        pass

                self._wakeup_cb = _on_wakeup
                self.dll.mpv_set_wakeup_callback(self.handle, _on_wakeup, None)
        except Exception as exc:
            self.close()
            raise MpvError(f"{exc}\n请确认 DLL 与 Python 的位数相同，且 DLL 依赖完整。") from exc

    def _bind(self):
        P, I, U, S = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint64, ctypes.c_char_p
        signatures = {
            "mpv_client_api_version": (ctypes.c_ulong, []),
            "mpv_create": (P, []),
            "mpv_initialize": (I, [P]),
            "mpv_set_option_string": (I, [P, S, S]),
            "mpv_observe_property": (I, [P, U, S, I]),
            "mpv_command_async": (I, [P, U, ctypes.POINTER(S)]),
            "mpv_get_property_async": (I, [P, U, S, I]),
            "mpv_wait_event": (ctypes.POINTER(MpvEvent), [P, ctypes.c_double]),
            "mpv_error_string": (S, [I]),
            "mpv_terminate_destroy": (None, [P]),
            "mpv_render_context_create": (I, [ctypes.POINTER(P), P, ctypes.POINTER(RenderParam)]),
            "mpv_render_context_set_update_callback": (None, [P, RenderUpdate, P]),
            "mpv_render_context_update": (U, [P]),
            "mpv_render_context_render": (I, [P, ctypes.POINTER(RenderParam)]),
            "mpv_render_context_free": (None, [P]),
        }
        for name, (ret, args) in signatures.items():
            fn = getattr(self.dll, name)
            fn.restype, fn.argtypes = ret, args
        if hasattr(self.dll, "mpv_set_wakeup_callback"):
            fn = self.dll.mpv_set_wakeup_callback
            fn.restype, fn.argtypes = None, [P, WakeupCallback, P]
            self._has_wakeup_api = True

    def error(self, code):
        return decode_utf8(self.dll.mpv_error_string(code)) + f" ({code})"

    def check(self, code, label):
        if code < 0:
            raise MpvError(f"{label}：{self.error(code)}")

    def get(self, name, default=None):
        value = self.cache.get(name.replace("_", "-"))
        return default if value is None else value

    def request_property(self, name):
        if not self.handle:
            return
        prop = name.replace("_", "-")
        self.serial += 1
        tag = self.serial
        if self.dll.mpv_get_property_async(self.handle, tag, prop.encode("utf-8"), 6) >= 0:
            self.property_requests[tag] = prop

    def clear_file_properties(self):
        self.property_requests.clear()
        for name in self.FILE_PROPERTIES:
            self.cache.pop(name, None)

    def refresh_file_properties(self):
        for name in self.FILE_PROPERTIES:
            self.request_property(name)

    def command(self, *args, callback=None, quiet=False):
        if not self.handle:
            raise MpvError("播放器内核已关闭")
        self.serial += 1
        tag = self.serial
        values = [str(arg).encode("utf-8") for arg in args]
        array = (ctypes.c_char_p * (len(values) + 1))(*values, None)
        self.check(self.dll.mpv_command_async(self.handle, tag, array), str(args[0]))
        self.callbacks[tag] = (callback, str(args[0]), quiet)
        return tag

    def set(self, name, value, callback=None, quiet=False):
        name = name.replace("_", "-")
        text = "yes" if value is True else "no" if value is False else str(value)
        self.command("set", name, text, callback=callback, quiet=quiet)

    def __getattr__(self, name):
        norm = name.replace("_", "-")
        if norm in self.PROPERTIES or norm in self.FILE_PROPERTIES:
            return self.get(name)
        raise AttributeError(name)

    def __setattr__(self, name, value):
        if name.replace("_", "-") in self.PROPERTIES or name in ("hwdec", "video_aspect_override"):
            self.set(name, value)
        else:
            object.__setattr__(self, name, value)

    def sub_add(self, path):
        self.command("sub-add", path, "select")

    def poll(self, listener):
        """Drain pending libmpv events. Returns True if more events may remain."""
        batch_limit = 512
        for idx in range(batch_limit):
            if not self.handle:
                return False
            ev = self.dll.mpv_wait_event(self.handle, 0).contents
            kind = ev.event_id
            if kind == 0:
                return False
            if kind == 3 and ev.reply_userdata not in self.property_requests:
                continue
            if kind in (3, 22) and ev.data:
                if kind == 3:
                    self.property_requests.pop(ev.reply_userdata, None)
                    if ev.error < 0:
                        continue
                prop = ctypes.cast(ev.data, ctypes.POINTER(MpvEventProperty)).contents
                name = decode_utf8(prop.name)
                value = (
                    decode_node(ctypes.cast(prop.data, ctypes.POINTER(MpvNode)).contents)
                    if prop.format == 6 and prop.data
                    else None
                )
                self.cache[name] = value
                listener("property", name, value)
            elif kind == 5:  # COMMAND_REPLY
                callback, label, quiet = self.callbacks.pop(ev.reply_userdata, (None, "", True))
                error = self.error(ev.error) if ev.error < 0 else None
                if callback:
                    callback(error)
                elif error and not quiet:
                    listener("command-error", label, error)
            elif kind == 6 and ev.data:
                entry = ctypes.cast(ev.data, ctypes.POINTER(MpvStartFile)).contents.playlist_entry_id
                listener("start", entry)
            elif kind == 7 and ev.data:
                end = ctypes.cast(ev.data, ctypes.POINTER(MpvEndFile)).contents
                listener(
                    "end",
                    end.playlist_entry_id,
                    end.reason,
                    self.error(end.error) if end.error < 0 else "",
                )
            elif kind == 8:
                listener("loaded")
            elif kind == 1:
                listener("shutdown")
            elif kind == 24:
                # Non-fatal event queue overflow (e.g. during modal Win32 dialog/resize loop)
                self.refresh_file_properties()
                listener("overflow")
            if idx == batch_limit - 1:
                return True
        return False

    def close(self):
        if self.handle:
            handle, self.handle = self.handle, None
            if self._has_wakeup_api and self._wakeup_cb is not None:
                try:
                    self.dll.mpv_set_wakeup_callback(handle, WakeupCallback(), None)
                except Exception:
                    pass
            self._wakeup_cb = None
            self.dll.mpv_terminate_destroy(handle)
        if self.dll_dir:
            self.dll_dir.close()
            self.dll_dir = None
        self.callbacks.clear()
        self.property_requests.clear()


class JumpSlider(QSlider):
    """Click/drag seek slider with hover timestamp preview and A-B loop range markers."""

    def __init__(self, orientation=Qt.Horizontal, parent=None):
        super().__init__(orientation, parent)
        self.setMouseTracking(True)
        self._duration = 0.0
        self._ab_a = None
        self._ab_b = None
        self._marker_color = QColor("#39C9A9")
        self._last_hover_text = ""

    def set_media_state(self, duration, ab_a=None, ab_b=None, accent_hex=None):
        changed = (
            self._ab_a != ab_a
            or self._ab_b != ab_b
            or (accent_hex and self._marker_color.name().lower() != accent_hex.lower())
        )
        self._duration = max(0.0, float(duration or 0.0))
        self._ab_a = ab_a
        self._ab_b = ab_b
        if accent_hex:
            self._marker_color = QColor(accent_hex)
        if changed:
            self.update()

    def _groove_span(self):
        opt = QtWidgets.QStyleOptionSlider()
        self.initStyleOption(opt)
        handle = self.style().subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderHandle, self)
        groove = self.style().subControlRect(QStyle.CC_Slider, opt, QStyle.SC_SliderGroove, self)
        span = max(1, groove.width() - handle.width())
        start_x = groove.x() + handle.width() // 2
        return opt, groove, start_x, span

    def _value_at_x(self, x_pos):
        opt, _groove, start_x, span = self._groove_span()
        rel = int(x_pos) - start_x
        return QStyle.sliderValueFromPosition(
            self.minimum(), self.maximum(), rel, span, opt.upsideDown
        )

    def _jump(self, event):
        self.setSliderPosition(self._value_at_x(event.position().x()))

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.isEnabled():
            self.setSliderDown(True)
            self._jump(event)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.isSliderDown():
            self._jump(event)
            event.accept()
        else:
            super().mouseMoveEvent(event)
        if self.isEnabled() and self._duration > 0 and self.maximum() > 0:
            val = self._value_at_x(event.position().x())
            sec = val / self.maximum() * self._duration
            tip = fmt_time(sec)
            if tip != self._last_hover_text:
                self._last_hover_text = tip
                QToolTip.showText(event.globalPosition().toPoint(), tip, self, self.rect(), 1200)

    def leaveEvent(self, event):
        self._last_hover_text = ""
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.isSliderDown():
            self._jump(event)
            self.setSliderDown(False)
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        event.ignore()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._duration <= 0 or (self._ab_a is None and self._ab_b is None):
            return
        _opt, groove, start_x, span = self._groove_span()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        def x_for_sec(sec):
            ratio = max(0.0, min(1.0, float(sec) / self._duration))
            return start_x + ratio * span

        cy = groove.center().y()
        if self._ab_a is not None and self._ab_b is not None:
            xa = x_for_sec(self._ab_a)
            xb = x_for_sec(self._ab_b)
            fill = QColor(self._marker_color)
            fill.setAlpha(115)
            painter.setPen(Qt.NoPen)
            painter.setBrush(fill)
            painter.drawRoundedRect(QtCore.QRectF(xa, cy - 3, max(2.0, xb - xa), 6), 2, 2)

        pin_color = QColor("#FFD166")
        painter.setPen(Qt.NoPen)
        painter.setBrush(pin_color)
        for pt in (self._ab_a, self._ab_b):
            if pt is not None:
                xp = x_for_sec(pt)
                painter.drawRoundedRect(QtCore.QRectF(xp - 1.5, cy - 7, 3.0, 14.0), 1.5, 1.5)
        painter.end()


class InteractiveSurfaceMixin:
    """Shared mouse, wheel, and file-drop interactions without double-click release bugs."""

    def _init_interactive_surface(self):
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self.clicked.emit)
        self._wheel_remainder = 0
        self._left_pressed = False

    def cancel_pending_click(self):
        self._click_timer.stop()
        self._left_pressed = False

    def mousePressEvent(self, event):
        self.activity.emit()
        self.setFocus(Qt.MouseFocusReason)
        if event.button() == Qt.LeftButton:
            self._left_pressed = True
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self._left_pressed:
                self._left_pressed = False
                self._click_timer.start(QApplication.styleHints().mouseDoubleClickInterval())
        event.accept()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._click_timer.stop()
            self._left_pressed = False
            self.doubleClicked.emit()
        event.accept()

    def wheelEvent(self, event):
        self._wheel_remainder += event.angleDelta().y()
        steps = int(self._wheel_remainder / 120)
        if steps:
            self._wheel_remainder -= steps * 120
            self.wheelScrolled.emit(steps)
        self.activity.emit()
        event.accept()

    def mouseMoveEvent(self, event):
        self.activity.emit()
        event.accept()

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            self.dragStateChanged.emit(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.dragStateChanged.emit(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self.dragStateChanged.emit(False)
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self.filesDropped.emit(paths)
            event.acceptProposedAction()


class AudioDeckWidget(InteractiveSurfaceMixin, QWidget):
    """Dedicated audio-only view so music files never appear as a dead black screen."""

    doubleClicked = Signal()
    clicked = Signal()
    wheelScrolled = Signal(int)
    activity = Signal()
    filesDropped = Signal(list)
    dragStateChanged = Signal(bool)

    def __init__(self, theme, parent=None):
        super().__init__(parent)
        self.setObjectName("audioState")
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self._init_interactive_surface()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 32, 40, 32)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignCenter)

        self.badge = QLabel()
        self.badge.setObjectName("audioBadge")
        self.badge.setFixedSize(92, 92)
        self.badge.setAlignment(Qt.AlignCenter)

        self.title_label = QLabel("音频播放中")
        self.title_label.setObjectName("audioTitle")
        self.title_label.setAlignment(Qt.AlignCenter)
        self.title_label.setWordWrap(True)
        self.title_label.setMaximumWidth(580)

        self.meta_label = QLabel("纯音频流")
        self.meta_label.setObjectName("audioMeta")
        self.meta_label.setAlignment(Qt.AlignCenter)

        self.hint_label = QLabel("单击暂停/播放 · 双击切换全屏 · 滚轮调节音量")
        self.hint_label.setObjectName("hint")
        self.hint_label.setAlignment(Qt.AlignCenter)

        layout.addStretch(1)
        layout.addWidget(self.badge, 0, Qt.AlignCenter)
        layout.addSpacing(4)
        layout.addWidget(self.title_label, 0, Qt.AlignCenter)
        layout.addWidget(self.meta_label, 0, Qt.AlignCenter)
        layout.addSpacing(4)
        layout.addWidget(self.hint_label, 0, Qt.AlignCenter)
        layout.addStretch(1)
        self.apply_theme(theme)

    def apply_theme(self, theme):
        self.badge.setPixmap(make_icon("audio", theme["accent"], 44).pixmap(44, 44))

    def set_track_info(self, title, meta):
        self.title_label.setText(title or "音频播放中")
        self.meta_label.setText(meta or "纯音频媒体")


class VideoPane(InteractiveSurfaceMixin, QOpenGLWidget):
    doubleClicked = Signal()
    clicked = Signal()
    wheelScrolled = Signal(int)
    activity = Signal()
    filesDropped = Signal(list)
    dragStateChanged = Signal(bool)
    rendererReady = Signal()
    rendererError = Signal(str)
    redrawRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("videoPane")
        self.setMouseTracking(True)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self._init_interactive_surface()
        self.core = None
        self.renderer = None
        self._proc_cb = None
        self._update_cb = None
        self._last_context = None
        self._failed = False
        self.redrawRequested.connect(self._redraw, Qt.QueuedConnection)

    def prepare(self, core):
        self.core = core
        self._failed = False
        if self.isValid() and self.context():
            self.makeCurrent()
            try:
                self._create_renderer()
            finally:
                self.doneCurrent()
        self.update()

    def initializeGL(self):
        ctx = self.context()
        if ctx is not self._last_context:
            ctx.aboutToBeDestroyed.connect(self.release_renderer, Qt.DirectConnection)
            self._last_context = ctx
        if self.core:
            self._create_renderer()

    def _create_renderer(self):
        if self.renderer or self._failed or not self.core or not self.core.handle:
            return
        try:
            ctx = self.context()
            gl = ctypes.WinDLL("opengl32.dll") if sys.platform == "win32" else None
            if gl:
                gl.wglGetProcAddress.argtypes = [ctypes.c_char_p]
                gl.wglGetProcAddress.restype = ctypes.c_void_p
                kernel = ctypes.WinDLL("kernel32.dll")
                kernel.GetProcAddress.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
                kernel.GetProcAddress.restype = ctypes.c_void_p

            @GLGetProc
            def get_proc(_opaque, name):
                try:
                    address = ctx.getProcAddress(QtCore.QByteArray(name))
                    if address:
                        address = int(address)
                        if address not in (0, 1, 2, 3, ctypes.c_void_p(-1).value):
                            return address
                except Exception:
                    pass
                if gl:
                    address = gl.wglGetProcAddress(name)
                    if address not in (None, 0, 1, 2, 3, ctypes.c_void_p(-1).value):
                        return address
                    return kernel.GetProcAddress(gl._handle, name)
                return None

            @RenderUpdate
            def update(_opaque):
                try:
                    self.redrawRequested.emit()
                except RuntimeError:
                    pass

            self._proc_cb, self._update_cb = get_proc, update
            init = GLInitParams(get_proc, None, None)
            params = render_params((1, ctypes.c_char_p(b"opengl")), (2, ctypes.byref(init)))
            handle = ctypes.c_void_p()
            self.core.check(
                self.core.dll.mpv_render_context_create(
                    ctypes.byref(handle), self.core.handle, params
                ),
                "创建 OpenGL 渲染器",
            )
            self.renderer = handle
            self.core.dll.mpv_render_context_set_update_callback(handle, update, None)
            self.rendererReady.emit()
        except Exception as exc:
            self._failed = True
            self.rendererError.emit(str(exc))

    def _redraw(self):
        if not (self.renderer and self.core):
            return
        flags = self.core.dll.mpv_render_context_update(self.renderer)
        if not (flags & 1):  # MPV_RENDER_UPDATE_FRAME
            return
        if (self.window().isMinimized() or not self.isVisible()) and self.isValid():
            self.makeCurrent()
            try:
                skip = ctypes.c_int(1)
                self.core.dll.mpv_render_context_render(
                    self.renderer, render_params((13, ctypes.byref(skip)))
                )
            finally:
                self.doneCurrent()
        else:
            self.update()

    def paintGL(self):
        if not self.renderer or not self.core:
            functions = self.context().functions()
            functions.glClearColor(0, 0, 0, 1)
            functions.glClear(0x4000)
            return
        ratio = self.devicePixelRatioF()
        fbo = GLFBO(
            self.defaultFramebufferObject(),
            max(1, round(self.width() * ratio)),
            max(1, round(self.height() * ratio)),
            0,
        )
        flip = ctypes.c_int(1)
        params = render_params((3, ctypes.byref(fbo)), (4, ctypes.byref(flip)))
        result = self.core.dll.mpv_render_context_render(self.renderer, params)
        if result < 0 and not self._failed:
            self._failed = True
            self.rendererError.emit(self.core.error(result))

    def release_renderer(self):
        if not self.renderer:
            return
        self.makeCurrent()
        try:
            handle, self.renderer = self.renderer, None
            if self.core and self.core.dll:
                self.core.dll.mpv_render_context_set_update_callback(handle, RenderUpdate(), None)
                self.core.dll.mpv_render_context_free(handle)
            self._update_cb = self._proc_cb = None
        finally:
            self.doneCurrent()

    def set_radius(self, radius):
        pass


class PlayerWindow(QMainWindow):
    mpvWakeup = Signal()

    LOOP_LABELS = {"off": "关闭循环", "list": "列表循环", "one": "单曲循环"}
    LOOP_CYCLE = ("off", "list", "one")

    def __init__(self):
        super().__init__()
        self.setWindowTitle("光影影音")
        self.resize(1220, 770)
        self.setMinimumSize(880, 560)
        self.setAcceptDrops(True)

        self.settings = self._load_settings()
        self._theme_icon_actions = []
        self._apply_theme(self.settings.get("theme", "jade"), persist=False)
        if self.settings.get("always_on_top", False):
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)

        self.mpv_player = None
        self._phase = "idle"
        self._pending_request = None
        self._request_subs = []
        self._entry_id = None
        self._load_ack = False
        self._stop_ack = False
        self._end_seen = False
        self._closing = False
        self._desired_pause = False
        self._last_position = None
        self._last_duration = None
        self._last_saved_pos = None
        self._resume_wait = None
        self._settings_error = False
        self._shuffle_seen = set()
        self._shuffle_history = []
        self._fullscreen_was_max = False
        self._renderer_deadline = 0.0
        self._stop_deadline = 0.0
        self._stop_sent = False
        self._generation = 0
        self._shuffle_back = False
        self._ab_a = None
        self._ab_b = None
        self._ab_last_seek = 0.0
        self._video_rotation = 0
        self._mirror_enabled = False

        self.playlist_paths = []
        self.current_index = -1
        self.current_path = None
        self._loaded = False
        self._pending_subs = []
        self._seeking = False
        self._play_icon_state = None
        self._volume_icon_state = None
        self._tick_counter = 0
        self._last_badge = ""
        self._drag_active = False

        self.loop_mode = self.settings.get("loop_mode", "off")
        self.shuffle_enabled = bool(self.settings.get("shuffle", False))
        self.show_remaining_time = bool(self.settings.get("show_remaining_time", False))
        self.last_dir = self.settings.get("last_dir", "")

        self.mpvWakeup.connect(self._poll_mpv, Qt.QueuedConnection)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(lambda: self.toast_label.setText(""))
        self._auto_hide_timer = QTimer(self)
        self._auto_hide_timer.setSingleShot(True)
        self._auto_hide_timer.timeout.connect(self._hide_controls)

        self._build_ui()
        self._restore_window_layout()
        self._refresh_theme_icons()
        self._connect_signals()
        self._install_shortcuts()
        self._restore_playlist()
        self._rebuild_recent_menu()
        self._rebuild_empty_state()

        self.tick_timer = QTimer(self)
        self.tick_timer.setInterval(200)
        self.tick_timer.timeout.connect(self._on_tick)
        self.tick_timer.start()

        # Fallback safety timer at low frequency (primary wakeup is event-driven via mpvWakeup)
        self._event_timer = QTimer(self)
        self._event_timer.setInterval(250)
        self._event_timer.timeout.connect(self._poll_mpv)
        self._event_timer.start()

        self._save_timer = QTimer(self)
        self._save_timer.setInterval(15000)
        self._save_timer.timeout.connect(lambda: self._save_position(flush=False))
        self._save_timer.start()

        self._settings_timer = QTimer(self)
        self._settings_timer.setSingleShot(True)
        self._settings_timer.setInterval(500)
        self._settings_timer.timeout.connect(self._save_settings)

        QApplication.instance().installEventFilter(self)
        self._update_play_button(True)
        self._update_loop_ui()
        self._update_shuffle_ui()
        self._update_ab_ui()
        self.progress.setEnabled(False)
        self._update_actions()
        self._update_volume_button(0 if self.settings.get("mute") else self.settings["volume"])
        self.speed_btn.setText(f"{self.settings['speed']:g}x")

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        self.root = QWidget()
        self.root.setObjectName("root")
        self.setCentralWidget(self.root)
        outer = QVBoxLayout(self.root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.header = self._build_header()
        outer.addWidget(self.header)

        self.body = QWidget()
        self.body.setObjectName("body")
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(0)

        self.splitter = QSplitter(Qt.Horizontal)
        self.video_card = self._build_video_card()
        self.playlist_card = self._build_playlist_card()
        self.splitter.addWidget(self.video_card)
        self.splitter.addWidget(self.playlist_card)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes([920, 300])
        self.splitter.setHandleWidth(1)
        self.splitter.setCollapsible(0, False)
        self.splitter.setCollapsible(1, False)
        self.splitter.splitterMoved.connect(lambda *_: self._schedule_layout_save())
        self.body_layout.addWidget(self.splitter, 1)

        self.control_card = self._build_control_card()
        self.body_layout.addWidget(self.control_card)
        outer.addWidget(self.body, 1)

        if self.settings.get("playlist_visible", True) is False:
            self.playlist_card.setVisible(False)

    def _build_header(self):
        header = QWidget()
        header.setObjectName("header")
        header.setFixedHeight(58)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(10)

        logo = QLabel()
        self.logo_label = logo
        logo.setObjectName("logoBox")
        logo.setFixedSize(34, 34)
        logo.setAlignment(Qt.AlignCenter)
        logo.setPixmap(make_icon("logo", self._theme["on_accent"], 20).pixmap(20, 20))

        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("光影影音")
        title.setObjectName("appTitle")
        sub = QLabel("本地高清播放")
        sub.setObjectName("appSub")
        titles.addWidget(title)
        titles.addWidget(sub)

        layout.addWidget(logo)
        layout.addLayout(titles)
        layout.addSpacing(14)

        self.menu_bar = QMenuBar(header)
        self.menu_bar.setObjectName("menuBar")
        self._build_menus()
        layout.addWidget(self.menu_bar)
        layout.addStretch(1)

        self.toast_label = QLabel()
        self.toast_label.setObjectName("toast")
        self.toast_label.setTextFormat(Qt.PlainText)
        self.toast_label.setMaximumWidth(290)
        layout.addWidget(self.toast_label)
        layout.addSpacing(6)

        btn_open = QPushButton("打开文件")
        btn_open.setObjectName("primary")
        btn_open.setFocusPolicy(Qt.NoFocus)
        btn_open.clicked.connect(lambda: self.open_file_dialog())
        btn_folder = QPushButton("打开文件夹")
        btn_folder.setObjectName("ghost")
        btn_folder.setFocusPolicy(Qt.NoFocus)
        btn_folder.clicked.connect(self.open_folder_dialog)
        btn_url = QPushButton("打开链接")
        btn_url.setObjectName("ghost")
        btn_url.setFocusPolicy(Qt.NoFocus)
        btn_url.clicked.connect(self.open_url_dialog)
        layout.addWidget(btn_open)
        layout.addWidget(btn_folder)
        layout.addWidget(btn_url)
        return header

    def _build_video_card(self):
        card = QWidget()
        card.setObjectName("videoCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)

        self.stack = QStackedWidget()
        self.empty_state = self._build_empty_state()
        self.audio_state = AudioDeckWidget(self._theme)
        self.video_pane = VideoPane()

        for surface in (self.video_pane, self.audio_state):
            surface.doubleClicked.connect(self.toggle_fullscreen)
            surface.clicked.connect(self.toggle_play_pause)
            surface.wheelScrolled.connect(lambda delta: self.change_volume(5 * delta))
            surface.activity.connect(self._on_activity)
            surface.filesDropped.connect(self._handle_dropped_paths)
            surface.dragStateChanged.connect(self._set_drag_active)
            surface.customContextMenuRequested.connect(
                lambda point, s=surface: self._show_video_context_menu(s.mapToGlobal(point))
            )

        self.video_pane.rendererReady.connect(self._renderer_ready, Qt.QueuedConnection)
        self.video_pane.rendererError.connect(self._renderer_error, Qt.QueuedConnection)

        self.stack.addWidget(self.empty_state)
        self.stack.addWidget(self.audio_state)
        self.stack.addWidget(self.video_pane)
        self.stack.setCurrentWidget(self.empty_state)
        layout.addWidget(self.stack)
        return card

    def _build_empty_state(self):
        widget = QWidget()
        widget.setObjectName("emptyState")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignCenter)

        icon = QLabel()
        self.empty_icon_label = icon
        icon.setAlignment(Qt.AlignCenter)
        icon.setPixmap(make_icon("logo", self._theme["dim"], 76).pixmap(76, 76))

        main_label = QLabel("把视频或音频拖到这里开始播放")
        main_label.setObjectName("bigHint")
        main_label.setAlignment(Qt.AlignCenter)

        hint = QLabel("支持 MP4 / MKV / AVI / MOV / FLAC / MP3 等常见格式 · 自动硬解 · 模糊匹配外挂字幕")
        hint.setObjectName("hint")
        hint.setAlignment(Qt.AlignCenter)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.setAlignment(Qt.AlignCenter)
        b1 = QPushButton("选择媒体文件")
        b1.setObjectName("primary")
        b1.setFocusPolicy(Qt.NoFocus)
        b1.clicked.connect(lambda: self.open_file_dialog())
        b2 = QPushButton("选择文件夹")
        b2.setObjectName("ghost")
        b2.setFocusPolicy(Qt.NoFocus)
        b2.clicked.connect(self.open_folder_dialog)
        b3 = QPushButton("打开网络链接")
        b3.setObjectName("ghost")
        b3.setFocusPolicy(Qt.NoFocus)
        b3.clicked.connect(self.open_url_dialog)
        buttons.addWidget(b1)
        buttons.addWidget(b2)
        buttons.addWidget(b3)

        self.recent_title = QLabel("最近播放")
        self.recent_title.setObjectName("recentTitle")
        self.recent_title.setAlignment(Qt.AlignCenter)
        self.recent_box = QVBoxLayout()
        self.recent_box.setSpacing(2)
        self.recent_box.setAlignment(Qt.AlignCenter)

        layout.addStretch(1)
        layout.addWidget(icon)
        layout.addWidget(main_label)
        layout.addWidget(hint)
        layout.addSpacing(6)
        layout.addLayout(buttons)
        layout.addSpacing(10)
        layout.addWidget(self.recent_title)
        layout.addLayout(self.recent_box)
        layout.addStretch(1)
        return widget

    def _build_playlist_card(self):
        card = QWidget()
        card.setObjectName("playlistCard")
        card.setMinimumWidth(285)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 14, 14)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(6)
        title = QLabel("播放列表")
        title.setObjectName("sectionTitle")
        self.playlist_count = QLabel("0 个文件")
        self.playlist_count.setObjectName("hint")
        head.addWidget(title)
        head.addWidget(self.playlist_count)
        head.addStretch(1)

        add_btn = self._icon_button("add", "添加文件到播放列表")
        add_btn.clicked.connect(lambda: self.open_file_dialog(play=False))
        tools_btn = self._icon_button("more", "播放列表工具：排序、同目录导入、清理失效项")
        self.playlist_tools_btn = tools_btn
        tools_btn.clicked.connect(self._show_playlist_tools_menu)
        clear_btn = self._icon_button("trash", "清空列表")
        clear_btn.clicked.connect(self.clear_playlist)
        head.addWidget(add_btn)
        head.addWidget(tools_btn)
        head.addWidget(clear_btn)
        layout.addLayout(head)

        self.playlist_search = QLineEdit()
        self.playlist_search.setObjectName("playlistSearch")
        self.playlist_search.setPlaceholderText("搜索名称或路径…  Ctrl+F（Esc 清空）")
        self.playlist_search.setClearButtonEnabled(True)
        self.playlist_search.setFixedHeight(35)
        self.playlist_search.setToolTip("筛选播放列表；按 Esc 或点击清除按钮恢复全部")
        self.playlist_search.textChanged.connect(self._filter_playlist)
        layout.addWidget(self.playlist_search)

        self.playlist_widget = PlaylistListWidget()
        self.playlist_widget.setObjectName("playlist")
        self.playlist_widget.setSelectionMode(QAbstractItemView.SingleSelection)
        self.playlist_widget.setItemDelegate(PlaylistDelegate(self.playlist_widget, self._theme))
        self.playlist_widget.setDragEnabled(True)
        self.playlist_widget.setAcceptDrops(True)
        self.playlist_widget.setDropIndicatorShown(True)
        self.playlist_widget.setDragDropMode(QAbstractItemView.InternalMove)
        self.playlist_widget.setDefaultDropAction(Qt.MoveAction)
        self.playlist_widget.setDragDropOverwriteMode(False)
        self.playlist_widget.model().rowsMoved.connect(
            lambda *_: QTimer.singleShot(0, self._sync_playlist_order)
        )
        self.playlist_widget.externalFilesDropped.connect(self._handle_playlist_dropped_paths)
        self.playlist_widget.dragStateChanged.connect(self._set_drag_active)
        self.playlist_widget.setMouseTracking(True)
        self.playlist_widget.setContextMenuPolicy(Qt.CustomContextMenu)
        self.playlist_widget.setFocusPolicy(Qt.StrongFocus)
        self.playlist_widget.setToolTip(
            "双击或回车播放 · 拖动调整顺序 · 支持直接拖入外部文件 · 右键更多操作 · Delete 移除"
        )
        layout.addWidget(self.playlist_widget, 1)
        return card

    def _build_control_card(self):
        card = QWidget()
        card.setObjectName("controlCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(10)
        self.time_cur = QLabel("00:00")
        self.time_cur.setObjectName("timeLabel")
        self.time_cur.setMinimumWidth(68)
        self.progress = JumpSlider(Qt.Horizontal)
        self.progress.setRange(0, 10000)
        self.progress.setSingleStep(10)
        self.progress.setPageStep(50)
        self.progress.setFocusPolicy(Qt.NoFocus)
        self.progress.setToolTip("点击或拖动跳转播放位置（悬停可预览时间点）")

        self.time_total = QPushButton("00:00")
        self.time_total.setObjectName("timeToggle")
        self.time_total.setMinimumWidth(72)
        self.time_total.setCursor(Qt.PointingHandCursor)
        self.time_total.setFocusPolicy(Qt.NoFocus)
        self.time_total.setToolTip("点击切换显示「总时长 / 剩余时长」")
        self.time_total.clicked.connect(self._toggle_remaining_time)

        row1.addWidget(self.time_cur)
        row1.addWidget(self.progress, 1)
        row1.addWidget(self.time_total)

        row2 = QHBoxLayout()
        row2.setSpacing(6)
        self.prev_btn = self._icon_button("previous", "上一个 (P)")
        self.play_btn = self._icon_button("play", "播放 / 暂停 (空格)", size=44, name="playButton")
        self.next_btn = self._icon_button("next", "下一个 (N)")
        self.stop_btn = self._icon_button("stop", "停止")
        for button in (self.prev_btn, self.play_btn, self.next_btn, self.stop_btn):
            row2.addWidget(button)

        row2.addSpacing(10)
        info_box = QVBoxLayout()
        info_box.setSpacing(1)
        self.name_label = QLabel("未打开文件")
        self.name_label.setObjectName("nowTitle")
        self.name_label.setTextFormat(Qt.PlainText)
        self.name_label.setSizePolicy(
            QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred
        )
        self.info_label = QLabel("拖入媒体或点击右上角「打开文件」")
        self.info_label.setObjectName("nowInfo")
        self.info_label.setTextFormat(Qt.PlainText)
        self.info_label.setSizePolicy(
            QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred
        )
        info_box.addWidget(self.name_label)
        info_box.addWidget(self.info_label)
        row2.addLayout(info_box, 1)

        self.ab_chip = QPushButton("A-B")
        self.ab_chip.setObjectName("abChip")
        self.ab_chip.setFocusPolicy(Qt.NoFocus)
        self.ab_chip.setCursor(Qt.PointingHandCursor)
        self.ab_chip.setToolTip("点击清除当前 A-B 片段循环")
        self.ab_chip.clicked.connect(self.clear_ab_loop)
        self.ab_chip.setVisible(False)
        row2.addWidget(self.ab_chip)

        self.speed_btn = QPushButton("1.0x")
        self.speed_btn.setObjectName("chip")
        self.speed_btn.setFocusPolicy(Qt.NoFocus)
        self.speed_btn.setCursor(Qt.PointingHandCursor)
        self.speed_btn.setToolTip("播放速度（快捷键 [ / ] 调节，Backspace 恢复 1.0x）")
        self.speed_btn.clicked.connect(self._show_speed_menu)
        row2.addWidget(self.speed_btn)

        self.loop_btn = self._icon_button("repeat", "循环模式：关闭")
        self.loop_btn.clicked.connect(self.cycle_loop_mode)
        self.shuffle_btn = self._icon_button("shuffle", "随机播放：关闭")
        self.shuffle_btn.clicked.connect(self.toggle_shuffle)
        self.audio_btn = self._icon_button("audio", "音轨切换")
        self.audio_btn.clicked.connect(lambda: self._show_tracks_menu("audio"))
        self.subtitle_btn = self._icon_button("subtitle", "字幕：加载 / 切换 / 样式")
        self.subtitle_btn.clicked.connect(self._show_subtitle_menu)
        self.snapshot_btn = self._icon_button("snapshot", "截图 (Ctrl+S)")
        self.snapshot_btn.clicked.connect(self.take_screenshot)
        self.more_btn = self._icon_button("more", "更多功能（旋转、镜像、A-B 循环、画面调节）")
        self.more_btn.clicked.connect(self._show_more_menu)
        self.playlist_btn = self._icon_button("playlist", "显示 / 隐藏播放列表")
        self.playlist_btn.clicked.connect(self.toggle_playlist_panel)
        self.fullscreen_btn = self._icon_button("fullscreen", "全屏 (F11)")
        self.fullscreen_btn.clicked.connect(self.toggle_fullscreen)
        for button in (
            self.loop_btn,
            self.shuffle_btn,
            self.audio_btn,
            self.subtitle_btn,
            self.snapshot_btn,
            self.more_btn,
            self.playlist_btn,
            self.fullscreen_btn,
        ):
            row2.addWidget(button)

        self.mute_btn = self._icon_button("volume", "静音 (M)")
        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setObjectName("volumeSlider")
        self.volume_slider.setRange(0, 130)
        self.volume_slider.setValue(int(self.settings.get("volume", 80)))
        self.volume_slider.setFixedWidth(92)
        self.volume_slider.setFocusPolicy(Qt.NoFocus)
        self.volume_slider.setToolTip(f"音量：{self.volume_slider.value()}%（滚轮也可调节）")
        row2.addSpacing(4)
        row2.addWidget(self.mute_btn)
        row2.addWidget(self.volume_slider)

        layout.addLayout(row1)
        layout.addLayout(row2)
        return card

    def _icon_button(self, icon_name, tip, size=34, name=None):
        button = QToolButton()
        if name:
            button.setObjectName(name)
        icon_size = 22 if size < 40 else 26
        button.setProperty("iconName", icon_name)
        icon_color = self._theme["on_accent"] if name == "playButton" else self._theme["icon"]
        button.setIcon(make_icon(icon_name, icon_color, icon_size))
        button.setIconSize(QtCore.QSize(icon_size, icon_size))
        button.setToolTip(tip)
        button.setCursor(Qt.PointingHandCursor)
        button.setFocusPolicy(Qt.NoFocus)
        button.setFixedSize(size, size)
        return button

    def _build_menus(self):
        mb = self.menu_bar

        file_menu = mb.addMenu("文件(F)")
        self._add_action(file_menu, "open", "打开文件...", lambda: self.open_file_dialog(), "Ctrl+O")
        self._add_action(
            file_menu, "folder", "打开文件夹...", self.open_folder_dialog, "Ctrl+Shift+O"
        )
        self._add_action(file_menu, "link", "打开网络链接...", self.open_url_dialog, "Ctrl+U")
        file_menu.addSeparator()
        self.recent_menu = sub_menu(file_menu, "recent", "最近播放", self._theme_icon_actions)
        file_menu.addSeparator()
        self._add_action(file_menu, "subtitle", "加载字幕文件...", self.add_subtitle)
        self._add_action(file_menu, "folder", "导入当前文件同目录媒体", self.load_sibling_media)
        self._add_action(file_menu, "folder", "打开截图文件夹", self.open_screenshot_dir)
        file_menu.addSeparator()
        self._add_action(file_menu, "close", "退出", self.close, "Ctrl+Q")

        play_menu = mb.addMenu("播放(P)")
        self.act_playpause = self._add_action(
            play_menu, "play", "播放 / 暂停", self.toggle_play_pause
        )
        self._add_action(play_menu, "stop", "停止", self.stop)
        play_menu.addSeparator()
        self._add_action(play_menu, "previous", "上一个", self.play_previous)
        self._add_action(play_menu, "next", "下一个", self.play_next)
        self._add_action(play_menu, "step_back", "上一帧", lambda: self.frame_step(-1))
        self._add_action(play_menu, "step_forward", "下一帧", lambda: self.frame_step(1))
        play_menu.addSeparator()

        loop_menu = sub_menu(play_menu, "repeat", "循环模式", self._theme_icon_actions)
        self.loop_group = QActionGroup(self)
        self.loop_group.setExclusive(True)
        self.loop_actions = {}
        for mode_key, label in self.LOOP_LABELS.items():
            act = loop_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(mode_key == self.loop_mode)
            act.triggered.connect(lambda _c=False, m=mode_key: self.set_loop_mode(m))
            self.loop_group.addAction(act)
            self.loop_actions[mode_key] = act

        self.act_shuffle = self._add_action(play_menu, "shuffle", "随机播放", self.toggle_shuffle)
        self.act_shuffle.setCheckable(True)
        self.act_shuffle.setChecked(self.shuffle_enabled)

        ab_menu = sub_menu(play_menu, "repeat", "A-B 片段循环", self._theme_icon_actions)
        menu_action(ab_menu, None, "设置 A 点（片段起点）", self.set_ab_a)
        menu_action(ab_menu, None, "设置 B 点（片段终点）", self.set_ab_b)
        menu_action(ab_menu, None, "清除 A-B 循环", self.clear_ab_loop)

        view_menu = mb.addMenu("画面(V)")
        self.ratio_group = QActionGroup(self)
        self.ratio_group.setExclusive(True)
        self.ratio_actions = {}
        for key, label in (
            ("auto", "适应窗口"),
            ("16:9", "16:9"),
            ("4:3", "4:3"),
            ("2.35:1", "2.35:1"),
            ("9:16", "9:16 竖屏"),
        ):
            act = self._add_action(
                view_menu, None, label, lambda _c=False, k=key: self.set_aspect_ratio(k)
            )
            act.setCheckable(True)
            act.setChecked(key == self.settings.get("aspect", "auto"))
            self.ratio_group.addAction(act)
            self.ratio_actions[key] = act

        rotate_menu = sub_menu(view_menu, "rotate", "画面旋转与镜像", self._theme_icon_actions)
        self._add_action(rotate_menu, "rotate", "顺时针旋转 90°", self.rotate_video_90, "Ctrl+R")
        for deg in (0, 90, 180, 270):
            rotate_menu.addAction(
                f"旋转 {deg}°", lambda _c=False, d=deg: self.set_video_rotation(d)
            )
        rotate_menu.addSeparator()
        self.act_mirror = rotate_menu.addAction("水平镜像翻转")
        self.act_mirror.setCheckable(True)
        self.act_mirror.triggered.connect(self.toggle_mirror)

        theme_menu = sub_menu(view_menu, "palette", "主题配色", self._theme_icon_actions)
        self.theme_group = QActionGroup(self)
        self.theme_group.setExclusive(True)
        self.theme_actions = {}
        for key, palette in THEMES.items():
            act = theme_menu.addAction(palette["name"])
            act.setCheckable(True)
            act.setChecked(key == self.settings.get("theme", "jade"))
            act.triggered.connect(lambda _checked=False, k=key: self.set_theme(k))
            self.theme_group.addAction(act)
            self.theme_actions[key] = act

        view_menu.addSeparator()
        self.act_stay_on_top = view_menu.addAction("窗口始终置顶")
        self.act_stay_on_top.setCheckable(True)
        self.act_stay_on_top.setChecked(bool(self.settings.get("always_on_top", False)))
        self.act_stay_on_top.toggled.connect(self.toggle_stay_on_top)

        view_menu.addSeparator()
        self._add_action(view_menu, "tune", "画面色彩调节...", self._show_video_adjust)
        self._add_action(view_menu, "info", "媒体详细信息", self._show_media_info)

        view_menu.addSeparator()
        hwdec_menu = sub_menu(view_menu, "settings", "硬件加速解码", self._theme_icon_actions)
        self.hwdec_group = QActionGroup(self)
        self.hwdec_group.setExclusive(True)
        self.hwdec_actions = {}
        current_hwdec = self._normalized_hwdec(self.settings.get("hwdec", "auto-copy"))
        for mode_key, label in (
            ("auto-copy", "兼容硬解（推荐 · 支持镜像滤镜）"),
            ("auto-safe", "原生硬解（零拷贝优先）"),
            ("no", "关闭硬解（纯软件解码）"),
        ):
            act = hwdec_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(mode_key == current_hwdec)
            act.triggered.connect(lambda _c=False, m=mode_key: self.set_hwdec_mode(m))
            self.hwdec_group.addAction(act)
            self.hwdec_actions[mode_key] = act

        view_menu.addSeparator()
        self._add_action(view_menu, "snapshot", "画面截图", self.take_screenshot)
        self._add_action(view_menu, "fullscreen", "全屏 / 退出全屏", self.toggle_fullscreen)

        audio_menu = mb.addMenu("声音(A)")
        self._add_action(audio_menu, None, "音量增加 (+5%)", lambda: self.change_volume(5))
        self._add_action(audio_menu, None, "音量减小 (-5%)", lambda: self.change_volume(-5))
        self._add_action(audio_menu, "muted", "静音 / 取消静音", self.toggle_mute)
        audio_menu.addSeparator()
        self._add_action(
            audio_menu, "audio", "音轨切换...", lambda: self._show_tracks_menu("audio")
        )
        audio_menu.addSeparator()
        self._add_action(
            audio_menu, "tune", "音频同步延迟...", lambda: self._adjust_delay("audio")
        )
        self._add_action(
            audio_menu, None, "音频提前 50 ms", lambda: self._nudge_delay("audio", -0.05)
        )
        self._add_action(
            audio_menu, None, "音频延后 50 ms", lambda: self._nudge_delay("audio", 0.05)
        )

        help_menu = mb.addMenu("帮助(H)")
        self._add_action(help_menu, "help", "快捷键说明", self.show_shortcuts)
        self._add_action(help_menu, None, "关于", self.show_about)

    def _add_action(self, menu, icon_name, text, slot, shortcut=None):
        icon = make_icon(icon_name, ICON_COLOR, 18) if icon_name else QIcon()
        action = menu.addAction(icon, text)
        if icon_name:
            self._theme_icon_actions.append((action, icon_name))
        action.triggered.connect(slot)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
        return action

    def _apply_theme(self, key, persist=True):
        global ICON_COLOR, ACCENT
        if key not in THEMES:
            key = "jade"
        self._theme_key = key
        self._theme = THEMES[key]
        ICON_COLOR = self._theme["icon"]
        ACCENT = self._theme["accent"]
        self.setStyleSheet(build_stylesheet(self._theme))
        if hasattr(self, "theme_actions"):
            for name, action in self.theme_actions.items():
                action.setChecked(name == key)
        if hasattr(self, "playlist_widget"):
            self.playlist_widget.setItemDelegate(
                PlaylistDelegate(self.playlist_widget, self._theme)
            )
            self.playlist_widget.viewport().update()
        if hasattr(self, "logo_label"):
            self.logo_label.setPixmap(make_icon("logo", self._theme["on_accent"], 20).pixmap(20, 20))
        if hasattr(self, "empty_icon_label"):
            self.empty_icon_label.setPixmap(
                make_icon("logo", self._theme["dim"], 76).pixmap(76, 76)
            )
        if hasattr(self, "audio_state"):
            self.audio_state.apply_theme(self._theme)
        if hasattr(self, "progress"):
            self.progress.set_media_state(
                self._prop("duration", 0) or 0, self._ab_a, self._ab_b, self._theme["accent"]
            )
        self._refresh_theme_icons()
        if persist and hasattr(self, "_settings_timer"):
            self.settings["theme"] = key
            self._schedule_settings()

    def _refresh_theme_icons(self):
        if not hasattr(self, "_theme"):
            return
        for button in self.findChildren(QToolButton):
            name = button.property("iconName")
            if name:
                if button.objectName() == "playButton":
                    color = self._theme["on_accent"]
                elif button.property("activeMode") == "true":
                    color = self._theme["accent"]
                else:
                    color = self._theme["icon"]
                size = max(16, button.iconSize().width())
                button.setIcon(make_icon(str(name), color, size))
        for action, icon_name in getattr(self, "_theme_icon_actions", []):
            if icon_name:
                action.setIcon(make_icon(icon_name, self._theme["icon"], 18))
        if hasattr(self, "_play_icon_state") and self._play_icon_state:
            self._play_icon_state = None
            self._update_play_button(
                not (self._phase in ("loading", "playing") and not self._desired_pause)
            )
        if hasattr(self, "_volume_icon_state") and self._volume_icon_state:
            self._volume_icon_state = None
            self._update_volume_button(
                0 if self.settings.get("mute") else self.volume_slider.value()
            )
        if hasattr(self, "fullscreen_btn"):
            self._update_fullscreen_icon(self.isFullScreen())

    def set_theme(self, key):
        if key == self._theme_key:
            return
        self.settings["theme"] = key
        self._apply_theme(key, persist=True)
        self._feedback(f"已切换主题：{THEMES[key]['name']}")

    def toggle_stay_on_top(self, enabled):
        enabled = bool(enabled)
        was_visible = self.isVisible()
        was_fullscreen = self.isFullScreen()
        was_maximized = self.isMaximized()
        self.settings["always_on_top"] = enabled
        self.setWindowFlag(Qt.WindowStaysOnTopHint, enabled)
        if was_visible:
            if was_fullscreen:
                self.showFullScreen()
            elif was_maximized:
                self.showMaximized()
            else:
                self.show()
        self._schedule_settings()
        self._feedback("窗口置顶已" + ("开启" if enabled else "关闭"))

    # -------------------------------------------------------------- signals

    def _connect_signals(self):
        self.play_btn.clicked.connect(self.toggle_play_pause)
        self.prev_btn.clicked.connect(self.play_previous)
        self.next_btn.clicked.connect(self.play_next)
        self.stop_btn.clicked.connect(self.stop)
        self.mute_btn.clicked.connect(self.toggle_mute)

        self.progress.sliderPressed.connect(lambda: setattr(self, "_seeking", True))
        self.progress.sliderReleased.connect(self._on_seek_finished)
        self.progress.sliderMoved.connect(self._preview_seek)
        self.volume_slider.valueChanged.connect(self._on_volume_changed)
        self.playlist_widget.doubleClicked.connect(self._on_playlist_double_clicked)
        self.playlist_widget.customContextMenuRequested.connect(self._show_playlist_context_menu)

    def _install_shortcuts(self):
        bindings = [
            ("Space", self.toggle_play_pause),
            ("P", self.play_previous),
            ("N", self.play_next),
            ("Left", lambda: self.seek_by(-5)),
            ("Right", lambda: self.seek_by(5)),
            ("Ctrl+Left", lambda: self.seek_by(-60)),
            ("Ctrl+Right", lambda: self.seek_by(60)),
            ("Home", lambda: self.seek_to(0)),
            ("Up", lambda: self.change_volume(5)),
            ("Down", lambda: self.change_volume(-5)),
            ("M", self.toggle_mute),
            ("[", lambda: self.step_speed(-1)),
            ("]", lambda: self.step_speed(1)),
            ("Backspace", lambda: self.set_speed(1.0)),
            ("F11", self.toggle_fullscreen),
            ("Esc", self._handle_escape),
            ("Ctrl+S", self.take_screenshot),
            ("Ctrl+F", self._focus_playlist_search),
            ("Ctrl+Alt+A", self.set_ab_a),
            ("Ctrl+Alt+B", self.set_ab_b),
            ("Ctrl+Alt+Shift+B", self.clear_ab_loop),
            (",", lambda: self.frame_step(-1)),
            (".", lambda: self.frame_step(1)),
        ]
        for key, slot in bindings:
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(slot)

        # Restrict Delete & Return/Enter specifically to the playlist widget
        del_sc = QShortcut(QKeySequence("Delete"), self.playlist_widget)
        del_sc.setContext(Qt.WidgetWithChildrenShortcut)
        del_sc.activated.connect(self.remove_selected_playlist_item)

        enter_sc = QShortcut(QKeySequence("Return"), self.playlist_widget)
        enter_sc.setContext(Qt.WidgetWithChildrenShortcut)
        enter_sc.activated.connect(self._play_selected_playlist_item)

        kp_enter_sc = QShortcut(QKeySequence("Enter"), self.playlist_widget)
        kp_enter_sc.setContext(Qt.WidgetWithChildrenShortcut)
        kp_enter_sc.activated.connect(self._play_selected_playlist_item)

    def _handle_escape(self):
        if self.playlist_search.hasFocus() or self.playlist_search.text():
            if self.playlist_search.text():
                self.playlist_search.clear()
            self.playlist_search.clearFocus()
            self.video_pane.setFocus()
            return
        self.exit_fullscreen()

    # ------------------------------------------------------------ playback

    @staticmethod
    def _normalized_hwdec(raw_mode):
        if raw_mode == "no":
            return "no"
        if raw_mode in ("auto", "auto-safe"):
            return "auto-safe"
        return "auto-copy"

    def _ensure_player(self):
        if self.mpv_player:
            return True
        try:
            hwdec_mode = self._normalized_hwdec(self.settings.get("hwdec", "auto-copy"))
            options = {
                "config": "no",
                "load-scripts": "no",
                "osc": "no",
                "idle": "yes",
                "keep-open": "no",
                "vo": "libmpv",
                "hwdec": hwdec_mode,
                "input-default-bindings": "no",
                "input-vo-keyboard": "no",
                "screenshot-format": "png",
                "volume": self.volume_slider.value(),
                "mute": "yes" if self.settings["mute"] else "no",
                "volume-max": 130,
                "speed": self.settings["speed"],
                "audio-delay": self.settings["audio_delay"],
                "sub-delay": self.settings["subtitle_delay"],
                "sub-scale": self.settings["subtitle_scale"],
                "sub-pos": self.settings["subtitle_position"],
                "sub-auto": "fuzzy",
                "brightness": self.settings.get("brightness", 0),
                "contrast": self.settings.get("contrast", 0),
                "saturation": self.settings.get("saturation", 0),
                "gamma": self.settings.get("gamma", 0),
                "video-aspect-override": (
                    self.settings["aspect"] if self.settings["aspect"] != "auto" else "-1"
                ),
                "ytdl": "no",
            }
            self.mpv_player = DirectMpv(options, wakeup_handler=self.mpvWakeup.emit)
            return True
        except Exception as exc:
            self.mpv_player = None
            QMessageBox.critical(self, "无法加载播放器内核", str(exc))
            return False

    def _find_playlist_index(self, target_path):
        if not target_path:
            return -1
        target_key = norm_path(target_path)
        for idx, item_path in enumerate(self.playlist_paths):
            if norm_path(item_path) == target_key:
                return idx
        return -1

    def open_paths(self, paths, play=True):
        videos, subtitles, rejected = [], [], []
        known_input = set()
        for raw in paths:
            try:
                path = str(Path(raw).expanduser().resolve())
                key = norm_path(path)
                if key in known_input:
                    continue
                known_input.add(key)
                if not os.path.isfile(path):
                    rejected.append(path)
                elif is_subtitle(path):
                    subtitles.append(path)
                elif is_video(path) or (play and not is_subtitle(path)):
                    videos.append(path)
                else:
                    rejected.append(path)
            except (OSError, ValueError, RuntimeError):
                rejected.append(str(raw))
        if not videos:
            if subtitles:
                for sub in subtitles:
                    self._queue_subtitle(sub)
            if rejected:
                self._feedback(f"跳过 {len(rejected)} 个不存在或不支持的文件")
            return
        if subtitles and not play:
            self._feedback("仅添加列表时不挂载字幕；播放后可单独加载")
        existing = {norm_path(p): i for i, p in enumerate(self.playlist_paths)}
        added = 0
        for path in videos:
            key = norm_path(path)
            if key not in existing:
                existing[key] = len(self.playlist_paths)
                self.playlist_paths.append(path)
                added += 1
        self.last_dir = str(Path(videos[0]).parent)
        self._refresh_playlist()
        self._persist_playlist()
        if play:
            self.play_index(existing[norm_path(videos[0])], subtitles=subtitles)
        else:
            self._feedback(f"已导入 {added} 个新文件（共选 {len(videos)} 个）")
        if rejected:
            self._feedback(f"已跳过 {len(rejected)} 个无效文件")

    def open_files(self, paths, play=True):
        self.open_paths(paths, play)

    def play_index(self, index, subtitles=None):
        if not 0 <= index < len(self.playlist_paths):
            return
        path = self.playlist_paths[index]
        if not is_url(path) and not os.path.isfile(path):
            self._feedback(f"文件不存在：{Path(path).name}")
            return
        self._start_playback(path, subtitles)

    def play_url(self, url):
        url = url.strip()
        if not is_url(url):
            QMessageBox.warning(
                self, "地址无效", "请输入有效的网络媒体直链，例如 https://example.com/video.mp4。"
            )
            return
        self._start_playback(url)

    def _start_playback(self, path, subtitles=None):
        if not self._ensure_player():
            return
        subs = list(dict.fromkeys(self._pending_subs + list(subtitles or [])))
        self._pending_subs.clear()
        self._pending_request = (path, subs)
        self._stop_label = "已停止"
        if self._phase in ("loading", "playing", "stopping"):
            if self._phase != "stopping":
                self._save_position(flush=False)
                self._phase = "stopping"
                self._loaded = False
                self._resume_wait = None
                self._stop_ack = False
                self._stop_sent = False
                self._stop_deadline = time.monotonic() + 15
                self._request_stop()
        else:
            self._phase = "preparing"
            self.stack.setCurrentWidget(self.video_pane)
            self._renderer_deadline = time.monotonic() + 8
            self.video_pane.prepare(self.mpv_player)
            if self.video_pane.renderer:
                self._renderer_ready()
        self._update_actions()

    def play_previous(self):
        if not self.playlist_paths:
            return
        if self.shuffle_enabled:
            cur_key = norm_path(self.current_path) if self.current_path else None
            while self._shuffle_history:
                prev_key = self._shuffle_history.pop()
                idx = self._find_playlist_index(prev_key)
                if idx >= 0 and prev_key != cur_key:
                    self._shuffle_back = True
                    self.play_index(idx)
                    return
        index = (
            self.current_index - 1
            if self.current_index > 0
            else len(self.playlist_paths) - 1
            if self.current_index == 0
            else 0
        )
        self.play_index(index)

    def play_next(self):
        if not self.playlist_paths:
            return
        index = self._next_index(auto=False)
        if index >= 0:
            self.play_index(index)

    def _next_index(self, auto):
        if auto and self.loop_mode == "one":
            if 0 <= self.current_index < len(self.playlist_paths):
                return self.current_index
            return -2 if self.current_path else -1

        count = len(self.playlist_paths)
        if not count:
            return -1
        if self.current_index < 0:
            return -1 if auto else 0

        list_loop = self.loop_mode == "list"
        cur_key = norm_path(self.current_path) if self.current_path else ""
        if self.shuffle_enabled:
            candidates = [
                i
                for i, path in enumerate(self.playlist_paths)
                if norm_path(path) not in self._shuffle_seen
                and norm_path(path) != cur_key
                and os.path.isfile(path)
            ]
            if candidates:
                return random.choice(candidates)
            if auto and not list_loop:
                return -1
            self._shuffle_seen.clear()
            candidates = [
                i
                for i, path in enumerate(self.playlist_paths)
                if i != self.current_index and os.path.isfile(path)
            ]
            return random.choice(candidates) if candidates else self.current_index

        for offset in range(1, count + 1):
            index = self.current_index + offset
            if index >= count and auto and not list_loop:
                break
            index %= count
            if os.path.isfile(self.playlist_paths[index]):
                return index
        return -1

    def stop(self):
        self._pending_request = None
        self._stop_label = "已停止"
        self.video_pane.cancel_pending_click()
        self.audio_state.cancel_pending_click()
        self._pending_subs.clear()
        if self._phase in ("loading", "playing"):
            self._save_position(flush=False)
            self._phase = "stopping"
            self._loaded = False
            self._resume_wait = None
            self._stop_ack = False
            self._stop_sent = False
            self._stop_deadline = time.monotonic() + 15
            self._request_stop()
        elif self._phase in ("preparing", "idle"):
            self._reset_playback("已停止")
        self._update_actions()

    def toggle_play_pause(self):
        if self._phase == "idle":
            row = self.playlist_widget.currentRow()
            if self.playlist_paths:
                target = (
                    row
                    if (0 <= row < self.playlist_widget.count() and not self.playlist_widget.item(row).isHidden())
                    else 0
                )
                self.play_index(target)
            else:
                self.open_file_dialog()
            return
        if self._phase in ("loading", "playing") and self.mpv_player:
            self._desired_pause = not self._desired_pause
            self.mpv_player.set("pause", self._desired_pause)
            self._update_play_button(self._desired_pause)

    def seek_by(self, seconds):
        if self._loaded and self._prop("seekable", False):
            self._resume_wait = None
            self.mpv_player.command("seek", seconds, "relative+exact")

    def seek_to(self, seconds):
        if self._loaded and self._prop("seekable", False):
            self._resume_wait = None
            duration = self._prop("duration", 0) or 0
            target = max(0.0, float(seconds))
            if duration > 0:
                target = min(target, duration)
            self.mpv_player.command("seek", target, "absolute+exact")

    def frame_step(self, direction):
        if not self.mpv_player or not self._loaded:
            return
        try:
            self._desired_pause = True
            self.mpv_player.pause = True
            self._update_play_button(True)
            self.mpv_player.command("frame-step" if direction > 0 else "frame-back-step")
        except Exception:
            pass

    def _on_seek_finished(self):
        self._seeking = False
        duration = self._prop("duration", 0) or 0
        if self._loaded and duration > 0:
            self.seek_to(self.progress.value() / self.progress.maximum() * duration)

    def _toggle_remaining_time(self):
        self.show_remaining_time = not self.show_remaining_time
        self.settings["show_remaining_time"] = self.show_remaining_time
        self._schedule_settings()
        self._on_tick()

    def _format_total_or_remaining(self, position, duration):
        if duration <= 0:
            return "直播/未知"
        if self.show_remaining_time and position is not None and math.isfinite(position):
            rem = max(0.0, duration - max(0.0, position))
            return "-" + fmt_time(rem)
        return fmt_time(duration)

    def _sync_media_surface(self):
        """Switch between VideoPane and AudioDeckWidget based on video stream presence."""
        if not self._loaded or self._phase not in ("loading", "playing"):
            return
        has_video = bool(self._prop("width") and self._prop("height"))
        if has_video:
            if self.stack.currentWidget() is not self.video_pane:
                self.stack.setCurrentWidget(self.video_pane)
        elif is_audio_only_ext(self.current_path or "") or self._prop("audio_format"):
            self.audio_state.set_track_info(self.name_label.text(), self._last_badge or "纯音频流")
            if self.stack.currentWidget() is not self.audio_state:
                self.stack.setCurrentWidget(self.audio_state)

    def _on_tick(self):
        if self._phase == "preparing" and time.monotonic() > self._renderer_deadline:
            self._renderer_error("OpenGL 上下文创建超时，请检查显卡驱动。")
            return
        if self._phase == "stopping" and time.monotonic() > self._stop_deadline:
            self._renderer_error("停止播放超时，请重新打开媒体。")
            return
        if not self.mpv_player or not self._loaded:
            return

        duration = self._prop("duration", 0) or 0
        position = self._prop("time_pos")
        if position is not None:
            self._check_ab_loop(position)

        can_seek = bool(duration > 0 and self._prop("seekable", False))
        self.progress.setEnabled(can_seek)
        self.progress.set_media_state(duration, self._ab_a, self._ab_b, self._theme["accent"])
        self.time_total.setText(self._format_total_or_remaining(position, duration))

        if not self._seeking:
            self.time_cur.setText(fmt_time(position))
            value = (
                round(max(0.0, min(1.0, (position or 0.0) / duration)) * self.progress.maximum())
                if duration > 0
                else 0
            )
            self.progress.setValue(value)

        self._update_play_button(self._desired_pause)
        self._tick_counter += 1
        if self._tick_counter % 5 == 0:
            if self.mpv_player:
                self.mpv_player.request_property("estimated-frame-fps")
            self._update_media_badge()
            self._sync_media_surface()
            self.snapshot_btn.setEnabled(bool(self._loaded and self._prop("width")))

        if self._prop("paused_for_cache", False):
            self.info_label.setText("缓冲中…")
        elif self._last_badge:
            self.info_label.setText(self._last_badge)

    def _on_file_loaded(self):
        self._phase = "playing"
        self._loaded = True
        self.mpv_player.refresh_file_properties()
        self._update_playlist_selection()
        for sub in self._request_subs:
            self._add_subtitle_file(sub)
        self._request_subs.clear()
        if self.current_path and os.path.isfile(self.current_path):
            self._push_recent(self.current_path)
        self._restore_position(self.current_path)
        self._update_media_badge()
        self._sync_media_surface()
        self._update_actions()
        self._feedback("已加载：" + self.name_label.text())

    def _on_playback_finished(self):
        index = self._next_index(auto=True)
        if self.current_path and os.path.isfile(self.current_path):
            if self.settings["resume"].pop(norm_path(self.current_path), None) is not None:
                self._schedule_settings()
        if index == -2 and self.current_path:
            self._pending_request = (self.current_path, [])
        elif index >= 0:
            self._pending_request = (self.playlist_paths[index], [])
        else:
            self._pending_request = None
        self._phase = "stopping"
        self._loaded = False
        self._end_seen = True
        self._stop_ack = self._stop_sent = False
        self._stop_deadline = time.monotonic() + 15
        self._stop_label = "播放完成"
        self._request_stop()

    def _update_media_badge(self):
        if not self.mpv_player or not self._loaded:
            return
        parts = []
        width = self._prop("width")
        height = self._prop("height")
        if width and height:
            parts.append(f"{width}×{height}")
        fps = self._prop("container_fps") or self._prop("estimated_frame_fps")
        try:
            if fps and float(fps) > 1:
                parts.append(f"{float(fps):.2f}fps")
        except Exception:
            pass
        video_format = self._prop("video_format")
        if video_format:
            parts.append(str(video_format))
        audio_format = self._prop("audio_format")
        if audio_format:
            parts.append(str(audio_format))
        hwdec_cur = self._prop("hwdec_current")
        if hwdec_cur and str(hwdec_cur) not in ("no", ""):
            parts.append(f"硬解:{hwdec_cur}")
        badge = " · ".join(parts) or "已加载媒体"
        if badge != self._last_badge:
            self._last_badge = badge
            self.info_label.setText(badge)
            if self.stack.currentWidget() is self.audio_state:
                self.audio_state.set_track_info(self.name_label.text(), badge)

    def _prop(self, name, default=None):
        return self.mpv_player.get(name, default) if self.mpv_player else default

    def _restore_position(self, path):
        if not path or not os.path.isfile(path):
            return
        saved = self.settings["resume"].get(norm_path(path), 0)
        if saved > 10:
            self._resume_wait = saved
            self._try_restore()

    def _save_position(self, flush=False):
        changed = False
        if (
            self._loaded
            and self.current_path
            and os.path.isfile(self.current_path)
            and self._resume_wait is None
        ):
            position, duration = self._last_position, self._last_duration
            if position is not None and duration is not None and duration > 0:
                resume = self.settings["resume"]
                key = norm_path(self.current_path)
                if 10 < position < duration - 15:
                    rounded = round(position, 1)
                    if self._last_saved_pos is None or abs(rounded - self._last_saved_pos) >= 1.0:
                        resume.pop(key, None)
                        resume[key] = rounded
                        self._last_saved_pos = rounded
                        changed = True
                elif position >= duration - 15:
                    if resume.pop(key, None) is not None:
                        changed = True
                while len(resume) > 200:
                    resume.pop(next(iter(resume)))
                    changed = True

        if flush:
            self.settings["playlist"] = self.playlist_paths[:]
            self._capture_window_layout()
            self._save_settings()
        elif changed:
            self._schedule_settings()

    # ------------------------------------------------------------- playlist

    def _refresh_playlist(self):
        self.playlist_widget.setUpdatesEnabled(False)
        self.playlist_widget.blockSignals(True)
        try:
            self.playlist_widget.clear()
            for path in self.playlist_paths:
                item = QListWidgetItem(Path(path).name)
                item.setData(FULL_PATH_ROLE, path)
                item.setData(DIR_ROLE, str(Path(path).parent))
                item.setToolTip(path)
                self.playlist_widget.addItem(item)
        finally:
            self.playlist_widget.blockSignals(False)
            self.playlist_widget.setUpdatesEnabled(True)
        self._filter_playlist(
            self.playlist_search.text() if hasattr(self, "playlist_search") else ""
        )
        self._update_playlist_selection()

    def _filter_playlist(self, query):
        query = (query or "").strip().casefold()
        total = self.playlist_widget.count() if hasattr(self, "playlist_widget") else 0
        visible = 0
        if hasattr(self, "playlist_widget"):
            for row in range(total):
                item = self.playlist_widget.item(row)
                haystack = f"{item.text()} {item.data(DIR_ROLE) or ''}".casefold()
                hidden = bool(query and query not in haystack)
                item.setHidden(hidden)
                if not hidden:
                    visible += 1
            self.playlist_widget.setDragEnabled(not bool(query))
            cur_row = self.playlist_widget.currentRow()
            if 0 <= cur_row < total and self.playlist_widget.item(cur_row).isHidden():
                self.playlist_widget.setCurrentRow(-1)
        if hasattr(self, "playlist_count"):
            self.playlist_count.setText(f"{visible} / {total} 项" if query else f"{total} 个文件")

    def _focus_playlist_search(self):
        if not self.playlist_card.isVisible():
            self.toggle_playlist_panel()
        self.playlist_search.setFocus(Qt.ShortcutFocusReason)
        self.playlist_search.selectAll()

    def _sync_playlist_order(self):
        ordered = [
            self.playlist_widget.item(i).data(FULL_PATH_ROLE)
            for i in range(self.playlist_widget.count())
        ]
        if len(ordered) != len(self.playlist_paths) or not all(ordered):
            return
        self.playlist_paths = ordered
        self.current_index = self._find_playlist_index(self.current_path)
        valid_keys = {norm_path(p) for p in ordered}
        self._shuffle_seen.intersection_update(valid_keys)
        self._refresh_playlist()
        self._persist_playlist()
        self._feedback("播放列表顺序已更新")

    def _sort_playlist(self, mode="name"):
        if len(self.playlist_paths) < 2:
            return
        if mode == "mtime":
            def key_fn(p):
                try:
                    return -os.path.getmtime(p)
                except OSError:
                    return 0.0
            label = "已按修改时间（最新优先）排序"
        elif mode == "path":
            key_fn = lambda p: str(p).casefold()
            label = "已按目录路径排序"
        else:
            key_fn = lambda p: Path(p).name.casefold()
            label = "已按文件名排序"

        self.playlist_paths.sort(key=key_fn)
        self.current_index = self._find_playlist_index(self.current_path)
        self._shuffle_seen.clear()
        self._refresh_playlist()
        self._persist_playlist()
        self._feedback(label)

    def load_sibling_media(self):
        anchor = self.current_path
        if (not anchor or not os.path.isfile(anchor)) and self.playlist_paths:
            row = self.playlist_widget.currentRow()
            anchor = self.playlist_paths[row if 0 <= row < len(self.playlist_paths) else 0]
        if not anchor or is_url(anchor) or not os.path.isfile(anchor):
            self._feedback("请先打开或选中一个本地媒体文件")
            return
        folder = Path(anchor).parent
        try:
            siblings = [
                str(x)
                for x in sorted(folder.iterdir(), key=lambda x: x.name.casefold())
                if x.is_file() and is_video(x)
            ]
        except OSError as exc:
            self._feedback(f"读取同目录失败：{exc}")
            return
        if siblings:
            self.open_paths(siblings, play=False)
            self.current_index = self._find_playlist_index(self.current_path)
            self._update_playlist_selection()
        else:
            self._feedback("同目录下没有发现其他媒体文件")

    def _remove_missing_playlist_items(self):
        missing_keys = {norm_path(p) for p in self.playlist_paths if not os.path.isfile(p)}
        if not missing_keys:
            self._feedback("播放列表没有失效文件")
            return
        if self.current_path and norm_path(self.current_path) in missing_keys:
            self.stop()
        self.playlist_paths = [p for p in self.playlist_paths if os.path.isfile(p)]
        if self._pending_request:
            req_path = self._pending_request[0]
            if not is_url(req_path) and not os.path.isfile(req_path):
                self._pending_request = None
        self.current_index = self._find_playlist_index(self.current_path)
        valid_keys = {norm_path(p) for p in self.playlist_paths}
        self._shuffle_seen.intersection_update(valid_keys)
        self._refresh_playlist()
        self._persist_playlist()
        self._feedback(f"已清理 {len(missing_keys)} 个失效文件")

    def _show_playlist_tools_menu(self):
        menu = QMenu(self)
        menu_action(menu, "sort", "按文件名排序", lambda: self._sort_playlist("name"))
        menu_action(menu, "clock", "按修改时间排序（最新在前）", lambda: self._sort_playlist("mtime"))
        menu_action(menu, "folder", "按文件夹路径排序", lambda: self._sort_playlist("path"))
        menu.addSeparator()
        menu_action(menu, "add", "导入当前文件同目录媒体", self.load_sibling_media)
        menu_action(menu, "close", "移除不存在的失效文件", self._remove_missing_playlist_items)
        menu.addSeparator()
        menu_action(menu, "trash", "清空播放列表", self.clear_playlist)
        menu.exec(
            self.playlist_tools_btn.mapToGlobal(self.playlist_tools_btn.rect().bottomLeft())
        )

    def _update_playlist_selection(self):
        for row in range(self.playlist_widget.count()):
            item = self.playlist_widget.item(row)
            is_playing = bool(
                self.current_path
                and row == self.current_index
                and self._phase in ("loading", "playing")
            )
            item.setData(PLAYING_ROLE, is_playing)
        if 0 <= self.current_index < self.playlist_widget.count():
            cur_item = self.playlist_widget.item(self.current_index)
            if not cur_item.isHidden():
                self.playlist_widget.setCurrentRow(self.current_index)
                self.playlist_widget.scrollToItem(cur_item)
        self.playlist_widget.viewport().update()

    def _on_playlist_double_clicked(self, index):
        self.play_index(index.row())

    def _play_selected_playlist_item(self):
        row = self.playlist_widget.currentRow()
        if 0 <= row < self.playlist_widget.count() and not self.playlist_widget.item(row).isHidden():
            self.play_index(row)

    def _show_playlist_context_menu(self, point):
        item = self.playlist_widget.itemAt(point)
        if not item:
            return
        menu = QMenu(self)
        act_play = menu_action(menu, "play", "播放此项", lambda: None)
        act_sibling = menu_action(menu, "add", "导入同目录其他媒体", lambda: None)
        act_dir = menu_action(menu, "folder", "在资源管理器中定位", lambda: None)
        act_copy = menu_action(menu, "copy", "复制完整路径", lambda: None)
        menu.addSeparator()
        act_remove = menu_action(menu, "close", "从列表移除", lambda: None)
        chosen = menu.exec(self.playlist_widget.mapToGlobal(point))
        row = self.playlist_widget.row(item)
        path = item.data(FULL_PATH_ROLE)
        if chosen == act_play:
            self.play_index(row)
        elif chosen == act_sibling:
            self.playlist_widget.setCurrentRow(row)
            self.load_sibling_media()
        elif chosen == act_dir:
            reveal_in_file_manager(path)
        elif chosen == act_copy:
            QApplication.clipboard().setText(str(path))
            self._feedback("已复制文件路径")
        elif chosen == act_remove:
            self._remove_playlist_row(row)

    def _remove_playlist_row(self, row):
        if not 0 <= row < len(self.playlist_paths):
            return
        path = self.playlist_paths[row]
        key = norm_path(path)
        if self._pending_request and norm_path(self._pending_request[0]) == key:
            self._pending_request = None
        if self.current_path and norm_path(self.current_path) == key:
            self.stop()
        self.playlist_paths.pop(row)
        self._shuffle_seen.discard(key)
        self.current_index = self._find_playlist_index(self.current_path)
        self._refresh_playlist()
        self._persist_playlist()
        self._feedback("已从播放列表移除")

    def remove_selected_playlist_item(self):
        if not self.playlist_card.isVisible():
            return
        row = self.playlist_widget.currentRow()
        if 0 <= row < self.playlist_widget.count() and not self.playlist_widget.item(row).isHidden():
            self._remove_playlist_row(row)

    def clear_playlist(self):
        self.stop()
        self.playlist_paths.clear()
        self._shuffle_seen.clear()
        self._shuffle_history.clear()
        self.current_index = -1
        self._refresh_playlist()
        self._persist_playlist()

    def toggle_playlist_panel(self):
        visible = not self.settings.get("playlist_visible", True)
        self.settings["playlist_visible"] = visible
        if not self.isFullScreen():
            self.playlist_card.setVisible(visible)
        self._schedule_settings()

    def _persist_playlist(self):
        self.settings["playlist"] = self.playlist_paths[:]
        self._schedule_settings()

    def _restore_playlist(self):
        self.playlist_paths = list(dict.fromkeys(self.settings["playlist"]))
        self._refresh_playlist()

    # --------------------------------------------------------------- recent

    def _push_recent(self, path):
        key = norm_path(path)
        recent = [p for p in self.settings.get("recent", []) if norm_path(p) != key]
        recent.insert(0, path)
        self.settings["recent"] = recent[:RECENT_MAX]
        self._schedule_settings()
        self._rebuild_recent_menu()
        self._rebuild_empty_state()

    def _rebuild_recent_menu(self):
        if not hasattr(self, "recent_menu"):
            return
        self.recent_menu.clear()
        recent = self.settings.get("recent", [])
        if not recent:
            empty = self.recent_menu.addAction("（暂无记录）")
            empty.setEnabled(False)
            return
        for path in recent:
            action = self.recent_menu.addAction(Path(path).name)
            action.setToolTip(path)
            action.triggered.connect(lambda _c=False, p=path: self.open_paths([p]))
        self.recent_menu.addSeparator()
        clear = self.recent_menu.addAction("清空最近播放")
        clear.triggered.connect(self._clear_recent)

    def _clear_recent(self):
        self.settings["recent"] = []
        self._schedule_settings()
        self._rebuild_recent_menu()
        self._rebuild_empty_state()

    def _rebuild_empty_state(self):
        if not hasattr(self, "recent_box"):
            return
        while self.recent_box.count():
            item = self.recent_box.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        recent = [p for p in self.settings.get("recent", []) if os.path.exists(p)][:5]
        self.recent_title.setVisible(bool(recent))
        for path in recent:
            button = QPushButton(Path(path).name)
            button.setObjectName("recentItem")
            button.setFocusPolicy(Qt.NoFocus)
            button.setToolTip(path)
            button.setFixedWidth(390)
            button.clicked.connect(lambda _c=False, p=path: self.open_paths([p]))
            self.recent_box.addWidget(button, 0, Qt.AlignCenter)

    # -------------------------------------------------------- audio / video

    def _on_volume_changed(self, value):
        self.settings["volume"] = value
        self.volume_slider.setToolTip(f"音量：{value}%（滚轮也可调节）")
        if self.mpv_player:
            self.mpv_player.set("volume", value)
        self._update_volume_button(0 if self.settings["mute"] else value)
        self._schedule_settings()

    def change_volume(self, delta):
        new_val = max(0, min(130, self.volume_slider.value() + delta))
        if self.settings.get("mute") and delta > 0:
            self.settings["mute"] = False
            if self.mpv_player:
                self.mpv_player.set("mute", False)
        self.volume_slider.setValue(new_val)
        self._feedback(f"音量：{new_val}%")

    def toggle_mute(self):
        self.settings["mute"] = not self.settings["mute"]
        if self.mpv_player:
            self.mpv_player.set("mute", self.settings["mute"])
        self._update_volume_button(
            0 if self.settings["mute"] else self.volume_slider.value()
        )
        self._schedule_settings()
        self._feedback("已静音" if self.settings["mute"] else f"取消静音（{self.volume_slider.value()}%）")

    def _update_volume_button(self, value):
        name = "muted" if value == 0 else "volume"
        if name != self._volume_icon_state:
            self.mute_btn.setProperty("iconName", name)
            self.mute_btn.setIcon(make_icon(name, self._theme["icon"], 22))
            self.mute_btn.setIconSize(QtCore.QSize(22, 22))
            self._volume_icon_state = name

    def _update_play_button(self, paused):
        name = "play" if paused else "pause"
        if name != self._play_icon_state:
            self.play_btn.setProperty("iconName", name)
            self.play_btn.setIcon(make_icon(name, self._theme["on_accent"], 26))
            self.play_btn.setIconSize(QtCore.QSize(26, 26))
            self._play_icon_state = name
        self.act_playpause.setText("播放" if paused else "暂停")

    SPEED_STEPS = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0, 4.0)

    def _show_speed_menu(self):
        menu = QMenu(self)
        current = self.settings["speed"]
        for value in self.SPEED_STEPS:
            act = menu.addAction(f"{value:g}x")
            act.setCheckable(True)
            act.setChecked(abs(current - value) < 0.01)
            act.triggered.connect(lambda _c=False, v=value: self.set_speed(v))
        menu.exec(self.speed_btn.mapToGlobal(self.speed_btn.rect().bottomLeft()))

    def step_speed(self, direction):
        current = float(self.settings.get("speed", 1.0))
        if direction > 0:
            higher = [s for s in self.SPEED_STEPS if s > current + 0.01]
            target = higher[0] if higher else self.SPEED_STEPS[-1]
        else:
            lower = [s for s in self.SPEED_STEPS if s < current - 0.01]
            target = lower[-1] if lower else self.SPEED_STEPS[0]
        self.set_speed(target)

    def set_speed(self, value):
        value = max(0.25, min(4.0, round(float(value), 2)))
        self.settings["speed"] = value
        if self.mpv_player:
            self.mpv_player.set("speed", value)
        self.speed_btn.setText(f"{value:g}x")
        self._schedule_settings()
        self._feedback(f"播放速度 {value:g}x")

    def set_aspect_ratio(self, value):
        self.settings["aspect"] = value
        for key, act in self.ratio_actions.items():
            act.setChecked(key == value)
        if self.mpv_player:
            self.mpv_player.set("video-aspect-override", "-1" if value == "auto" else value)
        self._schedule_settings()
        self._feedback(f"画面比例：{'适应窗口' if value == 'auto' else value}")

    def rotate_video_90(self):
        self.set_video_rotation((self._video_rotation + 90) % 360)

    def set_video_rotation(self, degrees):
        degrees = int(degrees) % 360
        self._video_rotation = degrees
        if self.mpv_player:
            self.mpv_player.set("video-rotate", degrees)
        self._feedback(f"画面旋转：{degrees}°")

    def toggle_mirror(self):
        if not self.mpv_player or not self._loaded:
            if hasattr(self, "act_mirror"):
                self.act_mirror.setChecked(self._mirror_enabled)
            self._feedback("请先打开视频后再切换镜像")
            return

        def _done(err):
            if err:
                self._mirror_enabled = False
                if hasattr(self, "act_mirror"):
                    self.act_mirror.setChecked(False)
                self._feedback("当前硬解模式不支持镜像滤镜，请切换为兼容硬解")
            else:
                self._mirror_enabled = not self._mirror_enabled
                if hasattr(self, "act_mirror"):
                    self.act_mirror.setChecked(self._mirror_enabled)
                self._feedback("水平镜像已" + ("开启" if self._mirror_enabled else "关闭"))

        self.mpv_player.command("vf", "toggle", "hflip", callback=_done)

    def set_hwdec_mode(self, mode):
        mode = self._normalized_hwdec(mode)
        self.settings["hwdec"] = mode
        for key, act in self.hwdec_actions.items():
            act.setChecked(key == mode)
        self._schedule_settings()
        if self.mpv_player:
            try:
                self.mpv_player.hwdec = mode
            except Exception:
                pass
        labels = {
            "auto-copy": "兼容硬解（复制模式）",
            "auto-safe": "原生硬解（零拷贝优先）",
            "no": "关闭（纯软解）",
        }
        self._feedback("硬件加速：" + labels.get(mode, mode))

    def _set_tool_active(self, btn, active, icon_name=None):
        if icon_name:
            btn.setProperty("iconName", icon_name)
        btn.setProperty("activeMode", "true" if active else "false")
        color = self._theme["accent"] if active else self._theme["icon"]
        name = str(btn.property("iconName") or "repeat")
        btn.setIcon(make_icon(name, color, max(16, btn.iconSize().width())))
        btn.style().unpolish(btn)
        btn.style().polish(btn)

    def cycle_loop_mode(self):
        idx = self.LOOP_CYCLE.index(self.loop_mode) if self.loop_mode in self.LOOP_CYCLE else 0
        self.set_loop_mode(self.LOOP_CYCLE[(idx + 1) % len(self.LOOP_CYCLE)])

    def set_loop_mode(self, mode):
        if mode not in self.LOOP_LABELS:
            mode = "off"
        self.loop_mode = mode
        self.settings["loop_mode"] = mode
        self.settings["loop"] = mode != "off"  # Backward compatibility key
        self._update_loop_ui()
        self._schedule_settings()
        self._feedback(f"循环模式：{self.LOOP_LABELS[mode]}")

    def _update_loop_ui(self):
        if hasattr(self, "loop_actions"):
            for key, act in self.loop_actions.items():
                act.setChecked(key == self.loop_mode)
        if hasattr(self, "loop_btn"):
            icon_name = "repeat_one" if self.loop_mode == "one" else "repeat"
            self._set_tool_active(self.loop_btn, self.loop_mode != "off", icon_name)
            self.loop_btn.setToolTip(f"循环模式：{self.LOOP_LABELS[self.loop_mode]}（点击切换）")

    def toggle_shuffle(self):
        self.shuffle_enabled = not self.shuffle_enabled
        self.settings["shuffle"] = self.shuffle_enabled
        self._shuffle_seen = {norm_path(self.current_path)} if self.current_path else set()
        self._shuffle_history.clear()
        self._update_shuffle_ui()
        self._schedule_settings()
        self._feedback("随机播放已" + ("开启" if self.shuffle_enabled else "关闭"))

    def _update_shuffle_ui(self):
        if hasattr(self, "act_shuffle"):
            self.act_shuffle.setChecked(self.shuffle_enabled)
        if hasattr(self, "shuffle_btn"):
            self._set_tool_active(self.shuffle_btn, self.shuffle_enabled, "shuffle")
            self.shuffle_btn.setToolTip("随机播放：" + ("开启" if self.shuffle_enabled else "关闭"))

    def _update_ab_ui(self):
        if not hasattr(self, "ab_chip"):
            return
        if self._ab_a is not None and self._ab_b is not None:
            self.ab_chip.setText(f"A-B {fmt_time(self._ab_a)}~{fmt_time(self._ab_b)} ×")
            self.ab_chip.setVisible(True)
        elif self._ab_a is not None:
            self.ab_chip.setText(f"A: {fmt_time(self._ab_a)} …")
            self.ab_chip.setVisible(True)
        else:
            self.ab_chip.setVisible(False)
        if hasattr(self, "progress"):
            self.progress.set_media_state(
                self._prop("duration", 0) or 0, self._ab_a, self._ab_b, self._theme["accent"]
            )

    def set_ab_a(self):
        position = self._prop("time_pos")
        if not self._loaded or not isinstance(position, (int, float)):
            self._feedback("请先播放媒体，再设置 A 点")
            return
        self._ab_a = float(position)
        self._ab_b = None
        self._ab_last_seek = 0.0
        self._update_ab_ui()
        self._feedback(f"已设置 A 点：{fmt_time(self._ab_a)}，请在终点设置 B 点")

    def set_ab_b(self):
        position = self._prop("time_pos")
        if not self._loaded or not isinstance(position, (int, float)):
            self._feedback("请先播放媒体，再设置 B 点")
            return
        if self._ab_a is None:
            self.set_ab_a()
            return
        position = float(position)
        if position <= self._ab_a + 0.25:
            self._feedback("B 点必须晚于 A 点至少 0.25 秒")
            return
        self._ab_b = position
        self._ab_last_seek = 0.0
        self._update_ab_ui()
        self._feedback(f"A-B 循环已启用：{fmt_time(self._ab_a)} → {fmt_time(self._ab_b)}")

    def clear_ab_loop(self):
        if self._ab_a is None and self._ab_b is None:
            return
        self._ab_a = self._ab_b = None
        self._ab_last_seek = 0.0
        self._update_ab_ui()
        self._feedback("已清除 A-B 片段循环")

    def _check_ab_loop(self, position):
        if self._ab_a is None or self._ab_b is None or self._desired_pause:
            return
        if self._prop("pause", False):
            return
        now = time.monotonic()
        if position >= self._ab_b - 0.12 and now - self._ab_last_seek > 0.55:
            self._ab_last_seek = now
            self.seek_to(self._ab_a)

    def _adjust_delay(self, kind):
        is_audio = kind == "audio"
        key = "audio_delay" if is_audio else "subtitle_delay"
        title = "音频同步延迟" if is_audio else "字幕同步延迟"
        value, ok = QInputDialog.getDouble(
            self,
            title,
            "延迟秒数（正数为延后，负数为提前）：",
            float(self.settings.get(key, 0.0)),
            -10.0,
            10.0,
            2,
        )
        if ok:
            self._set_delay(kind, value)

    def _nudge_delay(self, kind, delta):
        key = "audio_delay" if kind == "audio" else "subtitle_delay"
        self._set_delay(kind, round(float(self.settings.get(key, 0.0)) + delta, 2))

    def _set_delay(self, kind, value):
        key = "audio_delay" if kind == "audio" else "subtitle_delay"
        prop = "audio-delay" if kind == "audio" else "sub-delay"
        label = "音频延迟" if kind == "audio" else "字幕延迟"
        value = max(-10.0, min(10.0, round(float(value), 2)))
        self.settings[key] = value
        if self.mpv_player:
            self.mpv_player.set(
                prop,
                value,
                callback=lambda err: self._feedback(
                    f"同步设置失败：{err}" if err else f"{label}：{value:+.2f}s"
                ),
            )
        else:
            self._feedback(f"{label} {value:+.2f}s 已保存，将在下次播放生效")
        self._schedule_settings()

    def _adjust_subtitle_scale(self, delta):
        value = max(0.5, min(3.0, round(float(self.settings.get("subtitle_scale", 1.0)) + delta, 2)))
        self.settings["subtitle_scale"] = value
        if self.mpv_player:
            self.mpv_player.set("sub-scale", value)
        self._schedule_settings()
        self._feedback(f"字幕大小：{value:.1f}x")

    def _adjust_subtitle_position(self, delta):
        value = max(0, min(100, int(self.settings.get("subtitle_position", 100)) + delta))
        self.settings["subtitle_position"] = value
        if self.mpv_player:
            self.mpv_player.set("sub-pos", value)
        self._schedule_settings()
        self._feedback(f"字幕位置：{value}%")

    def _reset_subtitle_style(self):
        self.settings["subtitle_scale"] = 1.0
        self.settings["subtitle_position"] = 100
        self.settings["subtitle_delay"] = 0.0
        if self.mpv_player:
            self.mpv_player.set("sub-scale", 1.0)
            self.mpv_player.set("sub-pos", 100)
            self.mpv_player.set("sub-delay", 0.0)
        self._schedule_settings()
        self._feedback("字幕样式与延迟已恢复默认")

    def take_screenshot(self):
        if not self._loaded or not self._prop("width"):
            self._feedback("请先打开有画面的视频")
            return
        try:
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            stem = (
                Path(self.current_path).stem
                if os.path.isfile(self.current_path or "")
                else "screenshot"
            )
            stamp = QtCore.QDateTime.currentDateTime().toString("yyyyMMdd_HHmmss_zzz")
            target = SCREENSHOT_DIR / f"{stem[:100]}_{stamp}.png"

            def finished(error):
                self._feedback(
                    f"截图失败：{error}" if error else f"截图已保存：{target.name}"
                )

            self.mpv_player.command(
                "screenshot-to-file", str(target), "subtitles", callback=finished
            )
        except (OSError, MpvError) as exc:
            self._feedback(f"截图失败：{exc}")

    def open_screenshot_dir(self):
        try:
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(SCREENSHOT_DIR))):
                self._feedback("无法打开截图文件夹")
        except OSError as exc:
            self._feedback(str(exc))

    def _add_subtitle_file(self, path):
        if not self.mpv_player or not os.path.isfile(path):
            self._feedback("字幕文件不存在或播放器未准备好")
            return
        self.mpv_player.command(
            "sub-add",
            path,
            "select",
            callback=lambda err: self._feedback(
                f"字幕加载失败：{err}" if err else f"已加载字幕：{Path(path).name}"
            ),
        )

    def add_subtitle(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择字幕文件",
            self.last_dir if os.path.isdir(self.last_dir) else str(BASE_DIR),
            "字幕文件 (*.srt *.ass *.ssa *.sub *.vtt *.idx *.sup);;所有文件 (*.*)",
        )
        if path:
            self._queue_subtitle(path)

    def _show_subtitle_menu(self):
        menu = QMenu(self)
        menu_action(menu, "subtitle", "加载字幕文件...", self.add_subtitle)
        menu.addSeparator()
        self._fill_tracks_menu(menu, "sub")
        menu.addSeparator()
        menu_action(menu, "tune", "字幕同步延迟...", lambda: self._adjust_delay("subtitle"))
        menu_action(menu, None, "字幕提前 50 ms", lambda: self._nudge_delay("subtitle", -0.05))
        menu_action(menu, None, "字幕延后 50 ms", lambda: self._nudge_delay("subtitle", 0.05))
        style_menu = sub_menu(menu, "tune", "字幕样式调节")
        menu_action(style_menu, None, "字幕放大 (+10%)", lambda: self._adjust_subtitle_scale(0.1))
        menu_action(style_menu, None, "字幕缩小 (-10%)", lambda: self._adjust_subtitle_scale(-0.1))
        menu_action(style_menu, None, "字幕上移", lambda: self._adjust_subtitle_position(-2))
        menu_action(style_menu, None, "字幕下移", lambda: self._adjust_subtitle_position(2))
        menu_action(style_menu, None, "恢复字幕默认样式与延迟", self._reset_subtitle_style)
        menu.exec(self.subtitle_btn.mapToGlobal(self.subtitle_btn.rect().bottomLeft()))

    def _show_tracks_menu(self, kind):
        menu = QMenu(self)
        self._fill_tracks_menu(menu, kind)
        button = self.audio_btn if kind == "audio" else self.subtitle_btn
        menu.exec(button.mapToGlobal(button.rect().bottomLeft()))

    def _fill_tracks_menu(self, menu, kind):
        tracks = self._prop("track_list", []) or []
        property_name = "aid" if kind == "audio" else "sid"
        current = self._prop(property_name)
        none_act = menu.addAction("关闭字幕" if kind == "sub" else "禁用音轨")
        none_act.setCheckable(True)
        none_act.setChecked(current in (None, "no", False))
        none_act.triggered.connect(lambda _c=False: self._set_track(property_name, "no"))
        found = False
        for track in tracks:
            if track.get("type") != kind:
                continue
            found = True
            details = [
                str(v)
                for v in (track.get("title"), track.get("lang"), track.get("codec"))
                if v
            ]
            title = f"#{track.get('id')}" + (" · " + " · ".join(details) if details else "")
            act = menu.addAction(title)
            act.setCheckable(True)
            act.setChecked(bool(track.get("selected")))
            track_id = track.get("id")
            act.triggered.connect(
                lambda _c=False, i=track_id: self._set_track(property_name, i)
            )
        if not found:
            empty = menu.addAction("（当前媒体没有可用轨道）")
            empty.setEnabled(False)

    def _set_track(self, property_name, value):
        if not self.mpv_player or not self._loaded:
            return
        try:
            self.mpv_player.set(
                property_name,
                value,
                callback=lambda err: self._feedback(
                    f"切换轨道失败：{err}" if err else "已切换轨道"
                ),
            )
        except Exception:
            pass

    def _show_more_menu(self):
        menu = QMenu(self)
        menu_action(menu, "rotate", "顺时针旋转 90° (Ctrl+R)", self.rotate_video_90)
        act_m = menu.addAction("水平镜像翻转")
        act_m.setCheckable(True)
        act_m.setChecked(self._mirror_enabled)
        act_m.triggered.connect(self.toggle_mirror)
        menu.addSeparator()
        menu_action(menu, "tune", "画面色彩调节...", self._show_video_adjust)
        menu_action(menu, "info", "媒体详细信息", self._show_media_info)
        menu_action(menu, "snapshot", "截图", self.take_screenshot)
        menu_action(menu, "folder", "打开截图文件夹", self.open_screenshot_dir)
        menu.addSeparator()
        menu_action(menu, "link", "打开网络链接...", self.open_url_dialog)
        menu_action(menu, "clock", "从头开始播放", lambda: self.seek_to(0))
        menu.addSeparator()
        ab_menu = sub_menu(menu, "repeat", "A-B 片段循环")
        menu_action(ab_menu, None, "设置 A 点", self.set_ab_a)
        menu_action(ab_menu, None, "设置 B 点", self.set_ab_b)
        menu_action(ab_menu, None, "清除 A-B 循环", self.clear_ab_loop)
        menu_action(menu, "tune", "音频同步延迟...", lambda: self._adjust_delay("audio"))
        menu_action(menu, "tune", "字幕同步延迟...", lambda: self._adjust_delay("subtitle"))
        menu.exec(self.more_btn.mapToGlobal(self.more_btn.rect().bottomLeft()))

    def _show_video_context_menu(self, global_pos):
        menu = QMenu(self)
        is_paused = not (self._phase in ("loading", "playing") and not self._desired_pause)
        menu_action(
            menu,
            "play" if is_paused else "pause",
            "播放" if is_paused else "暂停",
            self.toggle_play_pause,
        )
        act_stop = menu_action(menu, "stop", "停止", self.stop)
        act_stop.setEnabled(self._phase != "idle")
        menu.addSeparator()
        menu_action(menu, "previous", "上一个", self.play_previous)
        menu_action(menu, "next", "下一个", self.play_next)
        menu.addSeparator()

        ratio_menu = sub_menu(menu, "aspect", "画面比例")
        for key, label in (
            ("auto", "适应窗口"),
            ("16:9", "16:9"),
            ("4:3", "4:3"),
            ("2.35:1", "2.35:1"),
            ("9:16", "9:16 竖屏"),
        ):
            act = ratio_menu.addAction(label)
            act.setCheckable(True)
            act.setChecked(key == self.settings.get("aspect", "auto"))
            act.triggered.connect(lambda _c=False, k=key: self.set_aspect_ratio(k))

        rotate_menu = sub_menu(menu, "rotate", "旋转与镜像")
        rotate_menu.addAction("顺时针旋转 90°", self.rotate_video_90)
        rotate_menu.addAction("重置为 0°", lambda: self.set_video_rotation(0))
        act_m = rotate_menu.addAction("水平镜像翻转")
        act_m.setCheckable(True)
        act_m.setChecked(self._mirror_enabled)
        act_m.triggered.connect(self.toggle_mirror)

        speed_menu = sub_menu(menu, "clock", "播放速度")
        cur_speed = self.settings["speed"]
        for value in self.SPEED_STEPS:
            act = speed_menu.addAction(f"{value:g}x")
            act.setCheckable(True)
            act.setChecked(abs(cur_speed - value) < 0.01)
            act.triggered.connect(lambda _c=False, v=value: self.set_speed(v))

        menu_action(menu, "subtitle", "字幕...", self._show_subtitle_menu)
        menu_action(menu, "audio", "音轨...", lambda: self._show_tracks_menu("audio"))
        ab_menu = sub_menu(menu, "repeat", "A-B 片段循环")
        menu_action(ab_menu, None, "设置 A 点", self.set_ab_a)
        menu_action(ab_menu, None, "设置 B 点", self.set_ab_b)
        menu_action(ab_menu, None, "清除 A-B 循环", self.clear_ab_loop)
        menu.addSeparator()
        menu_action(menu, "tune", "画面色彩调节...", self._show_video_adjust)
        menu_action(menu, "info", "媒体详细信息", self._show_media_info)
        act_snap = menu_action(menu, "snapshot", "截图", self.take_screenshot)
        act_snap.setEnabled(bool(self._loaded and self._prop("width")))
        menu_action(menu, "fullscreen", "全屏 / 退出全屏", self.toggle_fullscreen)
        menu.exec(global_pos)

    # -------------------------------------------------------------- dialogs

    def _show_video_adjust(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("画面色彩调节")
        dialog.setMinimumWidth(390)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        form.setSpacing(12)
        sliders = {}

        for label, prop in (
            ("亮度", "brightness"),
            ("对比度", "contrast"),
            ("饱和度", "saturation"),
            ("伽马", "gamma"),
        ):
            row_widget = QWidget()
            row_layout = QHBoxLayout(row_widget)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(10)

            slider = QSlider(Qt.Horizontal)
            slider.setRange(-100, 100)
            init_val = int(self._prop(prop, self.settings.get(prop, 0)) or 0)
            slider.setValue(init_val)

            val_label = QLabel(f"{init_val:+d}" if init_val else "0")
            val_label.setObjectName("valueLabel")
            val_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

            def on_change(v, p=prop, lbl=val_label):
                lbl.setText(f"{v:+d}" if v else "0")
                self._set_video_prop(p, v)

            slider.valueChanged.connect(on_change)
            sliders[prop] = slider
            row_layout.addWidget(slider, 1)
            row_layout.addWidget(val_label)
            form.addRow(label, row_widget)

        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Reset | QDialogButtonBox.Close)
        buttons.button(QDialogButtonBox.Reset).setText("全部重置")
        buttons.button(QDialogButtonBox.Close).setText("关闭")
        buttons.button(QDialogButtonBox.Reset).clicked.connect(
            lambda: [s.setValue(0) for s in sliders.values()]
        )
        buttons.button(QDialogButtonBox.Close).clicked.connect(dialog.close)
        layout.addWidget(buttons)
        dialog.exec()

    def _set_video_prop(self, name, value):
        self.settings[name] = int(value)
        self._schedule_settings()
        if self.mpv_player:
            try:
                self.mpv_player.set(name, int(value), quiet=True)
            except Exception:
                pass

    def _show_media_info(self):
        if not self.mpv_player or not self.current_path:
            QMessageBox.information(self, "媒体详细信息", "当前没有正在播放的媒体。")
            return
        fps = self._prop("container_fps") or self._prop("estimated_frame_fps") or "-"
        if isinstance(fps, float):
            fps = f"{fps:.3f} fps"
        rows = [
            ("媒体路径", self.current_path),
            ("媒体标题", self._prop("media_title", "-") or "-"),
            ("总时长", fmt_time(self._prop("duration", 0))),
            ("视频分辨率", f"{self._prop('width', '-')} × {self._prop('height', '-')}"),
            ("视频编码", self._prop("video_format", "-")),
            ("音频编码", self._prop("audio_format", "-")),
            ("视频帧率", fps),
            ("当前硬解状态", self._prop("hwdec_current", "no")),
            ("画面旋转", f"{self._video_rotation}°" + ("（已镜像）" if self._mirror_enabled else "")),
            ("当前音量", f"{self._prop('volume', '-')}%"),
            ("播放速度", f"{self.settings.get('speed', 1.0):g}x"),
            ("音频延迟", f"{self.settings.get('audio_delay', 0.0):+.2f} 秒"),
            ("字幕延迟", f"{self.settings.get('subtitle_delay', 0.0):+.2f} 秒"),
            (
                "音轨数量",
                sum(1 for t in (self._prop("track_list", []) or []) if t.get("type") == "audio"),
            ),
            (
                "字幕轨道数量",
                sum(1 for t in (self._prop("track_list", []) or []) if t.get("type") == "sub"),
            ),
        ]
        text = "\n".join(f"{name}：{value}" for name, value in rows)
        QMessageBox.information(self, "媒体详细信息", text)

    def open_file_dialog(self, play=True):
        media_patterns = " ".join("*" + ext for ext in sorted(VIDEO_EXT))
        sub_patterns = " ".join("*" + ext for ext in sorted(SUBTITLE_EXT))
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "打开媒体文件" if play else "添加媒体到播放列表",
            self.last_dir if os.path.isdir(self.last_dir) else str(BASE_DIR),
            f"媒体文件 ({media_patterns});;字幕文件 ({sub_patterns});;所有文件 (*.*)",
        )
        if paths:
            self.open_paths(paths, play=play)

    def open_folder_dialog(self):
        directory = QFileDialog.getExistingDirectory(
            self,
            "选择文件夹",
            self.last_dir if os.path.isdir(self.last_dir) else str(BASE_DIR),
        )
        if directory:
            self._handle_dropped_paths([directory])

    def open_url_dialog(self):
        url, ok = QInputDialog.getText(
            self, "打开网络链接", "请输入媒体直链地址（http / https / rtsp / rtmp 等）："
        )
        if ok and url.strip():
            self.play_url(url.strip())

    def show_shortcuts(self):
        QMessageBox.information(
            self,
            "快捷键说明",
            "空格：播放 / 暂停\n"
            "← / →：后退 / 前进 5 秒（Ctrl + 方向键：60 秒）\n"
            "↑ / ↓：音量增减 5%（画面区鼠标滚轮同效）\n"
            "[ / ]：减速 / 加速播放　Backspace：恢复 1.0x 原速\n"
            "P / N：上一个 / 下一个\n"
            "M：静音 / 取消静音\n"
            ", / .：逐帧后退 / 逐帧前进\n"
            "Ctrl + R：画面顺时针旋转 90°\n"
            "F11：全屏 / 退出全屏（双击画面同效）\n"
            "Esc：清空播放列表搜索框 / 退出全屏\n"
            "Ctrl + S：视频画面截图\n"
            "Ctrl + F：定位并搜索播放列表\n"
            "Ctrl + Alt + A / B：设置 A-B 循环起点与终点\n"
            "Ctrl + Alt + Shift + B：清除 A-B 循环\n"
            "回车 / Delete（播放列表焦点时）：播放选中项 / 移除选中项\n"
            "Ctrl + O：打开文件　Ctrl + Shift + O：打开文件夹　Ctrl + U：打开链接\n"
            "Ctrl + Q：退出程序",
        )

    def show_about(self):
        QMessageBox.about(
            self,
            "关于",
            "光影影音 · 单文件增强版\n\n"
            "基于 PySide6 + libmpv C/Render API（事件唤醒架构）。\n"
            f"内核版本：{self._prop('mpv_version', '按需延迟加载（尚未初始化）')}\n"
            "直接调用同目录 libmpv-2.dll，无需安装 python-mpv。\n"
            "支持高清硬解、纯音频专属视图、外挂字幕模糊匹配、A-B 片段可视化循环、"
            "画面旋转镜像、色彩持久调节与无损断点续播。\n"
            f"当前主题：{self._theme['name']}。",
        )

    # ----------------------------------------------------------- fullscreen

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.exit_fullscreen()
        else:
            self._fullscreen_was_max = self.isMaximized()
            self.showFullScreen()
            self._enter_fullscreen_ui()

    def exit_fullscreen(self):
        if self.isFullScreen():
            if self._fullscreen_was_max:
                self.showMaximized()
            else:
                self.showNormal()
            self._leave_fullscreen_ui()

    def _enter_fullscreen_ui(self):
        self.header.setVisible(False)
        self.playlist_card.setVisible(False)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(0)
        self.video_card.setStyleSheet("QWidget#videoCard { border:none; border-radius:0px; }")
        self._update_fullscreen_icon(True)
        self._on_activity()

    def _leave_fullscreen_ui(self):
        self.header.setVisible(True)
        self.playlist_card.setVisible(bool(self.settings.get("playlist_visible", True)))
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(0)
        self.video_card.setStyleSheet("")
        self.control_card.setVisible(True)
        self.video_pane.unsetCursor()
        self.audio_state.unsetCursor()
        self._update_fullscreen_icon(False)
        self._auto_hide_timer.stop()

    def _update_fullscreen_icon(self, fullscreen):
        name = "exit_fullscreen" if fullscreen else "fullscreen"
        self.fullscreen_btn.setProperty("iconName", name)
        self.fullscreen_btn.setIcon(make_icon(name, self._theme["icon"], 22))
        self.fullscreen_btn.setIconSize(QtCore.QSize(22, 22))

    def _on_activity(self):
        if not self.isFullScreen():
            return
        self.control_card.setVisible(True)
        self.video_pane.unsetCursor()
        self.audio_state.unsetCursor()
        self._auto_hide_timer.start(2800)

    def _hide_controls(self):
        if self.isFullScreen():
            if (
                self.control_card.underMouse()
                or self._seeking
                or QApplication.activePopupWidget()
                or QApplication.activeModalWidget()
            ):
                self._auto_hide_timer.start(1000)
                return
            self.control_card.setVisible(False)
            self.video_pane.setCursor(Qt.BlankCursor)
            self.audio_state.setCursor(Qt.BlankCursor)

    # -------------------------------------------------------------- dropped

    def _expand_dropped_paths(self, paths):
        files = []
        for path in paths:
            try:
                p = Path(path)
                if p.is_dir():
                    files.extend(
                        str(x)
                        for x in sorted(p.iterdir(), key=lambda x: x.name.casefold())
                        if x.is_file() and is_video(x)
                    )
                elif p.is_file():
                    files.append(str(p))
            except OSError as exc:
                self._feedback(f"读取目录失败：{exc}")
        return files

    def _handle_dropped_paths(self, paths):
        self._set_drag_active(False)
        files = self._expand_dropped_paths(paths)
        if files:
            self.open_paths(files, play=True)
        else:
            self._feedback("未找到可播放的媒体文件")

    def _handle_playlist_dropped_paths(self, paths):
        self._set_drag_active(False)
        files = self._expand_dropped_paths(paths)
        if files:
            self.open_paths(files, play=(self._phase == "idle"))
        else:
            self._feedback("未找到可导入的媒体文件")

    # -------------------------------------------------------------- feedback

    def _feedback(self, text):
        if self._closing:
            return
        self.toast_label.setText(text)
        self.toast_label.setToolTip(text)
        self._toast_timer.start(3000)
        if self.mpv_player and self._loaded:
            try:
                self.mpv_player.command("show-text", text, 1800, quiet=True)
            except MpvError:
                pass

    # -------------------------------------------------------------- settings

    def _load_settings(self):
        defaults = {
            "volume": 80,
            "last_dir": "",
            "resume": {},
            "hwdec": "auto-copy",
            "loop": False,
            "loop_mode": "off",
            "shuffle": False,
            "aspect": "auto",
            "recent": [],
            "playlist": [],
            "playlist_visible": True,
            "mute": False,
            "speed": 1.0,
            "theme": "jade",
            "always_on_top": False,
            "show_remaining_time": False,
            "audio_delay": 0.0,
            "subtitle_delay": 0.0,
            "subtitle_scale": 1.0,
            "subtitle_position": 100,
            "brightness": 0,
            "contrast": 0,
            "saturation": 0,
            "gamma": 0,
            "window_width": 1220,
            "window_height": 770,
            "window_maximized": False,
            "splitter_sizes": [920, 300],
        }
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict):
                return defaults
        except (OSError, ValueError):
            return defaults

        for key in (
            "loop",
            "shuffle",
            "playlist_visible",
            "mute",
            "always_on_top",
            "show_remaining_time",
            "window_maximized",
        ):
            if isinstance(data.get(key), bool):
                defaults[key] = data[key]

        if data.get("loop_mode") in ("off", "list", "one"):
            defaults["loop_mode"] = data["loop_mode"]
        elif isinstance(data.get("loop"), bool):
            defaults["loop_mode"] = "list" if data["loop"] else "off"
        defaults["loop"] = defaults["loop_mode"] != "off"

        if isinstance(data.get("last_dir"), str):
            defaults["last_dir"] = data["last_dir"]
        if data.get("hwdec") in ("no", "auto", "auto-safe", "auto-copy", "auto-safe-copy"):
            defaults["hwdec"] = data["hwdec"]
        if data.get("aspect") in ("auto", "4:3", "16:9", "2.35:1", "9:16"):
            defaults["aspect"] = data["aspect"]
        if data.get("theme") in THEMES:
            defaults["theme"] = data["theme"]

        int_keys = {
            "volume",
            "subtitle_position",
            "brightness",
            "contrast",
            "saturation",
            "gamma",
            "window_width",
            "window_height",
        }
        ranges = [
            ("volume", 0, 130),
            ("speed", 0.25, 4.0),
            ("audio_delay", -10.0, 10.0),
            ("subtitle_delay", -10.0, 10.0),
            ("subtitle_scale", 0.5, 3.0),
            ("subtitle_position", 0, 100),
            ("brightness", -100, 100),
            ("contrast", -100, 100),
            ("saturation", -100, 100),
            ("gamma", -100, 100),
            ("window_width", 880, 7680),
            ("window_height", 560, 4320),
        ]
        for key, low, high in ranges:
            val = data.get(key)
            if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
                clamped = max(low, min(high, val))
                defaults[key] = int(clamped) if key in int_keys else float(clamped)

        sp = data.get("splitter_sizes")
        if (
            isinstance(sp, list)
            and len(sp) == 2
            and all(isinstance(x, int) and not isinstance(x, bool) and x >= 150 for x in sp)
        ):
            defaults["splitter_sizes"] = sp

        for key in ("recent", "playlist"):
            if isinstance(data.get(key), list):
                seen = set()
                for p in data[key]:
                    if isinstance(p, str) and p and "\x00" not in p and norm_path(p) not in seen:
                        seen.add(norm_path(p))
                        defaults[key].append(p)
                if key == "recent":
                    defaults[key] = defaults[key][:RECENT_MAX]

        if isinstance(data.get("resume"), dict):
            defaults["resume"] = {
                norm_path(k): float(v)
                for k, v in data["resume"].items()
                if isinstance(k, str)
                and "\x00" not in k
                and isinstance(v, (int, float))
                and not isinstance(v, bool)
                and math.isfinite(v)
                and v > 0
            }
        return defaults

    def _restore_window_layout(self):
        w = int(self.settings.get("window_width", 1220))
        h = int(self.settings.get("window_height", 770))
        screen = QApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            w = min(w, max(880, avail.width()))
            h = min(h, max(560, avail.height()))
        self.resize(w, h)
        sp = self.settings.get("splitter_sizes")
        if isinstance(sp, list) and len(sp) == 2:
            self.splitter.setSizes(sp)

    def _capture_window_layout(self):
        if not self.isFullScreen():
            self.settings["window_maximized"] = bool(self.isMaximized())
            if not self.isMaximized():
                self.settings["window_width"] = max(880, self.width())
                self.settings["window_height"] = max(560, self.height())
            if self.playlist_card.isVisible():
                sizes = self.splitter.sizes()
                if len(sizes) == 2 and all(s >= 150 for s in sizes):
                    self.settings["splitter_sizes"] = sizes

    def _schedule_layout_save(self):
        if not self._closing and not self.isFullScreen():
            self._capture_window_layout()
            self._schedule_settings()

    def _save_settings(self):
        self.settings["last_dir"] = self.last_dir
        temp = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=BASE_DIR,
                prefix=".settings-",
                suffix=".tmp",
                delete=False,
            ) as f:
                temp = Path(f.name)
                json.dump(self.settings, f, ensure_ascii=False, indent=2, allow_nan=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, SETTINGS_FILE)
            self._settings_error = False
        except (OSError, ValueError) as exc:
            logging.warning("保存设置失败: %s", exc)
            if not self._settings_error and not self._closing:
                self._settings_error = True
                self._feedback("设置保存失败，请检查程序目录写入权限")
        finally:
            if temp and temp.exists():
                try:
                    temp.unlink()
                except OSError:
                    pass

    # ---------------------------------------------------------------- events

    def _set_drag_active(self, active):
        if active == self._drag_active:
            return
        self._drag_active = active
        self.video_card.setProperty("dragActive", "true" if active else "false")
        self.video_card.style().unpolish(self.video_card)
        self.video_card.style().polish(self.video_card)
        if active:
            self.toast_label.setText("松开鼠标即可导入媒体")
        elif self.toast_label.text() == "松开鼠标即可导入媒体":
            self.toast_label.setText("")

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            self._set_drag_active(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self._set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        self._set_drag_active(False)
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if paths:
            self._handle_dropped_paths(paths)
            event.acceptProposedAction()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "_settings_timer"):
            self._schedule_layout_save()

    def showEvent(self, event):
        super().showEvent(event)
        try:
            apply_dark_titlebar(int(self.winId()))
        except Exception:
            pass

    def closeEvent(self, event):
        self._closing = True
        for timer in (
            self.tick_timer,
            self._event_timer,
            self._save_timer,
            self._settings_timer,
            self._auto_hide_timer,
            self._toast_timer,
        ):
            timer.stop()
        QApplication.instance().removeEventFilter(self)
        self._save_position(flush=True)
        self._pending_request = None
        self.video_pane.release_renderer()
        if self.mpv_player:
            self.mpv_player.close()
            self.mpv_player = None
        self.video_pane.core = None
        super().closeEvent(event)

    def _schedule_settings(self):
        if hasattr(self, "_settings_timer") and not self._closing:
            self._settings_timer.start()

    def _update_actions(self):
        active = self._phase in ("loading", "playing")
        self.stop_btn.setEnabled(self._phase != "idle")
        self.snapshot_btn.setEnabled(bool(self._loaded and self._prop("width")))
        self.audio_btn.setEnabled(self._loaded)
        self.progress.setEnabled(
            bool(self._loaded and self._prop("seekable", False) and self._prop("duration", 0))
        )
        self._update_play_button(not active or self._desired_pause)

    def _preview_seek(self, value):
        duration = self._prop("duration", 0) or 0
        if duration > 0:
            preview_pos = value / self.progress.maximum() * duration
            self.time_cur.setText(fmt_time(preview_pos))
            if self.show_remaining_time:
                self.time_total.setText(self._format_total_or_remaining(preview_pos, duration))

    def _queue_subtitle(self, path):
        if self._pending_request:
            if path not in self._pending_request[1]:
                self._pending_request[1].append(path)
        elif self._phase == "loading":
            if path not in self._request_subs:
                self._request_subs.append(path)
        elif self._loaded:
            self._add_subtitle_file(path)
        else:
            if path not in self._pending_subs:
                self._pending_subs.append(path)
            self._feedback("字幕将在下次媒体加载时挂载")

    def _renderer_ready(self):
        if not self._closing and self._phase == "preparing" and self.video_pane.renderer:
            self._begin_pending()

    def _renderer_error(self, message):
        if self._closing or not self.mpv_player:
            return
        self._save_position(flush=False)
        self._pending_request = None
        self.video_pane.release_renderer()
        self.mpv_player.close()
        self.mpv_player = None
        self.video_pane.core = None
        self._reset_playback("渲染器初始化失败")
        QMessageBox.critical(
            self,
            "视频渲染失败",
            message + "\n请检查 OpenGL 显卡驱动和 libmpv DLL 版本。",
        )

    def _begin_pending(self):
        if not self._pending_request or not self.mpv_player:
            self._reset_playback("已停止")
            return
        path, subs = self._pending_request
        self._pending_request = None
        if (
            self.current_path
            and norm_path(self.current_path) != norm_path(path)
            and self.shuffle_enabled
            and not self._shuffle_back
        ):
            self._shuffle_history.append(norm_path(self.current_path))
        self._shuffle_back = False
        self._generation += 1
        generation = self._generation
        self.current_path = path
        self.current_index = self._find_playlist_index(path)
        if self.current_index >= 0:
            self._shuffle_seen.add(norm_path(path))
        self._request_subs = subs
        self._phase = "loading"
        self._entry_id = None
        self._load_ack = self._stop_ack = self._end_seen = self._stop_sent = False
        self._loaded = False
        self._desired_pause = False
        self._last_position = self._last_duration = self._resume_wait = None
        self._last_saved_pos = None
        self._last_badge = ""
        self._seeking = False
        self._ab_a = self._ab_b = None
        self._ab_last_seek = 0.0
        self._video_rotation = 0
        self._mirror_enabled = False
        if hasattr(self, "act_mirror"):
            self.act_mirror.setChecked(False)
        self._update_ab_ui()
        self.mpv_player.clear_file_properties()

        name = Path(path).name if os.path.isfile(path) else path
        if is_audio_only_ext(path):
            self.audio_state.set_track_info(name, "正在加载音频…")
            self.stack.setCurrentWidget(self.audio_state)
        else:
            self.stack.setCurrentWidget(self.video_pane)

        self.name_label.setText(name)
        self.name_label.setToolTip(path)
        self.info_label.setText("加载中…")
        self.info_label.setToolTip("")
        self.setWindowTitle(name + " - 光影影音")
        self.progress.setValue(0)
        self.time_cur.setText("00:00")
        self.time_total.setText("00:00")
        self._update_playlist_selection()
        self._update_actions()
        try:
            self.mpv_player.set("pause", False, quiet=True)
            self.mpv_player.set("video-rotate", 0, quiet=True)
            self.mpv_player.command("vf", "clr", "", quiet=True)
            self.mpv_player.command(
                "loadfile",
                path,
                "replace",
                callback=lambda err: self._load_reply(err)
                if generation == self._generation
                else None,
            )
        except MpvError as exc:
            self._load_reply(str(exc))

    def _load_reply(self, error):
        self._load_ack = True
        if error:
            if self._phase == "stopping":
                self._end_seen = True
                self._request_stop()
            else:
                self._reset_playback("加载失败")
                self._feedback("加载失败：" + error)
            return
        if self._phase == "stopping":
            self._request_stop()

    def _request_stop(self):
        if not self._load_ack or self._stop_sent or not self.mpv_player:
            return
        self._stop_sent = True
        generation = self._generation
        try:
            self.mpv_player.command(
                "stop",
                callback=lambda err: self._stop_reply(err)
                if generation == self._generation
                else None,
            )
        except MpvError as exc:
            self._stop_reply(str(exc))

    def _stop_reply(self, error):
        self._stop_ack = True
        if error:
            self._renderer_error("停止播放失败：" + error)
            return
        self._finish_stop()

    def _finish_stop(self):
        if self._phase != "stopping" or not self._stop_ack:
            return
        idle_now = bool(self._prop("idle_active", False))
        if self._entry_id is not None and not self._end_seen and not idle_now:
            return
        if self._pending_request:
            self._begin_pending()
        else:
            self._reset_playback(getattr(self, "_stop_label", "已停止"))

    def _reset_playback(self, label="未打开文件"):
        self._phase = "idle"
        self._generation += 1
        self.video_pane.cancel_pending_click()
        self.audio_state.cancel_pending_click()
        self._loaded = False
        self.current_path = None
        self.current_index = -1
        self._entry_id = None
        self._request_subs.clear()
        self._last_position = self._last_duration = self._resume_wait = None
        self._last_saved_pos = None
        self._last_badge = ""
        self._seeking = False
        self._desired_pause = False
        self._ab_a = self._ab_b = None
        self._ab_last_seek = 0.0
        self._video_rotation = 0
        self._mirror_enabled = False
        if hasattr(self, "act_mirror"):
            self.act_mirror.setChecked(False)
        self._update_ab_ui()
        self.progress.setValue(0)
        self.time_cur.setText("00:00")
        self.time_total.setText("00:00")
        self.stack.setCurrentWidget(self.empty_state)
        self.name_label.setText(label)
        self.name_label.setToolTip("")
        self.info_label.setText("拖入媒体或点击右上角「打开文件」")
        self.setWindowTitle("光影影音")
        self._update_playlist_selection()
        self._update_actions()

    def _poll_mpv(self):
        if self.mpv_player and not self._closing:
            try:
                more = self.mpv_player.poll(self._mpv_event)
                if more and not self._closing:
                    QTimer.singleShot(0, self._poll_mpv)
            except Exception as exc:
                logging.exception("libmpv event error")
                self._renderer_error(str(exc))

    def _mpv_event(self, event, *data):
        if self._closing:
            return
        if event == "start":
            if self._phase in ("loading", "stopping", "playing"):
                self._entry_id = data[0]
                self._end_seen = False
        elif event == "loaded":
            if self._phase == "loading":
                self._on_file_loaded()
        elif event == "end":
            entry, reason, error = data
            if self._entry_id is not None and entry != self._entry_id:
                return
            if reason == 5:  # Redirect: mpv may start a replacement entry.
                if self._phase == "stopping":
                    self._end_seen = True
                    self._finish_stop()
                else:
                    self._entry_id = None
                    self._loaded = False
                    self._phase = "loading"
                return
            if self._phase == "stopping":
                self._end_seen = True
                self._finish_stop()
            elif self._phase in ("loading", "playing"):
                if reason == 0 and self._loaded:
                    self._on_playback_finished()
                else:
                    self._save_position(flush=False)
                    name = self.name_label.text()
                    self._reset_playback("播放失败" if error or reason == 4 else "播放结束")
                    if error or reason == 4:
                        self._feedback(f"无法播放 {name}：{error or '未知错误'}")
        elif event == "property":
            name, value = data
            if name == "idle-active" and value is True and self._phase == "stopping":
                self._end_seen = True
                self._finish_stop()
                return
            if name == "pause" and isinstance(value, bool) and self._phase == "playing":
                self._desired_pause = value
            if (
                name == "time-pos"
                and isinstance(value, (int, float))
                and math.isfinite(value)
                and self._phase in ("loading", "playing")
            ):
                self._last_position = value
            elif (
                name == "duration"
                and isinstance(value, (int, float))
                and math.isfinite(value)
                and self._phase in ("loading", "playing")
            ):
                self._last_duration = value
            elif name in ("width", "height", "audio-format", "video-format", "hwdec-current"):
                if self._loaded:
                    self._update_media_badge()
                    self._sync_media_surface()
                    self.snapshot_btn.setEnabled(bool(self._loaded and self._prop("width")))
            if self._loaded and name in ("duration", "seekable"):
                self._try_restore()
        elif event == "command-error":
            self._feedback(f"操作失败（{data[0]}）：{data[1]}")
        elif event == "overflow":
            logging.warning("libmpv 事件队列满，已自动重新同步媒体属性")
        elif event == "shutdown":
            self._renderer_error("libmpv 内核已退出")

    def _try_restore(self):
        saved = self._resume_wait
        duration = self._prop("duration", 0) or 0
        if saved is None or not self._loaded or duration <= 0 or not self._prop("seekable", False):
            return
        self._resume_wait = None
        if 10 < saved < duration - 10:
            self.mpv_player.command(
                "seek",
                saved,
                "absolute+exact",
                callback=lambda err: self._feedback(
                    "恢复进度失败：" + err if err else f"已从 {fmt_time(saved)} 继续播放"
                ),
            )

    def eventFilter(self, watched, event):
        if (
            sys.platform == "win32"
            and isinstance(watched, QDialog)
            and event.type() == QtCore.QEvent.Show
        ):
            try:
                apply_dark_titlebar(int(watched.winId()))
            except Exception:
                pass
        if event.type() == QtCore.QEvent.WindowDeactivate and self._drag_active:
            self._set_drag_active(False)
        if (
            watched is getattr(self, "playlist_search", None)
            and event.type() == QtCore.QEvent.ShortcutOverride
        ):
            if event.key() != Qt.Key_Escape:
                event.accept()
                return True
        if self.isFullScreen() and event.type() in (
            QtCore.QEvent.MouseMove,
            QtCore.QEvent.MouseButtonPress,
            QtCore.QEvent.Wheel,
        ):
            if isinstance(watched, QWidget) and (watched is self or self.isAncestorOf(watched)):
                self._on_activity()
        return super().eventFilter(watched, event)


def main():
    locale.setlocale(locale.LC_NUMERIC, "C")
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    if sys.platform == "win32":
        QApplication.setAttribute(Qt.AA_UseDesktopOpenGL)
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    fmt = QtGui.QSurfaceFormat()
    fmt.setRenderableType(QtGui.QSurfaceFormat.OpenGL)
    fmt.setVersion(3, 3)
    fmt.setProfile(QtGui.QSurfaceFormat.CoreProfile)
    QtGui.QSurfaceFormat.setDefaultFormat(fmt)
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        QtCore.Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QtGui.QFont("Microsoft YaHei UI", 9))
    window = PlayerWindow()
    if window.settings.get("window_maximized", False):
        window.showMaximized()
    else:
        window.show()
    arguments = sys.argv[1:]
    if arguments:
        def open_args():
            local = [arg for arg in arguments if os.path.exists(arg)]
            if local:
                window._handle_dropped_paths(local)
            else:
                window.play_url(arguments[0])

        QTimer.singleShot(0, open_args)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())