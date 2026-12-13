"""Turn messy resume or job text into canonical skill IDs.

Example:
    extract_skills("NodeJS, Vue 3, C++, sklearn")
    -> {"canonical_skills": ["cpp", "nodejs", "scikit-learn", "vue"],
        "matched_aliases": ["c++", "nodejs", "sklearn", "vue 3"]}
"""

import json
import re
from functools import lru_cache
from pathlib import Path

# normalizer.py -> taxonomy -> matcher -> src -> repo root
TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "data" / "taxonomy.json"

# Aliases that are also ordinary words or single letters. They only match when
# written exactly like this, so "I excel at teamwork" is not Excel.
STRICT_FORMS = {"go": "Go", "r": "R", "c": "C", "excel": "Excel"}

# A skill must not touch another letter, digit, "_", "+" or "#" on either side.
# That is what keeps "Go" out of "Google", "R" out of "React" and "C" out of "C++".
_BEFORE = r"(?<![A-Za-z0-9_+#])(?<![A-Za-z0-9]\.)"
# A dot after a skill only blocks the match when more text follows it
# ("node.jsx"), so a sentence-ending "I know Python." still matches.
_AFTER = r"(?![A-Za-z0-9_+#])(?!\.[A-Za-z0-9])"
# Extra guard for strict aliases: "R&D", "R & D", "R-squared", "Go-to-market".
_STRICT_BEFORE = r"(?<![-&])"
_STRICT_AFTER = r"(?![-&])(?!\s*&)"


def _clean(text):
    """Lowercase and collapse any whitespace to single spaces."""
    return " ".join(text.lower().split())


def _alias_regex(alias):
    """Escape an alias, but let any run of whitespace match between its words."""
    return r"\s+".join(re.escape(part) for part in alias.split())


def _build_alias_map(taxonomy):
    """Return {alias: canonical skill}. A skill's own name counts as an alias."""
    alias_to_skill = {}
    for skill, aliases in taxonomy.items():
        for alias in [skill, *aliases]:
            key = _clean(alias)
            if not key:
                continue
            owner = alias_to_skill.setdefault(key, skill)
            if owner != skill:
                raise ValueError(f"alias {key!r} maps to both {owner!r} and {skill!r}")
    return alias_to_skill


class SkillMatcher:
    """Compiles a taxonomy into two regexes and extracts skills from text."""

    def __init__(self, taxonomy):
        self._alias_to_skill = _build_alias_map(taxonomy)

        strict = [a for a in self._alias_to_skill if a in STRICT_FORMS]
        normal = [a for a in self._alias_to_skill if a not in STRICT_FORMS]

        # Longest first, so "vue.js" and "asp.net" win over shorter aliases.
        normal.sort(key=len, reverse=True)
        self._patterns = []
        if normal:
            body = "|".join(_alias_regex(a) for a in normal)
            self._patterns.append(
                re.compile(_BEFORE + "(?:" + body + ")" + _AFTER, re.IGNORECASE)
            )
        if strict:
            body = "|".join(re.escape(STRICT_FORMS[a]) for a in strict)
            self._patterns.append(
                re.compile(
                    _BEFORE + _STRICT_BEFORE + "(?:" + body + ")" + _AFTER + _STRICT_AFTER
                )
            )

    def extract(self, text):
        if not isinstance(text, str) or not text.strip():
            return {"canonical_skills": [], "matched_aliases": []}

        found = set()
        for pattern in self._patterns:
            for match in pattern.finditer(text):
                found.add(_clean(match.group(0)))

        skills = {self._alias_to_skill[alias] for alias in found}
        return {
            "canonical_skills": sorted(skills),
            "matched_aliases": sorted(found),
        }


@lru_cache(maxsize=1)
def _default_matcher():
    with open(TAXONOMY_PATH, encoding="utf-8") as f:
        return SkillMatcher(json.load(f))


def extract_skills(text: str) -> dict:
    """Return unique sorted canonical skills and the aliases that matched."""
    return _default_matcher().extract(text)
