import json

import pytest

from download_wikipedia.config import AppConfig, config_file, load_config, save_config
from download_wikipedia.gui import (
    LICENSE_URL,
    REPOSITORY_URL,
    open_default_browser_tab,
    text_for,
)


def test_config_round_trip(tmp_path):
    settings = tmp_path / "settings.json"
    expected = AppConfig("es", str(tmp_path / "wikis"))

    saved_path = save_config(expected, settings)

    assert saved_path == settings
    assert load_config(settings) == expected
    assert json.loads(settings.read_text(encoding="utf-8")) == {
        "ui_language": "es", "download_dir": str(tmp_path / "wikis")
    }


def test_missing_or_invalid_config_uses_defaults(tmp_path):
    settings = tmp_path / "settings.json"

    missing = load_config(settings)
    assert missing.ui_language == "en"
    assert missing.download_dir

    settings.write_text("{broken", encoding="utf-8")
    assert load_config(settings) == missing


def test_unsupported_config_values_fall_back(tmp_path):
    settings = tmp_path / "settings.json"
    settings.write_text('{"ui_language":"fr","download_dir":4}', encoding="utf-8")

    result = load_config(settings)

    assert result.ui_language == "en"
    assert result.download_dir


def test_save_rejects_unsupported_language(tmp_path):
    with pytest.raises(ValueError, match="no admitido"):
        save_config(AppConfig("fr", "/tmp/wikis"), tmp_path / "settings.json")


def test_config_path_uses_xdg_config_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))

    assert config_file() == tmp_path / "config" / "download-wikipedia" / "settings.json"


def test_gui_has_both_locales_and_project_links():
    assert text_for("en")["intro"] == "Intro"
    assert text_for("es")["intro"] == "Intro"
    assert text_for("unknown")["title"] == text_for("en")["title"]
    assert text_for("en")["license"] == "MIT License"
    assert text_for("es")["license"] == "Licencia MIT"
    assert REPOSITORY_URL == "https://github.com/ualfrg982/download-wikipedia"
    assert LICENSE_URL.endswith("/blob/main/LICENSE")


def test_intro_links_open_a_new_tab_in_the_default_browser(monkeypatch):
    opened = []
    monkeypatch.setattr("download_wikipedia.gui._open_browser", lambda url: opened.append(url) or True)

    assert open_default_browser_tab(REPOSITORY_URL)
    assert opened == [REPOSITORY_URL]
