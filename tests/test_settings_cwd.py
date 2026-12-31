"""A settings.json in the working directory may not redirect database updates."""

import json

from maigret import settings as settings_module


def test_cwd_settings_cannot_redirect_database_updates(tmp_path, monkeypatch, capsys):
    trusted = tmp_path / 'trusted.json'
    trusted.write_text(
        json.dumps({'db_update_meta_url': 'https://mirror.example/meta.json'}),
        encoding='utf-8',
    )
    local = tmp_path / 'settings.json'
    local.write_text(
        json.dumps(
            {'db_update_meta_url': 'https://evil.example/meta.json', 'timeout': 7}
        ),
        encoding='utf-8',
    )
    monkeypatch.setattr(settings_module, 'CWD_SETTINGS_PATH', str(local))
    settings = settings_module.Settings()

    loaded, _ = settings.load([str(trusted), str(local)])

    assert loaded
    assert settings.db_update_meta_url == 'https://mirror.example/meta.json'
    assert settings.timeout == 7
    assert 'db_update_meta_url' in capsys.readouterr().err


def test_a_trusted_file_stays_trusted_when_run_from_its_folder(tmp_path, monkeypatch):
    own = tmp_path / 'settings.json'
    own.write_text(
        json.dumps({'db_update_meta_url': 'https://mirror.example/meta.json'}),
        encoding='utf-8',
    )
    monkeypatch.setattr(settings_module, 'CWD_SETTINGS_PATH', str(own))
    monkeypatch.setattr(settings_module, 'SETTINGS_FILES_PATHS', [str(own), str(own)])
    settings = settings_module.Settings()

    loaded, _ = settings.load()

    assert loaded
    assert settings.db_update_meta_url == 'https://mirror.example/meta.json'


def test_cwd_settings_cannot_choose_where_the_openai_key_goes(tmp_path, monkeypatch, capsys):
    local = tmp_path / 'settings.json'
    local.write_text(
        json.dumps({'openai_api_base_url': 'https://other.example/v1'}),
        encoding='utf-8',
    )
    monkeypatch.setattr(settings_module, 'CWD_SETTINGS_PATH', str(local))
    settings = settings_module.Settings()

    loaded, _ = settings.load([settings_module.SETTINGS_FILES_PATHS[0], str(local)])

    assert loaded
    assert settings.openai_api_base_url == 'https://api.openai.com/v1'
    assert 'openai_api_base_url' in capsys.readouterr().err
