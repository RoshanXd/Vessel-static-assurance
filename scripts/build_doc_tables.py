"""Regenerate the reference tables in docs/generated/ from the code, so documentation never drifts.

Usage:  python scripts/build_doc_tables.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from vsa import rules  # noqa: E402
from vsa.schema import data_dictionary  # noqa: E402


def md_table(df) -> str:
    cols = list(df.columns)
    esc = lambda x: str(x).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(esc(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def main():
    out = ROOT / "docs" / "generated"
    out.mkdir(parents=True, exist_ok=True)
    cat = rules.rule_catalogue()
    (out / "rule_catalogue.md").write_text(
        "# Rule catalogue (generated from `vsa/rules.py`)\n\n"
        f"{len(cat)} rules. Do not edit by hand: run `python scripts/build_doc_tables.py`.\n\n" + md_table(cat) + "\n")
    dd = data_dictionary()
    (out / "data_dictionary.md").write_text(
        "# Data dictionary and source-of-truth matrix (generated from `vsa/schema.py`)\n\n"
        "Do not edit by hand: run `python scripts/build_doc_tables.py`.\n\n" + md_table(dd) + "\n")
    print(f"Wrote {out / 'rule_catalogue.md'} and {out / 'data_dictionary.md'}")


if __name__ == "__main__":
    main()
