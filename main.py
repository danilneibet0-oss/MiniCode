"""Точка входа и главное окно простого редактора кода."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import re
import sys
import webbrowser

from PyQt6.QtCore import (
    QAbstractNativeEventFilter,
    QEvent,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    pyqtSignal,
)
from PyQt6.QtGui import (
    QAction,
    QActionGroup,
    QCloseEvent,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QKeySequence,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QTextDocument,
)
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from editor import CodeEditor
from highlighter import (
    LANGUAGES,
    PRIMARY_EXTENSIONS,
    detect_language,
    detect_language_from_content,
)
from updater import (
    GITHUB_REPO,
    UpdateCheckThread,
    UpdateDownloadThread,
    get_current_install_dir,
    launch_installer_and_update,
)

APP_VERSION = "1.2.6"
APP_TITLE = f"MiniCode v{APP_VERSION} — Редактор кода"

# Цвета в стиле тёмного Windows 11 Блокнота
TITLEBAR_BG = "#181818"
TOOLBAR_BG = "#252526"
EDITOR_BG = "#1E1E1E"
TAB_HOVER_BG = "#2A2A2A"
TAB_DIVIDER_COLOR = "#3A3A3A"
ACCENT_COLOR = "#007ACC"

DARK_STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {EDITOR_BG};
    color: #D4D4D4;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}}
QMenu {{
    background-color: #252526;
    color: #E0E0E0;
    border: 1px solid #3E3E42;
    border-radius: 6px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: #094771;
    color: #FFFFFF;
}}
QMenu::separator {{
    height: 1px;
    background-color: #383838;
    margin: 4px 8px;
}}
QPlainTextEdit {{
    background-color: {EDITOR_BG};
    color: #D4D4D4;
    border: none;
    selection-background-color: #264F78;
    selection-color: #FFFFFF;
}}
QScrollBar:vertical {{
    background-color: {EDITOR_BG};
    width: 12px;
    margin: 0px;
}}
QScrollBar::handle:vertical {{
    background-color: #424242;
    min-height: 28px;
    border-radius: 5px;
    margin: 2px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: #555555;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: none;
    height: 0px;
}}
QScrollBar:horizontal {{
    background-color: {EDITOR_BG};
    height: 12px;
    margin: 0px;
}}
QScrollBar::handle:horizontal {{
    background-color: #424242;
    min-width: 28px;
    border-radius: 5px;
    margin: 2px;
}}
QScrollBar::handle:horizontal:hover {{
    background-color: #555555;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: none;
    width: 0px;
}}
QStatusBar {{
    background-color: {ACCENT_COLOR};
    color: #FFFFFF;
    font-size: 12px;
}}
QStatusBar QLabel {{
    background-color: transparent;
    color: #FFFFFF;
    padding: 0 8px;
}}
QLineEdit {{
    background-color: #3C3C3C;
    color: #FFFFFF;
    border: 1px solid #555555;
    border-radius: 4px;
    padding: 4px 8px;
}}
QLineEdit:focus {{
    border: 1px solid {ACCENT_COLOR};
}}
QPushButton {{
    background-color: #3A3D41;
    color: #FFFFFF;
    border: none;
    border-radius: 4px;
    padding: 5px 12px;
}}
QPushButton:hover {{
    background-color: #45494E;
}}
QToolButton {{
    background-color: transparent;
    color: #D4D4D4;
    border: none;
    border-radius: 4px;
    padding: 4px 8px;
}}
QToolButton:hover {{
    background-color: #353537;
    color: #FFFFFF;
}}
QToolButton:pressed {{
    background-color: #2D2D30;
}}
QToolButton:checked {{
    background-color: #37373D;
    color: #FFFFFF;
}}
QToolButton::menu-indicator {{
    image: none;
    width: 0px;
}}
"""

FILE_FILTER = (
    "Все файлы (*.*);;"
    "Файл MiniCode (*.mcode);;"
    "Python (*.py *.pyw);;"
    "SQL (*.sql *.sqlite *.ddl *.dml);;"
    "JavaScript / TypeScript (*.js *.jsx *.ts *.tsx);;"
    "HTML / XML (*.html *.htm *.xml *.svg);;"
    "CSS (*.css *.scss);;"
    "C / C++ / C# / Java (*.c *.h *.cpp *.hpp *.cs *.java);;"
    "JSON (*.json);;"
    "Markdown (*.md);;"
    "Текст (*.txt)"
)

# Готовые шаблоны SQL-запросов для быстрой вставки
SQL_TEMPLATES: list[tuple[str, str]] = [
    (
        "SELECT — выборка",
        "SELECT col1, col2\nFROM table_name\nWHERE condition = 'value'\nORDER BY col1 ASC\nLIMIT 50;\n",
    ),
    (
        "SELECT + INNER JOIN",
        "SELECT a.id, a.name, b.title\n"
        "FROM table_a AS a\n"
        "INNER JOIN table_b AS b ON b.a_id = a.id\n"
        "WHERE a.is_active = TRUE\n"
        "ORDER BY a.id DESC;\n",
    ),
    (
        "SELECT + LEFT JOIN",
        "SELECT a.id, a.name, b.value\n"
        "FROM table_a AS a\n"
        "LEFT JOIN table_b AS b ON b.a_id = a.id\n"
        "WHERE b.id IS NULL;\n",
    ),
    (
        "GROUP BY / HAVING",
        "SELECT category, COUNT(*) AS total, AVG(price) AS avg_price\n"
        "FROM products\n"
        "GROUP BY category\n"
        "HAVING COUNT(*) > 5\n"
        "ORDER BY total DESC;\n",
    ),
    (
        "CTE (WITH запрос)",
        "WITH filtered AS (\n"
        "    SELECT id, user_id, amount\n"
        "    FROM orders\n"
        "    WHERE amount > 100\n"
        ")\n"
        "SELECT user_id, SUM(amount) AS total_amount\n"
        "FROM filtered\n"
        "GROUP BY user_id;\n",
    ),
    (
        "INSERT INTO — вставка",
        "INSERT INTO table_name (col1, col2, col3)\n"
        "VALUES ('value1', 123, CURRENT_TIMESTAMP);\n",
    ),
    (
        "UPDATE — обновление",
        "UPDATE table_name\n"
        "SET col1 = 'new_value',\n"
        "    updated_at = CURRENT_TIMESTAMP\n"
        "WHERE id = 1;\n",
    ),
    (
        "DELETE — удаление",
        "DELETE FROM table_name\n"
        "WHERE id = 1;\n",
    ),
    (
        "CREATE TABLE — создание таблицы",
        "CREATE TABLE IF NOT EXISTS users (\n"
        "    id INTEGER PRIMARY KEY,\n"
        "    username VARCHAR(100) NOT NULL UNIQUE,\n"
        "    email VARCHAR(255) NOT NULL,\n"
        "    is_active BOOLEAN DEFAULT TRUE,\n"
        "    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP\n"
        ");\n",
    ),
    (
        "ALTER TABLE — добавить колонку",
        "ALTER TABLE table_name\n"
        "ADD COLUMN new_column VARCHAR(255) DEFAULT '';\n",
    ),
    (
        "CREATE INDEX — индекс",
        "CREATE INDEX idx_table_col\n"
        "ON table_name (col_name);\n",
    ),
    (
        "Оконная функция (ROW_NUMBER)",
        "SELECT\n"
        "    id,\n"
        "    category,\n"
        "    amount,\n"
        "    ROW_NUMBER() OVER (PARTITION BY category ORDER BY amount DESC) AS rn\n"
        "FROM sales;\n",
    ),
    (
        "Транзакция (BEGIN / COMMIT)",
        "BEGIN TRANSACTION;\n\n"
        "UPDATE accounts SET balance = balance - 100 WHERE id = 1;\n"
        "UPDATE accounts SET balance = balance + 100 WHERE id = 2;\n\n"
        "COMMIT;\n",
    ),
]


def _resource_path(relative_path: str) -> str:
    """Возвращает путь к ресурсу при запуске из исходников или из PyInstaller."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, relative_path)


def create_app_icon(size: int = 32) -> QIcon:
    """Возвращает иконку MiniCode (вариант 3: графитовый squircle с >_)."""
    ico_path = _resource_path(os.path.join("assets", "icon.ico"))
    if os.path.isfile(ico_path):
        icon = QIcon(ico_path)
        if not icon.isNull():
            return icon

    png_path = _resource_path(os.path.join("assets", "icon.png"))
    if os.path.isfile(png_path):
        icon = QIcon(png_path)
        if not icon.isNull():
            return icon

    # Запасная отрисовка на случай отсутствия файлов в assets/
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    pad = size * 0.05
    side = size - pad * 2
    rect = QRectF(pad, pad, side, side)
    tile = QPainterPath()
    tile.addRoundedRect(rect, side * 0.24, side * 0.24)
    bg = QLinearGradient(0, rect.top(), 0, rect.bottom())
    bg.setColorAt(0.0, QColor("#2D3340"))
    bg.setColorAt(1.0, QColor("#151820"))
    p.fillPath(tile, bg)

    glow = QRadialGradient(QPointF(size * 0.45, size * 0.14), side * 0.72)
    glow.setColorAt(0.0, QColor(255, 255, 255, 26))
    glow.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.fillPath(tile, glow)

    p.setPen(QPen(QColor(255, 255, 255, 65), max(1.0, size * 0.03)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(tile)

    sw = max(1.8, side * 0.115)
    chev = QPainterPath()
    chev.moveTo(size * 0.275, size * 0.335)
    chev.lineTo(size * 0.455, size * 0.505)
    chev.lineTo(size * 0.275, size * 0.675)
    p.setPen(QPen(QColor("#4EC9B0"), sw, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(chev)

    p.setPen(QPen(QColor("#569CD6"), sw * 0.88, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(size * 0.525, size * 0.675), QPointF(size * 0.750, size * 0.675))

    p.end()
    return QIcon(pm)


class NotepadTabBar(QWidget):
    """Полоса вкладок в стиле Windows 11 Блокнот с плавной кнопкой '+'."""

    currentChanged = pyqtSignal(int)
    tabCloseRequested = pyqtSignal(int)
    newTabRequested = pyqtSignal()

    TAB_MIN_WIDTH = 96
    TAB_MAX_WIDTH = 210
    CLOSE_BTN_SIZE = 22
    PLUS_BTN_SIZE = 32
    TOP_MARGIN = 5

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._tabs: list[dict] = []  # [{"title": str, "modified": bool}]
        self._current_index = -1
        self._hover_index = -1
        self._hover_close_index = -1
        self._hover_plus = False
        self._press_index = -1
        self._press_pos = QPoint()

        self.setMouseTracking(True)
        self.setFixedHeight(40)
        self.setSizePolicy(
            self.sizePolicy().Policy.Expanding, self.sizePolicy().Policy.Fixed
        )

    def count(self) -> int:
        return len(self._tabs)

    def currentIndex(self) -> int:
        return self._current_index

    def tabText(self, index: int) -> str:
        if 0 <= index < len(self._tabs):
            return self._tabs[index]["title"]
        return ""

    def setTabText(self, index: int, title: str) -> None:
        if 0 <= index < len(self._tabs):
            self._tabs[index]["title"] = title
            self.update()

    def setTabModified(self, index: int, modified: bool) -> None:
        if 0 <= index < len(self._tabs):
            self._tabs[index]["modified"] = modified
            self.update()

    def addTab(self, title: str, modified: bool = False) -> int:
        self._tabs.append({"title": title, "modified": modified})
        idx = len(self._tabs) - 1
        self.update()
        return idx

    def removeTab(self, index: int) -> None:
        if not (0 <= index < len(self._tabs)):
            return
        self._tabs.pop(index)
        if not self._tabs:
            self._current_index = -1
        elif self._current_index >= len(self._tabs):
            self._current_index = len(self._tabs) - 1
        elif index < self._current_index:
            self._current_index -= 1
        self.update()
        if self._current_index >= 0:
            self.currentChanged.emit(self._current_index)

    def setCurrentIndex(self, index: int) -> None:
        if 0 <= index < len(self._tabs) and index != self._current_index:
            self._current_index = index
            self.update()
            self.currentChanged.emit(index)

    def _tab_width(self) -> int:
        if not self._tabs:
            return self.TAB_MAX_WIDTH
        avail = max(120, self.width() - self.PLUS_BTN_SIZE - 16)
        w = avail // len(self._tabs)
        return max(self.TAB_MIN_WIDTH, min(self.TAB_MAX_WIDTH, w))

    def _tab_rect(self, index: int, tab_w: int) -> QRect:
        x = index * tab_w
        return QRect(x, self.TOP_MARGIN, tab_w, self.height() - self.TOP_MARGIN)

    def _close_rect(self, tab_rect: QRect) -> QRect:
        cx = tab_rect.right() - self.CLOSE_BTN_SIZE - 7
        cy = tab_rect.top() + (tab_rect.height() - self.CLOSE_BTN_SIZE) // 2
        return QRect(cx, cy, self.CLOSE_BTN_SIZE, self.CLOSE_BTN_SIZE)

    def _plus_rect(self, tab_w: int) -> QRect:
        x = len(self._tabs) * tab_w + 6
        cy = self.TOP_MARGIN + (self.height() - self.TOP_MARGIN - 28) // 2
        return QRect(x, cy, self.PLUS_BTN_SIZE, 28)

    def is_over_interactive(self, pos: QPoint) -> bool:
        """Проверяет, находится ли курсор над вкладкой или кнопкой '+'."""
        tab_w = self._tab_width()
        for i in range(len(self._tabs)):
            if self._tab_rect(i, tab_w).contains(pos):
                return True
        return self._plus_rect(tab_w).contains(pos)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        tab_w = self._tab_width()
        h = self.height()

        for i, tab in enumerate(self._tabs):
            rect = self._tab_rect(i, tab_w)
            is_selected = i == self._current_index
            is_hovered = i == self._hover_index

            # Фон вкладки
            if is_selected:
                path = QPainterPath()
                r = 8.0
                x, y, rw, rh = rect.x(), rect.y(), rect.width(), rect.height()
                path.moveTo(x, y + rh)
                path.lineTo(x, y + r)
                path.quadTo(x, y, x + r, y)
                path.lineTo(x + rw - r, y)
                path.quadTo(x + rw, y, x + rw, y + r)
                path.lineTo(x + rw, y + rh)
                path.closeSubpath()
                painter.fillPath(path, QColor(TOOLBAR_BG))
            elif is_hovered:
                path = QPainterPath()
                r = 7.0
                hr = QRectF(rect.x() + 2, rect.y() + 1, rect.width() - 4, rect.height() - 5)
                path.addRoundedRect(hr, r, r)
                painter.fillPath(path, QColor(TAB_HOVER_BG))

            # Тонкий разделитель между соседними неактивными вкладками
            if (
                not is_selected
                and not is_hovered
                and i < len(self._tabs) - 1
                and (i + 1) != self._current_index
                and (i + 1) != self._hover_index
            ):
                painter.setPen(QPen(QColor(TAB_DIVIDER_COLOR), 1))
                div_x = rect.right()
                painter.drawLine(div_x, rect.top() + 9, div_x, h - 9)

            # Текст вкладки
            font = QFont("Segoe UI", 9)
            if is_selected:
                font.setWeight(QFont.Weight.DemiBold)
                painter.setPen(QColor("#FFFFFF"))
            else:
                painter.setPen(QColor("#A8A8A8" if not is_hovered else "#E0E0E0"))
            painter.setFont(font)

            close_rect = self._close_rect(rect)
            text_right = close_rect.left() - 6
            text_rect = QRect(rect.left() + 12, rect.top(), max(20, text_right - rect.left() - 12), rect.height())
            fm = QFontMetrics(font)
            elided = fm.elidedText(tab["title"], Qt.TextElideMode.ElideRight, text_rect.width())
            painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, elided)

            # Индикатор несохранённых изменений (•) и кнопка закрытия (×)
            show_close = is_selected or is_hovered
            show_dot = tab["modified"] and not (self._hover_close_index == i)

            if show_dot and not is_hovered:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#CCCCCC" if is_selected else "#9E9E9E"))
                dot_r = 3
                painter.drawEllipse(close_rect.center(), dot_r, dot_r)
            elif show_close:
                if self._hover_close_index == i:
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QColor("#3E3E42" if is_selected else "#454549"))
                    painter.drawRoundedRect(close_rect, 4, 4)

                cx, cy = close_rect.center().x(), close_rect.center().y()
                d = 4
                pen_color = "#FFFFFF" if (is_selected or self._hover_close_index == i) else "#B0B0B0"
                painter.setPen(QPen(QColor(pen_color), 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawLine(cx - d, cy - d, cx + d, cy + d)
                painter.drawLine(cx + d, cy - d, cx - d, cy + d)

        # Кнопка '+' сразу после последней вкладки
        plus_rect = self._plus_rect(tab_w)
        if self._hover_plus:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(TAB_HOVER_BG))
            painter.drawRoundedRect(plus_rect, 5, 5)
        pcx, pcy = plus_rect.center().x(), plus_rect.center().y()
        painter.setPen(QPen(QColor("#E0E0E0" if self._hover_plus else "#B8B8B8"), 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(pcx - 5, pcy, pcx + 5, pcy)
        painter.drawLine(pcx, pcy - 5, pcx, pcy + 5)

        painter.end()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        tab_w = self._tab_width()

        new_hover = -1
        new_hover_close = -1
        for i in range(len(self._tabs)):
            r = self._tab_rect(i, tab_w)
            if r.contains(pos):
                new_hover = i
                if self._close_rect(r).contains(pos):
                    new_hover_close = i
                break

        new_hover_plus = self._plus_rect(tab_w).contains(pos)

        if (
            new_hover != self._hover_index
            or new_hover_close != self._hover_close_index
            or new_hover_plus != self._hover_plus
        ):
            self._hover_index = new_hover
            self._hover_close_index = new_hover_close
            self._hover_plus = new_hover_plus
            self.update()

        super().mouseMoveEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._hover_index = -1
        self._hover_close_index = -1
        self._hover_plus = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        tab_w = self._tab_width()

        if event.button() == Qt.MouseButton.LeftButton:
            if self._plus_rect(tab_w).contains(pos):
                self.newTabRequested.emit()
                return

            for i in range(len(self._tabs)):
                r = self._tab_rect(i, tab_w)
                if r.contains(pos):
                    if self._close_rect(r).contains(pos):
                        self.tabCloseRequested.emit(i)
                        return
                    self.setCurrentIndex(i)
                    self._press_index = i
                    self._press_pos = pos
                    return

        elif event.button() == Qt.MouseButton.MiddleButton:
            for i in range(len(self._tabs)):
                if self._tab_rect(i, tab_w).contains(pos):
                    self.tabCloseRequested.emit(i)
                    return

        # Клик по пустому месту — передаём родителю (перетаскивание окна)
        event.ignore()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._press_index = -1
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        if not self.is_over_interactive(pos):
            event.ignore()
            return
        super().mouseDoubleClickEvent(event)


class UpdateBadgeButton(QToolButton):
    """Кнопка проверки обновлений с синей точкой-индикатором при наличии новой версии."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._has_update = False
        self.setFixedSize(30, 28)
        self.setToolTip("Проверить обновления")

    def set_has_update(self, value: bool) -> None:
        self._has_update = value
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        color = QColor("#FFFFFF") if self.underMouse() else QColor("#CCCCCC")
        p.setPen(QPen(color, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)

        # Простой контур рупора (как в примере Windows 11 Блокнот)
        path = QPainterPath()
        path.moveTo(9, 13)
        path.lineTo(13, 13)
        path.lineTo(20, 9)
        path.lineTo(20, 19)
        path.lineTo(13, 15)
        path.lineTo(9, 15)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(12, 15, 13, 20)

        if self._has_update:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#3794FF"))
            p.drawEllipse(QPoint(22, 8), 3, 3)

        p.end()


class TitleBar(QWidget):
    """Верхняя шапка окна: иконка, вкладки, '+' и системные кнопки управления."""

    def __init__(self, window: QMainWindow, tab_bar: NotepadTabBar) -> None:
        super().__init__(window)
        self._window = window
        self.setFixedHeight(40)
        self.setStyleSheet(f"background-color: {TITLEBAR_BG};")

        h = QHBoxLayout(self)
        h.setContentsMargins(10, 0, 0, 0)
        h.setSpacing(6)

        # Иконка приложения
        icon_lbl = QLabel()
        icon_lbl.setStyleSheet("background-color: transparent;")
        icon_lbl.setPixmap(create_app_icon(22).pixmap(22, 22))
        icon_lbl.setFixedSize(26, 26)
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        h.addWidget(icon_lbl)

        # Вкладки
        h.addWidget(tab_bar, 1)

        # Кнопки окна (—, □, ×)
        btn_style = """
            QPushButton {
                background-color: transparent;
                color: #D4D4D4;
                border: none;
                border-radius: 0px;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 13px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: #2D2D2D;
                color: #FFFFFF;
            }
        """
        close_style = """
            QPushButton {
                background-color: transparent;
                color: #D4D4D4;
                border: none;
                border-radius: 0px;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 14px;
                padding: 0px;
            }
            QPushButton:hover {
                background-color: #E81123;
                color: #FFFFFF;
            }
        """

        self.btn_min = QPushButton("─")
        self.btn_min.setFixedSize(46, 40)
        self.btn_min.setStyleSheet(btn_style)
        self.btn_min.setToolTip("Свернуть")
        self.btn_min.clicked.connect(window.showMinimized)
        h.addWidget(self.btn_min)

        self.btn_max = QPushButton("☐")
        self.btn_max.setFixedSize(46, 40)
        self.btn_max.setStyleSheet(btn_style)
        self.btn_max.setToolTip("Развернуть")
        self.btn_max.clicked.connect(self._toggle_maximize)
        h.addWidget(self.btn_max)

        self.btn_close = QPushButton("✕")
        self.btn_close.setFixedSize(46, 40)
        self.btn_close.setStyleSheet(close_style)
        self.btn_close.setToolTip("Закрыть")
        self.btn_close.clicked.connect(window.close)
        h.addWidget(self.btn_close)

    def _toggle_maximize(self) -> None:
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()
        self.sync_maximize_icon()

    def sync_maximize_icon(self) -> None:
        if self._window.isMaximized():
            self.btn_max.setText("❐")
            self.btn_max.setToolTip("Восстановить")
        else:
            self.btn_max.setText("☐")
            self.btn_max.setToolTip("Развернуть")

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._window.windowHandle()
            if handle is not None:
                handle.startSystemMove()
                return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_maximize()
            return
        super().mouseDoubleClickEvent(event)


# Константы Win32 для нативной поддержки Windows 11 Snap Assist / Snap Layouts
if sys.platform == "win32":
    WM_NCCALCSIZE = 0x0083
    WM_NCHITTEST = 0x0084
    HTCLIENT = 1
    HTCAPTION = 2
    HTLEFT = 10
    HTRIGHT = 11
    HTTOP = 12
    HTTOPLEFT = 13
    HTTOPRIGHT = 14
    HTBOTTOM = 15
    HTBOTTOMLEFT = 16
    HTBOTTOMRIGHT = 17
    SM_CXSIZEFRAME = 32
    SM_CYSIZEFRAME = 33
    SM_CXPADDEDBORDER = 92
    SWP_FRAMECHANGED = 0x0020
    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010

    class _NCCALCSIZE_PARAMS(ctypes.Structure):
        _fields_ = [("rgrc", wintypes.RECT * 3), ("lppos", ctypes.c_void_p)]

    class _MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    class _Win32SnapEventFilter(QAbstractNativeEventFilter):
        """Обрабатывает WM_NCCALCSIZE и WM_NCHITTEST без переопределения QWidget.nativeEvent."""

        def __init__(self, window: "MainWindow") -> None:
            super().__init__()
            self._window = window

        def nativeEventFilter(self, eventType, message):
            if eventType != b"windows_generic_MSG":
                return False, 0
            try:
                win = self._window
                if not win.isVisible():
                    return False, 0
                target_hwnd = int(win.winId())
                msg = wintypes.MSG.from_address(int(message))
                if int(msg.hWnd) != target_hwnd:
                    return False, 0

                user32 = ctypes.windll.user32
                hwnd_val = wintypes.HWND(target_hwnd)

                if msg.message == WM_NCCALCSIZE and msg.wParam:
                    if user32.IsZoomed(hwnd_val):
                        params = _NCCALCSIZE_PARAMS.from_address(msg.lParam)
                        pad = user32.GetSystemMetrics(SM_CXPADDEDBORDER)
                        fx = user32.GetSystemMetrics(SM_CXSIZEFRAME) + pad
                        fy = user32.GetSystemMetrics(SM_CYSIZEFRAME) + pad
                        params.rgrc[0].left += fx
                        params.rgrc[0].top += fy
                        params.rgrc[0].right -= fx
                        params.rgrc[0].bottom -= fy
                    return True, 0

                if msg.message == WM_NCHITTEST:
                    x = ctypes.c_short(msg.lParam & 0xFFFF).value
                    y = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value
                    win_rect = wintypes.RECT()
                    user32.GetWindowRect(hwnd_val, ctypes.byref(win_rect))

                    if not user32.IsZoomed(hwnd_val):
                        border = max(6, round(win.RESIZE_MARGIN * win.devicePixelRatioF()))
                        left = x < win_rect.left + border
                        right = x >= win_rect.right - border
                        top = y < win_rect.top + border
                        bottom = y >= win_rect.bottom - border

                        if top and left:
                            return True, HTTOPLEFT
                        if top and right:
                            return True, HTTOPRIGHT
                        if bottom and left:
                            return True, HTBOTTOMLEFT
                        if bottom and right:
                            return True, HTBOTTOMRIGHT
                        if left:
                            return True, HTLEFT
                        if right:
                            return True, HTRIGHT
                        if top:
                            return True, HTTOP
                        if bottom:
                            return True, HTBOTTOM

                    local_pos = win.mapFromGlobal(QCursor.pos())
                    if win._is_in_titlebar_caption(local_pos):
                        return True, HTCAPTION
                    return True, HTCLIENT
            except Exception:
                pass
            return False, 0


class MainWindow(QMainWindow):
    RESIZE_MARGIN = 6

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(create_app_icon(64))
        if sys.platform == "win32":
            # На Windows оставляем нативные флаги окна (WS_THICKFRAME/WS_MAXIMIZEBOX/WS_CAPTION),
            # чтобы работали Snap Assist, разделение экрана и верхний бар Windows 11,
            # а стандартную шапку убираем через WM_NCCALCSIZE.
            self.setWindowFlags(Qt.WindowType.Window)
        else:
            self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self._dwm_initialized = False
        self.resize(1120, 740)
        self.setMinimumSize(640, 420)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)

        self._untitled_counter = 1
        self._lang_actions: dict[str, QAction] = {}
        self._update_thread: UpdateCheckThread | None = None
        self._download_thread: UpdateDownloadThread | None = None
        self._progress_dialog: QProgressDialog | None = None
        self._manual_update_check = False
        self._update_info: dict | None = None
        self._detect_timer = QTimer(self)
        self._detect_timer.setSingleShot(True)
        self._detect_timer.setInterval(200)
        self._detect_timer.timeout.connect(self._auto_detect_current_language)

        # Вкладки и стек редакторов
        self.tab_bar = NotepadTabBar(self)
        self.tab_bar.currentChanged.connect(self._on_tab_changed)
        self.tab_bar.tabCloseRequested.connect(self.close_tab)
        self.tab_bar.newTabRequested.connect(self.new_file)

        self.editors = QStackedWidget()

        # Центральный контейнер
        central = QWidget()
        central.setObjectName("centralRoot")
        central.setStyleSheet(f"#centralRoot {{ border: 1px solid #303030; background-color: {EDITOR_BG}; }}")
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 1. Шапка окна с вкладками
        self.title_bar = TitleBar(self, self.tab_bar)
        layout.addWidget(self.title_bar)

        # 2. Компактная строка меню + быстрые кнопки (как в примере)
        self._build_menus()
        self.toolbar = self._create_toolbar()
        layout.addWidget(self.toolbar)

        # 3. Область редактора
        layout.addWidget(self.editors, 1)

        # 4. Скрытая панель поиска
        self.find_bar = self._create_find_bar()
        self.find_bar.setVisible(False)
        layout.addWidget(self.find_bar)

        self.setCentralWidget(central)

        self._create_status_bar()
        self.new_file()

        self._active_resize_edges = Qt.Edge(0)
        self._native_filter = None
        app = QApplication.instance()
        if sys.platform == "win32":
            if app is not None:
                self._native_filter = _Win32SnapEventFilter(self)
                app.installNativeEventFilter(self._native_filter)
        else:
            self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
            if app is not None:
                app.installEventFilter(self)

        # Проверка обновлений через GitHub при запуске
        QTimer.singleShot(600, lambda: self.check_for_updates(manual=False))

    # --- Построение меню ---
    def _build_menus(self) -> None:
        # Файл
        self.file_menu = QMenu(self)
        self._add_action(self.file_menu, "Новый файл", QKeySequence.StandardKey.New, self.new_file)
        self._add_action(
            self.file_menu,
            "Новый SQL-файл",
            QKeySequence("Ctrl+Shift+N"),
            lambda: self.new_file(language="SQL", ext=".sql"),
        )
        self._add_action(self.file_menu, "Открыть...", QKeySequence.StandardKey.Open, self.open_file)
        self._add_action(self.file_menu, "Сохранить", QKeySequence.StandardKey.Save, self.save_file)
        self._add_action(
            self.file_menu, "Сохранить как...", QKeySequence("Ctrl+Shift+S"), self.save_file_as
        )
        self.file_menu.addSeparator()
        self._add_action(
            self.file_menu,
            "Закрыть вкладку",
            QKeySequence.StandardKey.Close,
            lambda: self.close_tab(self.tab_bar.currentIndex()),
        )
        self.file_menu.addSeparator()
        self._add_action(self.file_menu, "Выход", QKeySequence("Ctrl+Q"), self.close)

        # Правка
        self.edit_menu = QMenu(self)
        self._add_action(
            self.edit_menu, "Отменить", QKeySequence.StandardKey.Undo, lambda: self._exec("undo")
        )
        self._add_action(
            self.edit_menu, "Повторить", QKeySequence.StandardKey.Redo, lambda: self._exec("redo")
        )
        self.edit_menu.addSeparator()
        self._add_action(
            self.edit_menu, "Вырезать", QKeySequence.StandardKey.Cut, lambda: self._exec("cut")
        )
        self._add_action(
            self.edit_menu, "Копировать", QKeySequence.StandardKey.Copy, lambda: self._exec("copy")
        )
        self._add_action(
            self.edit_menu, "Вставить", QKeySequence.StandardKey.Paste, lambda: self._exec("paste")
        )
        self._add_action(
            self.edit_menu,
            "Выделить всё",
            QKeySequence.StandardKey.SelectAll,
            lambda: self._exec("selectAll"),
        )
        self.edit_menu.addSeparator()
        self._add_action(self.edit_menu, "Найти...", QKeySequence.StandardKey.Find, self.show_find_bar)

        # Вид
        self.view_menu = QMenu(self)
        self._add_action(
            self.view_menu,
            "Увеличить шрифт",
            QKeySequence("Ctrl+="),
            lambda: self._change_font_size(1),
        )
        self._add_action(
            self.view_menu,
            "Уменьшить шрифт",
            QKeySequence("Ctrl+-"),
            lambda: self._change_font_size(-1),
        )
        self._add_action(
            self.view_menu,
            "Сбросить масштаб",
            QKeySequence("Ctrl+0"),
            lambda: self._set_font_size(11),
        )
        self.view_menu.addSeparator()
        self.wrap_action = QAction("Перенос строк", self, checkable=True)
        self.wrap_action.toggled.connect(self._toggle_word_wrap)
        self.view_menu.addAction(self.wrap_action)

        # Язык
        self.lang_menu = QMenu(self)
        group = QActionGroup(self)
        group.setExclusive(True)
        for lang_name in LANGUAGES:
            act = QAction(lang_name, self, checkable=True)
            act.triggered.connect(lambda _checked, name=lang_name: self._set_language(name))
            group.addAction(act)
            self.lang_menu.addAction(act)
            self._lang_actions[lang_name] = act

        # SQL-запросы
        self.sql_menu = QMenu(self)
        act_new_sql = QAction("Новый SQL-файл", self)
        act_new_sql.triggered.connect(lambda: self.new_file(language="SQL", ext=".sql"))
        self.sql_menu.addAction(act_new_sql)
        self.sql_menu.addSeparator()
        for label, snippet in SQL_TEMPLATES:
            act = QAction(label, self)
            act.triggered.connect(lambda _checked, s=snippet: self.insert_sql_template(s))
            self.sql_menu.addAction(act)

        # Справка
        self.help_menu = QMenu(self)
        act_upd = QAction("Проверить обновления...", self)
        act_upd.triggered.connect(lambda: self.check_for_updates(manual=True))
        self.help_menu.addAction(act_upd)
        self.help_menu.addSeparator()
        act_about = QAction("О программе...", self)
        act_about.triggered.connect(self.show_about)
        self.help_menu.addAction(act_about)

    def _create_menu_button(self, text: str, menu: QMenu) -> QToolButton:
        btn = QToolButton()
        btn.setText(text)
        btn.setMenu(menu)
        btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        btn.setFixedHeight(28)
        btn.setStyleSheet(
            """
            QToolButton {
                background-color: transparent;
                color: #E0E0E0;
                border: none;
                border-radius: 5px;
                padding: 2px 10px;
                font-size: 13px;
            }
            QToolButton:hover {
                background-color: #353537;
                color: #FFFFFF;
            }
            QToolButton::menu-indicator { image: none; width: 0px; }
            """
        )
        return btn

    def _create_action_button(self, text: str, tooltip: str, handler, checkable: bool = False) -> QToolButton:
        btn = QToolButton()
        btn.setText(text)
        btn.setToolTip(tooltip)
        btn.setCheckable(checkable)
        btn.setFixedHeight(28)
        btn.setStyleSheet(
            """
            QToolButton {
                background-color: transparent;
                color: #E0E0E0;
                border: none;
                border-radius: 5px;
                padding: 2px 10px;
                font-size: 13px;
            }
            QToolButton:hover {
                background-color: #353537;
                color: #FFFFFF;
            }
            QToolButton:pressed {
                background-color: #2D2D30;
                color: #FFFFFF;
            }
            QToolButton:checked {
                background-color: #3E3E42;
                color: #FFFFFF;
            }
            """
        )
        btn.clicked.connect(handler)
        return btn

    def _create_toolbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("mainToolbar")
        bar.setFixedHeight(38)
        bar.setStyleSheet(
            f"#mainToolbar {{ background-color: {TOOLBAR_BG}; border-bottom: 1px solid #333333; }}"
        )
        h = QHBoxLayout(bar)
        h.setContentsMargins(8, 4, 10, 4)
        h.setSpacing(2)

        # Основные пункты меню (как в примере)
        h.addWidget(self._create_menu_button("Файл", self.file_menu))
        h.addWidget(self._create_menu_button("Правка", self.edit_menu))
        h.addWidget(self._create_menu_button("Вид", self.view_menu))
        h.addWidget(self._create_menu_button("Язык", self.lang_menu))

        # Тонкий вертикальный разделитель
        sep = QWidget()
        sep.setObjectName("toolbarSep1")
        sep.setFixedSize(1, 18)
        sep.setStyleSheet("#toolbarSep1 { background-color: #3E3E42; margin-left: 6px; margin-right: 6px; }")
        h.addWidget(sep)

        # Дополнительные быстрые кнопки
        h.addWidget(self._create_action_button("Открыть", "Открыть файл (Ctrl+O)", self.open_file))
        h.addWidget(self._create_action_button("Сохранить", "Сохранить файл (Ctrl+S)", self.save_file))
        h.addWidget(self._create_action_button("Поиск", "Найти текст (Ctrl+F)", self.show_find_bar))

        # Выпадающее меню SQL-запросов
        sql_btn = QToolButton()
        sql_btn.setText("SQL ▾")
        sql_btn.setToolTip("Вставить готовый SQL-запрос")
        sql_btn.setMenu(self.sql_menu)
        sql_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        sql_btn.setFixedHeight(28)
        sql_btn.setStyleSheet(
            """
            QToolButton {
                background-color: transparent;
                color: #4EC9B0;
                border: none;
                border-radius: 4px;
                padding: 2px 9px;
                font-weight: 600;
            }
            QToolButton:hover {
                background-color: #353537;
                color: #6EE7CE;
            }
            QToolButton::menu-indicator { image: none; width: 0px; }
            """
        )
        h.addWidget(sql_btn)

        sep2 = QWidget()
        sep2.setObjectName("toolbarSep2")
        sep2.setFixedSize(1, 18)
        sep2.setStyleSheet("#toolbarSep2 { background-color: #3E3E42; margin-left: 6px; margin-right: 6px; }")
        h.addWidget(sep2)

        h.addWidget(self._create_action_button("A−", "Уменьшить шрифт (Ctrl+-)", lambda: self._change_font_size(-1)))
        h.addWidget(self._create_action_button("A+", "Увеличить шрифт (Ctrl+=)", lambda: self._change_font_size(1)))

        self.wrap_btn = self._create_action_button(
            "Перенос", "Перенос строк", lambda checked: self.wrap_action.setChecked(checked), checkable=True
        )
        self.wrap_action.toggled.connect(self.wrap_btn.setChecked)
        h.addWidget(self.wrap_btn)

        h.addStretch(1)

        # Кнопка обновлений (рупор с синей точкой, как в примере)
        self.btn_updates = UpdateBadgeButton()
        self.btn_updates.setStyleSheet(
            """
            QToolButton {
                background-color: transparent;
                border: none;
                border-radius: 5px;
                padding: 0px;
            }
            QToolButton:hover {
                background-color: #353537;
            }
            QToolButton:pressed {
                background-color: #2D2D30;
            }
            """
        )
        self.btn_updates.clicked.connect(self._on_updates_button_clicked)
        h.addWidget(self.btn_updates)

        # Кнопка «Справка / О программе» (шестерёнка, как в примере)
        btn_help = QToolButton()
        btn_help.setText("⚙")
        btn_help.setToolTip("Справка и о программе")
        btn_help.setMenu(self.help_menu)
        btn_help.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        btn_help.setFixedSize(30, 28)
        btn_help.setStyleSheet(
            """
            QToolButton {
                background-color: transparent;
                color: #CCCCCC;
                border: none;
                border-radius: 4px;
                font-size: 16px;
                padding: 0px;
            }
            QToolButton:hover {
                background-color: #353537;
                color: #FFFFFF;
            }
            QToolButton::menu-indicator { image: none; width: 0px; }
            """
        )
        h.addWidget(btn_help)

        return bar

    def _create_find_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("findBar")
        bar.setStyleSheet(
            "#findBar { background-color: #252526; border-top: 1px solid #333333; }"
            " #findBar QLabel { background-color: transparent; }"
        )
        h = QHBoxLayout(bar)
        h.setContentsMargins(10, 6, 10, 6)
        h.setSpacing(6)

        h.addWidget(QLabel("Поиск:"))
        self.find_input = QLineEdit()
        self.find_input.setPlaceholderText("Введите текст...")
        self.find_input.returnPressed.connect(lambda: self.find_text(forward=True))
        h.addWidget(self.find_input)

        btn_prev = QPushButton("Назад")
        btn_prev.clicked.connect(lambda: self.find_text(forward=False))
        h.addWidget(btn_prev)

        btn_next = QPushButton("Далее")
        btn_next.clicked.connect(lambda: self.find_text(forward=True))
        h.addWidget(btn_next)

        btn_close = QPushButton("✕")
        btn_close.setFixedWidth(28)
        btn_close.clicked.connect(lambda: self.find_bar.setVisible(False))
        h.addWidget(btn_close)
        return bar

    def _add_action(self, menu: QMenu, text: str, shortcut: QKeySequence, handler) -> QAction:
        act = QAction(text, self)
        act.setShortcut(shortcut)
        act.triggered.connect(handler)
        menu.addAction(act)
        self.addAction(act)
        return act

    def _create_status_bar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)

        self.lbl_pos = QLabel("Стр 1, Кол 1")
        self.lbl_lang = QLabel("Python")
        self.lbl_enc = QLabel("UTF-8")
        self.lbl_font = QLabel("11 pt")

        sb.addPermanentWidget(self.lbl_pos)
        sb.addPermanentWidget(self.lbl_lang)
        sb.addPermanentWidget(self.lbl_enc)
        sb.addPermanentWidget(self.lbl_font)

    # --- Управление вкладками и редакторами ---
    def current_editor(self) -> CodeEditor | None:
        widget = self.editors.currentWidget()
        return widget if isinstance(widget, CodeEditor) else None

    def _exec(self, method_name: str) -> None:
        ed = self.current_editor()
        if ed:
            getattr(ed, method_name)()

    def _create_editor_tab(
        self, title: str, content: str = "", file_path: str | None = None, language: str = "Python"
    ) -> CodeEditor:
        ed = CodeEditor(self, language=language, default_word_wrap=self.wrap_action.isChecked())
        ed.file_path = file_path
        ed._manual_language = False  # type: ignore[attr-defined]
        if content:
            ed.setPlainText(content)
        ed.document().setModified(False)

        ed.cursorPositionChanged.connect(self._update_status)
        ed.modificationChanged.connect(lambda _mod, editor=ed: self._update_tab_title(editor))
        ed.textChanged.connect(lambda editor=ed: self._on_editor_text_changed(editor))

        self.editors.addWidget(ed)
        idx = self.tab_bar.addTab(title, modified=False)
        self.tab_bar.setCurrentIndex(idx)
        self.editors.setCurrentIndex(idx)
        ed.setFocus()
        self._update_status()
        return ed

    def new_file(self, _checked: bool = False, language: str = "Python", ext: str = ".py") -> None:
        title = f"Новый_{self._untitled_counter}{ext}"
        self._untitled_counter += 1
        self._create_editor_tab(title, language=language)

    def insert_sql_template(self, snippet: str) -> None:
        ed = self.current_editor()
        if not ed:
            self.new_file(language="SQL", ext=".sql")
            ed = self.current_editor()
        if not ed:
            return

        # Если вкладка пустая и без сохранённого файла — включаем подсветку SQL автоматически
        if not ed.toPlainText().strip() and not ed.file_path:
            ed.set_language("SQL")
            idx = self.editors.indexOf(ed)
            if idx >= 0:
                base = self.tab_bar.tabText(idx)
                if base.endswith(".py"):
                    self.tab_bar.setTabText(idx, base[:-3] + ".sql")
            self._update_status()
        elif ed.language != "SQL":
            ed.set_language("SQL")
            self._update_status()

        cursor = ed.textCursor()
        if cursor.positionInBlock() > 0:
            cursor.insertText("\n")
        cursor.insertText(snippet)
        ed.setFocus()

    def open_file(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Открыть файл", "", FILE_FILTER)
        for path in paths:
            self.load_file(path)

    def load_file(self, path: str) -> None:
        for i in range(self.editors.count()):
            ed = self.editors.widget(i)
            if isinstance(ed, CodeEditor) and ed.file_path == path:
                self.tab_bar.setCurrentIndex(i)
                return

        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except UnicodeDecodeError:
            try:
                with open(path, "r", encoding="cp1251") as f:
                    content = f.read()
            except OSError as exc:
                QMessageBox.critical(self, "Ошибка", f"Не удалось открыть файл:\n{exc}")
                return
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка", f"Не удалось открыть файл:\n{exc}")
            return

        lang = detect_language(path)
        self._create_editor_tab(
            os.path.basename(path), content=content, file_path=path, language=lang
        )

    def save_file(self, editor: CodeEditor | None = None) -> bool:
        ed = editor or self.current_editor()
        if not ed:
            return False
        if not ed.file_path:
            return self.save_file_as(ed)
        return self._write_to_disk(ed, ed.file_path)

    def save_file_as(self, editor: CodeEditor | None = None) -> bool:
        ed = editor or self.current_editor()
        if not ed:
            return False
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить файл как", "", FILE_FILTER)
        if not path:
            return False
        ed.file_path = path
        ed.set_language(detect_language(path))
        ok = self._write_to_disk(ed, path)
        if ok:
            self._update_tab_title(ed)
            self._update_status()
        return ok

    def _write_to_disk(self, ed: CodeEditor, path: str) -> bool:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(ed.toPlainText())
        except OSError as exc:
            QMessageBox.critical(self, "Ошибка сохранения", f"Не удалось сохранить файл:\n{exc}")
            return False
        ed.document().setModified(False)
        self._update_tab_title(ed)
        self.statusBar().showMessage(f"Сохранено: {path}", 3000)
        return True

    def close_tab(self, index: int) -> bool:
        if index < 0 or index >= self.editors.count():
            return False
        ed = self.editors.widget(index)
        if isinstance(ed, CodeEditor) and ed.document().isModified():
            name = self.tab_bar.tabText(index)
            reply = QMessageBox.question(
                self,
                "Несохранённые изменения",
                f"Сохранить изменения в «{name}»?",
                QMessageBox.StandardButton.Save
                | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                return False
            if reply == QMessageBox.StandardButton.Save:
                if not self.save_file(ed):
                    return False

        self.editors.removeWidget(ed)
        ed.deleteLater()
        self.tab_bar.removeTab(index)

        if self.tab_bar.count() == 0:
            self.new_file()
        else:
            self.editors.setCurrentIndex(self.tab_bar.currentIndex())
            self._update_status()
        return True

    def _update_tab_title(self, ed: CodeEditor) -> None:
        idx = self.editors.indexOf(ed)
        if idx < 0:
            return
        if ed.file_path:
            self.tab_bar.setTabText(idx, os.path.basename(ed.file_path))
        self.tab_bar.setTabModified(idx, ed.document().isModified())

    def _on_tab_changed(self, index: int) -> None:
        if 0 <= index < self.editors.count():
            self.editors.setCurrentIndex(index)
            self._update_status()

    def _update_status(self) -> None:
        ed = self.current_editor()
        if not ed:
            return
        cursor = ed.textCursor()
        self.lbl_pos.setText(f"Стр {cursor.blockNumber() + 1}, Кол {cursor.positionInBlock() + 1}")
        self.lbl_lang.setText(ed.language)
        self.lbl_font.setText(f"{ed.font_size} pt")
        act = self._lang_actions.get(ed.language)
        if act:
            act.setChecked(True)

    def _on_editor_text_changed(self, ed: CodeEditor) -> None:
        if ed.file_path:
            return
        # Если вкладку полностью очистили — снова включаем автоопределение языка
        if not ed.toPlainText().strip():
            ed._manual_language = False  # type: ignore[attr-defined]
            return
        if not getattr(ed, "_manual_language", False) and ed is self.current_editor():
            self._detect_timer.start()

    def _auto_detect_current_language(self) -> None:
        ed = self.current_editor()
        if not ed or ed.file_path or getattr(ed, "_manual_language", False):
            return
        detected = detect_language_from_content(ed.toPlainText())
        if not detected or detected == ed.language:
            return
        ed.set_language(detected)
        idx = self.editors.indexOf(ed)
        if idx >= 0:
            title = self.tab_bar.tabText(idx)
            stem, ext = os.path.splitext(title)
            new_ext = PRIMARY_EXTENSIONS.get(detected)
            if new_ext and stem.startswith("Новый_") and ext.lower() != new_ext:
                self.tab_bar.setTabText(idx, f"{stem}{new_ext}")
        self._update_status()

    def _set_language(self, language: str) -> None:
        ed = self.current_editor()
        if ed:
            ed._manual_language = True  # type: ignore[attr-defined]
            ed.set_language(language)
            self._update_status()

    def _change_font_size(self, delta: int) -> None:
        ed = self.current_editor()
        if ed:
            ed.set_font_size(ed.font_size + delta)
            self._update_status()

    def _set_font_size(self, size: int) -> None:
        ed = self.current_editor()
        if ed:
            ed.set_font_size(size)
            self._update_status()

    def _toggle_word_wrap(self, checked: bool) -> None:
        for i in range(self.editors.count()):
            ed = self.editors.widget(i)
            if isinstance(ed, CodeEditor):
                ed.set_default_word_wrap(checked)

    def show_find_bar(self) -> None:
        self.find_bar.setVisible(True)
        self.find_input.setFocus()
        self.find_input.selectAll()

    def find_text(self, forward: bool = True) -> None:
        ed = self.current_editor()
        query = self.find_input.text()
        if not ed or not query:
            return
        flags = QTextDocument.FindFlag(0)
        if not forward:
            flags |= QTextDocument.FindFlag.FindBackward
        found = ed.find(query, flags)
        if not found:
            cursor = ed.textCursor()
            cursor.movePosition(
                cursor.MoveOperation.Start if forward else cursor.MoveOperation.End
            )
            ed.setTextCursor(cursor)
            ed.find(query, flags)

    # --- Изменение размера безрамочного окна ---
    def _hit_test_edges(self, pos: QPoint) -> Qt.Edge:
        if self.isMaximized() or not self.rect().contains(pos):
            return Qt.Edge(0)
        m = self.RESIZE_MARGIN
        edges = Qt.Edge(0)
        if pos.x() <= m:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= self.width() - m:
            edges |= Qt.Edge.RightEdge
        if pos.y() <= m:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= self.height() - m:
            edges |= Qt.Edge.BottomEdge
        return edges

    def _update_resize_cursor(self, edges: Qt.Edge) -> None:
        if edges == self._active_resize_edges:
            return
        self._active_resize_edges = edges
        if edges in (Qt.Edge.LeftEdge | Qt.Edge.TopEdge, Qt.Edge.RightEdge | Qt.Edge.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        elif edges in (Qt.Edge.RightEdge | Qt.Edge.TopEdge, Qt.Edge.LeftEdge | Qt.Edge.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeBDiagCursor)
        elif edges & (Qt.Edge.LeftEdge | Qt.Edge.RightEdge):
            self.setCursor(Qt.CursorShape.SizeHorCursor)
        elif edges & (Qt.Edge.TopEdge | Qt.Edge.BottomEdge):
            self.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self.unsetCursor()

    def eventFilter(self, obj, event: QEvent) -> bool:
        etype = event.type()
        if etype in (QEvent.Type.MouseMove, QEvent.Type.HoverMove):
            if isinstance(obj, QWidget) and obj.window() is self:
                pos = self.mapFromGlobal(QCursor.pos())
                self._update_resize_cursor(self._hit_test_edges(pos))
        elif etype == QEvent.Type.MouseButtonPress and isinstance(event, QMouseEvent):
            if (
                event.button() == Qt.MouseButton.LeftButton
                and isinstance(obj, QWidget)
                and obj.window() is self
            ):
                pos = self.mapFromGlobal(QCursor.pos())
                edges = self._hit_test_edges(pos)
                if edges and self.windowHandle() is not None:
                    self._update_resize_cursor(Qt.Edge(0))
                    self.windowHandle().startSystemResize(edges)
                    return True
        return super().eventFilter(obj, event)

    def leaveEvent(self, event: QEvent) -> None:
        self._update_resize_cursor(Qt.Edge(0))
        super().leaveEvent(event)

    def resizeEvent(self, event) -> None:
        pos = self.mapFromGlobal(QCursor.pos())
        self._update_resize_cursor(self._hit_test_edges(pos))
        super().resizeEvent(event)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if sys.platform == "win32" and not self._dwm_initialized:
            self._dwm_initialized = True
            self._apply_win32_frameless_frame()

    def _apply_win32_frameless_frame(self) -> None:
        """Включает нативную тень/скругление Windows 11 и применяет WM_NCCALCSIZE."""
        try:
            hwnd = wintypes.HWND(int(self.winId()))
            user32 = ctypes.windll.user32
            dwmapi = ctypes.windll.dwmapi
            margins = _MARGINS(0, 0, 1, 0)
            dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
            user32.SetWindowPos(
                hwnd,
                wintypes.HWND(0),
                0,
                0,
                0,
                0,
                SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE,
            )
        except Exception:
            pass

    def _is_in_titlebar_caption(self, local_pos: QPoint) -> bool:
        """Возвращает True, если курсор находится в пустой области шапки (для перетаскивания/Snap)."""
        if not hasattr(self, "title_bar"):
            return False
        tb_pos = self.title_bar.mapFrom(self, local_pos)
        if not self.title_bar.rect().contains(tb_pos):
            return False
        for btn in (self.title_bar.btn_min, self.title_bar.btn_max, self.title_bar.btn_close):
            if btn.geometry().contains(tb_pos):
                return False
        tab_pos = self.tab_bar.mapFrom(self.title_bar, tb_pos)
        if self.tab_bar.rect().contains(tab_pos) and self.tab_bar.is_over_interactive(tab_pos):
            return False
        return True

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.WindowStateChange and hasattr(self, "title_bar"):
            self._update_resize_cursor(Qt.Edge(0))
            self.title_bar.sync_maximize_icon()
        super().changeEvent(event)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if os.path.isfile(local):
                self.load_file(local)

    # --- Обновления ---
    def _on_updates_button_clicked(self) -> None:
        if self._update_info:
            self._show_update_dialog(self._update_info)
        else:
            self.check_for_updates(manual=True)

    def check_for_updates(self, manual: bool = False) -> None:
        if self._update_thread and self._update_thread.isRunning():
            return
        self._manual_update_check = manual
        if manual:
            self.statusBar().showMessage("Проверка обновлений...", 3000)
        self._update_thread = UpdateCheckThread(APP_VERSION, self)
        self._update_thread.update_available.connect(self._on_update_available)
        self._update_thread.no_update.connect(self._on_no_update)
        self._update_thread.check_failed.connect(self._on_update_check_failed)
        self._update_thread.start()

    def _on_update_available(self, info: dict) -> None:
        self._update_info = info
        self.btn_updates.set_has_update(True)
        self.btn_updates.setToolTip(f"Доступно обновление: MiniCode {info['version']}")
        self._show_update_dialog(info)

    def _show_update_dialog(self, info: dict) -> None:
        new_ver = info["version"]
        url = info["url"]
        asset_url = info.get("asset_url")
        asset_size = info.get("asset_size") or 0
        notes = info.get("body", "")

        plain_text = (
            f"Доступна новая версия MiniCode: {new_ver}\n"
            f"(установлена версия: {APP_VERSION}).\n"
        )
        if asset_size > 0:
            plain_text += f"Размер обновления: {asset_size / (1024 * 1024):.1f} МБ.\n"
        if notes:
            clean_notes = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", notes)
            clean_notes = re.sub(r"(?m)^\s*#{1,6}\s*", "", clean_notes)
            clean_notes = clean_notes.replace("**", "").replace("`", "").strip()
            short_notes = clean_notes[:350] + ("..." if len(clean_notes) > 350 else "")
            plain_text += f"\nЧто нового:\n{short_notes}\n"

        if asset_url:
            plain_text += "\nСкачать и установить обновление автоматически прямо сейчас?"
            box = QMessageBox(self)
            box.setWindowTitle("Доступно обновление")
            box.setIcon(QMessageBox.Icon.Information)
            box.setText(plain_text)
            btn_update = box.addButton("Обновить сейчас", QMessageBox.ButtonRole.AcceptRole)
            box.addButton("Позже", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(btn_update)
            box.exec()
            if box.clickedButton() == btn_update:
                self._start_update_download(info)
        else:
            plain_text += "\nОткрыть страницу релиза на GitHub?"
            reply = QMessageBox.question(
                self,
                "Доступно обновление",
                plain_text,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.Yes,
            )
            if reply == QMessageBox.StandardButton.Yes:
                webbrowser.open(url)

    def _start_update_download(self, info: dict) -> None:
        if self._download_thread and self._download_thread.isRunning():
            return
        asset_url = info.get("asset_url")
        if not asset_url:
            webbrowser.open(info["url"])
            return

        new_ver = info["version"]
        total_size = int(info.get("asset_size") or 0)

        dlg = QProgressDialog(
            f"Скачивание обновления MiniCode {new_ver}...",
            "Отмена",
            0,
            100,
            self,
        )
        dlg.setWindowTitle("Обновление MiniCode")
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setValue(0)
        dlg.setStyleSheet(
            "QProgressDialog, QLabel { background-color: #252526; color: #E0E0E0; }"
            " QProgressBar { background-color: #3C3C3C; border: none; border-radius: 4px; text-align: center; color: #FFFFFF; }"
            " QProgressBar::chunk { background-color: #007ACC; border-radius: 4px; }"
        )
        self._progress_dialog = dlg

        thread = UpdateDownloadThread(asset_url, new_ver, total_size=total_size, parent=self)
        thread.progress.connect(self._on_download_progress)
        thread.download_finished.connect(self._on_download_finished)
        thread.download_failed.connect(self._on_download_failed)
        dlg.canceled.connect(thread.cancel)

        self._download_thread = thread
        thread.start()

    def _on_download_progress(self, downloaded: int, total: int) -> None:
        dlg = self._progress_dialog
        if not dlg:
            return
        if total > 0:
            percent = min(100, int(downloaded * 100 / total))
            dlg.setValue(percent)
            dlg.setLabelText(
                f"Скачивание обновления: {downloaded / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} МБ"
            )
        else:
            dlg.setLabelText(f"Скачивание обновления: {downloaded / (1024 * 1024):.1f} МБ")

    def _on_download_finished(self, installer_path: str) -> None:
        if self._progress_dialog:
            self._progress_dialog.close()
            self._progress_dialog = None

        # Сначала даём пользователю сохранить несохранённые вкладки
        if not self._confirm_save_all_tabs():
            QMessageBox.information(
                self,
                "Обновление отложено",
                "Обновление скачано, но установка отменена.\n"
                f"Вы можете запустить его позже:\n{installer_path}",
            )
            return

        install_dir = get_current_install_dir()
        try:
            launch_installer_and_update(installer_path, install_dir=install_dir)
        except OSError as exc:
            QMessageBox.critical(
                self,
                "Ошибка обновления",
                f"Не удалось запустить установочник:\n{exc}",
            )
            return

        # Закрываем приложение без повторного запроса сохранения
        QApplication.quit()

    def _on_download_failed(self, error_msg: str) -> None:
        if self._progress_dialog:
            self._progress_dialog.close()
            self._progress_dialog = None
        if "отменена" in error_msg.lower():
            return
        QMessageBox.warning(
            self,
            "Ошибка скачивания",
            f"Не удалось скачать обновление:\n{error_msg}\n\n"
            "Проверьте подключение к интернету и попробуйте снова.",
        )

    def _confirm_save_all_tabs(self) -> bool:
        for i in range(self.editors.count() - 1, -1, -1):
            ed = self.editors.widget(i)
            if isinstance(ed, CodeEditor) and ed.document().isModified():
                self.tab_bar.setCurrentIndex(i)
                if not self.close_tab(i):
                    return False
        return True

    def _on_no_update(self) -> None:
        self.btn_updates.set_has_update(False)
        if self._manual_update_check:
            QMessageBox.information(
                self,
                "Обновления",
                f"У вас установлена последняя версия MiniCode ({APP_VERSION}).",
            )

    def _on_update_check_failed(self, error_msg: str) -> None:
        if self._manual_update_check:
            QMessageBox.warning(
                self,
                "Ошибка проверки обновлений",
                f"Не удалось проверить обновления на GitHub:\n{error_msg}",
            )

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "О программе MiniCode",
            f"MiniCode v{APP_VERSION}\n\n"
            "Простой редактор кода на Python + PyQt6.\n"
            f"Репозиторий: https://github.com/{GITHUB_REPO}\n"
            "Лицензия: MIT",
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._confirm_save_all_tabs():
            event.ignore()
            return
        if self._native_filter is not None:
            app = QApplication.instance()
            if app is not None:
                app.removeNativeEventFilter(self._native_filter)
            self._native_filter = None
        if self._update_thread and self._update_thread.isRunning():
            self._update_thread.wait(1000)
        if self._download_thread and self._download_thread.isRunning():
            self._download_thread.cancel()
            self._download_thread.wait(1000)
        event.accept()


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLESHEET)
    app.setWindowIcon(create_app_icon(64))
    window = MainWindow()
    window.show()
    for arg in sys.argv[1:]:
        if os.path.isfile(arg):
            window.load_file(arg)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
