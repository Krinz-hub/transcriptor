"""Keep API tests out of the local project library."""
import pytest
from src import server
from src.storage import project_store


@pytest.fixture(autouse=True)
def isolate_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(server.store, 'projects_dir', str(tmp_path))
    monkeypatch.setattr(server.store, '_cache', {})
    monkeypatch.setattr(server, 'EXPORTS_DIR', str(tmp_path))
    monkeypatch.setattr(server, 'MEDIA_UPLOAD_DIR', str(tmp_path))
    monkeypatch.setattr(project_store, 'GLOBAL_DICT_FILE', str(tmp_path / 'dictionary.json'))
