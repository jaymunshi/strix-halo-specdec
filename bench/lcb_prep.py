"""Pick the LiveCodeBench problems for the Z13 run from a downloaded code_generation_lite JSONL file.

Newest N problems by contest_date, difficulty medium or hard. Private tests are base64(zlib(pickle(json str)));
they are decoded with an unpickler that refuses every class, so only plain strings can come out.
Usage: python -I lcb_prep.py <downloaded .jsonl> <out problems.jsonl> [N]
"""
import base64
import io
import json
import pickle
import sys
import zlib


class StrOnly(pickle.Unpickler):
    def find_class(self, module, name):
        raise pickle.UnpicklingError(f"refused class {module}.{name}")


def private_tests(blob):
    try:
        return json.loads(blob)  # some releases store plain JSON
    except (json.JSONDecodeError, TypeError):
        pass
    raw = zlib.decompress(base64.b64decode(blob.encode("utf-8")))
    s = StrOnly(io.BytesIO(raw)).load()
    if not isinstance(s, str):
        raise ValueError("private tests did not decode to a string")
    return json.loads(s)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    with open(src, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    pick = sorted((r for r in rows if r["difficulty"] in ("medium", "hard")),
                  key=lambda r: (r["contest_date"], r["question_id"]), reverse=True)[:n]
    with open(dst + ".tmp", "w", encoding="utf-8") as f:
        for r in pick:
            tests = json.loads(r["public_test_cases"]) + private_tests(r["private_test_cases"])
            meta = json.loads(r.get("metadata") or "{}")
            f.write(json.dumps({"question_id": r["question_id"], "title": r["question_title"],
                                "platform": r["platform"], "contest_date": r["contest_date"],
                                "difficulty": r["difficulty"], "question_content": r["question_content"],
                                "starter_code": r.get("starter_code") or "", "func_name": meta.get("func_name"),
                                "tests": tests}) + "\n")
    import os
    os.replace(dst + ".tmp", dst)
    print(len(pick), "problems;", "dates", pick[-1]["contest_date"], "to", pick[0]["contest_date"],
          "; hard", sum(r["difficulty"] == "hard" for r in pick))


if __name__ == "__main__":
    main()
