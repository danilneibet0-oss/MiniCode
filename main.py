"""Точка входа и главное окно простого редактора кода."""

from __future__ import annotations

import os
import sys
import webbrowser

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QAction, QActionGroup, QCloseEvent, QKeySequence, QTextDocument
from PyQt6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from editor import CodeEditor
from highlighter import LANGUAGES, detect_language
from updater import GITHUB_REPO, UpdateCheckThread

APP_VERSION = "1.0.0"
APP_TITLE = f"MiniCode v{APP_VERSION} — Редактор кода"

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #1E1E1E;
    color: #D4D4D4;
    font-family: "Segoe UI", Arial, sans-serif;
    font-size: 13px;
}
QMenuBar {
    background-color: #252526;
    color: #D4D4D4;
    border-bottom: 1px solid #333333;
    padding: 2px;
}
QMenuBar::item:selected {
    background-color: #3E3E42;
    border-radius: 3px;
}
QMenu {
    background-color: #252526;
    color: #D4D4D4;
    border: 1px solid #3E3E42;
}
QMenu::item:selected {
    background-color: #094771;
}
QTabWidget::pane {
    border: none;
    background-color: #1E1E1E;
}
QTabBar::tab {
    background-color: #2D2D2D;
    color: #969696;
    padding: 7px 14px;
    border-right: 1px solid #252526;
}
QTabBar::tab:selected {
    background-color: #1E1E1E;
    color: #FFFFFF;
    border-top: 2px solid #007ACC;
}
QTabBar::tab:hover:!selected {
    background-color: #333333;
    color: #D4D4D4;
}
QPlainTextEdit {
    background-color: #1E1E1E;
    color: #D4D4D4;
    border: none;
    selection-background-color: #264F78;
    selection-color: #FFFFFF;
}
QStatusBar {
    background-color: #007ACC;
    color: #FFFFFF;
    font-size: 12px;
}
QStatusBar QLabel {
    color: #FFFFFF;
    padding: 0 8px;
}
QLineEdit {
    background-color: #3C3C3C;
    color: #FFFFFF;
    border: 1px solid #555555;
    border-radius: 3px;
    padding: 4px 8px;
}
QLineEdit:focus {
    border: 1px solid #007ACC;
}
QPushButton {
    background-color: #3A3D41;
    color: #FFFFFF;
    border: none;
    border-radius: 3px;
    padding: 5px 12px;
}
QPushButton:hover {
    background-color: #45494E;
}
"""

FILE_FILTER = (
    "Все файлы (*.*);;"
    "Python (*.py *.pyw);;"
    "JavaScript / TypeScript (*.js *.jsx *.ts *.tsx);;"
    "HTML / XML (*.html *.htm *.xml *.svg);;"
    "CSS (*.css *.scss);;"
    "C / C++ / C# / Java (*.c *.h *.cpp *.hpp *.cs *.java);;"
    "JSON (*.json);;"
    "Markdown (*.md);;"
    "SQL (*.sql);;"
    "Текст (*.txt)"
)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1100, 720)
        self.setAcceptDrops(True)

        self._untitled_counter = 1
        self._lang_actions: dict[str, QAction] = {}
        self._update_thread: UpdateCheckThread | None = None
        self._manual_update_check = False

        # Центральный контейнер: вкладки + скрытая панель поиска
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._on_tab_changed)
        layout.addWidget(self.tabs)

        self.find_bar = self._create_find_bar()
        self.find_bar.setVisible(False)
        layout.addWidget(self.find_bar)

        self.setCentralWidget(central)

        self._create_menus()
        self._create_status_bar()
        self.new_file()

        # Проверка обновлений через GitHub при запуске (без автоматического скачивания)
        QTimer.singleShot(500, lambda: self.check_for_updates(manual=False))

    def _create_find_bar(self) -> QWidget:
        bar = QWidget()
        bar.setStyleSheet("background-color: #252526; border-top: 1px solid #333333;")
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

    def _create_menus(self) -> None:
        mb = self.menuBar()

        # --- Файл ---
        file_menu = mb.addMenu("Файл")
        self._add_action(file_menu, "Новый файл", QKeySequence.StandardKey.New, self.new_file)
        self._add_action(file_menu, "Открыть...", QKeySequence.StandardKey.Open, self.open_file)
        self._add_action(file_menu, "Сохранить", QKeySequence.StandardKey.Save, self.save_file)
        self._add_action(
            file_menu, "Сохранить как...", QKeySequence("Ctrl+Shift+S"), self.save_file_as
        )
        file_menu.addSeparator()
        self._add_action(
            file_menu,
            "Закрыть вкладку",
            QKeySequence.StandardKey.Close,
            lambda: self.close_tab(self.tabs.currentIndex()),
        )
        file_menu.addSeparator()
        self._add_action(file_menu, "Выход", QKeySequence("Ctrl+Q"), self.close)

        # --- Правка ---
        edit_menu = mb.addMenu("Правка")
        self._add_action(
            edit_menu, "Отменить", QKeySequence.StandardKey.Undo, lambda: self._exec("undo")
        )
        self._add_action(
            edit_menu, "Повторить", QKeySequence.StandardKey.Redo, lambda: self._exec("redo")
        )
        edit_menu.addSeparator()
        self._add_action(
            edit_menu, "Вырезать", QKeySequence.StandardKey.Cut, lambda: self._exec("cut")
        )
        self._add_action(
            edit_menu, "Копировать", QKeySequence.StandardKey.Copy, lambda: self._exec("copy")
        )
        self._add_action(
            edit_menu, "Вставить", QKeySequence.StandardKey.Paste, lambda: self._exec("paste")
        )
        self._add_action(
            edit_menu,
            "Выделить всё",
            QKeySequence.StandardKey.SelectAll,
            lambda: self._exec("selectAll"),
        )
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Найти...", QKeySequence.StandardKey.Find, self.show_find_bar)

        # --- Вид ---
        view_menu = mb.addMenu("Вид")
        self._add_action(
            view_menu,
            "Увеличить шрифт",
            QKeySequence("Ctrl+="),
            lambda: self._change_font_size(1),
        )
        self._add_action(
            view_menu,
            "Уменьшить шрифт",
            QKeySequence("Ctrl+-"),
            lambda: self._change_font_size(-1),
        )
        self._add_action(
            view_menu,
            "Сбросить масштаб",
            QKeySequence("Ctrl+0"),
            lambda: self._set_font_size(11),
        )
        view_menu.addSeparator()
        self.wrap_action = QAction("Перенос строк", self, checkable=True)
        self.wrap_action.toggled.connect(self._toggle_word_wrap)
        view_menu.addAction(self.wrap_action)

        # --- Язык ---
        lang_menu = mb.addMenu("Язык")
        group = QActionGroup(self)
        group.setExclusive(True)
        for lang_name in LANGUAGES:
            act = QAction(lang_name, self, checkable=True)
            act.triggered.connect(lambda checked, name=lang_name: self._set_language(name))
            group.addAction(act)
            lang_menu.addAction(act)
            self._lang_actions[lang_name] = act

        # --- Справка ---
        help_menu = mb.addMenu("Справка")
        act_upd = QAction("Проверить обновления...", self)
        act_upd.triggered.connect(lambda: self.check_for_updates(manual=True))
        help_menu.addAction(act_upd)
        help_menu.addSeparator()
        act_about = QAction("О программе...", self)
        act_about.triggered.connect(self.show_about)
        help_menu.addAction(act_about)

    def _add_action(self, menu, text: str, shortcut: QKeySequence, handler) -> QAction:
        act = QAction(text, self)
        act.setShortcut(shortcut)
        act.triggered.connect(handler)
        menu.addAction(act)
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

    def current_editor(self) -> CodeEditor | None:
        widget = self.tabs.currentWidget()
        return widget if isinstance(widget, CodeEditor) else None

    def _exec(self, method_name: str) -> None:
        ed = self.current_editor()
        if ed:
            getattr(ed, method_name)()

    def _create_editor_tab(
        self, title: str, content: str = "", file_path: str | None = None, language: str = "Python"
    ) -> CodeEditor:
        ed = CodeEditor(self, language=language)
        ed.file_path = file_path
        if content:
            ed.setPlainText(content)
        ed.document().setModified(False)
        ed.setLineWrapMode(
            CodeEditor.LineWrapMode.WidgetWidth
            if self.wrap_action.isChecked()
            else CodeEditor.LineWrapMode.NoWrap
        )

        ed.cursorPositionChanged.connect(self._update_status)
        ed.modificationChanged.connect(lambda mod, editor=ed: self._update_tab_title(editor))

        idx = self.tabs.addTab(ed, title)
        self.tabs.setCurrentIndex(idx)
        self._update_status()
        return ed

    def new_file(self) -> None:
        title = f"Новый_{self._untitled_counter}.py"
        self._untitled_counter += 1
        self._create_editor_tab(title, language="Python")

    def open_file(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Открыть файл", "", FILE_FILTER)
        for path in paths:
            self.load_file(path)

    def load_file(self, path: str) -> None:
        # Если файл уже открыт — просто переключаемся на его вкладку
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, CodeEditor) and ed.file_path == path:
                self.tabs.setCurrentIndex(i)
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
        if index < 0 or index >= self.tabs.count():
            return False
        ed = self.tabs.widget(index)
        if isinstance(ed, CodeEditor) and ed.document().isModified():
            name = self.tabs.tabText(index).rstrip(" *")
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

        self.tabs.removeTab(index)
        if self.tabs.count() == 0:
            self.new_file()
        return True

    def _update_tab_title(self, ed: CodeEditor) -> None:
        idx = self.tabs.indexOf(ed)
        if idx < 0:
            return
        base = os.path.basename(ed.file_path) if ed.file_path else self.tabs.tabText(idx).rstrip(" *")
        suffix = " *" if ed.document().isModified() else ""
        self.tabs.setTabText(idx, f"{base}{suffix}")

    def _on_tab_changed(self, _index: int) -> None:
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

    def _set_language(self, language: str) -> None:
        ed = self.current_editor()
        if ed:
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
        mode = CodeEditor.LineWrapMode.WidgetWidth if checked else CodeEditor.LineWrapMode.NoWrap
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if isinstance(ed, CodeEditor):
                ed.setLineWrapMode(mode)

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
            # Переход по кругу (в начало или в конец файла)
            cursor = ed.textCursor()
            cursor.movePosition(
                cursor.MoveOperation.Start if forward else cursor.MoveOperation.End
            )
            ed.setTextCursor(cursor)
            ed.find(query, flags)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if os.path.isfile(local):
                self.load_file(local)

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
        new_ver = info["version"]
        url = info["url"]
        notes = info.get("body", "")
        plain_text = (
            f"Доступна новая версия MiniCode: {new_ver}\n"
            f"(установлена версия: {APP_VERSION}).\n"
        )
        if notes:
            short_notes = notes[:350] + ("..." if len(notes) > 350 else "")
            plain_text += f"\nЧто нового:\n{short_notes}\n"
        plain_text += "\nОткрыть страницу релиза на GitHub для обновления?"

        reply = QMessageBox.question(
            self,
            "Доступно обновление",
            plain_text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if reply == QMessageBox.StandardButton.Yes:
            webbrowser.open(url)

    def _on_no_update(self) -> None:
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
        for i in range(self.tabs.count() - 1, -1, -1):
            ed = self.tabs.widget(i)
            if isinstance(ed, CodeEditor) and ed.document().isModified():
                self.tabs.setCurrentIndex(i)
                if not self.close_tab(i):
                    event.ignore()
                    return
        if self._update_thread and self._update_thread.isRunning():
            self._update_thread.wait(1000)
        event.accept()


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLESHEET)
    window = MainWindow()
    window.show()
    # Если передан путь к файлу аргументом командной строки
    for arg in sys.argv[1:]:
        if os.path.isfile(arg):
            window.load_file(arg)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
