from collections import defaultdict
from uuid import UUID


def reciprocal_rank_fusion(rankings: list[list[UUID]], k: int = 60) -> list[UUID]:
    scores: dict[UUID, float] = defaultdict(float)
    for ranking in rankings:
        for position, chunk_id in enumerate(dict.fromkeys(ranking), start=1):
            scores[chunk_id] += 1 / (k + position)
    return sorted(scores, key=lambda chunk_id: (-scores[chunk_id], str(chunk_id)))
