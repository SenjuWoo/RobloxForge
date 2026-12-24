"""Structured error contract.

Every failure an agent can hit is a ForgeError with {code, message, hint}.
Codes are stable strings; agents may branch on them.

    RBF-STUDIO-*   Roblox Studio installation / process / settings
    RBF-MCP-*      official Studio MCP launcher / handshake
    RBF-PLAY-*     wrong playtest state: Play needed (servertest) or Play must stop first (push)
    RBF-DOCS-*     creator-docs cache
    RBF-PROJECT-*  project detection / analysis
    RBF-TOOLS-*    optional Luau toolchain
    RBF-TYPES-*    Roblox type definitions for luau-lsp (download / digest)
    RBF-VERIFY-*   verification contract / receipts
    RBF-AGENT-*    agent config + skill installation
    RBF-SAVE-*     not saved: test state in the place (save-check), a playtest, or Studio's own answer
    RBF-CAPTURE-*  screen capture failed or looked blank
    RBF-ARG-*      caller supplied bad input
"""


class ExitCode:
    OK = 0
    GENERIC = 1
    VALIDATION = 2
    NOT_FOUND = 3
    DEPENDENCY = 4
    REFUSED = 5


# code prefix -> exit code
_EXIT_BY_PREFIX = {
    "RBF-ARG": ExitCode.VALIDATION,
    "RBF-STUDIO": ExitCode.NOT_FOUND,
    "RBF-MCP": ExitCode.DEPENDENCY,
    "RBF-PLAY": ExitCode.DEPENDENCY,
    "RBF-DOCS": ExitCode.DEPENDENCY,
    "RBF-PROJECT": ExitCode.NOT_FOUND,
    "RBF-TOOLS": ExitCode.DEPENDENCY,
    "RBF-TYPES": ExitCode.DEPENDENCY,
    "RBF-VERIFY": ExitCode.VALIDATION,
    "RBF-AGENT": ExitCode.GENERIC,
    "RBF-SAVE": ExitCode.REFUSED,
    "RBF-CAPTURE": ExitCode.GENERIC,
}


# One code whose meaning differs from its family's: the docs cache is there, the page is not.
_EXIT_BY_CODE = {"RBF-DOCS-005": ExitCode.NOT_FOUND}


class ForgeError(Exception):
    """Machine-readable failure. Never raise a bare Exception at a boundary."""

    def __init__(self, code, message, hint=None, **details):
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.details = details or {}

    @property
    def exit_code(self):
        if self.code in _EXIT_BY_CODE:
            return _EXIT_BY_CODE[self.code]
        prefix = "-".join(self.code.split("-")[:2])
        return _EXIT_BY_PREFIX.get(prefix, ExitCode.GENERIC)

    def to_dict(self):
        out = {"ok": False, "error": {"code": self.code, "message": self.message}}
        if self.hint:
            out["error"]["hint"] = self.hint
        if self.details:
            out["error"]["details"] = self.details
        return out

    def __str__(self):
        s = "%s: %s" % (self.code, self.message)
        if self.hint:
            s += "\n  hint: %s" % self.hint
        return s
