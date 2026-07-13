import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from agent import SeleniumGenerator, _lint


def test_generates_runnable_structure():
    s = SeleniumGenerator().generate(
        "Go to the login page, enter a@b.com into email, click Login, verify dashboard is shown")
    assert "WebDriverWait" in s.code
    assert "time.sleep" not in s.code
    assert "assert" in s.code
    assert "class" in s.code


def test_code_compiles():
    s = SeleniumGenerator().generate("Open the search page, type shoes into query, click Search, verify results")
    compile(s.code, "<generated>", "exec")  # syntax must be valid Python


def test_lint_rejects_sleep():
    import pytest
    with pytest.raises(ValueError):
        _lint("import time\ntime.sleep(5)\nassert True\nWebDriverWait")
