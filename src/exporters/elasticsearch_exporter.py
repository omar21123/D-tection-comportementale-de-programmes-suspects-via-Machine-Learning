import argparse
import json
import os
import time
from typing import Dict, Any, List, Optional, Tuple

from elasticsearch import Elasticsearch, helpers


def build_default_mapping() -> Dict[str, Any]:
    return {
        "mappings": {
            "properties": {
                "ts_ms": {"type": "date", "format": "epoch_millis"},
                "type": {"type": "keyword"},
                "action": {"type": "keyword"},
                "path": {"type": "keyword", "ignore_above": 512},
                "dest_path": {"type": "keyword", "ignore_above": 512},
                "cpu_percent": {"type": "float"},
                "ram_used_bytes": {"type": "long"},
                "io_read_bytes": {"type": "long"},
                "io_write_bytes": {"type": "long"},
                "threads_total": {"type": "integer"},
                "outgoing_count": {"type": "integer"},
                "remote_ports": {"type": "integer"},
                "distinct_remote_addrs": {"type": "keyword"},
                "label": {"type": "integer"}
            }
        }
    }


def ensure_index(es: Elasticsearch, index_name: str, mapping: Dict[str, Any]):
    if not es.indices.exists(index=index_name):
        es.indices.create(index=index_name, **mapping)


def iter_jsonl(path: str):
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except Exception:
                continue


def bulk_index(es: Elasticsearch, index_name: str, docs: List[Dict[str, Any]], chunk_size: int, timeout: int) -> Tuple[int, int]:
    actions = ({"_index": index_name, "_source": doc} for doc in docs)
    ok = 0
    ko = 0
    for success, info in helpers.streaming_bulk(
        es.options(request_timeout=timeout),
        actions,
        chunk_size=chunk_size,
        max_retries=3,
        raise_on_error=False,
        raise_on_exception=False,
    ):
        if success:
            ok += 1
        else:
            ko += 1
    return ok, ko


def main():
    parser = argparse.ArgumentParser(description="Exporter JSONL vers Elasticsearch (fiable, scalable, avec suivi)")
    parser.add_argument("--jsonl", required=True)
    parser.add_argument("--index", required=True)
    parser.add_argument("--es-url", default="http://localhost:9200")
    parser.add_argument("--user")
    parser.add_argument("--password")
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--bulk-size", type=int, default=1000)
    parser.add_argument("--mapping-file")
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()

    auth = None
    if args.user and args.password:
        auth = (args.user, args.password)
    es = Elasticsearch(
        args.es_url,
        basic_auth=auth,
        retry_on_timeout=True,
        request_timeout=args.timeout,
        max_retries=args.retries,
    )
    mapping = build_default_mapping()
    if args.mapping_file and os.path.exists(args.mapping_file):
        with open(args.mapping_file, "r", encoding="utf-8") as f:
            mapping = json.load(f)

    ensure_index(es, args.index, mapping)
    exported_ok = 0
    exported_ko = 0
    t0 = time.time()
    buffer: List[Dict[str, Any]] = []
    for doc in iter_jsonl(args.jsonl):
        buffer.append(doc)
        if len(buffer) >= args.bulk_size:
            ok, ko = bulk_index(es, args.index, buffer, chunk_size=args.bulk_size, timeout=args.timeout)
            exported_ok += ok
            exported_ko += ko
            buffer.clear()
    if buffer:
        ok, ko = bulk_index(es, args.index, buffer, chunk_size=args.bulk_size, timeout=args.timeout)
        exported_ok += ok
        exported_ko += ko

    elapsed = time.time() - t0
    rate = float(exported_ok) / elapsed if elapsed > 0 else 0.0
    print(json.dumps({"exported_ok": exported_ok, "exported_ko": exported_ko, "elapsed_s": round(elapsed, 3), "rate_docs_per_s": round(rate, 2)}))

    if args.validate:
        try:
            es.indices.refresh(index=args.index)
            cnt = es.count(index=args.index).get("count", 0)
            print(json.dumps({"index_count": int(cnt)}))
        except Exception as e:
            print(json.dumps({"validation_error": str(e)}))


if __name__ == "__main__":
    main()
