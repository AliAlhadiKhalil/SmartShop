import sqlite3
import pytest
import core
from streamlit.testing.v1 import AppTest

@pytest.fixture
def runtime(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'DB',tmp_path/'runtime.db')
    monkeypatch.setattr(core,'DB_TIMEOUT',0.02)
    monkeypatch.setattr(core.business,'DB',tmp_path/'absent.db')
    core.init()

def test_connection_commits_and_closes(runtime):
    with core.db() as connection:
        connection.execute("INSERT INTO settings VALUES('probe','yes')")
    assert core.setting('probe')=='yes'
    with pytest.raises(sqlite3.ProgrammingError):connection.execute('SELECT 1')

def test_connection_rolls_back_and_closes(runtime):
    with pytest.raises(ValueError):
        with core.db() as connection:
            connection.execute("INSERT INTO settings VALUES('probe','yes')")
            raise ValueError('test rollback')
    assert core.setting('probe')==''
    with pytest.raises(sqlite3.ProgrammingError):connection.execute('SELECT 1')

def test_locked_startup_then_retry(runtime):
    blocker=sqlite3.connect(core.DB)
    try:
        blocker.execute('BEGIN IMMEDIATE')
        app=AppTest.from_file('app.py', default_timeout=10).run()
        assert not app.exception
        assert 'database is busy' in app.error[0].value
        assert app.button[0].label=='Retry database connection'
        blocker.rollback()
        app.button[0].click().run()
        assert not app.exception
        assert not app.error
        assert app.chat_input
    finally:
        blocker.close()
