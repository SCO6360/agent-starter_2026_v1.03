"""Small hardening helpers used by the agent's entry points."""

import ctypes
import sys
import unicodedata

_PR_SET_DUMPABLE = 4


def make_non_dumpable() -> bool:
    """Stop other processes running as the same user from reading this process.

    Without this, a local MCP server (a child process with the same user ID)
    can read the agent's API keys from /proc/<agent pid>/environ, even though
    they are not passed to it. Linux only; does nothing elsewhere.
    Returns True when the protection is on.
    """
    if not sys.platform.startswith("linux"):
        return False
    libc = ctypes.CDLL(None, use_errno=True)
    return libc.prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0) == 0


def for_terminal(text: str) -> str:
    """Make untrusted text (model output, tool names and results) safe to print.

    Control characters (terminal escape codes, carriage returns) and invisible
    formatting characters (text-direction overrides, zero-width characters) are
    shown as visible escapes like \\x1b or \\u202e instead of being acted on.
    Newlines and tabs are kept.
    """
    out = []
    for char in text:
        if char in "\n\t" or unicodedata.category(char) not in ("Cc", "Cf"):
            out.append(char)
        elif ord(char) <= 0xFF:
            out.append(f"\\x{ord(char):02x}")
        else:
            out.append(f"\\u{ord(char):04x}")
    return "".join(out)
