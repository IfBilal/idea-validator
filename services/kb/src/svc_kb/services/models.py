"""FastEmbed-backed ``Models``: bge-small dense, BM25 sparse, MiniLM cross-encoder (ADR-002).

FastEmbed runs ONNX on CPU and is synchronous, so each call goes through a worker thread. Models are
loaded lazily on first use and cached on disk (``cache_dir``), so a pod downloads them once.
"""

import asyncio
import shutil
from functools import cached_property
from pathlib import Path

from fastembed import SparseTextEmbedding, TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

from svc_kb.services.cpus import usable_cpus
from svc_kb.services.search import SparseVec

DENSE_MODEL = "BAAI/bge-small-en-v1.5"
DENSE_DIM = 384
SPARSE_MODEL = "Qdrant/bm25"
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"


QUERY_BATCH = 4  # up to this many texts is a search query, more is an indexing batch


class FastEmbedModels:
    """``seed_dir`` holds the models baked into the image, read-only.

    The pod's root filesystem is read-only and the hub client writes lock files next to the models,
    so the first use copies the seed into the writable ``cache_dir`` (an emptyDir). No network.
    """

    def __init__(
        self, cache_dir: str | None = None, seed_dir: str | None = None, threads: int | None = None
    ) -> None:
        if threads is not None and threads < 1:
            raise ValueError("threads must be at least 1")
        self._cache = cache_dir
        self._seed = seed_dir
        self._threads = threads
        self.loaded = False

    @cached_property
    def _onnx_threads(self) -> int:
        """ONNX threads: set explicitly, else the container's CPU quota (see ``cpus.py``)."""
        return self._threads if self._threads is not None else usable_cpus()

    def _prepare_cache(self) -> None:
        if not (self._seed and self._cache):
            return
        target = Path(self._cache)
        if target.exists() and any(target.iterdir()):
            return
        shutil.copytree(self._seed, target, dirs_exist_ok=True)

    @cached_property
    def _dense(self) -> TextEmbedding:
        """The query embedder: one thread. More threads leave a spinning pool behind that spends the
        container's CPU quota and slows the rerank after it (1.3 s against 0.53 s, measured)."""
        return TextEmbedding(DENSE_MODEL, cache_dir=self._cache, threads=1)

    @cached_property
    def _dense_bulk(self) -> TextEmbedding:
        """Used for indexing batches, where nothing is reranked right after: the whole quota."""
        return TextEmbedding(DENSE_MODEL, cache_dir=self._cache, threads=self._onnx_threads)

    @cached_property
    def _sparse(self) -> SparseTextEmbedding:
        return SparseTextEmbedding(SPARSE_MODEL, cache_dir=self._cache, threads=1)

    @cached_property
    def _rerank(self) -> TextCrossEncoder:
        return TextCrossEncoder(RERANK_MODEL, cache_dir=self._cache, threads=self._onnx_threads)

    def warm(self) -> None:
        """Load all three models now (blocking: run it in a thread) so request one is not slow."""
        self._prepare_cache()
        _ = (self._dense, self._sparse, self._rerank)
        self.loaded = True

    async def dense(self, texts: list[str]) -> list[list[float]]:
        model = self._dense if len(texts) <= QUERY_BATCH else self._dense_bulk
        return await asyncio.to_thread(lambda: [v.tolist() for v in model.embed(texts)])

    async def sparse(self, texts: list[str]) -> list[SparseVec]:
        def run() -> list[SparseVec]:
            return [
                SparseVec(indices=v.indices.tolist(), values=v.values.tolist())
                for v in self._sparse.embed(texts)
            ]

        return await asyncio.to_thread(run)

    async def rerank(self, query: str, texts: list[str]) -> list[float]:
        return await asyncio.to_thread(
            lambda: [float(s) for s in self._rerank.rerank(query, texts)]
        )
