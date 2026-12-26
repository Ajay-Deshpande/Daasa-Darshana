import re
import unicodedata
from typing import Any, Literal
import numpy as np
from rapidfuzz import fuzz, process, utils


class DasaSongMatcher:
    """Fuzzy matcher and deduplicator for Kannada Haridasa (Dasara Pada) song titles.

    Handles domain-specific Kannada orthographic variations common across lyric
    repositories, including Anusvara vs. half-nasal conjuncts, sung vs. written
    vowel lengthenings, inconsistent ZWJ/ZWNJ joiners, and swapped pallavi word orders.

    Attributes:
        raw_titles (list[str]): Original unmodified song titles from the catalog.
        norm_titles (list[str]): Orthographically normalized titles used for scoring.
        norm_map (dict[int, str]): Index-to-normalized-title mapping for fast lookup.
    """

    _VOWEL_MAP = str.maketrans({"ಾ": "", "ೀ": "ಿ", "ೂ": "ು", "ೇ": "ೆ", "ೋ": "ೊ"})

    def __init__(self, titles: list[str]) -> None:
        """Initializes the matcher and pre-normalizes the song catalog.

        Args:
            titles: A list of Kannada song titles (typically 1,000–2,000 entries).
        """
        self.raw_titles: list[str] = titles
        self.norm_titles: list[str] = [self.normalize(t) for t in titles]
        self.norm_map: dict[int, str] = dict(enumerate(self.norm_titles))

    @classmethod
    def normalize(cls, text: str) -> str:
        """Normalizes Kannada text for consistent fuzzy matching.

        Applies Unicode NFC normalization, strips invisible joiners (ZWJ/ZWNJ),
        unifies nasal consonant conjuncts (ಙ್, ಞ್, ಣ್, ನ್, ಮ್) into Anusvara (ಂ),
        collapses long vowel signs to short forms, and retains Kannada vowel/virama
        combining marks while removing punctuation.

        Args:
            text: Raw Kannada string to normalize.

        Returns:
            Cleaned, normalized Kannada string ready for RapidFuzz comparison.
        """
        text = unicodedata.normalize("NFC", text).replace("\u200c", "").replace("\u200d", "")
        text = re.sub(r"[ಙಞಣನಮ]್", "ಂ", text)
        text = text.translate(cls._VOWEL_MAP)
        return utils.default_process_with_marks(text)

    def match(
        self,
        purpose: Literal["search", "dedupe"] = "search",
        query: str | None = None,
        cutoff: float | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Searches for a Kannada song title or deduplicates the catalog.

        Use ``purpose="search"`` to find songs matching a short or partial user query.
        Use ``purpose="dedupe"`` to scan the entire catalog and identify duplicate or
        near-duplicate title entries.

        Args:
            purpose: Operation mode. Must be ``"search"`` (query against catalog) or
                ``"dedupe"`` (all-pairs duplicate detection). Defaults to ``"search"``.
            query: Kannada search text (e.g., a partial pallavi line or single word).
                Required when ``purpose="search"``; ignored when ``purpose="dedupe"``.
            cutoff: Minimum similarity score threshold from 0.0 to 100.0. Defaults to
                ``80.0`` for ``"search"`` and ``88.0`` for ``"dedupe"``.
            limit: Maximum number of results to return. Defaults to ``5``.

        Returns:
            A list of JSON-serializable dictionaries sorted by descending similarity score:
            - When ``purpose="search"``: Each dict contains ``{"index": int, "title": str, "score": float}``.
            - When ``purpose="dedupe"``: Each dict contains ``{"index_a": int, "title_a": str, "index_b": int, "title_b": str, "score": float}``.

        Raises:
            ValueError: If ``purpose`` is not ``"search"`` or ``"dedupe"``, or if
                ``purpose="search"`` is called without a non-empty ``query``.
        """
        if purpose == "search":
            if not query or not query.strip():
                raise ValueError("A non-empty 'query' string is required when purpose='search'.")

            min_score = 80.0 if cutoff is None else cutoff
            q_norm = self.normalize(query)
            if not q_norm:
                return []

            candidates = process.extract(
                q_norm,
                self.norm_map,
                scorer=fuzz.token_set_ratio,
                score_cutoff=min_score,
                limit=limit * 4,
                processor=None,
            )

            ranked: list[dict[str, Any]] = []
            for _, set_score, idx in candidates:
                sort_score = fuzz.token_sort_ratio(q_norm, self.norm_titles[idx], processor=None)
                blended = round((0.8 * set_score) + (0.2 * sort_score), 1)
                ranked.append({
                    "index": int(idx),
                    "title": self.raw_titles[idx],
                    "score": blended,
                })

            ranked.sort(key=lambda x: x["score"], reverse=True)
            return ranked[:limit]

        elif purpose == "dedupe":
            min_score = 88.0 if cutoff is None else cutoff
            matrix = process.cdist(
                self.norm_titles,
                self.norm_titles,
                scorer=fuzz.token_sort_ratio,
                score_cutoff=min_score,
                workers=-1,
            )
            rows, cols = np.where(np.triu(matrix, k=1) >= min_score)
            pairs: list[dict[str, Any]] = [
                {
                    "index_a": int(r),
                    "title_a": self.raw_titles[r],
                    "index_b": int(c),
                    "title_b": self.raw_titles[c],
                    "score": round(float(matrix[r, c]), 1),
                }
                for r, c in zip(rows, cols)
            ]
            pairs.sort(key=lambda x: x["score"], reverse=True)
            return pairs[:limit]

        else:
            raise ValueError(f"Invalid purpose '{purpose}'. Expected 'search' or 'dedupe'.")
