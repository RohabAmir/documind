"""Semantic search: embed a query and return the nearest indexed chunks by cosine similarity.

This is the service layer behind the planned POST /orgs/{slug}/search route. It knows nothing
about HTTP or tenants. The caller chooses the store to search, and is responsible for keeping
only hits that belong to the organization before returning them.
"""

from app.llm.embeddings import EmbeddingProvider
from app.services.keyword_search import tokenize
from app.services.vector_store import SearchHit, VectorStore


def semantic_search(
    query: str,
    *,
    embedder: EmbeddingProvider,
    store: VectorStore,
    top_k: int = 5,
) -> list[SearchHit]:
    """Return up to ``top_k`` hits for ``query``, best first, with cosine scores.

    A query with no word tokens (for example an empty string or only punctuation) returns no
    hits without calling the embedder, because its vector would carry no meaning.
    """
    if top_k < 1:
        raise ValueError("top_k must be at least 1")
    if not tokenize(query):
        return []
    query_vector = embedder.embed([query])[0]
    return store.search(query_vector, top_k=top_k)
