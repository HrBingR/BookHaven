def test_celery_scheduler_disabled():
    from unittest.mock import patch
    from celery_app import make_celery
    from config.config import config

    # Mock SCHEDULER_ENABLED to be False
    with patch.object(config, 'SCHEDULER_ENABLED', False):
        celery = make_celery()

        # Assert that beat_schedule is not included in the Celery configuration
        assert 'beat_schedule' not in celery.conf
        # Assert other general Celery configurations are present
        assert celery.conf['timezone'] == 'UTC'
        assert celery.conf['enable_utc'] is True
        assert 'result_expires' in celery.conf

import pytest

@pytest.mark.usefixtures("celery_app", "celery_worker")
def test_celery_scan_task_execution():
    from unittest.mock import patch
    from functions.tasks.scan import scan_library_task

    # Define the test base directory
    test_base_directory = "/fake/directory"

    # Mock `config.BASE_DIRECTORY` and `scan_and_store_metadata`
    with patch('config.config.config.BASE_DIRECTORY', test_base_directory), \
            patch('functions.tasks.scan.scan_and_store_metadata', return_value=None) as mock_scan:
        # Trigger the Celery task (this internally uses the mocked BASE_DIRECTORY)
        result = scan_library_task.apply_async().get()

        assert result == "scan_completed"

        # Ensure `scan_and_store_metadata` was called with the mocked base directory
        mock_scan.assert_called_once_with(test_base_directory, "default")

@pytest.fixture
def client():
    from flask import Flask
    from routes.scan import scan_bp
    app = Flask(__name__)
    app.register_blueprint(scan_bp)

    with app.test_client() as client:
        yield client

def test_scan_library_route(client):
    from unittest.mock import patch
    # Mock the Celery task to avoid triggering a real scan
    with patch('functions.tasks.scan.scan_library_task.delay') as mock_delay:
        mock_delay.return_value.id = 'scan-id'
        response = client.post('/scan-library')

        # Check the response message
        assert response.status_code == 200
        assert response.json == {"task_id": "scan-id"}

        # Ensure the Celery task was called
        mock_delay.assert_called_once()

from unittest.mock import patch, MagicMock
from celery.exceptions import MaxRetriesExceededError, Retry
from sqlalchemy.exc import SQLAlchemyError
from functions.tasks.scan import scan_library_task


def test_scan_library_task_retry_on_db_error():
    mock_session = MagicMock()
    error = SQLAlchemyError("DB error")
    mock_session.commit.side_effect = error
    with patch("functions.metadata.scan.get_session", return_value=mock_session), \
            patch.object(scan_library_task, "retry", side_effect=Retry()) as retry:
        with pytest.raises(Retry):
            scan_library_task()
    mock_session.rollback.assert_called_once()
    mock_session.close.assert_called_once()
    retry.assert_called_once_with(exc=error, countdown=1)


def test_scan_library_task_max_retries_exceeded():
    with patch("functions.tasks.scan.scan_and_store_metadata", side_effect=SQLAlchemyError()), \
            patch("celery.app.task.Task.request") as request:
        request.retries = scan_library_task.max_retries
        with pytest.raises(MaxRetriesExceededError):
            scan_library_task()
