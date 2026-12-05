import pytest
from fastapi import HTTPException

from app.errors import map_ytdlp_error, sanitize_log_message
from app.validators import (
    apply_filename_template,
    parse_timestamp_seconds,
    sanitize_filename,
    validate_media_url,
)


def test_validate_media_url_accepts_youtube_and_instagram():
    assert validate_media_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ")[1] == "youtube"
    assert validate_media_url("https://youtu.be/dQw4w9WgXcQ")[1] == "youtube"
    assert validate_media_url("https://music.youtube.com/watch?v=abc")[1] == "youtube"
    assert validate_media_url("https://www.instagram.com/reel/Cx123/")[1] == "instagram"
    assert validate_media_url("https://instagram.com/p/Cx123/")[1] == "instagram"


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "not a url",
        "ftp://youtube.com/watch?v=123",
        "https://vimeo.com/12345",
        "https://tiktok.com/@user/video/1",
        "http://127.0.0.1:8000/api/health",
        "https://evil-youtube.com/watch?v=1",
    ],
)
def test_validate_media_url_rejects_other_domains(bad_url: str):
    with pytest.raises(HTTPException) as exc:
        validate_media_url(bad_url)
    assert exc.value.status_code == 400


def test_sanitize_filename_and_template():
    assert sanitize_filename('My <Video>: "Test"?') == "My Video Test"
    rendered = apply_filename_template(
        "{title} - {quality}",
        title="Demo/Video: 1",
        quality="1080p",
        ext="mp4",
    )
    assert rendered == "DemoVideo 1 - 1080p.mp4"


def test_parse_timestamp_seconds():
    assert parse_timestamp_seconds("45") == 45.0
    assert parse_timestamp_seconds("01:30") == 90.0
    assert parse_timestamp_seconds("01:02:03.5") == 3723.5
    assert parse_timestamp_seconds("") is None
    with pytest.raises(HTTPException):
        parse_timestamp_seconds("99:99")


def test_error_mapping_and_log_sanitization():
    code, msg = map_ytdlp_error(RuntimeError("ERROR: Private video. Sign in if you've been granted access"))
    assert code == 403
    assert "private" in msg.lower()

    code2, msg2 = map_ytdlp_error(RuntimeError("Sign in to confirm your age"))
    assert code2 == 401
    assert "cookies" in msg2.lower()

    assert "secret123" not in sanitize_log_message("Cookie: sessionid=secret123")
