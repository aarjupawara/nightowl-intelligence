"""Single-command builder for the curated NightOwl BM25 knowledge base & tool catalog."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai.knowledge_builder import build_knowledge_base  # noqa: E402
from ai.tool_registry import export_tool_catalog  # noqa: E402


def main() -> int:
    kb_info = build_knowledge_base()
    cat_path = export_tool_catalog()
    print(f"Built knowledge base: {kb_info['kb_path']} ({kb_info['chunk_count']} chunks across {len(kb_info['documents_indexed'])} docs + {kb_info['primer_chunks']} primers)")
    print(f"Exported tool catalog: {cat_path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
