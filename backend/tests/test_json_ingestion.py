import json

from app.services.json_text import json_to_text

BASE = "/api/v1/orgs/acme/documents"


def upload_json(client, text, *, name="config.json", content_type="application/json"):
    files = {"file": (name, text.encode(), content_type)}
    return client.post(BASE, files=files)


def test_json_to_text_flattens_nested_objects_with_dotted_paths():
    text = json.dumps({"order": {"id": 7, "customer": {"name": "Ada"}}})
    assert json_to_text(text) == "order.id: 7\norder.customer.name: Ada"


def test_json_to_text_names_array_positions_inside_objects():
    text = json.dumps({"items": [{"sku": "A-1"}, {"sku": "B-2"}], "tags": ["x", "y"]})
    assert json_to_text(text) == "items[0].sku: A-1\nitems[1].sku: B-2\ntags[0]: x\ntags[1]: y"


def test_json_to_text_renders_root_array_elements_as_blocks():
    text = json.dumps([{"name": "Ada", "age": 36}, {"name": "Grace"}])
    assert json_to_text(text) == "name: Ada\nage: 36\n\nname: Grace"


def test_json_to_text_renders_booleans_and_numbers():
    text = json.dumps({"active": True, "deleted": False, "ratio": 0.5})
    assert json_to_text(text) == "active: true\ndeleted: false\nratio: 0.5"


def test_json_to_text_skips_null_empty_strings_and_empty_containers():
    text = json.dumps({"a": None, "b": "  ", "c": {}, "d": [], "e": "kept"})
    assert json_to_text(text) == "e: kept"


def test_json_to_text_of_scalar_root_is_the_bare_value():
    assert json_to_text('"hello"') == "hello"


def test_json_to_text_of_empty_object_is_empty():
    assert json_to_text("{}") == ""


def test_json_upload_is_indexed_as_flattened_text(client, org):
    res = upload_json(client, json.dumps({"refund": {"window_days": 30}}))
    assert res.status_code == 201
    doc = res.json()
    assert doc["title"] == "config"
    assert doc["content_type"] == "application/json"

    chunks = client.get(f"{BASE}/{doc['id']}/chunks").json()
    assert chunks[0]["content"] == "refund.window_days: 30"


def test_json_detected_by_extension_when_content_type_is_generic(client, org):
    res = upload_json(client, '{"a": 1}', content_type="application/octet-stream")
    assert res.status_code == 201
    assert res.json()["filename"] == "config.json"


def test_invalid_json_is_rejected_with_422(client, org):
    res = upload_json(client, '{"a": ')
    assert res.status_code == 422
    assert res.json()["error"]["message"] == "file is not valid JSON"


def test_json_with_no_values_is_rejected_as_empty(client, org):
    res = upload_json(client, '{"a": null, "b": []}')
    assert res.status_code == 422
    assert res.json()["error"]["message"] == "file is empty"
