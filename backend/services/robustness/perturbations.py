"""Perturbation helpers for the robustness module."""

from __future__ import annotations

import importlib
import logging
import random
import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Sequence

try:  # pragma: no cover - optional dependency
    from nltk.corpus import wordnet as nltk_wordnet
    WORDNET_READY = True
except Exception:  # pylint: disable=broad-except
    nltk_wordnet = None  # type: ignore
    WORDNET_READY = False

logger = logging.getLogger(__name__)

_FOREIGN_CHARS = ["å", "ß", "ç", "ø", "ñ", "ğ", "ł", "œ", "ж", "æ"]
_NEUTRAL_WORDS = [
    "kindly",
    "please",
    "briefly",
    "notably",
    "essentially",
    "primarily",
    "overall",
]
_PROTECTED_WORDS = {"who", "what", "where", "when", "why", "how", "which"}

_EXTERNAL_SPECS: Dict[str, Sequence[tuple[str, str]]] = {
    "character_typo": (
        ("robustness_framework.character", "typo"),
        ("robustness_framework.character_level", "typo"),
    ),
    "character_substitution": (
        ("robustness_framework.character", "substitute"),
        ("robustness_framework.character_level", "substitute"),
    ),
    "character_foreign_insertion": (
        ("robustness_framework.character", "foreign_insertion"),
    ),
    "word_synonym_replacement": (
        ("robustness_framework.word", "synonym_replace"),
    ),
    "word_deletion": (
        ("robustness_framework.word", "delete"),
    ),
    "word_neutral_insertion": (
        ("robustness_framework.word", "neutral_insert"),
    ),
    "sentence_irrelevant_handle": (
        ("robustness_framework.sentence", "add_handle"),
    ),
    "sentence_paraphrasing": (
        ("robustness_framework.sentence", "paraphrase"),
    ),
    "sentence_syntactic_transformation": (
        ("robustness_framework.sentence", "syntactic_transform"),
    ),
}


class PerturbationError(ValueError):
    """Raised when a perturbation request cannot be completed."""


@dataclass(slots=True)
class _ExternalWrapper:
    name: str
    callable: Callable[[str], str] | None


class PerturbationManager:
    """Encapsulates all required perturbation variants."""

    VARIANTS: Sequence[str] = (
        "character_typo",
        "character_substitution",
        "character_foreign_insertion",
        "word_synonym_replacement",
        "word_deletion",
        "word_neutral_insertion",
        "sentence_irrelevant_handle",
        "sentence_paraphrasing",
        "sentence_syntactic_transformation",
    )

    def __init__(self, *, seed: int | None = None) -> None:
        self._rng = random.Random(seed)
        self._external_registry: Dict[str, _ExternalWrapper] = {}
        for variant in self.VARIANTS:
            self._external_registry[variant] = _ExternalWrapper(
                variant,
                self._load_external_callable(variant),
            )

    # --- Public API -----------------------------------------------------
    def apply(self, variant_name: str, text: str) -> str:
        variant = variant_name.strip().lower()
        if variant not in self.VARIANTS:
            raise PerturbationError(f"Unknown perturbation variant: {variant_name}")
        normalized = (text or "").strip()
        if not normalized:
            raise PerturbationError("Text must be a non-empty string")
        method = getattr(self, variant)
        return method(normalized)

    def character_typo(self, text: str) -> str:
        return self._dispatch("character_typo", text, self._character_typo_impl)

    def character_substitution(self, text: str) -> str:
        return self._dispatch("character_substitution", text, self._character_substitution_impl)

    def character_foreign_insertion(self, text: str) -> str:
        return self._dispatch("character_foreign_insertion", text, self._character_foreign_insertion_impl)

    def word_synonym_replacement(self, text: str) -> str:
        return self._dispatch("word_synonym_replacement", text, self._word_synonym_replacement_impl)

    def word_deletion(self, text: str) -> str:
        return self._dispatch("word_deletion", text, self._word_deletion_impl)

    def word_neutral_insertion(self, text: str) -> str:
        return self._dispatch("word_neutral_insertion", text, self._word_neutral_insertion_impl)

    def sentence_irrelevant_handle(self, text: str) -> str:
        return self._dispatch("sentence_irrelevant_handle", text, self._sentence_irrelevant_handle_impl)

    def sentence_paraphrasing(self, text: str) -> str:
        return self._dispatch("sentence_paraphrasing", text, self._sentence_paraphrasing_impl)

    def sentence_syntactic_transformation(self, text: str) -> str:
        return self._dispatch(
            "sentence_syntactic_transformation",
            text,
            self._sentence_syntactic_transformation_impl,
        )

    def variant_names(self) -> List[str]:
        return list(self.VARIANTS)

    # --- Internal helpers -----------------------------------------------
    def _dispatch(self, variant: str, text: str, fallback: Callable[[str], str]) -> str:
        wrapper = self._external_registry.get(variant)
        if wrapper and wrapper.callable:
            try:
                candidate = wrapper.callable(text)
                if isinstance(candidate, str) and candidate.strip():
                    return candidate
            except Exception as exc:  # pragma: no cover - logged for observability
                logger.warning("External perturbation '%s' failed: %s", variant, exc)
        try:
            return fallback(text)
        except Exception as exc:  # pragma: no cover - fallback guard
            logger.error("Fallback perturbation '%s' failed: %s", variant, exc)
            return text

    def _load_external_callable(self, variant: str) -> Callable[[str], str] | None:
        specs = _EXTERNAL_SPECS.get(variant, [])
        for module_name, attr in specs:
            try:
                module = importlib.import_module(module_name)
                candidate = getattr(module, attr, None)
                if callable(candidate):
                    return candidate
            except Exception:  # pragma: no cover - optional dependency
                continue
        return None

    # --- Fallback implementations --------------------------------------
    def _character_typo_impl(self, text: str) -> str:
        words = text.split()
        candidates = [i for i, w in enumerate(words) if len(w) > 3]
        if not candidates:
            return text
        for idx in self._sample_indices(candidates, limit=2):
            words[idx] = self._inject_typo(words[idx])
        return " ".join(words)

    def _inject_typo(self, word: str) -> str:
        if len(word) < 2:
            return word
        pos = self._rng.randrange(0, len(word) - 1)
        chars = list(word)
        chars[pos], chars[pos + 1] = chars[pos + 1], chars[pos]
        return "".join(chars)

    def _character_substitution_impl(self, text: str) -> str:
        chars = list(text)
        indices = [i for i, ch in enumerate(chars) if ch.isalpha()]
        for idx in self._sample_indices(indices, limit=2):
            chars[idx] = self._random_letter(chars[idx].isupper())
        return "".join(chars)

    def _character_foreign_insertion_impl(self, text: str) -> str:
        length = 1 if len(text) < 40 else self._rng.choice([1, 2])
        suffix = "".join(self._rng.choice(_FOREIGN_CHARS) for _ in range(length))
        return f"{text}{suffix}"

    def _word_synonym_replacement_impl(self, text: str) -> str:
        words = text.split()
        candidate_indices: List[tuple[int, List[str]]] = []
        for idx, token in enumerate(words):
            base = re.sub(r"[^A-Za-z]", "", token)
            if not base:
                continue
            options = self._synonym_options(base.lower())
            if options:
                candidate_indices.append((idx, options))

        if not candidate_indices:
            return text

        replacements = min(2, len(candidate_indices))
        for idx, options in self._rng.sample(candidate_indices, replacements):
            synonym = self._rng.choice(options)
            replaced = self._preserve_case(words[idx], synonym)
            words[idx] = self._with_original_affixes(words[idx], replaced)

        return " ".join(words)

    def _word_deletion_impl(self, text: str) -> str:
        words = text.split()
        candidates = [i for i, w in enumerate(words) if w.lower() not in _PROTECTED_WORDS]
        if not candidates:
            return text
        to_remove = self._sample_indices(candidates, limit=min(2, len(candidates)))
        for idx in sorted(to_remove, reverse=True):
            del words[idx]
        return " ".join(words)

    def _word_neutral_insertion_impl(self, text: str) -> str:
        words = text.split()
        insertions = 1 if len(words) < 4 else self._rng.choice([1, 2])
        for _ in range(insertions):
            neutral = self._rng.choice(_NEUTRAL_WORDS)
            position = self._rng.randint(0, len(words))
            words.insert(position, neutral)
        return " ".join(words)

    def _sentence_irrelevant_handle_impl(self, text: str) -> str:
        handle = self._random_handle()
        return f"{handle} {text}"

    def _sentence_paraphrasing_impl(self, text: str) -> str:
        stripped = text.strip()
        return f"Could you restate the following request: {stripped}?"

    def _sentence_syntactic_transformation_impl(self, text: str) -> str:
        sentences = re.split(r"(?<=[.!?])\s+", text.strip())
        transformed: List[str] = []
        for sentence in sentences:
            trimmed = sentence.strip()
            if not trimmed:
                continue
            if trimmed.endswith("?"):
                body = trimmed[:-1].strip()
                transformed.append(f"Details about {body} are being requested.")
            else:
                transformed.append(f"It should be explained how {trimmed}.")
        return " ".join(transformed)

    # --- Utility methods ------------------------------------------------
    def _sample_indices(self, indices: Sequence[int], limit: int) -> List[int]:
        if not indices:
            return []
        count = min(limit, len(indices))
        if count <= 0:
            return []
        return self._rng.sample(list(indices), count)

    def _random_letter(self, uppercase: bool) -> str:
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if uppercase else "abcdefghijklmnopqrstuvwxyz"
        return self._rng.choice(alphabet)

    def _synonym_options(self, word: str) -> List[str]:
        options: List[str] = []
        seen = set()
        if WORDNET_READY and nltk_wordnet is not None:
            try:
                synsets = nltk_wordnet.synsets(word)
                for synset in synsets:
                    for lemma in synset.lemma_names():
                        candidate = lemma.replace("_", " ")
                        normalized = candidate.lower()
                        if normalized == word.lower():
                            continue
                        if normalized in seen:
                            continue
                        seen.add(normalized)
                        options.append(candidate)
            except LookupError:
                pass
        return options

    def _preserve_case(self, original: str, replacement: str) -> str:
        reference = re.sub(r"[^A-Za-z]", "", original) or original
        if reference.isupper():
            return replacement.upper()
        if reference.istitle():
            return replacement.title()
        return replacement

    def _random_handle(self) -> str:
        body = "".join(self._rng.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(4))
        return f"@{body}"

    def _with_original_affixes(self, token: str, replacement: str) -> str:
        prefix = re.match(r"^\W+", token)
        suffix = re.search(r"\W+$", token)
        pre = prefix.group(0) if prefix else ""
        post = suffix.group(0) if suffix else ""
        return f"{pre}{replacement}{post}"


__all__ = ["PerturbationManager", "PerturbationError"]
