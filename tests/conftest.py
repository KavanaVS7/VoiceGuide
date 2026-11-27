import pytest
from app import app, RESULT_CACHE

@pytest.fixture
def client():
    app.config["TESTING"] = True
    RESULT_CACHE.clear()
    with app.test_client() as client:
        yield client
