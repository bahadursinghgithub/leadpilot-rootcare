"""Load the knowledge base (kb/*.md) into Supabase. Run again after every knowledge-base edit.

    uv run python -m scripts.ingest
"""

from app.config import get_settings
from app.rag import load_kb_chunks, make_embedder
from app.repo import make_repo


def main() -> None:
    settings = get_settings()
    repo = make_repo(settings.storage, settings.database_url)
    chunks = load_kb_chunks(make_embedder(settings.embedder))
    repo.replace_chunks(chunks)
    print(f"Loaded {len(chunks)} chunks into {settings.storage} using the {settings.embedder} embedder.")


if __name__ == "__main__":
    main()
