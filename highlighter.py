"""Модуль подсветки синтаксиса для популярных языков программирования."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from PyQt6.QtCore import QRegularExpression
from PyQt6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat


def _make_format(color: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    fmt = QTextCharFormat()
    fmt.setForeground(QColor(color))
    if bold:
        fmt.setFontWeight(QFont.Weight.Bold)
    if italic:
        fmt.setFontItalic(True)
    return fmt


# Палитра в стиле Dark+ (VS Code)
PALETTE = {
    "keyword": "#569CD6",
    "control": "#C586C0",
    "type": "#4EC9B0",
    "function": "#DCDCAA",
    "string": "#CE9178",
    "number": "#B5CEA8",
    "comment": "#6A9955",
    "decorator": "#DCDCAA",
    "operator": "#D4D4D4",
    "tag": "#569CD6",
    "attribute": "#9CDCFE",
    "property": "#9CDCFE",
    "heading": "#569CD6",
    "code": "#CE9178",
}


@dataclass
class MultiLineRule:
    start: QRegularExpression
    end: QRegularExpression
    fmt: QTextCharFormat
    state_id: int


@dataclass
class LanguageSpec:
    name: str
    extensions: tuple[str, ...]
    rules: list[tuple[QRegularExpression, QTextCharFormat]] = field(default_factory=list)
    multiline_rules: list[MultiLineRule] = field(default_factory=list)


def _word_regex(words: list[str], case_insensitive: bool = False) -> QRegularExpression:
    pattern = r"\b(?:" + "|".join(words) + r")\b"
    regex = QRegularExpression(pattern)
    if case_insensitive:
        regex.setPatternOptions(QRegularExpression.PatternOption.CaseInsensitiveOption)
    return regex


def _build_languages() -> dict[str, LanguageSpec]:
    f_kw = _make_format(PALETTE["keyword"], bold=True)
    f_ctrl = _make_format(PALETTE["control"], bold=True)
    f_type = _make_format(PALETTE["type"])
    f_fn = _make_format(PALETTE["function"])
    f_str = _make_format(PALETTE["string"])
    f_num = _make_format(PALETTE["number"])
    f_cmt = _make_format(PALETTE["comment"], italic=True)
    f_dec = _make_format(PALETTE["decorator"])
    f_tag = _make_format(PALETTE["tag"], bold=True)
    f_attr = _make_format(PALETTE["attribute"])
    f_prop = _make_format(PALETTE["property"])
    f_head = _make_format(PALETTE["heading"], bold=True)
    f_code = _make_format(PALETTE["code"])

    # --- Python ---
    py_keywords = [
        "and", "as", "assert", "async", "class", "def", "del", "global",
        "in", "is", "lambda", "nonlocal", "not", "or", "pass", "with",
        "True", "False", "None", "self", "cls",
    ]
    py_control = [
        "await", "break", "continue", "elif", "else", "except", "finally",
        "for", "from", "if", "import", "raise", "return", "try", "while", "yield",
        "match", "case",
    ]
    py_types = [
        "int", "float", "str", "bool", "list", "dict", "set", "tuple", "bytes",
        "object", "type", "Exception", "ValueError", "TypeError", "KeyError",
        "print", "len", "range", "enumerate", "zip", "map", "filter", "open",
        "super", "isinstance", "issubclass", "hasattr", "getattr", "setattr",
    ]
    python_spec = LanguageSpec(
        name="Python",
        extensions=(".py", ".pyw", ".pyi"),
        rules=[
            (_word_regex(py_keywords), f_kw),
            (_word_regex(py_control), f_ctrl),
            (_word_regex(py_types), f_type),
            (QRegularExpression(r"\bdef\s+([A-Za-z_]\w*)"), f_fn),
            (QRegularExpression(r"\b([A-Za-z_]\w*)\s*(?=\()"), f_fn),
            (QRegularExpression(r"@[A-Za-z_][\w\.]*"), f_dec),
            (QRegularExpression(r"\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b"), f_num),
            (QRegularExpression(r"0[xX][0-9a-fA-F]+|0[bB][01]+"), f_num),
            (QRegularExpression(r'"(?:\\.|[^"\\])*"'), f_str),
            (QRegularExpression(r"'(?:\\.|[^'\\])*'"), f_str),
            (QRegularExpression(r"#[^\n]*"), f_cmt),
        ],
        multiline_rules=[
            MultiLineRule(QRegularExpression(r'"""'), QRegularExpression(r'"""'), f_str, 1),
            MultiLineRule(QRegularExpression(r"'''"), QRegularExpression(r"'''"), f_str, 2),
        ],
    )

    # --- JavaScript / TypeScript ---
    js_keywords = [
        "var", "let", "const", "function", "class", "extends", "new", "this",
        "super", "typeof", "instanceof", "in", "of", "void", "delete", "async",
        "true", "false", "null", "undefined", "static", "get", "set",
        "interface", "type", "enum", "implements", "public", "private", "protected",
    ]
    js_control = [
        "if", "else", "for", "while", "do", "switch", "case", "default",
        "break", "continue", "return", "try", "catch", "finally", "throw",
        "import", "export", "from", "as", "await", "yield",
    ]
    js_types = [
        "Array", "Object", "String", "Number", "Boolean", "Promise", "Map",
        "Set", "Date", "RegExp", "Error", "JSON", "Math", "console", "window",
        "document", "string", "number", "boolean", "any", "unknown", "never",
    ]
    js_spec = LanguageSpec(
        name="JavaScript / TS",
        extensions=(".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"),
        rules=[
            (_word_regex(js_keywords), f_kw),
            (_word_regex(js_control), f_ctrl),
            (_word_regex(js_types), f_type),
            (QRegularExpression(r"\b([A-Za-z_$][\w$]*)\s*(?=\()"), f_fn),
            (QRegularExpression(r"\b\d+(?:\.\d+)?\b"), f_num),
            (QRegularExpression(r'"(?:\\.|[^"\\])*"'), f_str),
            (QRegularExpression(r"'(?:\\.|[^'\\])*'"), f_str),
            (QRegularExpression(r"`(?:\\.|[^`\\])*`"), f_str),
            (QRegularExpression(r"//[^\n]*"), f_cmt),
        ],
        multiline_rules=[
            MultiLineRule(QRegularExpression(r"/\*"), QRegularExpression(r"\*/"), f_cmt, 1),
        ],
    )

    # --- C / C++ / C# / Java ---
    c_keywords = [
        "auto", "bool", "char", "class", "const", "double", "enum", "extern",
        "false", "float", "inline", "int", "long", "namespace", "new", "delete",
        "nullptr", "null", "operator", "private", "protected", "public", "short",
        "signed", "sizeof", "static", "struct", "template", "this", "true",
        "typedef", "typename", "union", "unsigned", "using", "virtual", "void",
        "volatile", "override", "final", "var", "string", "boolean", "extends",
        "implements", "interface", "package", "abstract", "sealed", "readonly",
    ]
    c_control = [
        "if", "else", "for", "while", "do", "switch", "case", "default",
        "break", "continue", "return", "try", "catch", "finally", "throw",
        "include", "define", "ifdef", "ifndef", "endif", "import",
    ]
    c_spec = LanguageSpec(
        name="C / C++ / C# / Java",
        extensions=(".c", ".h", ".cpp", ".cc", ".hpp", ".cs", ".java"),
        rules=[
            (QRegularExpression(r"^\s*#\s*[A-Za-z_]\w*"), f_ctrl),
            (_word_regex(c_keywords), f_kw),
            (_word_regex(c_control), f_ctrl),
            (QRegularExpression(r"\b([A-Za-z_]\w*)\s*(?=\()"), f_fn),
            (QRegularExpression(r"\b\d+(?:\.\d+)?[fFlLuU]?\b"), f_num),
            (QRegularExpression(r'"(?:\\.|[^"\\])*"'), f_str),
            (QRegularExpression(r"'(?:\\.|[^'\\])*'"), f_str),
            (QRegularExpression(r"//[^\n]*"), f_cmt),
        ],
        multiline_rules=[
            MultiLineRule(QRegularExpression(r"/\*"), QRegularExpression(r"\*/"), f_cmt, 1),
        ],
    )

    # --- HTML / XML ---
    html_spec = LanguageSpec(
        name="HTML / XML",
        extensions=(".html", ".htm", ".xml", ".svg"),
        rules=[
            (QRegularExpression(r"</?[A-Za-z][\w:-]*"), f_tag),
            (QRegularExpression(r"/?>"), f_tag),
            (QRegularExpression(r"\b[A-Za-z_:][\w.:-]*(?=\s*=)"), f_attr),
            (QRegularExpression(r'"(?:\\.|[^"\\])*"'), f_str),
            (QRegularExpression(r"'(?:\\.|[^'\\])*'"), f_str),
        ],
        multiline_rules=[
            MultiLineRule(QRegularExpression(r"<!--"), QRegularExpression(r"-->"), f_cmt, 1),
        ],
    )

    # --- CSS ---
    css_spec = LanguageSpec(
        name="CSS",
        extensions=(".css", ".scss", ".less"),
        rules=[
            (QRegularExpression(r"^[^{]+(?=\s*\{)"), f_tag),
            (QRegularExpression(r"\b[a-zA-Z-]+(?=\s*:)"), f_prop),
            (QRegularExpression(r"#[0-9a-fA-F]{3,8}\b"), f_num),
            (QRegularExpression(r"\b\d+(?:\.\d+)?(?:px|em|rem|%|vh|vw|s|ms|deg)?\b"), f_num),
            (QRegularExpression(r'"(?:\\.|[^"\\])*"'), f_str),
            (QRegularExpression(r"'(?:\\.|[^'\\])*'"), f_str),
        ],
        multiline_rules=[
            MultiLineRule(QRegularExpression(r"/\*"), QRegularExpression(r"\*/"), f_cmt, 1),
        ],
    )

    # --- JSON ---
    json_spec = LanguageSpec(
        name="JSON",
        extensions=(".json", ".jsonc"),
        rules=[
            (QRegularExpression(r'"(?:\\.|[^"\\])*"\s*(?=:)'), f_prop),
            (QRegularExpression(r'(?<=:)\s*"(?:\\.|[^"\\])*"'), f_str),
            (QRegularExpression(r"\b(?:true|false|null)\b"), f_kw),
            (QRegularExpression(r"-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b"), f_num),
        ],
    )

    # --- Markdown ---
    md_spec = LanguageSpec(
        name="Markdown",
        extensions=(".md", ".markdown"),
        rules=[
            (QRegularExpression(r"^#{1,6}\s+.*$"), f_head),
            (QRegularExpression(r"`[^`]+`"), f_code),
            (QRegularExpression(r"\*\*[^*]+\*\*"), _make_format(PALETTE["operator"], bold=True)),
            (QRegularExpression(r"\*[^*]+\*"), _make_format(PALETTE["operator"], italic=True)),
            (QRegularExpression(r"^\s*[-*+]\s+"), f_kw),
            (QRegularExpression(r"\[[^\]]+\]\([^)]+\)"), f_attr),
        ],
        multiline_rules=[
            MultiLineRule(QRegularExpression(r"^```"), QRegularExpression(r"^```"), f_code, 1),
        ],
    )

    # --- SQL ---
    sql_keywords = [
        "SELECT", "FROM", "WHERE", "INSERT", "INTO", "VALUES", "UPDATE", "SET",
        "DELETE", "CREATE", "TABLE", "DROP", "ALTER", "ADD", "COLUMN", "MODIFY",
        "RENAME", "TRUNCATE", "JOIN", "INNER", "LEFT", "RIGHT", "FULL", "CROSS",
        "OUTER", "NATURAL", "ON", "USING", "AND", "OR", "NOT", "XOR", "NULL",
        "TRUE", "FALSE", "AS", "ORDER", "BY", "GROUP", "HAVING", "LIMIT",
        "OFFSET", "FETCH", "NEXT", "ROWS", "ONLY", "TOP", "DISTINCT", "ALL",
        "ANY", "SOME", "PRIMARY", "KEY", "FOREIGN", "REFERENCES", "UNIQUE",
        "CHECK", "DEFAULT", "CONSTRAINT", "INDEX", "VIEW", "DATABASE", "SCHEMA",
        "TRIGGER", "PROCEDURE", "FUNCTION", "CASCADE", "RESTRICT", "WITH",
        "RECURSIVE", "ASC", "DESC", "IN", "LIKE", "ILIKE", "BETWEEN", "IS",
        "EXISTS", "NULLS", "FIRST", "LAST", "COLLATE", "ENGINE", "CHARSET",
        "COMMENT", "GRANT", "REVOKE", "TO", "USE", "SHOW", "DESCRIBE", "EXPLAIN",
        "MERGE", "OUTPUT", "RETURNING", "TEMP", "TEMPORARY", "IF",
    ]
    sql_control = [
        "CASE", "WHEN", "THEN", "ELSE", "END", "ELSIF", "ELSEIF", "ENDIF",
        "UNION", "INTERSECT", "EXCEPT", "MINUS", "BEGIN", "START", "TRANSACTION",
        "COMMIT", "ROLLBACK", "SAVEPOINT", "RELEASE", "DECLARE", "WHILE", "LOOP",
        "FOR", "DO", "RETURN", "CALL", "EXEC", "EXECUTE", "GO", "THROW", "RAISE",
        "TRY", "CATCH", "OVER", "PARTITION",
    ]
    sql_types = [
        "INT", "INTEGER", "BIGINT", "SMALLINT", "TINYINT", "MEDIUMINT",
        "DECIMAL", "NUMERIC", "NUMBER", "FLOAT", "DOUBLE", "PRECISION", "REAL",
        "BIT", "BOOL", "BOOLEAN", "CHAR", "NCHAR", "VARCHAR", "NVARCHAR",
        "VARCHAR2", "TEXT", "MEDIUMTEXT", "LONGTEXT", "CLOB", "BLOB", "BINARY",
        "VARBINARY", "BYTEA", "DATE", "TIME", "DATETIME", "DATETIME2",
        "TIMESTAMP", "TIMESTAMPTZ", "INTERVAL", "YEAR", "JSON", "JSONB", "XML",
        "UUID", "UNIQUEIDENTIFIER", "SERIAL", "BIGSERIAL", "SMALLSERIAL",
        "AUTO_INCREMENT", "IDENTITY", "ENUM", "MONEY",
    ]
    sql_functions = [
        "COUNT", "SUM", "AVG", "MIN", "MAX", "COALESCE", "IFNULL", "ISNULL",
        "NVL", "NULLIF", "IIF", "CAST", "CONVERT", "CONCAT", "CONCAT_WS",
        "SUBSTRING", "SUBSTR", "LENGTH", "LEN", "CHAR_LENGTH", "LOWER", "UPPER",
        "INITCAP", "TRIM", "LTRIM", "RTRIM", "REPLACE", "REVERSE", "POSITION",
        "INSTR", "CHARINDEX", "LPAD", "RPAD", "ROUND", "CEIL", "CEILING",
        "FLOOR", "ABS", "MOD", "POWER", "SQRT", "RAND", "RANDOM", "NOW",
        "CURRENT_DATE", "CURRENT_TIME", "CURRENT_TIMESTAMP", "GETDATE",
        "SYSDATE", "DATEADD", "DATEDIFF", "DATE_TRUNC", "DATE_FORMAT",
        "TO_CHAR", "TO_DATE", "EXTRACT", "ROW_NUMBER", "RANK", "DENSE_RANK",
        "NTILE", "LAG", "LEAD", "FIRST_VALUE", "LAST_VALUE", "STRING_AGG",
        "GROUP_CONCAT", "ARRAY_AGG", "JSON_EXTRACT", "JSON_OBJECT", "JSON_ARRAY",
    ]
    sql_fn_call_re = QRegularExpression(r"\b([A-Za-z_]\w*)\s*(?=\()")
    sql_spec = LanguageSpec(
        name="SQL",
        extensions=(".sql", ".sqlite", ".ddl", ".dml"),
        rules=[
            (_word_regex(sql_keywords, case_insensitive=True), f_kw),
            (_word_regex(sql_control, case_insensitive=True), f_ctrl),
            (_word_regex(sql_types, case_insensitive=True), f_type),
            (sql_fn_call_re, f_fn),
            (_word_regex(sql_functions, case_insensitive=True), f_fn),
            (QRegularExpression(r"(?:@[A-Za-z_]\w*|:[A-Za-z_]\w*|\$\d+)\b"), f_prop),
            (QRegularExpression(r"`[^`]+`"), f_attr),
            (QRegularExpression(r"\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b"), f_num),
            (QRegularExpression(r"'(?:''|[^'])*'"), f_str),
            (QRegularExpression(r"--[^\n]*"), f_cmt),
        ],
        multiline_rules=[
            MultiLineRule(QRegularExpression(r"/\*"), QRegularExpression(r"\*/"), f_cmt, 1),
        ],
    )

    # --- Plain Text ---
    plain_spec = LanguageSpec(name="Обычный текст", extensions=(".txt", ".log", ".mcode", ""))

    specs = [
        plain_spec,
        python_spec,
        js_spec,
        c_spec,
        html_spec,
        css_spec,
        json_spec,
        md_spec,
        sql_spec,
    ]
    return {s.name: s for s in specs}


LANGUAGES: dict[str, LanguageSpec] = _build_languages()


def detect_language(file_path: str | None) -> str:
    """Определяет язык программирования по расширению файла."""
    if not file_path:
        return "Python"
    ext = os.path.splitext(file_path)[1].lower()
    for name, spec in LANGUAGES.items():
        if name == "Обычный текст":
            continue
        if ext in spec.extensions:
            return name
    return "Обычный текст"


# Основное расширение для несохранённых вкладок при автосмене языка
PRIMARY_EXTENSIONS: dict[str, str] = {
    "Python": ".py",
    "SQL": ".sql",
    "JavaScript / TS": ".js",
    "HTML / XML": ".html",
    "CSS": ".css",
    "JSON": ".json",
    "Markdown": ".md",
    "C / C++ / C# / Java": ".cpp",
    "Обычный текст": ".txt",
}

_CONTENT_PATTERNS: list[tuple[str, list[tuple[re.Pattern[str], int]]]] = [
    (
        "Python",
        [
            (re.compile(r"^\s*def\s+[A-Za-z_]\w*\s*\(", re.MULTILINE), 3),
            (re.compile(r"^\s*class\s+[A-Za-z_]\w*\s*[:(]", re.MULTILINE), 3),
            (re.compile(r"^\s*(?:import\s+\w+|from\s+[\w.]+\s+import\s+)", re.MULTILINE), 2),
            (re.compile(r"^\s*(?:try|else|finally)\s*:\s*$", re.MULTILINE), 2),
            (re.compile(r"^\s*(?:elif|if|for|while|except|with)\b.+:\s*$", re.MULTILINE), 2),
            (re.compile(r"\bprint\s*\("), 2),
            (re.compile(r'"""|\'\'\''), 2),
            (re.compile(r"^\s*#\s+.+", re.MULTILINE), 1),
        ],
    ),
    (
        "SQL",
        [
            (re.compile(r"\bSELECT\b[\s\S]+?\bFROM\b", re.IGNORECASE), 4),
            (re.compile(r"\bINSERT\s+INTO\b", re.IGNORECASE), 4),
            (re.compile(r"\bUPDATE\s+\w[\w.]*\s+SET\b", re.IGNORECASE), 4),
            (re.compile(r"\bDELETE\s+FROM\b", re.IGNORECASE), 4),
            (re.compile(r"\bCREATE\s+(?:TABLE|INDEX|VIEW|DATABASE|SCHEMA)\b", re.IGNORECASE), 4),
            (re.compile(r"\bALTER\s+TABLE\b", re.IGNORECASE), 4),
            (re.compile(r"\bDROP\s+(?:TABLE|INDEX|VIEW|DATABASE)\b", re.IGNORECASE), 4),
            (re.compile(r"\b(?:INNER|LEFT|RIGHT|FULL|CROSS)\s+JOIN\b", re.IGNORECASE), 3),
            (re.compile(r"\b(?:GROUP|ORDER)\s+BY\b", re.IGNORECASE), 2),
            (re.compile(r"^\s*--", re.MULTILINE), 1),
        ],
    ),
    (
        "JavaScript / TS",
        [
            (re.compile(r"\b(?:const|let|var)\s+[A-Za-z_$][\w$]*\s*="), 3),
            (re.compile(r"\bfunction\s+[A-Za-z_$][\w$]*\s*\("), 3),
            (re.compile(r"\bconsole\.(?:log|warn|error)\s*\("), 3),
            (re.compile(r"=>\s*\{"), 2),
        ],
    ),
    (
        "HTML / XML",
        [
            (re.compile(r"<!DOCTYPE\s+html", re.IGNORECASE), 4),
            (re.compile(r"<\s*(?:html|head|body|div|script|style)\b[^>]*>", re.IGNORECASE), 3),
            (re.compile(r"<!--[\s\S]*?-->"), 2),
        ],
    ),
    (
        "JSON",
        [
            (re.compile(r'^\s*[\{\[]\s*"[^"]+"\s*:', re.MULTILINE), 4),
        ],
    ),
]


def detect_language_from_content(text: str) -> str | None:
    """Пытается определить язык по содержимому кода для несохранённых вкладок."""
    sample = text.strip()
    if len(sample) < 6:
        return None
    # Ограничиваем объём проверки для скорости на больших файлах
    sample = sample[:4000]

    best_lang: str | None = None
    best_score = 0
    for lang, checks in _CONTENT_PATTERNS:
        score = 0
        for pattern, weight in checks:
            if pattern.search(sample):
                score += weight
        if score > best_score:
            best_score = score
            best_lang = lang

    return best_lang if best_score >= 3 else None


class CodeHighlighter(QSyntaxHighlighter):
    """Универсальный подсветчик синтаксиса на основе QRegularExpression."""

    def __init__(self, document, language: str = "Python") -> None:
        super().__init__(document)
        self._language = language if language in LANGUAGES else "Обычный текст"

    @property
    def language(self) -> str:
        return self._language

    def set_language(self, language: str) -> None:
        if language in LANGUAGES and language != self._language:
            self._language = language
            self.rehighlight()

    def highlightBlock(self, text: str) -> None:
        spec = LANGUAGES.get(self._language)
        if not spec or (not spec.rules and not spec.multiline_rules):
            return

        # 1. Однострочные правила
        for pattern, fmt in spec.rules:
            it = pattern.globalMatch(text)
            while it.hasNext():
                match = it.next()
                # Если есть захватывающая группа (например def имя), подсвечиваем её
                group = 1 if match.lastCapturedIndex() >= 1 else 0
                self.setFormat(match.capturedStart(group), match.capturedLength(group), fmt)

        # 2. Многострочные блоки (комментарии /* */, тройные кавычки, ```)
        self.setCurrentBlockState(0)
        for ml in spec.multiline_rules:
            self._apply_multiline(text, ml)

    def _apply_multiline(self, text: str, rule: MultiLineRule) -> None:
        start_index = 0
        if self.previousBlockState() != rule.state_id:
            m_start = rule.start.match(text)
            start_index = m_start.capturedStart() if m_start.hasMatch() else -1
            start_len = m_start.capturedLength() if m_start.hasMatch() else 0
        else:
            start_len = 0

        while start_index >= 0:
            search_from = start_index + start_len
            m_end = rule.end.match(text, search_from)
            if m_end.hasMatch():
                end_index = m_end.capturedStart()
                comment_len = end_index - start_index + m_end.capturedLength()
                self.setCurrentBlockState(0)
            else:
                self.setCurrentBlockState(rule.state_id)
                comment_len = len(text) - start_index

            self.setFormat(start_index, comment_len, rule.fmt)

            if self.currentBlockState() == rule.state_id:
                break

            next_start = rule.start.match(text, start_index + comment_len)
            start_index = next_start.capturedStart() if next_start.hasMatch() else -1
            start_len = next_start.capturedLength() if next_start.hasMatch() else 0
