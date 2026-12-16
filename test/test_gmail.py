import json
from unittest.mock import patch

from src import GmailScript as gmail


@patch("src.GmailScript.database.get_token")
def test_load_creds_from_database(get_token):
    get_token.return_value = json.dumps(
        {"token": "a", "refresh_token": "r", "client_id": "i", "client_secret": "s"}
    )
    assert gmail.load_creds("test@gmail.com").refresh_token == "r"


@patch("src.GmailScript.database.get_token")
def test_load_creds_missing_or_old_format(get_token):
    for stored in (None, "test@gmail.com_token.pickle"):
        get_token.return_value = stored
        assert gmail.load_creds("test@gmail.com") is None
