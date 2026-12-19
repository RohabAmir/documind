from app.core.config import Settings, get_settings

BASE = "/api/v1/orgs/acme/documents"


def upload_bytes(client, data: bytes, name: str, content_type: str):
    return client.post(BASE, files={"file": (name, data, content_type)})


def assert_rejected(res, code: str, message: str) -> None:
    assert res.status_code == 422
    error = res.json()["error"]
    assert error["code"] == code
    assert error["message"] == message


def test_unsupported_type_has_machine_readable_code(client, org):
    res = upload_bytes(client, b"%PDF-1.4", "scan.pdf", "application/pdf")
    assert_rejected(res, "unsupported_type", "unsupported file type: application/pdf")


def test_oversized_upload_has_too_large_code(client, org):
    client.app.dependency_overrides[get_settings] = lambda: Settings(max_upload_bytes=8)
    res = upload_bytes(client, b"x" * 9, "notes.txt", "text/plain")
    assert_rejected(res, "too_large", "file too large")


def test_blank_upload_has_empty_code(client, org):
    res = upload_bytes(client, b"   \n", "notes.txt", "text/plain")
    assert_rejected(res, "empty", "file is empty")


def test_non_utf8_upload_has_invalid_content_code(client, org):
    res = upload_bytes(client, b"\xff\xfe\x00", "notes.txt", "text/plain")
    assert_rejected(res, "invalid_content", "file must be UTF-8 text")


def test_malformed_json_has_invalid_content_code(client, org):
    res = upload_bytes(client, b'{"a": ', "config.json", "application/json")
    assert_rejected(res, "invalid_content", "file is not valid JSON")


def test_valid_upload_returns_no_error(client, org):
    res = upload_bytes(client, b"Hello world.", "notes.txt", "text/plain")
    assert res.status_code == 201
