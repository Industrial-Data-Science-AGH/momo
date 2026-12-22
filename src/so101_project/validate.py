"""Validate a LeRobot v3 training dataset.

Usage: uv run python -m so101_project.validate <dataset_dir>
"""

import argparse
import sys
from pathlib import Path
from typing import Annotated, Any

import pyarrow.parquet as pq
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

REQUIRED_COLUMNS = {
    "observation.state",
    "action",
    "timestamp",
    "frame_index",
    "episode_index",
}
N_JOINTS = 6
# LeRobot's normalized joint units. Datasets recorded in degrees need other limits.
JOINT_MIN, JOINT_MAX = -100.0, 100.0
MAX_ERRORS_PER_FILE = 20

Joint = Annotated[float, Field(ge=JOINT_MIN, le=JOINT_MAX)]
JointVec = Annotated[list[Joint], Field(min_length=N_JOINTS, max_length=N_JOINTS)]


class Frame(BaseModel):
    """One row of a data parquet file."""

    model_config = ConfigDict(allow_inf_nan=False)

    observation_state: JointVec = Field(alias="observation.state")
    action: JointVec
    timestamp: float = Field(ge=0)
    frame_index: int = Field(ge=0)
    episode_index: int = Field(ge=0)


class DatasetInfo(BaseModel):
    """The parts of meta/info.json that we rely on."""

    fps: int = Field(gt=0)
    total_episodes: int = Field(gt=0)
    total_frames: int = Field(gt=0)
    features: dict[str, dict[str, Any]]


FRAMES = TypeAdapter(list[Frame])


def validate_dataset(root: Path) -> list[str]:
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
    n_rows = 0
    episodes: set[int] = set()
    for f in files:
        rows = pq.read_table(f, columns=sorted(REQUIRED_COLUMNS)).to_pylist()
        n_rows += len(rows)
        episodes.update(
            r["episode_index"] for r in rows if r["episode_index"] is not None
        )
        try:
            FRAMES.validate_python(rows)
        except ValidationError as e:
            name = f.relative_to(root)
            for err in e.errors()[:MAX_ERRORS_PER_FILE]:
                row, *field = err["loc"]
                where = ".".join(map(str, field))
                errors.append(f"{name}: row {row} {where}: {err['msg']}")
            hidden = e.error_count() - MAX_ERRORS_PER_FILE
            if hidden > 0:
                errors.append(f"{name}: {hidden} more error(s) not shown")

    # 4. Completeness against metadata
    if n_rows != info.total_frames:
        errors.append(f"frames: {n_rows} in data, {info.total_frames} in info.json")
    if len(episodes) != info.total_episodes:
        errors.append(
            f"episodes: {len(episodes)} in data, {info.total_episodes} in info.json"
        )

    # 5. Camera videos (existence only, the content is not decoded)
    cameras = [k for k, v in info.features.items() if v.get("dtype") == "video"]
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
    errors = validate_dataset(parser.parse_args().dataset_dir)
    for error in errors:
        print(f"ERROR {error}")
    print("INVALID" if errors else "OK")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
