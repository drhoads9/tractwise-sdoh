import json

from tractwise.acs.fetch import BATCH_SIZE, make_batches, request_columns
from tractwise.legacy import resolve
from tractwise.provenance import redact_url, replace_auto_block
from tractwise.registry import load_registry


def test_batches_cover_all_columns_and_respect_limit():
    reg = load_registry()
    cols = request_columns(reg)
    batches = make_batches(cols)
    assert sum(len(b) for b in batches) == len(cols) == 2 * len(reg.estimate_cells())
    assert all(len(b) <= BATCH_SIZE for b in batches)
    assert all(c.endswith(("E", "M")) for c in cols)


def test_redact_url_never_keeps_the_key():
    u = "https://api.census.gov/data/2024/acs/acs5?get=B01001_001E&for=tract:*&key=SECRET123"
    assert "SECRET123" not in redact_url(u)
    assert "key=REDACTED" in redact_url(u)


def test_auto_block_is_idempotent(tmp_path):
    p = tmp_path / "x.md"
    replace_auto_block(p, "a", "one", header="# T\n")
    replace_auto_block(p, "a", "two")
    replace_auto_block(p, "b", "three")
    text = p.read_text()
    assert text.count("BEGIN AUTO: a") == 1 and "two" in text and "one" not in text and "three" in text


def test_legacy_selector_reproduces_silent_failures():
    variables = {
        "B11001_008E": {"label": "Estimate!!Total:!!Nonfamily households:!!Householder living alone"},
        "B16004_005E": {"label": 'Estimate!!Total:!!5 to 17 years:!!Speak Spanish:!!Speak English "very well"'},
        "B16004_006E": {"label": 'Estimate!!Total:!!5 to 17 years:!!Speak Spanish:!!Speak English "well"'},
    }
    # case-sensitive substring: "Living alone" does not match "Householder living alone"
    assert resolve({"group": "B11001", "patterns": ["Living alone"]}, variables) == []
    # the legacy LEP pattern selects the "very well" (English-proficient) cell only
    sel = resolve({"group": "B16004", "patterns": ["Speak English less than", "very well"]}, variables)
    assert sel == ["B16004_005E"]
    assert resolve({"ranges": [["B15003", 2, 4]]}, variables) == ["B15003_002E", "B15003_003E", "B15003_004E"]
    assert resolve({"total_of": "B27001"}, variables) == ["B27001_001E"]
    assert resolve(None, variables) is None
    json.dumps(sel)


def test_five_year_available(monkeypatch):
    import requests

    from tractwise.acs import metadata

    class R:
        def __init__(self, code):
            self.status_code = code

        def raise_for_status(self):
            raise requests.HTTPError(str(self.status_code))

    monkeypatch.setattr(requests, "get", lambda url, timeout: R(200 if "/2024/" in url else 404))
    assert metadata.five_year_available(2024) is True
    assert metadata.five_year_available(2025) is False
