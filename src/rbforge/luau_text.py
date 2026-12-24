"""Strip Luau comments (and optionally string literals) so a mention cannot pass for code.

One scanner, shared by every heuristic that reads source text: the server-test runner asks "does
this file call SetAttribute at all", and the offline gate asks "does this file call loadstring".
Both used to be fooled by a comment or a string that merely names the call.
"""
import re


def code_only(src, keep_strings=False, keep_lines=False):
    """`src` without comments; also without string literals unless `keep_strings`.

    `keep_lines` keeps every newline of a removed region, so a line number in the result is the line
    number in the file - which is what a lint that reports `file:line` needs.

    Luau allows long brackets at any level (`[[`, `[=[`, `[==[`, ...) for both strings and comments,
    and `--` starts a comment unless it opens a long bracket. A removed comment becomes one space so
    tokens on either side never fuse. Kept strings are copied verbatim, quotes included, which lets a
    caller still see `GetService("DataStoreService")` while ignoring a comment that names it.
    In a backtick string only the literal text is a string: its `{expressions}` are code.
    """
    out = []
    for kind, a, b in _segments(src):
        if kind == "code":
            out.append(src[a:b])
        elif kind == "comment":
            out.append(" ")
            if keep_lines:
                out.append("\n" * src.count("\n", a, b))
        elif keep_strings:
            out.append(src[a:b])
        elif keep_lines:
            out.append("\n" * src.count("\n", a, b))
    return "".join(out)


def masked(src, keep_strings=False):
    """`src` with every comment and string blanked out; newlines and length kept.

    Offsets and line numbers in the result are those of the file, so a rule can find a call in code
    that holds no strings or comments and still report or slice the original text at the same place.
    A string keeps a quote at each end: it is a value, and `local a = "x"` followed by `if` on the next
    line must not read as `local a = if`. `keep_strings` blanks the comments only.
    """
    out = []
    for kind, a, b in _segments(src):
        if kind == "code" or (kind == "string" and keep_strings):
            out.append(src[a:b])
            continue
        blank = "\n".join(" " * len(part) for part in src[a:b].split("\n"))
        if kind == "string":
            blank = '"' + blank[1:]
            if b - a > 1 and blank[-1] == " ":
                blank = blank[:-1] + '"'
        out.append(blank)
    return "".join(out)


_CODE_STOP = re.compile(r"--|[\[\"'`{}]")
_QUOTE_STOP = {'"': re.compile(r'["\\\n]'), "'": re.compile(r"['\\\n]")}
_TICK_STOP = re.compile(r"[`\\\n{]")


def _segments(src):
    """(kind, start, end) runs covering `src` in order; kind is 'code', 'comment' or 'string'.

    A quoted or backtick string that is not closed ends at its line: the newline stays code, so a
    broken string never swallows the line after it.
    """
    segs = []
    n = len(src)

    def long_bracket(at):
        """(level, end_index) for a `[=*[` opener at `at`, else (None, at)."""
        # `-- [plot] = owner` is a line comment: only a `[` directly after the dashes opens a long one.
        # Without this check any comment whose second character was `[` swallowed the file up to the
        # next `]]`, hiding real code from every scan built on this function.
        if at >= n or src[at] != "[":
            return None, at
        j = at + 1
        while j < n and src[j] == "=":
            j += 1
        if j < n and src[j] == "[":
            return j - at - 1, j + 1
        return None, at

    def add(kind, a, b):
        if b > a:
            segs.append((kind, a, b))

    def backtick(i):
        """Scan an interpolated string opening at `i`; `{...}` holes are scanned as code."""
        start, j = i, i + 1
        while True:
            m = _TICK_STOP.search(src, j)
            if not m:
                j = n
                break
            j, c = m.start(), m.group()
            if c == "\\":
                j += 2
            elif c == "`":
                add("string", start, j + 1)
                return j + 1
            elif c == "\n":
                break
            else:  # `{` opens a hole
                add("string", start, j + 1)
                k = scan(j + 1, True)
                if k >= n:
                    return n
                start, j = k, k + 1  # the closing `}` belongs to the string again
        j = min(j, n)
        add("string", start, j)
        return j

    def quoted(i):
        """End of the quoted string opening at `i`: past its closing quote, or at its line's end."""
        stop_rx, j = _QUOTE_STOP[src[i]], i + 1
        while True:
            m = stop_rx.search(src, j)
            if not m:
                return n
            j = m.start()
            if src[j] == "\\":
                j += 2  # an escape, including `\` + newline, which continues the string
            elif src[j] == "\n":
                return j
            else:
                return j + 1

    def scan(i, hole):
        """Scan from `i`; in a `{hole}` stop at the `}` that closes it and return its index."""
        depth, code_at = 0, i
        while i < n:
            # Jump straight to the next character that can start a comment, string or hole.
            m = _CODE_STOP.search(src, i)
            if not m:
                break
            i = m.start()
            ch = src[i]
            if src.startswith("--", i):
                add("code", code_at, i)
                level, after = long_bracket(i + 2)
                if level is not None:
                    end = src.find("]" + "=" * level + "]", after)
                    stop = n if end == -1 else end + level + 2
                else:
                    end = src.find("\n", i)
                    stop = n if end == -1 else end
                add("comment", i, stop)
                i = code_at = stop
            elif ch == "[":
                level, after = long_bracket(i)
                if level is None:
                    i += 1
                    continue
                add("code", code_at, i)
                end = src.find("]" + "=" * level + "]", after)
                stop = n if end == -1 else end + level + 2
                add("string", i, stop)
                i = code_at = stop
            elif ch in "\"'":
                add("code", code_at, i)
                stop = min(quoted(i), n)
                add("string", i, stop)
                i = code_at = stop
            elif ch == "`":
                add("code", code_at, i)
                i = code_at = backtick(i)
            elif hole and ch == "{":
                depth += 1
                i += 1
            elif hole and ch == "}":
                if depth == 0:
                    add("code", code_at, i)
                    return i
                depth -= 1
                i += 1
            else:
                i += 1
        add("code", code_at, n)
        return n

    scan(0, False)
    return segs


_TOKEN = re.compile(r"[A-Za-z_]\w*|\d[\w.]*|==|~=|<=|>=|\.\.\.?|::|->|//|\S")
# A token after which `if` starts an if-expression (`local x = if a then b else c`), which has no `end`.
# `>` is not here: it closes a generic type (`local m: Map<K, V>`) far more often than it compares with one.
_EXPR_BEFORE = frozenset({"=", "(", ",", "{", "[", "return", "and", "or", "not", "..", "+", "-", "*",
                          "/", "//", "%", "^", "#", "<", "<=", ">=", "==", "~=", "in", "if", "elseif",
                          "while", "until"})


def blocks(code, at=0):
    """(kind, start, end) of every block in `masked()` text from `at` on, inner blocks first.

    kind is 'function', 'if', 'loop' (the `do` of a while or for), 'do' or 'repeat'; `start` is the
    offset of that keyword and `end` lies just past the `end` or `until` that closes it. An if-expression
    is not a block. A block that never closes ends at len(code).
    """
    stack, loops, prev, expr_branch = [], [], None, False
    for m in _TOKEN.finditer(code, at):
        t = m.group()
        if t in ("while", "for"):
            loops.append(len(stack))
        elif t in ("function", "repeat"):
            stack.append((t, m.start()))
        elif t == "do":
            loop = bool(loops) and loops[-1] == len(stack)
            if loop:
                loops.pop()
            stack.append(("loop" if loop else "do", m.start()))
        elif t == "if":
            expr = prev in _EXPR_BEFORE or (prev in ("then", "else") and expr_branch)
            stack.append(("expr" if expr else "if", m.start()))
        elif t == "then":
            expr_branch = bool(stack) and stack[-1][0] == "expr"
        elif t == "else":  # an if-expression always has one, and it ends the expression's own branch
            expr_branch = bool(stack) and stack[-1][0] == "expr"
            if expr_branch:
                stack.pop()
        elif t in ("end", "until"):
            while stack and stack[-1][0] == "expr":
                stack.pop()
            if stack:
                kind, start = stack.pop()
                yield kind, start, m.end()
        prev = t
    for kind, start in reversed(stack):
        if kind != "expr":
            yield kind, start, len(code)


def block_end(code, at):
    """Offset just past the `end` (or `until`) that closes the block whose opener starts at `at`.

    `code` must be `masked()` text, so keywords inside strings and comments do not count. Returns
    len(code) when the block never closes.
    """
    return next((end for _kind, start, end in blocks(code, at) if start == at), len(code))


_ARG_TOKEN = re.compile(r"[()\[\]{},]|\bfunction\b")


def arguments(code, at):
    """(start, end) of each argument of the call whose `(` is at `at` in `masked()` text."""
    out, depth, begin, pos = [], 0, at + 1, at
    while True:
        m = _ARG_TOKEN.search(code, pos)
        if not m:
            return out
        c, pos = m.group(), m.end()
        if c == "function":
            pos = block_end(code, m.start())  # its body holds commas of its own
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                if code[begin:m.start()].strip():
                    out.append((begin, m.start()))
                return out
        elif depth == 1:
            out.append((begin, m.start()))
            begin = pos


_MODE = re.compile(r"(?m)^[ \t]*--!(strict|nonstrict|nocheck)\b")


def type_mode(src):
    """'strict', 'nonstrict' or 'nocheck' from the file's `--!` header, else None.

    A mode comment counts anywhere before the first line of code, so ordinary comment lines above
    `--!strict` do not hide it (luau-lsp honours it there too).
    """
    first = re.search(r"\S", masked(src))
    m = _MODE.search(src, 0, first.start() if first else len(src))
    return m.group(1) if m else None
