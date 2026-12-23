"""Unit tests for server/import_mail.py."""

from __future__ import annotations

from email.message import EmailMessage
from unittest.mock import MagicMock, patch

import import_mail
import pytest


def _make_email(sender: str, subject: str | None, body: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = sender
    if subject is not None:
        msg["Subject"] = subject
    msg.set_content(body)
    return msg


def test_parse_valid_provider_email() -> None:
    msg = _make_email(
        "Prolific <notifications@prolific.com>",
        "New study available",
        "Reward: USD 14.50\nOpen https://app.prolific.com/studies/42.",
    )
    parsed = import_mail.parse(msg)
    assert parsed == {
        "provider": "prolific",
        "title": "New study available",
        "url": "https://app.prolific.com/studies/42",
        "amount": 14.5,
    }


def test_parse_blank_subject_defaults_to_invitation() -> None:
    msg = _make_email(
        "noreply@mail.respondent.io",
        "   ",
        "Incentive: US$50\nLink: https://app.respondent.io/projects/99",
    )
    parsed = import_mail.parse(msg)
    assert parsed is not None
    assert parsed["provider"] == "respondent"
    assert parsed["title"] == "Invitation"
    assert parsed["amount"] == 50.0


def test_parse_rejects_spoofed_sender_http_and_credentials() -> None:
    spoofed = _make_email(
        "alerts@evil-prolific.com",
        "Study",
        "Reward: USD 20 https://app.prolific.com/studies/1",
    )
    assert import_mail.parse(spoofed) is None

    http_only = _make_email(
        "alerts@prolific.com",
        "Study",
        "Reward: USD 20 http://app.prolific.com/studies/1",
    )
    assert import_mail.parse(http_only) is None

    cred_url = _make_email(
        "alerts@prolific.com",
        "Study",
        "Reward: USD 20 https://user:pass@app.prolific.com/studies/1",
    )
    assert import_mail.parse(cred_url) is None

    non_study_path = _make_email(
        "alerts@prolific.com",
        "Account update",
        "Reward: USD 20 https://app.prolific.com/unsubscribe",
    )
    assert import_mail.parse(non_study_path) is None


def test_validate_folder_rejects_inbox_and_control_chars() -> None:
    assert import_mail.validate_folder("GigInvitations") == "GigInvitations"
    for bad in ("INBOX", "inbox", '"INBOX"', " ", "folder\r\nNOOP"):
        with pytest.raises(ValueError):
            import_mail.validate_folder(bad)


def test_validate_api_url_enforces_https_remotely() -> None:
    assert import_mail.validate_api_url("http://127.0.0.1:8091").scheme == "http"
    assert import_mail.validate_api_url("https://api.example.com").scheme == "https"

    for bad in (
        "file:///etc/passwd",
        "http://api.example.com",
        "https://user:pass@127.0.0.1:8091",
        "http://127.0.0.1:8091\n",
    ):
        with pytest.raises(ValueError):
            import_mail.validate_api_url(bad)


def test_post_invitation_handles_status_codes() -> None:
    mock_conn = MagicMock()
    mock_res = MagicMock()
    mock_res.status = 200
    mock_res.read.return_value = b'{"id":"1"}'
    mock_conn.getresponse.return_value = mock_res

    item = {
        "provider": "prolific",
        "title": "Study",
        "url": "https://prolific.com/study/1",
        "amount": 10,
    }
    with patch("http.client.HTTPConnection", return_value=mock_conn):
        import_mail.post_invitation("http://127.0.0.1:8091", "t" * 40, item)
    mock_conn.request.assert_called_once()
    mock_conn.close.assert_called_once()

    mock_res.status = 401
    mock_res.read.return_value = b"Unauthorized"
    with patch("http.client.HTTPConnection", return_value=mock_conn):
        with pytest.raises(RuntimeError, match="HTTP 401"):
            import_mail.post_invitation("http://127.0.0.1:8091", "t" * 40, item)
