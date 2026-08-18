from app.observability import redact_text, redact_url


def test_redacts_secrets_from_log_text():
    assert "super-secret" not in redact_text("Authorization: Bearer super-secret")
    assert "key-123" not in redact_text("api_key=key-123")


def test_redacts_signed_url_query_values():
    result = redact_url("https://cdn.example/video.mp4?signature=abc123&format=mp4")
    assert "abc123" not in result
    assert "format=mp4" in result

