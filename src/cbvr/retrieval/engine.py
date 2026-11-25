"""Leakage-free exact retrieval over six independently stored feature groups."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Final, Protocol

import numpy as np

from cbvr.features.combined import CombinedFeatures, GROUPS, observation_summary
from .catalog import Catalog, GroupMatrix, canonical_id


MIN_OBSERVATIONS: Final[int] = 25
MIN_OBSERVATION_RATIO: Final[float] = 0.5
MIN_ACTIVE_FRACTION: Final[float] = 0.5
MIN_COMMON_FRACTION: Final[float] = 0.5
MIN_SUPPORT: Final[float] = 0.7
MOTION_GROUPS: Final[frozenset[str]] = frozenset("abcd")
# Fixed semantic profile studied in exploratory weighted-similarity experiments.
# Cross-person folds are not an untouched final test after profile comparison.
SEMANTIC_WEIGHTS: Final[dict[str, float]] = {
    "a": 0.16,
    "b": 0.32,
    "c": 0.16,
    "d": 0.24,
    "e": 0.04,
    "f": 0.08,
}


@dataclass(frozen=True, slots=True)
class GroupProfile:
    mean: np.ndarray
    scale: np.ndarray
    active: np.ndarray
    distance_scale: float

    def to_dict(self) -> dict[str, object]:
        return {
            "mean": self.mean.tolist(),
            "scale": self.scale.tolist(),
            "active": self.active.tolist(),
            "distance_scale": self.distance_scale,
        }

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> "GroupProfile":
        return cls(
            mean=np.asarray(value["mean"], dtype=np.float64),
            scale=np.asarray(value["scale"], dtype=np.float64),
            active=np.asarray(value["active"], dtype=bool),
            distance_scale=float(value["distance_scale"]),
        )


@dataclass(frozen=True, slots=True)
class SearchProfile:
    groups: dict[str, GroupProfile]
    weights: dict[str, float]
    thresholds: dict[str, float | int]
    calibration_seed: int

    def to_dict(self) -> dict[str, object]:
        return {
            "version": "semantic-exact-v1",
            "groups": {group: profile.to_dict() for group, profile in self.groups.items()},
            "weights": self.weights,
            "thresholds": self.thresholds,
            "calibration_seed": self.calibration_seed,
            "fit_uses_labels": False,
        }

    @classmethod
    def from_dict(cls, value: dict[str, object]) -> "SearchProfile":
        groups = {
            group: GroupProfile.from_dict(value["groups"][group])
            for group in GROUPS
        }
        return cls(
            groups=groups,
            weights={group: float(value["weights"][group]) for group in GROUPS},
            thresholds=dict(value["thresholds"]),
            calibration_seed=int(value["calibration_seed"]),
        )


def _basic_usable(matrix: GroupMatrix, active: np.ndarray) -> np.ndarray:
    needed = int(np.ceil(MIN_ACTIVE_FRACTION * int(active.sum())))
    return (
        (matrix.counts >= MIN_OBSERVATIONS)
        & (matrix.ratios >= MIN_OBSERVATION_RATIO)
        & (matrix.valid[:, active].sum(axis=1) >= needed)
    )


def _fit_group(matrix: GroupMatrix, rng: np.random.Generator) -> GroupProfile:
    basic = (matrix.counts >= MIN_OBSERVATIONS) & (matrix.ratios >= MIN_OBSERVATION_RATIO)
    fit_mask = matrix.valid & basic[:, None]
    count = fit_mask.sum(axis=0)
    mean = np.divide(
        (matrix.vectors * fit_mask).sum(axis=0),
        count,
        out=np.zeros(matrix.vectors.shape[1], dtype=np.float64),
        where=count > 0,
    )
    variance = np.divide(
        (((matrix.vectors - mean) ** 2) * fit_mask).sum(axis=0),
        count,
        out=np.zeros(matrix.vectors.shape[1], dtype=np.float64),
        where=count > 0,
    )
    scale = np.sqrt(variance)
    active = (count >= 2) & (scale > 1e-8)
    if not np.any(active):
        raise ValueError("No non-constant, sufficiently observed dimensions")

    usable = np.flatnonzero(_basic_usable(matrix, active))
    if usable.size < 2:
        raise ValueError("Too few usable videos to calibrate group distance")
    pair_count = min(4096, usable.size * (usable.size - 1))
    left = rng.choice(usable, pair_count, replace=True)
    right = rng.choice(usable, pair_count, replace=True)
    different = left != right
    left, right = left[different], right[different]
    common = matrix.valid[left][:, active] & matrix.valid[right][:, active]
    common_count = common.sum(axis=1)
    allowed = common_count >= np.ceil(MIN_COMMON_FRACTION * active.sum())
    z = np.zeros_like(matrix.vectors)
    z[:, active] = (matrix.vectors[:, active] - mean[active]) / scale[active]
    squared = (((z[left][:, active] - z[right][:, active]) ** 2) * common).sum(axis=1)
    selected_counts = common_count[allowed]
    distances = np.sqrt(
        np.divide(
            squared[allowed],
            selected_counts,
            out=np.full(selected_counts.shape, np.nan, dtype=np.float64),
            where=selected_counts > 0,
        )
    )
    distance_scale = float(np.median(distances[np.isfinite(distances)]))
    if not np.isfinite(distance_scale) or distance_scale <= 1e-12:
        raise ValueError("Could not calibrate a positive group distance scale")
    return GroupProfile(mean=mean, scale=scale, active=active, distance_scale=distance_scale)


def fit_search_profile(catalog: Catalog, seed: int = 20261125) -> SearchProfile:
    """Fit normalization and distance calibration using pixels-derived values only."""

    rng = np.random.default_rng(seed)
    profiles = {group: _fit_group(catalog.groups[group], rng) for group in GROUPS}
    return SearchProfile(
        groups=profiles,
        weights=dict(SEMANTIC_WEIGHTS),
        thresholds={
            "min_observations": MIN_OBSERVATIONS,
            "min_observation_ratio": MIN_OBSERVATION_RATIO,
            "min_active_fraction": MIN_ACTIVE_FRACTION,
            "min_common_fraction": MIN_COMMON_FRACTION,
            "min_support": MIN_SUPPORT,
        },
        calibration_seed=seed,
    )


@dataclass(frozen=True, slots=True)
class QueryGroup:
    vector: np.ndarray
    valid: np.ndarray
    count: int
    ratio: float


@dataclass(frozen=True, slots=True)
class CandidateSelection:
    """Catalog positions returned by a coarse candidate index."""

    positions: np.ndarray
    per_group_counts: dict[str, int]
    elapsed_ms: float
    requested_per_group: int


class CandidateProvider(Protocol):
    def select(
        self,
        query: dict[str, QueryGroup],
        query_groups: tuple[str, ...],
        *,
        exclude_id: str | None,
    ) -> CandidateSelection: ...


class CandidateRetrievalError(RuntimeError):
    """A recoverable coarse-index failure that should fall back to exact."""


def derived_group_vector(query: QueryGroup, profile: GroupProfile) -> np.ndarray:
    """Create a fixed ANN vector; exact ranking still uses the original mask.

    Missing and inactive coordinates are zero only in this rebuildable coarse
    representation. They are never written back to the authoritative A--F row.
    """

    selected = profile.active & query.valid
    result = np.zeros(query.vector.shape, dtype=np.float32)
    result[selected] = (
        (query.vector[selected] - profile.mean[selected]) / profile.scale[selected]
    ).astype(np.float32)
    return result


def query_from_combined(features: CombinedFeatures) -> dict[str, QueryGroup]:
    groups = {}
    for group, record in features.groups.items():
        count, ratio = observation_summary(group, record.quality)
        groups[group] = QueryGroup(record.vector, record.valid, count, ratio)
    return groups


class SearchEngine:
    """Exact in-memory ranker; IDs are used only for lookup and self-exclusion."""

    def __init__(self, catalog: Catalog, profile: SearchProfile):
        self.catalog = catalog
        self.profile = profile
        self.index = {canonical_id(value): index for index, value in enumerate(catalog.video_ids)}
        self._z: dict[str, np.ndarray] = {}
        self._usable: dict[str, np.ndarray] = {}
        self._active_z: dict[str, np.ndarray] = {}
        self._active_masks: dict[str, np.ndarray] = {}
        for group in GROUPS:
            source = catalog.groups[group]
            fitted = profile.groups[group]
            z = np.zeros_like(source.vectors)
            z[:, fitted.active] = (
                source.vectors[:, fitted.active] - fitted.mean[fitted.active]
            ) / fitted.scale[fitted.active]
            self._z[group] = z
            self._usable[group] = _basic_usable(source, fitted.active)
            # Prepare contiguous active columns once, not once per query.
            self._active_z[group] = np.ascontiguousarray(z[:, fitted.active])
            self._active_masks[group] = np.ascontiguousarray(source.valid[:, fitted.active])

    def catalog_query(self, video_id: str) -> dict[str, QueryGroup]:
        position = self.index.get(canonical_id(video_id))
        if position is None:
            raise KeyError(video_id)
        return {
            group: QueryGroup(
                vector=self.catalog.groups[group].vectors[position],
                valid=self.catalog.groups[group].valid[position],
                count=int(self.catalog.groups[group].counts[position]),
                ratio=float(self.catalog.groups[group].ratios[position]),
            )
            for group in GROUPS
        }

    def query_group_usable(self, group: str, query: QueryGroup) -> bool:
        """Use the same quality gate for ranking and its UI explanation."""
        active = self.profile.groups[group].active
        return bool(
            query.count >= MIN_OBSERVATIONS
            and query.ratio >= MIN_OBSERVATION_RATIO
            and int(query.valid[active].sum()) >= np.ceil(MIN_ACTIVE_FRACTION * active.sum())
        )

    def search(
        self,
        query: dict[str, QueryGroup],
        *,
        k: int = 5,
        exclude_id: str | None = None,
        candidate_positions: np.ndarray | None = None,
    ) -> dict[str, object]:
        started = perf_counter()
        if not 1 <= k <= 50:
            raise ValueError("k must be between 1 and 50")
        catalog_count = len(self.catalog.video_ids)
        exact_scan = candidate_positions is None
        if exact_scan:
            positions = None
            count = catalog_count
        else:
            positions = np.asarray(candidate_positions, dtype=np.int64)
            if positions.ndim != 1 or np.any((positions < 0) | (positions >= catalog_count)):
                raise ValueError("candidate_positions must be valid catalog positions")
            # Catalog order supplies deterministic tie handling after ANN union.
            positions = np.unique(positions)
            count = int(positions.size)
        group_distances: dict[str, np.ndarray] = {}
        common_fractions: dict[str, np.ndarray] = {}
        query_groups: list[str] = []

        for group in GROUPS:
            q = query[group]
            fitted = self.profile.groups[group]
            active = fitted.active
            if not self.query_group_usable(group, q):
                continue
            query_groups.append(group)
            stored_masks = (
                self._active_masks[group]
                if exact_scan else self._active_masks[group][positions]
            )
            stored_z = self._active_z[group] if exact_scan else self._active_z[group][positions]
            stored_usable = self._usable[group] if exact_scan else self._usable[group][positions]
            common = stored_masks & q.valid[active]
            common_count = common.sum(axis=1)
            usable = stored_usable.copy()
            usable &= common_count >= np.ceil(MIN_COMMON_FRACTION * active.sum())
            qz = (q.vector[active] - fitted.mean[active]) / fitted.scale[active]
            squared = (((stored_z - qz) ** 2) * common).sum(axis=1)
            distance = np.full(count, np.nan, dtype=np.float64)
            distance[usable] = np.sqrt(squared[usable] / common_count[usable])
            group_distances[group] = distance
            denominator = max(1, int(q.valid[active].sum()))
            common_fractions[group] = common_count / denominator

        if len(query_groups) < 2 or not (set(query_groups) & MOTION_GROUPS):
            elapsed_ms = (perf_counter() - started) * 1000
            return {
                "reason": "insufficient_features",
                "mode": "quality_gated_exact",
                "query_groups": query_groups,
                "eligible_candidates": 0,
                "results": [],
                "ranking_ms": elapsed_ms,
                "catalog_candidates": catalog_count,
                "reranked_candidates": count,
                "retrieval_trace": {
                    "strategy": "exact" if candidate_positions is None else "candidate_rerank",
                    "catalog_size": catalog_count,
                    "candidate_union": count,
                    "reranked_candidates": count,
                    "candidate_ms": 0.0,
                    "rerank_ms": elapsed_ms,
                    "fallback_reason": None,
                },
            }

        total_query_weight = sum(self.profile.weights[group] for group in query_groups)
        weighted_similarity = np.zeros(count, dtype=np.float64)
        compared_weight = np.zeros(count, dtype=np.float64)
        support_weight = np.zeros(count, dtype=np.float64)
        compared_groups = np.zeros(count, dtype=np.int16)
        motion_compared = np.zeros(count, dtype=bool)
        for group in query_groups:
            distance = group_distances[group]
            valid = np.isfinite(distance)
            weight = self.profile.weights[group]
            similarity = np.zeros(count, dtype=np.float64)
            similarity[valid] = np.exp2(
                -distance[valid] / self.profile.groups[group].distance_scale
            )
            weighted_similarity[valid] += weight * similarity[valid]
            compared_weight[valid] += weight
            support_weight[valid] += weight * common_fractions[group][valid]
            compared_groups[valid] += 1
            if group in MOTION_GROUPS:
                motion_compared |= valid

        support = support_weight / total_query_weight
        partial = (
            (compared_groups >= 2)
            & motion_compared
            & (support >= MIN_SUPPORT)
            & (compared_weight > 0)
        )
        if exclude_id is not None and canonical_id(exclude_id) in self.index:
            excluded_position = self.index[canonical_id(exclude_id)]
            if exact_scan:
                partial[excluded_position] = False
            else:
                partial[positions == excluded_position] = False
        # Eligibility must not depend on requested K. Every result passes support.
        eligible = partial
        mode = "quality_gated_exact"
        score = np.divide(
            weighted_similarity,
            compared_weight,
            out=np.full(count, -np.inf),
            where=eligible & (compared_weight > 0),
        )
        order = np.argsort(-score, kind="stable")[:k]
        order = order[np.isfinite(score[order])]
        results = []
        for local_position in order:
            position = int(local_position if exact_scan else positions[local_position])
            used = [group for group in query_groups
                    if np.isfinite(group_distances[group][local_position])]
            results.append(
                {
                    "video_id": self.catalog.video_ids[position],
                    "similarity": float(score[local_position]),
                    "support": float(support[local_position]),
                    "groups": used,
                    "group_distances": {
                        group: float(group_distances[group][local_position]) for group in used
                    },
                    "group_similarities": {
                        group: float(
                            np.exp2(
                                -group_distances[group][local_position]
                                / self.profile.groups[group].distance_scale
                            )
                        )
                        for group in used
                    },
                    "common_dimension_fraction": {
                        group: float(common_fractions[group][local_position]) for group in used
                    },
                    "weighted_contributions": {
                        group: float(self.profile.weights[group] / compared_weight[local_position]
                                     * np.exp2(-group_distances[group][local_position]
                                               / self.profile.groups[group].distance_scale))
                        for group in used
                    },
                }
            )
        return {
            "reason": "ok" if results else "no_eligible_candidates",
            "mode": mode,
            "query_groups": query_groups,
            "eligible_candidates": int(eligible.sum()),
            "results": results,
            "ranking_ms": (perf_counter() - started) * 1000,
            "catalog_candidates": catalog_count - int(
                exclude_id is not None and canonical_id(exclude_id) in self.index
            ),
            "reranked_candidates": count,
            "retrieval_trace": {
                "strategy": "exact" if candidate_positions is None else "candidate_rerank",
                "catalog_size": catalog_count,
                "candidate_union": count,
                "reranked_candidates": count,
                "candidate_ms": 0.0,
                "rerank_ms": (perf_counter() - started) * 1000,
                "fallback_reason": None,
            },
        }


class HybridSearchEngine(SearchEngine):
    """Coarse ANN candidate retrieval followed by the unchanged exact scorer."""

    def __init__(self, catalog: Catalog, profile: SearchProfile, provider: CandidateProvider):
        super().__init__(catalog, profile)
        self.provider = provider

    def search(
        self,
        query: dict[str, QueryGroup],
        *,
        k: int = 5,
        exclude_id: str | None = None,
        candidate_positions: np.ndarray | None = None,
    ) -> dict[str, object]:
        if candidate_positions is not None:
            return super().search(
                query, k=k, exclude_id=exclude_id, candidate_positions=candidate_positions
            )
        started = perf_counter()
        query_groups = tuple(group for group in GROUPS if self.query_group_usable(group, query[group]))
        if len(query_groups) < 2 or not (set(query_groups) & MOTION_GROUPS):
            return super().search(query, k=k, exclude_id=exclude_id)
        try:
            selection = self.provider.select(
                query, query_groups, exclude_id=exclude_id
            )
            if selection.positions.size < k:
                raise CandidateRetrievalError(
                    "candidate index returned fewer positions than requested Top-K"
                )
            result = super().search(
                query,
                k=k,
                exclude_id=exclude_id,
                candidate_positions=selection.positions,
            )
            if len(result["results"]) < k:
                raise CandidateRetrievalError(
                    "candidate rerank produced fewer eligible results than Top-K"
                )
            total_ms = (perf_counter() - started) * 1000
            rerank_ms = float(result["ranking_ms"])
            result["mode"] = "hnsw_rerank"
            result["ranking_ms"] = total_ms
            result["retrieval_trace"] = {
                "strategy": "hnsw_rerank",
                "catalog_size": len(self.catalog.video_ids),
                "query_groups": list(query_groups),
                "requested_per_group": selection.requested_per_group,
                "per_group_candidates": selection.per_group_counts,
                "candidate_union": int(selection.positions.size),
                "reranked_candidates": int(selection.positions.size),
                "candidate_ms": selection.elapsed_ms,
                "rerank_ms": rerank_ms,
                "total_ms": total_ms,
                "fallback_reason": None,
            }
            return result
        except CandidateRetrievalError as error:
            # Availability and exactness are more important than ANN acceleration.
            result = super().search(query, k=k, exclude_id=exclude_id)
            result["mode"] = "quality_gated_exact_fallback"
            result["ranking_ms"] = (perf_counter() - started) * 1000
            result["retrieval_trace"]["strategy"] = "exact_fallback"
            result["retrieval_trace"]["fallback_reason"] = str(error)
            result["retrieval_trace"]["total_ms"] = result["ranking_ms"]
            return result
