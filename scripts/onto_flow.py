"""Build the flow lab preset from ONTO's procedure-guide data during Pages recording."""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import quote


def procedure_ttl(case):
    from fluidlib.moniac_engine import FIELD, Iri, Literal, write_ttl

    base = "urn:onto:procedure:" + quote(case["case_id"], safe="") + ":"
    iri = lambda name: Iri(base + quote(name, safe=""))
    triples = [
        ("urn:ffss:spec", FIELD + "title", case["title"]),
        ("urn:ffss:spec", FIELD + "unit", "進行量"),
        (iri("precedes"), FIELD + "direction", "forward"),
        (iri("precedes"), FIELD + "tau", 2),
        (iri("notice"), FIELD + "volume", 1),
    ]
    for node in case["nodes"]:
        subject = iri(node["id"])
        triples.append((subject, "http://www.w3.org/1999/02/22-rdf-syntax-ns#type", iri(node["type"])))
        triples.append((subject, "http://www.w3.org/2000/01/rdf-schema#label", Literal(node["name"], language="ja")))
    for edge in case["edges"]:
        triples.append((iri(edge["source"]), iri(edge["relation"]), iri(edge["target"])))
    return write_ttl(triples)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ffss", type=Path, help="FFSS checkout containing fluidlib/moniac_engine.py")
    parser.add_argument("case", type=Path, help="ONTO procedure-guide JSON file")
    args = parser.parse_args(argv)
    sys.path.insert(0, str(args.ffss.resolve()))
    print(procedure_ttl(json.loads(args.case.read_text(encoding="utf-8"))), end="")


if __name__ == "__main__":
    main()
