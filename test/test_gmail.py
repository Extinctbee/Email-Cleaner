import pytest
from unittest.mock import MagicMock, mock_open, patch
from src.GmailScript import SCOPES, get_gmail_service

@patch('src.GmailScript.pickle.dump')
@patch('src.GmailScript.database.get_token_filename')
@patch('builtins.open', new_callable=mock_open)
@patch('src.GmailScript.pickle.load')
@patch('src.GmailScript.os.path.exists')
@patch('src.GmailScript.build')
def test_get_gmail_service_with_valid_db_token(mock_build, mock_os_exists, mock_pickle_load, mock_open_file, mock_get_token, mock_pickle_dump):
    # ARRANGE
    mock_get_token.return_value = "C:/fake/path/token.pickle"
    mock_os_exists.return_value = True
    mock_creds = MagicMock()
    mock_creds.valid = True
    mock_pickle_load.return_value = mock_creds

    # ACT
    service, token_filename = get_gmail_service("test@gmail.com")

    # ASSERT
    mock_get_token.assert_called_once_with("test@gmail.com")
    mock_os_exists.assert_any_call("C:/fake/path/token.pickle")
    mock_build.assert_called_once_with('gmail', 'v1', credentials=mock_creds)


@patch('src.GmailScript.pickle.dump')
@patch('src.GmailScript.database.get_token_filename')
@patch('src.GmailScript.InstalledAppFlow.from_client_secrets_file')
@patch('builtins.open', new_callable=mock_open)
@patch('src.GmailScript.os.path.exists')
@patch('src.GmailScript.build')
def test_get_gmail_service_no_token_in_database(mock_build, mock_os_exists, mock_open_file, mock_flow, mock_get_token, mock_pickle_dump):
    # ARRANGE
    mock_get_token.return_value = None
    mock_os_exists.return_value = False
    mock_creds = MagicMock()
    mock_flow.return_value.run_local_server.return_value = mock_creds

    # ACT
    service, token_filename = get_gmail_service("test@gmail.com")

    # ASSERT
    mock_get_token.assert_called_once_with("test@gmail.com")
    mock_flow.assert_called_once_with('credentials.json', SCOPES)
    mock_flow.return_value.run_local_server.assert_called_once_with(port=0)
    mock_build.assert_called_once_with('gmail', 'v1', credentials=mock_creds)