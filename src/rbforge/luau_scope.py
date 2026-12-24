"""Who runs a line of Luau: the functions of one file, their names, and the calls they are handed to.

A lint that asks "is this data store read inside a pcall" or "what does this remote handler do" needs
the function around a line and the call that function is given to, not the words on nearby lines. One
pass over `luau_text.masked()` text answers both. It sees one file and no types: a function defined in
another module is unknown here, and every answer below says what it does with an unknown.
"""
import re
from bisect import bisect_right

from . import luau_text

# Words of a call that keeps an error from leaving the function it is handed.
_CATCHING = frozenset({"pcall", "xpcall", "retry", "retries", "retrying", "try", "attempt", "attempts", "safe",
                       "safely", "protect", "protected", "backoff", "promise"})
_PROMISE_STEPS = frozenset({"andThen", "catch", "finally"})
# A call that runs its function on another thread or later: an error there never reaches the caller.
_DETACHING = re.compile(r"(?:^|\.)(?:spawn|defer|delay)$|^coroutine\.(?:wrap|create)$|"
                        r":(?:[Cc]onnect|Once|ConnectParallel|BindToClose|BindToRenderStep|BindToSimulation|"
                        r"BindAction|BindActionAtPriority)$")
_WORD = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
_PATH_BEFORE = re.compile(r"([\w.:]+)\s*$")
_DECLARED = re.compile(r"function\s+([\w.:]+)\s*[(<]")
_ASSIGNED = re.compile(r"([\w.]+)\s*(?::[^=\n]*)?=\s*$")
_EXPRESSION = re.compile(r"\s*([\w.:]+)\s*(\(?)")


def words(name):
    """The lower-case words of an identifier: `DevProductPrompt` -> dev, product, prompt."""
    return [w.lower() for w in _WORD.findall(name)]


def _parts(path):
    return re.split(r"[.:]", path)


class Scope:
    """The functions of one file; `bare` is its `luau_text.masked()` text. A function is named by its
    index, and every offset is an offset in the file."""

    def __init__(self, bare):
        self.bare = bare
        self._funcs = sorted((s, e) for kind, s, e in luau_text.blocks(bare) if kind == "function")
        self._starts = [s for s, _e in self._funcs]
        self._parents, around = [], []
        for i, (start, _end) in enumerate(self._funcs):
            while around and self._funcs[around[-1]][1] <= start:
                around.pop()
            self._parents.append(around[-1] if around else None)
            around.append(i)
        # Which `(` is open after each paren of the file: _callee looks positions up in it.
        self._paren_at, self._paren_open, stack = [], [], []
        for m in re.finditer(r"[()]", bare):
            if m.group() == "(":
                stack.append(m.start())
            elif stack:
                stack.pop()
            self._paren_at.append(m.start())
            self._paren_open.append(stack[-1] if stack else None)
        self._names = [self._name(start) for start in self._starts]

    def _name(self, start):
        """(parts of the name, offset past it) of the function at `start`; no parts for a plain literal."""
        m = _DECLARED.match(self.bare, start) or _ASSIGNED.search(self.bare[max(0, start - 200):start])
        if not m:
            return (), 0
        return _parts(m.group(1)), m.end(1) + (0 if m.re is _DECLARED else max(0, start - 200))

    def innermost(self, pos):
        """The innermost function around `pos`, or None at the top level of the file."""
        i = bisect_right(self._starts, pos) - 1
        while i is not None and i >= 0:
            if self._starts[i] < pos < self._funcs[i][1]:
                return i
            i = self._parents[i]
        return None

    def span(self, i):
        """(start, end) of function `i`: from its `function` keyword to just past its `end`."""
        return self._funcs[i]

    def body(self, i):
        """The text of function `i`, header included."""
        return self.bare[slice(*self._funcs[i])]

    def params(self, i):
        """The parameter names of function `i`, without their types."""
        start, end = self._funcs[i]
        opened = self.bare.find("(", start, end)
        out, generic = [], 0
        for a, b in luau_text.arguments(self.bare, opened) if opened >= 0 else ():
            text = self.bare[a:b].replace("->", "  ")
            if generic <= 0:  # the comma of `Map<string, number>` separates types, not parameters
                out += re.findall(r"^\s*(\w+|\.\.\.)", text)
            generic += text.count("<") - text.count(">")
        return out

    def find(self, name, exact=False):
        """The function of this file that `name` stands for, or None. `self.onBuy` also finds
        `Shop:onBuy` unless `exact`."""
        parts, loose = _parts(name), None
        for i in range(len(self._funcs) - 1, -1, -1):  # the last definition is the one that is left
            known = self._names[i][0]
            if known == parts:
                return i
            if loose is None and len(parts) > 1 and len(known) > 1 and known[-1] == parts[-1]:
                loose = i
        return None if exact else loose

    def handed(self, at):
        """The function that the expression at `at` hands over, or None when it is not in this file: a
        literal, a name, or either inside a wrapping call (`limited(function(player) ... end)`)."""
        m = _EXPRESSION.match(self.bare, at)
        if not m:
            return None
        if m.group(1) == "function":
            return bisect_right(self._starts, m.start(1)) - 1
        if not m.group(2):
            return self.find(m.group(1))
        inner = (self.handed(a) for a, _b in luau_text.arguments(self.bare, m.end() - 1))
        return next((i for i in inner if i is not None), None)

    def _callee(self, pos):
        """What the innermost call around `pos` calls, "" for a plain paren and for none. A paren that
        opened outside the function around `pos` belongs to that function, not to `pos`."""
        i = bisect_right(self._paren_at, pos - 1) - 1
        opened = self._paren_open[i] if i >= 0 else None
        around = self.innermost(pos)
        if opened is None or (around is not None and opened < self._starts[around]):
            return ""
        m = _PATH_BEFORE.search(self.bare[max(0, opened - 120):opened])
        return m.group(1) if m else ""

    def _catches(self, callee):
        """True when a function handed to `callee` cannot throw into the code around that call. A helper
        of this file is judged by the calls it makes, any other by its name."""
        own = self.find(callee, exact=True)
        if own is None:
            return _catching_name(callee)
        return any(_catching_name(c) for c in re.findall(r"([\w.:]+)\s*\(", self.body(own)) if c != callee)

    def guarded(self, pos, _seen=()):
        """True when an error thrown at `pos` is caught in this file.

        Only the body of a function that is handed over is protected: in `pcall(store:GetAsync(key))` the
        read runs before pcall is entered. A named function is protected when every use of it is.
        """
        i = self.innermost(pos)
        while i is not None:
            callee = self._callee(self._starts[i])
            if callee:
                if self._catches(callee):
                    return True
                if _DETACHING.search(callee):
                    return False
            elif self._names[i][0]:
                return i not in _seen and self._uses_guarded(i, _seen + (i,))
            i = self._parents[i]
        return False

    def _uses_guarded(self, i, seen):
        parts, name_end = self._names[i]
        start, end = self._funcs[i]
        before = r"(?<![\w.:])" if len(parts) == 1 else r"[.:]\s*"
        used = False
        for m in re.finditer(before + re.escape(parts[-1]) + r"\b(\s*\()?", self.bare):
            if start <= m.start() < end or m.end() - len(m.group(1) or "") == name_end:
                continue  # a recursive call, or the definition itself
            if m.group(1):
                caught = self.guarded(m.start(), seen)
            else:
                callee = self._callee(m.start())
                if not callee:
                    continue  # exported or stored: this file does not say who calls it
                caught = self._catches(callee)
            if not caught:
                return False
            used = True
        return used


def _catching_name(callee):
    return bool(_CATCHING.intersection(words(callee))) or _parts(callee)[-1] in _PROMISE_STEPS
