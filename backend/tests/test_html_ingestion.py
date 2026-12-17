from app.services.html_text import html_to_text

BASE = "/api/v1/orgs/acme/documents"


def upload_html(client, markup, *, name="page.html", content_type="text/html"):
    files = {"file": (name, markup.encode(), content_type)}
    return client.post(BASE, files=files)


def test_html_to_text_strips_tags_and_keeps_text():
    markup = "<p>Hello <b>bold</b> <i>world</i>.</p>"
    assert html_to_text(markup) == "Hello bold world."


def test_html_to_text_drops_script_and_style_contents():
    markup = (
        "<html><head><style>p { color: red; }</style><script>alert('x')</script></head>"
        "<body><p>Visible</p><script type='text/javascript'>var a = 1;</script></body></html>"
    )
    assert html_to_text(markup) == "Visible"


def test_html_to_text_separates_blocks_and_unescapes_entities():
    markup = "<h1>Title</h1><ul><li>One &amp; two</li><li>Three&nbsp;four</li></ul><p>End</p>"
    assert html_to_text(markup) == "Title\n\nOne & two\n\nThree four\n\nEnd"


def test_html_to_text_collapses_whitespace_and_blank_lines():
    markup = "<div>\n   spaced    out\n</div>\n\n\n\n<div>\t next</div>"
    assert html_to_text(markup) == "spaced out\n\nnext"


def test_html_to_text_of_markup_only_is_empty():
    assert html_to_text("<script>only()</script><style>a{}</style>") == ""


def test_html_upload_is_indexed_as_visible_text(client, org):
    markup = "<html><script>x()</script><body><p>Refund policy: 30 days.</p></body></html>"
    res = upload_html(client, markup)
    assert res.status_code == 201
    doc = res.json()
    assert doc["title"] == "page"
    assert doc["content_type"] == "text/html"

    chunks = client.get(f"{BASE}/{doc['id']}/chunks").json()
    assert chunks[0]["content"] == "Refund policy: 30 days."


def test_html_detected_by_extension_when_content_type_is_generic(client, org):
    res = upload_html(client, "<p>Hi</p>", content_type="application/octet-stream")
    assert res.status_code == 201
    assert res.json()["filename"] == "page.html"


def test_html_with_no_visible_text_is_rejected_as_empty(client, org):
    res = upload_html(client, "<script>only()</script>")
    assert res.status_code == 422
    assert res.json()["error"]["message"] == "file is empty"
