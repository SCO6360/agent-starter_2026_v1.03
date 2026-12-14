import subprocess
import sys

import pytest

from agent_starter.security import for_terminal, make_non_dumpable


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("plain text\nnext line\tand a tab", "plain text\nnext line\tand a tab"),
        ("café 日本語 ✓", "café 日本語 ✓"),
        ("\x1b[2J\x1b[Hfake prompt", "\\x1b[2J\\x1b[Hfake prompt"),  # clear screen + cursor home
        ("report‮fdp.exe", "report\\u202efdp.exe"),  # right-to-left override
        ("over\rwrite", "over\\x0dwrite"),
        ("zero​width", "zero\\u200bwidth"),
        ("\x9b31m", "\\x9b31m"),  # 8-bit escape sequence start
    ],
)
def test_for_terminal(text, expected):
    assert for_terminal(text) == expected


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux only")
def test_non_dumpable_blocks_children_reading_our_environment():
    child = (
        "import os\n"
        "try:\n"
        "    open(f'/proc/{os.getppid()}/environ', 'rb').read()\n"
        "    print('read')\n"
        "except PermissionError:\n"
        "    print('blocked')\n"
    )
    assert make_non_dumpable()
    result = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True)
    assert result.stdout.strip() == "blocked"
