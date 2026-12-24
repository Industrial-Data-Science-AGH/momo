import json
import math
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from momo.validate import validate_dataset

CAMERA = "observation.images.up"


def frame(i: int, **overrides: Any) -> dict[str, Any]:
    """A valid frame, with selected columns overridden."""
    return {
        "observation.state": [0.0] * 6,
        "action": [0.0] * 6,
        "timestamp": i / 30,
        "frame_index": i,
        "episode_index": 0,
    } | overrides


def make_dataset(
    root: Path,
    rows: list[dict[str, Any]],
    video: bytes | None = b"fake",
    n_joints: int = 6,
    **info_overrides: Any,
) -> Path:
    """Write a minimal dataset in the LeRobot v3 layout."""
    info = {
        "fps": 30,
        "total_episodes": 1,
        "total_frames": len(rows),
        "features": {
            "observation.state": {"dtype": "float32", "shape": [n_joints]},
            "action": {"dtype": "float32", "shape": [n_joints]},
            CAMERA: {"dtype": "video"},
        },
    } | info_overrides
    (root / "meta").mkdir()
    (root / "meta" / "info.json").write_text(json.dumps(info))

    data_dir = root / "data" / "chunk-000"
    data_dir.mkdir(parents=True)
    pq.write_table(pa.Table.from_pylist(rows), data_dir / "file-000.parquet")

    if video is not None:
        video_dir = root / "videos" / CAMERA / "chunk-000"
        video_dir.mkdir(parents=True)
        (video_dir / "file-000.mp4").write_bytes(video)
    return root


def test_valid_dataset(tmp_path: Path) -> None:
    assert validate_dataset(make_dataset(tmp_path, [frame(0), frame(1)])) == []


@pytest.mark.parametrize("n_joints", [7, 10], ids=["arm_gripper", "arm_gripper_base"])
def test_joint_count_comes_from_metadata(tmp_path: Path, n_joints: int) -> None:
    vectors = {"observation.state": [0.0] * n_joints, "action": [0.0] * n_joints}
    root = make_dataset(tmp_path, [frame(0, **vectors)], n_joints=n_joints)
    assert validate_dataset(root) == []


def test_joint_limit(tmp_path: Path) -> None:
    root = make_dataset(tmp_path, [frame(0, action=[0.0] * 5 + [50.0])])
    assert validate_dataset(root) == []
    errors = validate_dataset(root, joint_limit=3.2)
    assert len(errors) == 1
    assert "row 0 action.5: " in errors[0]


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"frame_index": 0}, "episode 0: frame_index is not 0, 1, 2, ..."),
        ({"timestamp": 0.0}, "episode 0: timestamps do not increase"),
    ],
    ids=["repeated_index", "time_stands_still"],
)
def test_frame_order(tmp_path: Path, overrides: dict[str, Any], expected: str) -> None:
    root = make_dataset(tmp_path, [frame(0), frame(1, **overrides)])
    assert validate_dataset(root) == [expected]


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({"action": [0.0, 0.0, math.nan, 0.0, 0.0, 0.0]}, "row 1 action.2: "),
        ({"action": [0.0, 0.0, 0.0, 0.0, 0.0, 500.0]}, "row 1 action.5: "),
        ({"observation.state": [0.0] * 5}, "row 1 observation.state: "),
        ({"timestamp": None}, "row 1 timestamp: "),
    ],
    ids=["nan", "out_of_range", "wrong_joint_count", "none"],
)
def test_bad_value(tmp_path: Path, overrides: dict[str, Any], expected: str) -> None:
    root = make_dataset(tmp_path, [frame(0), frame(1, **overrides)])
    errors = validate_dataset(root)
    assert len(errors) == 1
    assert expected in errors[0]


def test_missing_column(tmp_path: Path) -> None:
    row = frame(0)
    del row["action"]
    errors = validate_dataset(make_dataset(tmp_path, [row]))
    assert len(errors) == 1
    assert "missing columns ['action']" in errors[0]


def test_missing_metadata(tmp_path: Path) -> None:
    errors = validate_dataset(tmp_path)
    assert len(errors) == 1
    assert "info.json" in errors[0]


def test_counts_must_match_metadata(tmp_path: Path) -> None:
    root = make_dataset(tmp_path, [frame(0)], total_frames=5, total_episodes=2)
    assert validate_dataset(root) == [
        "frames: 1 in data, 5 in info.json",
        "episodes: 1 in data, 2 in info.json",
    ]


@pytest.mark.parametrize(
    ("video", "expected"), [(None, "no .mp4 files"), (b"", "empty file")]
)
def test_bad_video(tmp_path: Path, video: bytes | None, expected: str) -> None:
    errors = validate_dataset(make_dataset(tmp_path, [frame(0)], video=video))
    assert len(errors) == 1
    assert expected in errors[0]
