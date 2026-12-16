from app.rag import HashEmbedder, chunk_markdown, cosine, load_kb_chunks
from app.repo import MemoryRepo


def test_chunk_markdown_splits_on_h2():
    chunks = chunk_markdown("x.md", "# Title\n\n## Q1?\nA1\n\n## Q2?\nA2")
    assert [c[1].splitlines()[0] for c in chunks] == ["## Q1?", "## Q2?"]


def test_kb_loads_all_files():
    chunks = load_kb_chunks(HashEmbedder())
    assert len({c.source for c in chunks}) == 5 and len(chunks) > 20


def test_hash_embedding_is_normalised_and_deterministic():
    e = HashEmbedder()
    a, b = e.embed(["free delivery"])[0], e.embed(["free delivery"])[0]
    assert a == b and abs(cosine(a, a) - 1) < 1e-9 and len(a) == 384


def test_search_finds_delivery_answer():
    e, repo = HashEmbedder(), MemoryRepo()
    repo.replace_chunks(load_kb_chunks(e))
    top_text, _ = repo.search_chunks(e.embed(["How much is delivery?"])[0], k=1)[0]
    assert "Delivery is free" in top_text
