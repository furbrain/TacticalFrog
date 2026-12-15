"""
Tests for the tactical_frog.aruco_pose.estimate_relative_pose_* functions using synthetic data.

A camera rig is set up with known geometry, a marker is placed in front of it at several different
positions/orientations, and the marker corners are projected into both (undistorted) cameras. The
algorithm is then asked to recover the pose of camera b in camera a's frame.

Run from the ROS2/tactical_frog directory with:  python -m pytest test
"""
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy.spatial.transform import Rotation

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tactical_frog.aruco_pose import estimate_relative_pose_cv2, estimate_relative_pose_gtsam, marker_object_corners  # noqa: E402

MARKER_SIZE = 0.10
IMAGE_SIZE = (1280, 720)
MARKER_ID = 7

# Marker frame has x right, y up, z out of the face. A camera looks along +z with y pointing down,
# so a marker squarely facing a camera is rotated 180 degrees about x relative to the camera.
FACING_CAMERA = Rotation.from_matrix(np.diag([1.0, -1.0, -1.0]))

ESTIMATORS = [estimate_relative_pose_cv2, estimate_relative_pose_gtsam]


def intrinsics(f: float, cx: float = 640.0, cy: float = 360.0) -> np.ndarray:
    return np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]])


K_A = intrinsics(900.0)
K_B = intrinsics(870.0, 645.0, 355.0)  # deliberately different to a

# Rigs: pose of camera b in camera a's frame (rotation, translation)
RIGS = {
    "side_by_side": (Rotation.identity(), np.array([0.10, 0.0, 0.0])),
    "toed_in": (Rotation.from_euler("y", -12, degrees=True), np.array([0.12, 0.0, 0.01])),
    "toed_in_and_rolled": (Rotation.from_euler("zyx", [3, -8, 2], degrees=True), np.array([0.09, 0.02, -0.01])),
    "wide_baseline": (Rotation.from_euler("y", -20, degrees=True), np.array([0.25, 0.0, 0.03])),
}

# Marker poses in camera a's frame: (position, tilt as euler "xyz" degrees about the marker facing the camera)
MARKER_POSES = [
    (np.array([0.05, 0.00, 0.60]), [10, -20, 5]),
    (np.array([0.02, -0.03, 0.75]), [-25, 15, -10]),
    (np.array([0.06, 0.04, 0.90]), [30, 30, 20]),
    (np.array([0.08, -0.02, 0.65]), [-15, -35, 0]),
    (np.array([0.04, 0.03, 0.80]), [0, 40, -25]),
    (np.array([0.07, 0.00, 0.70]), [35, -10, 15]),
    (np.array([0.03, -0.04, 1.00]), [-30, 25, 30]),
    (np.array([0.06, 0.02, 0.55]), [20, 0, -20]),
]


def project(rot_cam_marker: Rotation, t_cam_marker: np.ndarray, k: np.ndarray) -> np.ndarray:
    """Project the marker's corners into a camera. Returns 4x2 pixel coordinates"""
    pts = rot_cam_marker.apply(marker_object_corners(MARKER_SIZE)) + t_cam_marker
    assert np.all(pts[:, 2] > 0), "marker corner behind camera"
    uvw = pts @ k.T
    uv = uvw[:, :2] / uvw[:, 2:3]
    assert np.all(uv >= 0) and np.all(uv[:, 0] < IMAGE_SIZE[0]) and np.all(uv[:, 1] < IMAGE_SIZE[1]), \
        "marker not fully inside image"
    # The marker must be facing the camera for it to be visible
    normal = rot_cam_marker.apply([0, 0, 1])
    assert np.dot(normal, pts.mean(axis=0)) < 0, "marker facing away from camera"
    return uv


def make_scenario(rig: str, noise_px: float = 0.0, seed: int = 0):
    """
    Build detections for each marker pose as seen from both cameras.
    :return: detections_a, detections_b, true rotation (b in a), true translation (b in a)
    """
    rng = np.random.default_rng(seed)
    rot_ab, t_ab = RIGS[rig]  # pose of b in a: X_a = R X_b + t
    rot_ba = rot_ab.inv()
    t_ba = -rot_ba.apply(t_ab)

    det_a, det_b = [], []
    for position, tilt in MARKER_POSES:
        rot_a_marker = Rotation.from_euler("xyz", tilt, degrees=True) * FACING_CAMERA
        # marker pose in camera b's frame
        rot_b_marker = rot_ba * rot_a_marker
        t_b_marker = rot_ba.apply(position) + t_ba
        uv_a = project(rot_a_marker, position, K_A)
        uv_b = project(rot_b_marker, t_b_marker, K_B)
        if noise_px:
            uv_a = uv_a + rng.normal(0, noise_px, uv_a.shape)
            uv_b = uv_b + rng.normal(0, noise_px, uv_b.shape)
        det_a.append({MARKER_ID: uv_a})
        det_b.append({MARKER_ID: uv_b})
    return det_a, det_b, rot_ab, t_ab


def rotation_error_deg(r_est: np.ndarray, r_true: Rotation) -> float:
    return np.degrees((Rotation.from_matrix(r_est) * r_true.inv()).magnitude())


@pytest.mark.parametrize("estimator", ESTIMATORS, ids=lambda f: f.__name__)
@pytest.mark.parametrize("rig", list(RIGS))
def test_recovers_rig_pose_without_noise(estimator, rig):
    det_a, det_b, rot_true, t_true = make_scenario(rig)
    r_est, t_est = estimator(det_a, det_b, K_A, K_B, MARKER_SIZE)
    assert rotation_error_deg(np.asarray(r_est), rot_true) < 0.05
    assert np.linalg.norm(np.asarray(t_est).reshape(3) - t_true) < 0.0005


@pytest.mark.parametrize("estimator", ESTIMATORS, ids=lambda f: f.__name__)
@pytest.mark.parametrize("rig", list(RIGS))
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_recovers_rig_pose_with_pixel_noise(estimator, rig, seed):
    det_a, det_b, rot_true, t_true = make_scenario(rig, noise_px=0.3, seed=seed)
    r_est, t_est = estimator(det_a, det_b, K_A, K_B, MARKER_SIZE)
    assert rotation_error_deg(np.asarray(r_est), rot_true) < 2.0
    assert np.linalg.norm(np.asarray(t_est).reshape(3) - t_true) < 0.01


@pytest.mark.parametrize("estimator", ESTIMATORS, ids=lambda f: f.__name__)
def test_single_frame_pair_is_enough_without_noise(estimator):
    det_a, det_b, rot_true, t_true = make_scenario("toed_in")
    r_est, t_est = estimator(det_a[:1], det_b[:1], K_A, K_B, MARKER_SIZE)
    assert rotation_error_deg(np.asarray(r_est), rot_true) < 0.05
    assert np.linalg.norm(np.asarray(t_est).reshape(3) - t_true) < 0.0005


@pytest.mark.parametrize("estimator", ESTIMATORS, ids=lambda f: f.__name__)
def test_result_is_a_valid_rotation(estimator):
    det_a, det_b, _, _ = make_scenario("toed_in_and_rolled", noise_px=0.3)
    r_est, t_est = estimator(det_a, det_b, K_A, K_B, MARKER_SIZE)
    r_est = np.asarray(r_est)
    assert r_est.shape == (3, 3)
    assert np.allclose(r_est @ r_est.T, np.eye(3), atol=1e-6)
    assert np.linalg.det(r_est) == pytest.approx(1.0, abs=1e-6)
    assert np.asarray(t_est).reshape(-1).shape == (3,)

