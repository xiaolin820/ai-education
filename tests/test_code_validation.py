"""
校验层单元测试：语法、安全、Scene 类检查。

Run from project root: python -m pytest tests/test_code_validation.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.experimental.code_validation import (
    CodeValidationResult,
    validate_manim_code,
)


def test_valid_manim_code_passes() -> None:
    code = '''
from manim import *

class MyScene(Scene):
    def construct(self):
        self.add(Text("Hello"))
'''
    r = validate_manim_code(code)
    assert r.valid is True
    assert r.errors == []


def test_syntax_error_fails() -> None:
    code = "class X(Scene):\n  def construct( self"
    r = validate_manim_code(code)
    assert r.valid is False
    assert len(r.errors) >= 1
    assert "语法" in r.errors[0] or "Syntax" in r.errors[0].lower()


def test_no_scene_class_fails() -> None:
    code = '''
def foo():
    pass
'''
    r = validate_manim_code(code)
    assert r.valid is False
    assert any("Scene" in e for e in r.errors)


def test_forbidden_exec_fails() -> None:
    code = '''
from manim import *
class MyScene(Scene):
    def construct(self):
        exec("print(1)")
'''
    r = validate_manim_code(code)
    assert r.valid is False
    assert any("exec" in e for e in r.errors)


def test_forbidden_eval_fails() -> None:
    code = '''
from manim import *
class MyScene(Scene):
    def construct(self):
        eval("1+1")
'''
    r = validate_manim_code(code)
    assert r.valid is False
    assert any("eval" in e for e in r.errors)


def test_forbidden_os_system_fails() -> None:
    code = '''
import os
from manim import *
class MyScene(Scene):
    def construct(self):
        os.system("ls")
'''
    r = validate_manim_code(code)
    assert r.valid is False
    assert any("os.system" in e for e in r.errors)


def test_error_message_concatenates() -> None:
    r = CodeValidationResult(valid=False, errors=["err1", "err2"])
    assert "err1" in r.error_message()
    assert "err2" in r.error_message()
