import os

from app.config import share_api_key


def test_api_key_comes_from_env_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")  # restored afterwards
    monkeypatch.delenv("ANTHROPIC_API_KEY")

    env_file.write_text("ANTHROPIC_API_KEY=\n")
    share_api_key(env_file)
    assert "ANTHROPIC_API_KEY" not in os.environ  # an empty line must not hide an `ant auth login`

    env_file.write_text("ANTHROPIC_API_KEY=from-file\n")
    share_api_key(env_file)
    assert os.environ["ANTHROPIC_API_KEY"] == "from-file"


def test_real_environment_wins(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=from-file\n")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "from-shell")
    share_api_key(env_file)
    assert os.environ["ANTHROPIC_API_KEY"] == "from-shell"
