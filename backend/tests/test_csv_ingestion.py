from app.services.csv_text import csv_to_text

BASE = "/api/v1/orgs/acme/documents"


def upload_csv(client, text, *, name="people.csv", content_type="text/csv"):
    files = {"file": (name, text.encode(), content_type)}
    return client.post(BASE, files=files)


def test_csv_to_text_renders_each_row_as_column_value_lines():
    text = "name,city\nAda,London\nGrace,New York\n"
    assert csv_to_text(text) == "name: Ada\ncity: London\n\nname: Grace\ncity: New York"


def test_csv_to_text_skips_empty_cells_blank_rows_and_names_extra_cells():
    text = "name,city\nAda,\n\n,,\nGrace,Paris,extra\n"
    assert csv_to_text(text) == "name: Ada\n\nname: Grace\ncity: Paris\ncolumn_3: extra"


def test_csv_to_text_header_only_renders_nothing():
    assert csv_to_text("name,city\n") == ""


def test_csv_upload_is_indexed_as_readable_rows(client, org):
    res = upload_csv(client, "name,city\nAda,London\nGrace,\n")
    assert res.status_code == 201
    doc = res.json()
    assert doc["title"] == "people"
    assert doc["content_type"] == "text/csv"

    detail = client.get(f"{BASE}/{doc['id']}").json()
    assert detail["chunk_count"] == 1
    chunks = client.get(f"{BASE}/{doc['id']}/chunks").json()
    assert chunks[0]["content"] == "name: Ada\ncity: London\n\nname: Grace"


def test_csv_detected_by_extension_when_content_type_is_generic(client, org):
    res = upload_csv(client, "a,b\n1,2\n", content_type="application/octet-stream")
    assert res.status_code == 201
    assert res.json()["filename"] == "people.csv"


def test_header_only_csv_is_rejected_as_empty(client, org):
    res = upload_csv(client, "name,city\n")
    assert res.status_code == 422
    assert res.json()["error"]["message"] == "file is empty"


def test_malformed_csv_is_rejected_with_422(client, org):
    # csv's default field limit is 131072 characters; exceeding it raises csv.Error.
    res = upload_csv(client, "a,b\n" + "x" * 200_000 + ",y\n")
    assert res.status_code == 422
    assert res.json()["error"]["message"] == "file is not valid CSV"
