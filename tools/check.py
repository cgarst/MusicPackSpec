#!/usr/bin/env python3
"""Validates the examples (must pass) and conformance/invalid (must fail) against the schemas, and checks the rules a
JSON Schema cannot express: unique ids, references, strictly increasing sync times, anchor type matching the score.

Usage: python3 tools/check.py        (needs the `jsonschema` package)
"""
import json, sys, glob, os
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load = lambda p: json.load(open(p))
manifest_v = Draft202012Validator(load(f"{ROOT}/schema/manifest.schema.json"))
sync_v = Draft202012Validator(load(f"{ROOT}/schema/sync.schema.json"))
beats_v = Draft202012Validator(load(f"{ROOT}/schema/beats.schema.json"))
# The rig schema refers to the manifest schema's $defs
registry = Registry().with_resource("urn:mpak:schema:manifest:1", Resource.from_contents(load(f"{ROOT}/schema/manifest.schema.json")))
rig_v = Draft202012Validator(load(f"{ROOT}/schema/rig.schema.json"), registry=registry)
ANCHOR = {"gp3": "bar", "gp4": "bar", "gp5": "bar", "gp": "bar", "gpx": "bar", "musicxml": "bar", "mxl": "bar",
          "mscz": "bar", "alphatex": "bar", "midi": "tick", "abc": "text", "pdf": "pdf", "txt": "text"}


def schema_errors(validator, doc):
    return [f"{'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in validator.iter_errors(doc)]


def rule_errors_manifest(m):
    errs, recs, scores = [], m.get("recordings", []), m.get("scores", [])
    sids = [t.get("id") for t in scores]
    all_ids = []
    for t in scores:
        parts = [(t, f"score {t.get('id')}")] + [(a, f"alternate {a.get('id')}") for a in t.get("alternates", [])]
        for x, name in parts:
            all_ids.append(x.get("id"))
            if "startPage" in x and "endPage" in x and x["endPage"] < x["startPage"]:
                errs.append(f"{name}: endPage must be >= startPage")
            if "pages" in x and "startPage" in x and x["startPage"] > x["pages"]:
                errs.append(f"{name}: startPage exceeds pages")
            if "pages" in x and "endPage" in x and x["endPage"] > x["pages"]:
                errs.append(f"{name}: endPage exceeds pages")
            if x is not t and ANCHOR.get(x.get("format")) != ANCHOR.get(t.get("format")):
                errs.append(f"{name}: anchor type of {x.get('format')} differs from its parent score {t.get('id')}")
    if len(all_ids) != len(set(all_ids)):
        errs.append("duplicate score or alternate ids")
    ids = [r["id"] for r in recs]
    stem_ids = [s["id"] for r in recs for s in r.get("stems", []) if isinstance(s, dict) and "id" in s]
    if len(ids) + len(stem_ids) != len(set(ids + stem_ids)):
        errs.append("duplicate recording or stem ids")
    for r in recs:
        if "syncFrom" in r and r["syncFrom"] not in ids:
            errs.append(f"{r['id']}.syncFrom names unknown recording {r['syncFrom']}")
        for k in r.get("sync", {}):
            if k not in sids:
                errs.append(f"{r['id']}.sync names unknown score {k}")
        for k, v in r.get("scoreTracks", {}).items():
            if k not in sids:
                errs.append(f"{r['id']}.scoreTracks names unknown score {k}")
            lst = v.get("omits", v.get("only"))
            if "names" in v and lst is not None and len(v["names"]) != len(lst):
                errs.append(f"{r['id']}.scoreTracks.{k}: names must have one name for each index")
        for w in r.get("without", []):
            t = next((x for x in recs if x["id"] == w), None)
            if t is None and w not in stem_ids:
                errs.append(f"{r['id']}.without names unknown recording {w}")
            elif t is None and any(s.get("id") == w for s in r.get("stems", [])):
                errs.append(f"{r['id']}.without names {w}, a stem of itself")
            elif t is not None and t.get("role") != "stem":
                errs.append(f"{r['id']}.without names {w}, which is not a stem")
        sids_src = [s["id"] for s in r.get("sources", []) if "id" in s]
        for s in r.get("sources", []):
            if "derivedFrom" in s and s["derivedFrom"] not in sids_src:
                errs.append(f"{r['id']}: derivedFrom names unknown source {s['derivedFrom']}")
            if s.get("type") == "embedded" and "score" in s and s["score"] not in sids:
                errs.append(f"{r['id']}: source names unknown score {s['score']}")
    return errs


def rule_errors_rigs(rigs):
    ids = [g.get("id") for g in rigs]
    return [] if len(ids) == len(set(ids)) else ["duplicate rig ids"]


def rule_errors_tones(m):
    errs = []
    for t in m.get("scores", []):
        for x in [t, *t.get("alternates", [])]:
            bars = [c["bar"] for c in x.get("toneChanges", [])]
            if any(b <= a for a, b in zip(bars, bars[1:])):
                errs.append(f"{x.get('id')}.toneChanges: bars must be in ascending order, each once")
    return errs


def rule_errors_beats(b):
    errs = []
    for k in ("beats", "sections"):
        t = [x["timeMs"] for x in b.get(k, [])]
        if any(y <= x for x, y in zip(t, t[1:])):
            errs.append(f"{k}: timeMs not strictly increasing")
    return errs


def rule_errors_sync(s, score_format=None):
    errs = []
    pts = s.get("points", [])
    # The points are bare numbers (seconds, bar sync only) or objects with timeMs.
    t = [p if isinstance(p, (int, float)) else p.get("timeMs") if isinstance(p, dict) else None for p in pts]
    if all(isinstance(x, (int, float)) for x in t) and any(b <= a for a, b in zip(t, t[1:])):
        errs.append("times not strictly increasing")
    if score_format and ANCHOR[score_format] != s["anchorType"]:
        errs.append(f"anchorType {s['anchorType']} does not match score format {score_format}")
    return errs


bad = 0
for mp in sorted(glob.glob(f"{ROOT}/examples/*/manifest.json")):
    d = os.path.dirname(mp)
    m = load(mp)
    errs = schema_errors(manifest_v, m) + rule_errors_manifest(m) + rule_errors_rigs(m.get("rigs", [])) + rule_errors_tones(m)
    fmt = {t["id"]: t["format"] for t in m.get("scores", [])}
    for r in m.get("recordings", []):
        for sid, rel in r.get("sync", {}).items():
            sp = os.path.join(d, rel)
            if not os.path.exists(sp):
                errs.append(f"{r['id']}: missing {rel}")
                continue
            s = load(sp)
            errs += [f"{rel}: {e}" for e in schema_errors(sync_v, s) + rule_errors_sync(s, fmt.get(sid))]
            if s.get("recording") != r["id"]:
                errs.append(f"{rel}: recording id mismatch")
            if s.get("score") != sid:
                errs.append(f"{rel}: score id mismatch")
        if "beats" in r:
            bp = os.path.join(d, r["beats"])
            if not os.path.exists(bp):
                errs.append(f"{r['id']}: missing {r['beats']}")
            else:
                b = load(bp)
                errs += [f"{r['beats']}: {e}" for e in schema_errors(beats_v, b) + rule_errors_beats(b)]
                if b.get("recording") != r["id"]:
                    errs.append(f"{r['beats']}: recording id mismatch")
    print(("FAIL " if errs else "ok   ") + os.path.relpath(mp, ROOT))
    for e in errs:
        print("     ", e)
    bad += bool(errs)

for p in sorted(glob.glob(f"{ROOT}/examples/rig-file.json")):
    r = load(p)
    errs = schema_errors(rig_v, r) or rule_errors_rigs(r["rigs"])
    print(("FAIL " if errs else "ok   ") + os.path.relpath(p, ROOT))
    for e in errs:
        print("     ", e)
    bad += bool(errs)

for p in sorted(glob.glob(f"{ROOT}/conformance/invalid/*.json")):
    name = os.path.basename(p)
    v = rig_v if name.startswith("rig-") else sync_v if name.startswith("sync-") else beats_v if name.startswith("beats-") else manifest_v
    doc = load(p)
    errs = schema_errors(v, doc)
    if not errs and name.startswith("manifest-"):
        errs = rule_errors_manifest(doc) + rule_errors_rigs(doc.get("rigs", [])) + rule_errors_tones(doc)
    if not errs and name.startswith("beats-"):
        errs = rule_errors_beats(doc)
    if not errs and name.startswith("sync-"):
        errs = rule_errors_sync(doc)
    print(("ok   " if errs else "FAIL ") + "invalid/" + name + ("" if errs else "  (was accepted)"))
    bad += not errs

sys.exit(1 if bad else 0)
