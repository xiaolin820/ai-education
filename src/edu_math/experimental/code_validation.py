"""
LLM 生成 Manim 代码的校验层：语法、安全、结构通过后才允许保存与渲染。

校验项：
1. 语法：ast.parse 通过
2. 安全：禁止 exec / eval / __import__ / compile / os.system / subprocess 等
3. 结构：至少包含一个继承自 Scene 的类
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field


@dataclass
class CodeValidationResult:
    """代码校验结果：通过则 valid=True，否则 errors 列表非空。"""

    valid: bool
    errors: list[str] = field(default_factory=list)

    def error_message(self) -> str:
        """合并为单条错误信息，供管道返回。"""
        if not self.errors:
            return ""
        return "; ".join(self.errors)


# 禁止作为函数调用的名称（直接调用 exec(...)、eval(...) 等）
FORBIDDEN_CALL_NAMES = frozenset({
    "exec", "eval", "compile", "execfile",
    "__import__", "reload", "breakpoint",
    "open", "input", "raw_input",  # 禁止任意 IO
})

# 禁止的「模块.方法」调用（如 os.system、subprocess.run）
FORBIDDEN_ATTR_CALLS = frozenset({
    "os.system", "os.popen", "os.spawn", "os.exec", "os.execv", "os.execve",
    "subprocess.run", "subprocess.call", "subprocess.check_call",
    "subprocess.check_output", "subprocess.Popen",
})


def _collect_call_names(node: ast.AST) -> list[tuple[str, int]]:
    """收集 (名称, 行号) 的列表：所有顶层可视为「函数名」的调用。"""
    result: list[tuple[str, int]] = []

    class Visitor(ast.NodeVisitor):
        def visit_Call(self, node: ast.Call) -> None:
            name: str | None = None
            if isinstance(node.func, ast.Name):
                name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                # 例如 os.system, subprocess.run
                try:
                    parts = [node.func.attr]
                    n = node.func.value
                    while isinstance(n, ast.Attribute):
                        parts.append(n.attr)
                        n = n.value
                    if isinstance(n, ast.Name):
                        parts.append(n.id)
                        name = ".".join(reversed(parts))
                except Exception:
                    pass
            if name:
                result.append((name, node.lineno))
            self.generic_visit(node)

    Visitor().visit(node)
    return result


def _has_scene_class(node: ast.AST) -> bool:
    """是否包含至少一个继承自 Scene 的类。"""
    for child in ast.walk(node):
        if isinstance(child, ast.ClassDef):
            for base in child.bases:
                if isinstance(base, ast.Name) and base.id == "Scene":
                    return True
                if isinstance(base, ast.Attribute) and base.attr == "Scene":
                    return True
    return False


def validate_manim_code(code: str) -> CodeValidationResult:
    """
    校验 LLM 返回的 Manim 代码：语法合法、无危险调用、至少一个 Scene 子类。
    通过返回 valid=True、errors 为空；否则 valid=False、errors 含具体原因。
    """
    errors: list[str] = []

    # 1. 语法
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        errors.append(f"语法错误 (行 {e.lineno or '?'}): {e.msg}")
        return CodeValidationResult(valid=False, errors=errors)

    # 2. 安全：禁止的调用
    for name, lineno in _collect_call_names(tree):
        if name in FORBIDDEN_CALL_NAMES:
            errors.append(f"禁止的调用 (行 {lineno}): {name!r}")
        elif name in FORBIDDEN_ATTR_CALLS:
            errors.append(f"禁止的调用 (行 {lineno}): {name!r}")

    # 3. 结构：至少一个 Scene 子类
    if not _has_scene_class(tree):
        errors.append("未找到继承自 Scene 的类")

    return CodeValidationResult(
        valid=len(errors) == 0,
        errors=errors,
    )
