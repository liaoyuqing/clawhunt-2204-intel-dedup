"""Tracking-parameter configuration.

The blacklist has two halves: an exact-name set and a prefix tuple.  Both are
compared case-insensitively, so UTM_Source and utm_source behave the same.
Callers can extend the defaults without editing them via
TrackingParams.with_extra.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet, Iterable, Tuple

DEFAULT_EXACT_PARAMS: FrozenSet[str] = frozenset(
    {
        "spm",
        "from",
        "share",
        "timestamp",
        "fbclid",
        "gclid",
        "yclid",
        "msclkid",
        "mc_cid",
        "mc_eid",
        "_hsenc",
        "_hsmi",
        "igshid",
        "ref",
        "ref_src",
        "ref_url",
        "share_token",
        "share_source",
        "wt.mc_id",
        "vero_id",
        "oly_anon_id",
        "oly_enc_id",
    }
)

DEFAULT_PREFIXES: Tuple[str, ...] = ("utm_",)


@dataclass(frozen=True)
class TrackingParams:
    """Immutable tracking-parameter rule set."""

    exact: FrozenSet[str] = DEFAULT_EXACT_PARAMS
    prefixes: Tuple[str, ...] = DEFAULT_PREFIXES

    def __post_init__(self) -> None:
        object.__setattr__(self, "exact", frozenset(str(p).lower() for p in self.exact))
        object.__setattr__(
            self, "prefixes", tuple(str(p).lower() for p in self.prefixes)
        )

    def is_tracking(self, name: str) -> bool:
        key = name.lower()
        return key in self.exact or any(key.startswith(p) for p in self.prefixes)

    @classmethod
    def with_extra(
        cls, exact: Iterable[str] = (), prefixes: Iterable[str] = ()
    ) -> "TrackingParams":
        """Return a rule set that adds names/prefixes to the defaults."""
        return cls(
            exact=DEFAULT_EXACT_PARAMS | frozenset(exact),
            prefixes=DEFAULT_PREFIXES + tuple(prefixes),
        )


DEFAULT_TRACKING = TrackingParams()
