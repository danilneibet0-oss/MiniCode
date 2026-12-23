"""Виджет редактора кода с нумерацией строк, подсветкой текущей строки и базовым автодополнением."""

from __future__ import annotations

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QKeyEvent,
    QPainter,
    QTextCursor,
    QTextFormat,
    QWheelEvent,
)
from PyQt6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from highlighter import CodeHighlighter

OPEN_CLOSE_PAIRS = {
    "(": ")",
    "[": "]",
    "{": "}",
    '"': '"',
    "'": "'",
}
CLOSING_CHARS = set(OPEN_CLOSE_PAIRS.values())
TAB_WIDTH = 4


def get_preferred_mono_font(size: int = 11) -> QFont:
    """Подбирает лучший доступный моноширинный шрифт в системе."""
    candidates = ["Cascadia Code", "JetBrains Mono", "Fira Code", "Consolas", "Courier New"]
    available = set(QFontDatabase.families())
    for family in candidates:
        if family in available:
            font = QFont(family, size)
            font.setStyleHint(QFont.StyleHint.Monospace)
            return font
    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    font.setPointSize(size)
    return font


class LineNumberArea(QWidget):
    """Панель с номерами строк слева от редактора."""

    def __init__(self, editor: "CodeEditor") -> None:
        super().__init__(editor)
        self._editor = editor

    def sizeHint(self) -> QSize:
        return QSize(self._editor.line_number_area_width(), 0)

    def paintEvent(self, event) -> None:
        self._editor.line_number_area_paint_event(event)


class CodeEditor(QPlainTextEdit):
    """Удобный редактор кода на базе QPlainTextEdit."""

    def __init__(self, parent=None, language: str = "Python", default_word_wrap: bool = False) -> None:
        super().__init__(parent)
        self.file_path: str | None = None
        self._font_size = 11
        self._default_word_wrap = default_word_wrap

        self.setFont(get_preferred_mono_font(self._font_size))
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * TAB_WIDTH)

        self.line_number_area = LineNumberArea(self)
        self.highlighter = CodeHighlighter(self.document(), language=language)

        self.blockCountChanged.connect(self.update_line_number_area_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.cursorPositionChanged.connect(self.highlight_current_line)

        self._apply_mode_settings()
        self.highlight_current_line()

    @property
    def is_plain_text(self) -> bool:
        return self.highlighter.language == "Обычный текст"

    @property
    def language(self) -> str:
        return self.highlighter.language

    def set_language(self, language: str) -> None:
        self.highlighter.set_language(language)
        self._apply_mode_settings()

    def set_default_word_wrap(self, enabled: bool) -> None:
        self._default_word_wrap = enabled
        self._apply_mode_settings()

    def _apply_mode_settings(self) -> None:
        if self.is_plain_text:
            self.line_number_area.setVisible(False)
            self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        else:
            self.line_number_area.setVisible(True)
            self.setLineWrapMode(
                QPlainTextEdit.LineWrapMode.WidgetWidth
                if self._default_word_wrap
                else QPlainTextEdit.LineWrapMode.NoWrap
            )
        self.update_line_number_area_width(0)
        self.line_number_area.update()

    @property
    def font_size(self) -> int:
        return self._font_size

    def set_font_size(self, size: int) -> None:
        size = max(7, min(36, size))
        self._font_size = size
        font = self.font()
        font.setPointSize(size)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * TAB_WIDTH)
        self.update_line_number_area_width(0)

    def line_number_area_width(self) -> int:
        if self.is_plain_text:
            return 0
        digits = max(3, len(str(max(1, self.blockCount()))))
        return 14 + self.fontMetrics().horizontalAdvance("9") * digits

    def update_line_number_area_width(self, _) -> None:
        self.setViewportMargins(self.line_number_area_width(), 0, 0, 0)

    def update_line_number_area(self, rect: QRect, dy: int) -> None:
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(0, rect.y(), self.line_number_area.width(), rect.height())

        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width(0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.line_number_area.setGeometry(
            QRect(cr.left(), cr.top(), self.line_number_area_width(), cr.height())
        )

    def highlight_current_line(self) -> None:
        extra_selections = []
        if not self.isReadOnly():
            selection = QTextEdit.ExtraSelection()
            line_color = QColor("#2A2D2E")
            selection.format.setBackground(line_color)
            selection.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            selection.cursor = self.textCursor()
            selection.cursor.clearSelection()
            extra_selections.append(selection)
        self.setExtraSelections(extra_selections)

    def line_number_area_paint_event(self, event) -> None:
        painter = QPainter(self.line_number_area)
        painter.fillRect(event.rect(), QColor("#1E1E1E"))

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        current_line = self.textCursor().blockNumber()

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)
                if block_number == current_line:
                    painter.setPen(QColor("#C6C6C6"))
                else:
                    painter.setPen(QColor("#6E7681"))
                painter.setFont(self.font())
                painter.drawText(
                    0,
                    top,
                    self.line_number_area.width() - 8,
                    self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight,
                    number,
                )

            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            block_number += 1

    def wheelEvent(self, event: QWheelEvent) -> None:
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0:
                self.set_font_size(self._font_size + 1)
            elif delta < 0:
                self.set_font_size(self._font_size - 1)
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        text = event.text()
        cursor = self.textCursor()

        # Tab -> 4 пробела или отступ выделенных строк
        if key == Qt.Key.Key_Tab:
            self._indent_selection(cursor, unindent=False)
            return

        # Shift+Tab -> убрать отступ
        if key == Qt.Key.Key_Backtab:
            self._indent_selection(cursor, unindent=True)
            return

        # Enter -> автоотступ
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            line_text = cursor.block().text()
            leading_ws = line_text[: len(line_text) - len(line_text.lstrip(" \t"))]
            before_cursor = line_text[: cursor.positionInBlock()].rstrip()
            if before_cursor.endswith((":", "{", "[", "(")):
                leading_ws += " " * TAB_WIDTH
            super().keyPressEvent(event)
            self.insertPlainText(leading_ws)
            return

        # Перепрыгивание через уже стоящую закрывающую скобку/кавычку
        if text in CLOSING_CHARS and not cursor.hasSelection():
            pos = cursor.positionInBlock()
            line = cursor.block().text()
            if pos < len(line) and line[pos] == text:
                cursor.movePosition(QTextCursor.MoveOperation.Right)
                self.setTextCursor(cursor)
                return

        # Автозакрытие скобок и кавычек
        if text in OPEN_CLOSE_PAIRS and not cursor.hasSelection():
            closing = OPEN_CLOSE_PAIRS[text]
            super().keyPressEvent(event)
            cursor = self.textCursor()
            cursor.insertText(closing)
            cursor.movePosition(QTextCursor.MoveOperation.Left)
            self.setTextCursor(cursor)
            return

        # Backspace внутри пустой пары скобок/кавычек удаляет обе
        if key == Qt.Key.Key_Backspace and not cursor.hasSelection():
            pos = cursor.positionInBlock()
            line = cursor.block().text()
            if 0 < pos < len(line) and OPEN_CLOSE_PAIRS.get(line[pos - 1]) == line[pos]:
                cursor.deleteChar()
                cursor.deletePreviousChar()
                return

        super().keyPressEvent(event)

    def _indent_selection(self, cursor: QTextCursor, unindent: bool = False) -> None:
        spaces = " " * TAB_WIDTH
        if not cursor.hasSelection():
            if not unindent:
                cursor.insertText(spaces)
            else:
                line = cursor.block().text()
                remove_count = min(TAB_WIDTH, len(line) - len(line.lstrip(" ")))
                if remove_count > 0:
                    cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
                    for _ in range(remove_count):
                        cursor.deleteChar()
            return

        start = cursor.selectionStart()
        end = cursor.selectionEnd()
        cursor.setPosition(start)
        start_block = cursor.blockNumber()
        cursor.setPosition(end)
        end_block = cursor.blockNumber()
        if cursor.positionInBlock() == 0 and end_block > start_block:
            end_block -= 1

        cursor.beginEditBlock()
        block = self.document().findBlockByNumber(start_block)
        while block.isValid() and block.blockNumber() <= end_block:
            c = QTextCursor(block)
            if not unindent:
                c.insertText(spaces)
            else:
                text = block.text()
                remove_count = min(TAB_WIDTH, len(text) - len(text.lstrip(" ")))
                for _ in range(remove_count):
                    c.deleteChar()
            block = block.next()
        cursor.endEditBlock()
