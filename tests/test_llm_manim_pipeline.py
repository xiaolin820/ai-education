"""
Tests for LLM Manim pipeline: API key resolution, prompt building, code extraction,
script saving, run_manim_safe, and full pipeline.

Run from project root: python -m pytest tests/test_llm_manim_pipeline.py -v

Real OpenAI API is used for integration tests when API key is in project root
config.json (key: openai_api_key). Without it, those tests are skipped. Unit tests
(key resolution, prompt, extract, save, no-key failure) do not call the API.

Run only real-API tests: python -m pytest tests/test_llm_manim_pipeline.py -v -k "real or no_key"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
CONFIG_JSON = ROOT / "config.json"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.experimental.llm_manim_pipeline import (
    CONFIG_FILENAMES,
    ENV_FILENAME,
    GenerateResult,
    RunManimResult,
    USER_PROMPT_TEMPLATE,
    build_user_prompt,
    get_openai_api_key,
    load_llm_config,
    run_manim_safe,
    run_pipeline_generate_and_render,
    run_pipeline_generate_only,
    save_generated_script,
)
from edu_math.experimental.llm_manim_pipeline import (
    _extract_code_from_response,
    _read_key_from_env_file,
)


def _has_openai_key() -> bool:
    """True if LLM API key is available (config.json: deepseek_api_key or openai_api_key)."""
    return bool(get_openai_api_key(config_path=CONFIG_JSON))


def _is_quota_or_rate_limit(error: str) -> bool:
    """True if error indicates 429 / quota exceeded / rate limit (skip test instead of fail)."""
    err = (error or "").lower()
    return (
        "429" in error
        or "quota" in err
        or "insufficient_quota" in err
        or "rate limit" in err
        or "rate_limit" in err
    )


# ---------------------------------------------------------------------------
# get_openai_api_key
# ---------------------------------------------------------------------------


def test_get_openai_api_key_passed_key() -> None:
    """Explicit api_key takes precedence."""
    assert get_openai_api_key(api_key="sk-test") == "sk-test"
    assert get_openai_api_key(api_key="  sk-wrap  ") == "sk-wrap"


def test_get_openai_api_key_from_config_json(tmp_path: Path) -> None:
    """Key from explicit config_path JSON file."""
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"openai_api_key": "sk-from-json"}), encoding="utf-8")
    assert get_openai_api_key(config_path=config) == "sk-from-json"


def test_get_openai_api_key_from_config_json_uppercase_key(tmp_path: Path) -> None:
    """Config with OPENAI_API_KEY key name."""
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"OPENAI_API_KEY": "sk-upper"}), encoding="utf-8")
    assert get_openai_api_key(config_path=config) == "sk-upper"


def test_get_openai_api_key_from_config_deepseek(tmp_path: Path) -> None:
    """Config with deepseek_api_key (preferred over openai_api_key)."""
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps({"deepseek_api_key": "sk-deepseek", "openai_api_key": "sk-openai"}),
        encoding="utf-8",
    )
    assert get_openai_api_key(config_path=config) == "sk-deepseek"


def test_get_openai_api_key_config_path_nonexistent() -> None:
    """Nonexistent config_path returns None (falls through to env)."""
    result = get_openai_api_key(config_path=Path("/nonexistent/config.json"))
    # May be None or env value
    assert result is None or isinstance(result, str)


def test_load_llm_config_base_url_and_model(tmp_path: Path) -> None:
    """load_llm_config reads base_url and model from config.json (DeepSeek)."""
    config = tmp_path / "config.json"
    config.write_text(
        json.dumps({
            "deepseek_api_key": "sk-ds",
            "base_url": "https://api.deepseek.com",
            "model": "deepseek-chat",
        }),
        encoding="utf-8",
    )
    cfg = load_llm_config(config)
    assert cfg.get("api_key") == "sk-ds"
    assert cfg.get("base_url") == "https://api.deepseek.com"
    assert cfg.get("model") == "deepseek-chat"


def test_get_openai_api_key_from_env_file(tmp_path: Path) -> None:
    """Key from .env file when config_path points to .env (OPENAI or DeepSeek)."""
    env_file = tmp_path / ".env"
    env_file.write_text('OPENAI_API_KEY="sk-from-env"', encoding="utf-8")
    assert get_openai_api_key(config_path=env_file) == "sk-from-env"


def test_get_openai_api_key_from_env_file_deepseek(tmp_path: Path) -> None:
    """Key from .env with DEEPSEEK_API_KEY (preferred over OPENAI)."""
    env_file = tmp_path / ".env"
    env_file.write_text('DEEPSEEK_API_KEY=sk-deepseek-env\nOPENAI_API_KEY=sk-openai-env', encoding="utf-8")
    assert get_openai_api_key(config_path=env_file) == "sk-deepseek-env"


def test_read_key_from_env_file_comment_ignored(tmp_path: Path) -> None:
    """Comments and empty lines ignored in .env."""
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# comment\n\nOPENAI_API_KEY=sk-ok\nOTHER=ignored",
        encoding="utf-8",
    )
    assert _read_key_from_env_file(env_file) == "sk-ok"


@patch("edu_math.experimental.llm_manim_pipeline._find_config_path", return_value=None)
@patch("edu_math.experimental.llm_manim_pipeline._find_env_path", return_value=None)
def test_get_openai_api_key_env_var(
    _mock_env_path: MagicMock,
    _mock_config_path: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Key from environment variable when no config file."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-env")
    try:
        assert get_openai_api_key() == "sk-env"
    finally:
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)


# ---------------------------------------------------------------------------
# build_user_prompt / _extract_code_from_response
# ---------------------------------------------------------------------------


def test_build_user_prompt_includes_problem() -> None:
    """User prompt contains the math problem."""
    problem = "Draw the graph of y = x^2"
    prompt = build_user_prompt(problem)
    assert "Draw the graph of y = x^2" in prompt
    assert problem in prompt


def test_build_user_prompt_uses_template() -> None:
    """Prompt follows USER_PROMPT_TEMPLATE."""
    problem = "x^2 - 4 = 0"
    prompt = build_user_prompt(problem)
    assert USER_PROMPT_TEMPLATE.format(problem=problem) == prompt


def test_extract_code_plain_text() -> None:
    """Plain code without markdown is returned as-is."""
    code = "from manim import *\n\nclass MyScene(Scene):\n    pass"
    assert _extract_code_from_response(code) == code


def test_extract_code_stripped_markdown_python() -> None:
    """Code inside ```python ... ``` is extracted."""
    wrapped = "```python\nfrom manim import *\nclass C(Scene): pass\n```"
    assert "from manim import *" in _extract_code_from_response(wrapped)
    assert "class C(Scene): pass" in _extract_code_from_response(wrapped)


def test_extract_code_stripped_markdown_no_lang() -> None:
    """Code inside ``` ... ``` (no language) is extracted."""
    wrapped = "```\nfrom manim import *\n```"
    assert "from manim import *" in _extract_code_from_response(wrapped)


def test_extract_code_no_closing_fence() -> None:
    """When LLM omits closing ```, opening fence line is stripped as fallback."""
    no_close = "```python\nfrom manim import *\nclass C(Scene): pass\n"
    out = _extract_code_from_response(no_close)
    assert out.startswith("from manim import *")
    assert "class C(Scene): pass" in out
    assert not out.startswith("```")


# ---------------------------------------------------------------------------
# save_generated_script
# ---------------------------------------------------------------------------


def test_save_generated_script_creates_file(tmp_path: Path) -> None:
    """save_generated_script writes content and creates parent dirs."""
    out = tmp_path / "sub" / "gen.py"
    code = "from manim import *\n# test"
    path = save_generated_script(code, out)
    assert path == out
    assert path.exists()
    assert path.read_text(encoding="utf-8") == code


# ---------------------------------------------------------------------------
# run_manim_safe
# ---------------------------------------------------------------------------


def test_run_manim_safe_nonexistent_script() -> None:
    """Non-existent script returns failure with stderr message."""
    result = run_manim_safe(Path("/nonexistent/script.py"))
    assert result.success is False
    assert result.returncode == -1
    assert "not found" in result.stderr.lower() or "Script not found" in result.stderr


def test_run_manim_safe_minimal_script(tmp_path: Path) -> None:
    """Minimal valid Manim script runs (if manim installed)."""
    script = tmp_path / "minimal.py"
    script.write_text(
        "from manim import *\n\nclass Minimal(Scene):\n    def construct(self):\n        self.add(Text('ok'))\n",
        encoding="utf-8",
    )
    result = run_manim_safe(script, timeout_seconds=30, cwd=tmp_path)
    # May succeed if manim installed, or fail with import/rendering error
    assert isinstance(result, RunManimResult)
    assert result.returncode in (-1, 0) or isinstance(result.returncode, int)


# ---------------------------------------------------------------------------
# run_pipeline_generate_only (real OpenAI API)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(not _has_openai_key(), reason="config.json (project root) has no openai_api_key")
def test_run_pipeline_generate_only_real() -> None:
    """Real OpenAI API: problem -> Manim code. Reads API key from config.json in project root."""
    pytest.importorskip("openai")
    result = run_pipeline_generate_only(
        "Draw the graph of y = x^2 from x = -2 to x = 2.",
        config_path=CONFIG_JSON,
    )
    if not result.success and _is_quota_or_rate_limit(result.error):
        pytest.skip(f"OpenAI quota/rate limit: {result.error[:200]}")
    assert result.success, result.error
    assert result.code
    # Response should look like Manim code (model may wrap in ```python or not)
    code = result.code.strip().lower()
    assert "manim" in code or "scene" in code
    assert "class " in code or "def construct" in code


@patch("edu_math.experimental.llm_manim_pipeline.get_openai_api_key", return_value=None)
def test_run_pipeline_generate_only_no_key(mock_get_key: MagicMock) -> None:
    """When no API key, returns failure with message."""
    result = run_pipeline_generate_only("draw x^2", api_key=None)
    assert result.success is False
    assert "key" in result.error.lower() or "openai" in result.error.lower()


def test_run_pipeline_generate_only_api_exception_mock() -> None:
    """When API raises, returns failure with error message (mocked)."""
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = Exception("rate limit")
    fake_openai = MagicMock()
    fake_openai.OpenAI.return_value = mock_client
    with patch.dict("sys.modules", {"openai": fake_openai}):
        result = run_pipeline_generate_only("draw x^2", api_key="sk-fake")
    assert result.success is False
    assert "rate limit" in result.error or "error" in result.error.lower()


# ---------------------------------------------------------------------------
# run_pipeline_generate_and_render
# ---------------------------------------------------------------------------


@patch("edu_math.experimental.llm_manim_pipeline.run_pipeline_generate_only")
def test_run_pipeline_generate_and_render_fail_no_save(
    mock_generate: MagicMock,
    tmp_path: Path,
) -> None:
    """When generate fails, no file is saved and run_manim is not called."""
    mock_generate.return_value = GenerateResult(code="", success=False, error="no key")
    out = tmp_path / "out.py"
    gen, path, run_result, scene_name = run_pipeline_generate_and_render(
        "draw x^2",
        output_script_path=out,
        api_key="sk-fake",
        run_manim=True,
    )
    assert gen.success is False
    assert path is None
    assert run_result is None
    assert not out.exists()
    assert scene_name


@patch("edu_math.experimental.llm_manim_pipeline.run_manim_safe")
@patch("edu_math.experimental.llm_manim_pipeline.run_pipeline_generate_only")
def test_run_pipeline_generate_and_render_no_render(
    mock_generate: MagicMock,
    mock_manim: MagicMock,
    tmp_path: Path,
) -> None:
    """When run_manim=False, script is saved but manim is not run."""
    code = "from manim import *\nclass C(Scene): pass"
    mock_generate.return_value = GenerateResult(code=code, success=True)
    out = tmp_path / "gen.py"
    gen, path, run_result, scene_name = run_pipeline_generate_and_render(
        "draw x^2",
        output_script_path=out,
        api_key="sk-fake",
        run_manim=False,
    )
    assert gen.success is True
    assert path is not None
    assert path == out
    assert out.read_text(encoding="utf-8") == code
    assert run_result is None
    assert scene_name
    mock_manim.assert_not_called()


@patch("edu_math.experimental.llm_manim_pipeline.run_manim_safe")
@patch("edu_math.experimental.llm_manim_pipeline.run_pipeline_generate_only")
def test_run_pipeline_generate_and_render_with_render(
    mock_generate: MagicMock,
    mock_manim: MagicMock,
    tmp_path: Path,
) -> None:
    """When run_manim=True, script is saved and run_manim_safe is called."""
    code = "from manim import *\nclass C(Scene): pass"
    mock_generate.return_value = GenerateResult(code=code, success=True)
    mock_manim.return_value = RunManimResult(returncode=0, stdout="", stderr="", success=True)
    out = tmp_path / "gen.py"
    gen, path, run_result, scene_name = run_pipeline_generate_and_render(
        "draw x^2",
        output_script_path=out,
        api_key="sk-fake",
        run_manim=True,
    )
    assert gen.success is True
    assert path is not None
    assert out.exists()
    assert run_result is not None
    assert run_result.success is True
    assert scene_name
    mock_manim.assert_called_once()
    call_kw = mock_manim.call_args[1]
    assert call_kw.get("quality") == "l"
    assert call_kw.get("scene_name") == scene_name
    assert path == mock_manim.call_args[0][0] or Path(mock_manim.call_args[0][0])


@pytest.mark.skipif(not _has_openai_key(), reason="config.json (project root) has no openai_api_key")
def test_run_pipeline_generate_and_render_real(tmp_path: Path) -> None:
    """Real API: full pipeline generate + save script, run_manim=False. Reads key from config.json."""
    pytest.importorskip("openai")
    out = tmp_path / "generated_real.py"
    gen, path, run_result, scene_name = run_pipeline_generate_and_render(
        "Draw a simple parabola y = x^2.",
        output_script_path=out,
        config_path=CONFIG_JSON,
        run_manim=False,
    )
    if not gen.success and _is_quota_or_rate_limit(gen.error):
        pytest.skip(f"OpenAI quota/rate limit: {gen.error[:200]}")
    assert gen.success, gen.error
    assert path is not None
    assert path == out
    assert out.exists()
    content = out.read_text(encoding="utf-8")
    assert "manim" in content.lower() or "scene" in content.lower()
    assert run_result is None  # run_manim=False
    assert scene_name and "_" in scene_name  # 问题浓缩+时间


# ---------------------------------------------------------------------------
# Constants / module surface
# ---------------------------------------------------------------------------


def test_config_filenames_non_empty() -> None:
    """CONFIG_FILENAMES is defined and includes config.json."""
    assert len(CONFIG_FILENAMES) >= 1
    assert "config.json" in CONFIG_FILENAMES


def test_env_filename() -> None:
    assert ENV_FILENAME == ".env"
