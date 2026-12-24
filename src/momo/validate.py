"""Validate a LeRobot v3 training dataset.

Usage: uv run python -m momo.validate <dataset_dir> [--joint-limit X]
"""

import argparse
import sys
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Any

import pyarrow.parquet as pq
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    ValidationError,
    create_model,
)

REQUIRED_COLUMNS = {
    "observation.state",
    "action",
    "timestamp",
    "frame_index",
    "episode_index",
}
# LeRobot's normalized joint units. Our MuJoCo datasets are in radians (and metres
# for the base), so pass a smaller limit for them.
DEFAULT_JOINT_LIMIT = 100.0
MAX_ERRORS_PER_FILE = 20


class Frame(BaseModel):
    """One row of a data parquet file."""

    model_config = ConfigDict(allow_inf_nan=False)

    observation_state: list[float] = Field(alias="observation.state")
    action: list[float]
    timestamp: float = Field(ge=0)
    frame_index: int = Field(ge=0)
    episode_index: int = Field(ge=0)


class VectorFeature(BaseModel):
    """A one-dimensional feature, e.g. shape [7] for 6 axes and a gripper."""

    shape: tuple[Annotated[int, Field(gt=0)]]


class Features(BaseModel):
    """Features we need by name. Others, such as cameras, are kept as extras."""

    model_config = ConfigDict(extra="allow")

    observation_state: VectorFeature = Field(alias="observation.state")
    action: VectorFeature


class DatasetInfo(BaseModel):
    """The parts of meta/info.json that we rely on."""

    fps: int = Field(gt=0)
    total_episodes: int = Field(gt=0)
    total_frames: int = Field(gt=0)
    features: Features


def frames_adapter(info: DatasetInfo, joint_limit: float) -> TypeAdapter[list[Frame]]:
    """Build the row schema: vector lengths come from the dataset's own metadata."""
    joint = Annotated[float, Field(ge=-joint_limit, le=joint_limit)]

    def vector(feature: VectorFeature) -> Any:
        n = feature.shape[0]
        return Annotated[list[joint], Field(min_length=n, max_length=n)]

    model = create_model(
        "DatasetFrame",
        __base__=Frame,
        observation_state=(
            vector(info.features.observation_state),
            Field(alias="observation.state"),
        ),
        action=(vector(info.features.action), ...),
    )
    return TypeAdapter(list[model])


def check_order(episodes: dict[int, list[tuple[int, float]]]) -> list[str]:
    """Frames must be numbered 0, 1, 2, ... and time must increase in an episode."""
    errors = []
    for episode, frames in sorted(episodes.items()):
        if [index for index, _ in frames] != list(range(len(frames))):
            errors.append(f"episode {episode}: frame_index is not 0, 1, 2, ...")
        times = [time for _, time in frames]
        if any(b <= a for a, b in pairwise(times)):
            errors.append(f"episode {episode}: timestamps do not increase")
    return errors


def validate_dataset(root: Path, joint_limit: float = DEFAULT_JOINT_LIMIT) -> list[str]:
    """Return a list of problems found in the dataset; empty means it is valid."""
    # 1. Metadata
    info_path = root / "meta" / "info.json"
    if not info_path.is_file():
        return [f"missing {info_path}"]
    try:
        info = DatasetInfo.model_validate_json(info_path.read_bytes())
    except ValidationError as e:
        return [f"meta/info.json: {err['loc']} {err['msg']}" for err in e.errors()]

    # 2. Data files and required columns
    files = sorted((root / "data").glob("**/*.parquet"))
    if not files:
        return ["no parquet files in data/"]

    errors: list[str] = []
    for f in files:
        missing = REQUIRED_COLUMNS - set(pq.read_schema(f).names)
        if missing:
            errors.append(f"{f.relative_to(root)}: missing columns {sorted(missing)}")
    if errors:
        return errors

    # 3. Values: NaN, None, out of range, wrong number of joints
    adapter = frames_adapter(info, joint_limit)
    n_rows = 0
    episodes: dict[int, list[tuple[int, float]]] = {}
    for f in files:
        rows = pq.read_table(f, columns=sorted(REQUIRED_COLUMNS)).to_pylist()
        n_rows += len(rows)
        for r in rows:
            if r["episode_index"] is not None:
                frame = (r["frame_index"], r["timestamp"])
                episodes.setdefault(r["episode_index"], []).append(frame)
        try:
            adapter.validate_python(rows)
        except ValidationError as e:
            name = f.relative_to(root)
            for err in e.errors()[:MAX_ERRORS_PER_FILE]:
                row, *field = err["loc"]
                where = ".".join(map(str, field))
                errors.append(f"{name}: row {row} {where}: {err['msg']}")
            hidden = e.error_count() - MAX_ERRORS_PER_FILE
            if hidden > 0:
                errors.append(f"{name}: {hidden} more error(s) not shown")

    # 4. Order of frames; skipped when values are broken, e.g. a missing timestamp
    if not errors:
        errors.extend(check_order(episodes))

    # 5. Completeness against metadata
    if n_rows != info.total_frames:
        errors.append(f"frames: {n_rows} in data, {info.total_frames} in info.json")
    if len(episodes) != info.total_episodes:
        errors.append(
            f"episodes: {len(episodes)} in data, {info.total_episodes} in info.json"
        )

    # 6. Camera videos (existence only, the content is not decoded)
    extra = info.features.model_extra or {}
    cameras = [
        k for k, v in extra.items() if isinstance(v, dict) and v.get("dtype") == "video"
    ]
    if not cameras:
        errors.append("no camera (video) features in info.json")
    for camera in cameras:
        videos = list((root / "videos" / camera).glob("**/*.mp4"))
        if not videos:
            errors.append(f"camera {camera}: no .mp4 files")
        errors.extend(
            f"{v.relative_to(root)}: empty file"
            for v in sorted(videos)
            if v.stat().st_size == 0
        )

    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate a LeRobot v3 dataset.")
    parser.add_argument("dataset_dir", type=Path)
    parser.add_argument(
        "--joint-limit",
        type=float,
        default=DEFAULT_JOINT_LIMIT,
        help="largest allowed absolute joint value, in the dataset's own units",
    )
    args = parser.parse_args()
    errors = validate_dataset(args.dataset_dir, args.joint_limit)
    for error in errors:
        print(f"ERROR {error}")
    print("INVALID" if errors else "OK")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
