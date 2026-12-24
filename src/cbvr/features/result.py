"""Quy ước chung để kiểm tra và xuất kết quả của một nhóm đặc trưng."""

from dataclasses import asdict, dataclass
from typing import ClassVar

import numpy as np


@dataclass(frozen=True, slots=True)
class FeatureResult:
    vector: np.ndarray
    quality: object
    group: ClassVar[str]
    names: ClassVar[tuple[str, ...]]

    def __post_init__(self) -> None:
        vector = np.asarray(self.vector)
        expected = (len(self.names),)
        if vector.shape != expected:
            raise ValueError(f"feature {self.group} vector must have shape {expected}")
        if not np.all(np.isfinite(vector)):
            raise ValueError(f"feature {self.group} vector must contain finite values")

    def named_values(self) -> dict[str, float]:
        return dict(zip(self.names, map(float, self.vector), strict=True))

    def to_dict(self) -> dict[str, object]:
        return {
            "group": self.group,
            "dimension": len(self.names),
            "vector": [float(value) for value in self.vector],
            "named_values": self.named_values(),
            "quality": asdict(self.quality),
        }
