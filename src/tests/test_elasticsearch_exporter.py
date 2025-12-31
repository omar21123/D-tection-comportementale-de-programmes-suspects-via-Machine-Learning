import json
from exporters.elasticsearch_exporter import build_default_mapping

def test_default_mapping_structure():
    m = build_default_mapping()
    assert "mappings" in m
    props = m["mappings"]["properties"]
    for key in ["ts_ms", "type", "action", "path"]:
        assert key in props
    assert props["ts_ms"]["type"] == "date"
    assert props["path"]["type"] == "keyword"
