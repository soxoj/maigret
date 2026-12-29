"""A settings file saved with a UTF-8 byte order mark is still a settings file.

Notepad's "UTF-8 with BOM" and Windows PowerShell's `-Encoding utf8` both write
one, and Maigret refused to start with "Unexpected UTF-8 BOM".
"""

from maigret.settings import SETTINGS_FILES_PATHS, Settings


def test_settings_file_with_a_byte_order_mark_is_loaded(tmp_path):
    filename = tmp_path / 'settings.json'
    filename.write_text('{"timeout": 42}', encoding='utf-8-sig')

    settings = Settings()
    loaded, message = settings.load([SETTINGS_FILES_PATHS[0], str(filename)])

    assert loaded is True, message
    assert settings.timeout == 42
