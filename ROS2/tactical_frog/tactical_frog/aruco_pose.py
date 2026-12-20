"""
ROS-free maths for working out the pose relationship between two cameras from ArUco marker detections.
Kept separate from the node so it can be unit tested without a ROS environment.
"""
from typing import Dict, List, Tuple

import cv2
import gtsam
import numpy as np
from scipy.spatial.transform import Rotation

# Detections for one camera in one frame: marker id -> 4x2 array of corner pixel coordinates
# (top-left, top-right, bottom-right, bottom-left, as returned by the ArUco detector)
Detections = Dict[int, np.ndarray]


def marker_object_corners(marker_size: float) -> np.ndarray:
    """
    Corners of a single marker in its own frame (4x3), in the order returned by the ArUco detector.
    The marker is centred on the origin with z=0; x is right, y is up and z points out of the marker face.
    """
    h = marker_size / 2
    return np.array([[-h, h, 0],
                     [h, h, 0],
                     [h, -h, 0],
                     [-h, -h, 0]], dtype=np.float64)


def estimate_relative_pose_cv2(detections_a: List[Detections], detections_b: List[Detections],
                           k_a: np.ndarray, k_b: np.ndarray,
                           marker_size: float) -> Tuple[np.ndarray, np.ndarray]:
    """
    Estimate the pose of camera b relative to camera a.

    :param detections_a: One entry per frame pair: marker id -> 4x2 pixel corners as seen by camera a
    :param detections_b: As above for camera b. Entry i holds the same marker ids as entry i of detections_a
    :param k_a: 3x3 intrinsics of camera a. Images are assumed to be already undistorted
    :param k_b: 3x3 intrinsics of camera b
    :param marker_size: Side length of the markers in metres
    :return: (R, t) such that a point expressed in camera b's frame, X_b, is expressed in camera a's
      frame as X_a = R @ X_b + t. i.e. the pose of camera b in camera a's frame.
      R is 3x3, t has shape (3,)
    """
    obj = marker_object_corners(marker_size).astype(np.float32).reshape(-1, 1, 3)
    objects, img_a, img_b = [], [], []
    for det_a, det_b in zip(detections_a, detections_b):
        for marker_id in det_a.keys() & det_b.keys():
            objects.append(obj)
            img_a.append(np.asarray(det_a[marker_id], dtype=np.float32).reshape(-1, 1, 2))
            img_b.append(np.asarray(det_b[marker_id], dtype=np.float32).reshape(-1, 1, 2))
    # Returns retval, K1, D1, K2, D2, R, T, E, F. R, T map points from a to b: X_b = R X_a + T
    result = cv2.stereoCalibrate(objects, img_a, img_b, k_a, None, k_b, None, (1280, 720),
                                 flags=cv2.CALIB_FIX_INTRINSIC)
    r_ba, t_ba = result[5], result[6].reshape(3)
    # invert to get the pose of b in a: X_a = R X_b + t
    return r_ba.T, -r_ba.T @ t_ba


def _pose3_from_rt(r: np.ndarray, t: np.ndarray) -> gtsam.Pose3:
    return gtsam.Pose3(gtsam.Rot3(np.asarray(r, dtype=np.float64)), gtsam.Point3(*np.asarray(t, dtype=np.float64).reshape(3)))


def _reprojection_residual(cam_pose: gtsam.Pose3, corners_marker: np.ndarray, k: np.ndarray,
                           pixels: np.ndarray) -> np.ndarray:
    """Predicted minus measured pixel positions (flattened, 8 values) of the marker corners."""
    res = np.empty(2 * len(corners_marker))
    for n, corner in enumerate(corners_marker):
        p_cam = cam_pose.transformTo(corner)  # corner is in the marker frame, which is the "world" here
        res[2 * n] = k[0, 0] * p_cam[0] / p_cam[2] + k[0, 2] - pixels[n, 0]
        res[2 * n + 1] = k[1, 1] * p_cam[1] / p_cam[2] + k[1, 2] - pixels[n, 1]
    return res


def _numerical_jacobians(func, poses: List[gtsam.Pose3], eps: float = 1e-6) -> List[np.ndarray]:
    """Central-difference Jacobians of func(*poses) w.r.t. each pose's 6D tangent space (retract)"""
    jacs = []
    for idx, pose in enumerate(poses):
        cols = []
        for k in range(6):
            delta = np.zeros(6)
            delta[k] = eps
            plus = list(poses)
            minus = list(poses)
            plus[idx] = pose.retract(delta)
            minus[idx] = pose.retract(-delta)
            cols.append((func(*plus) - func(*minus)) / (2 * eps))
        jacs.append(np.column_stack(cols))
    return jacs


def estimate_relative_pose_gtsam(detections_a: List[Detections], detections_b: List[Detections],
                           k_a: np.ndarray, k_b: np.ndarray,
                           marker_size: float) -> Tuple[np.ndarray, np.ndarray]:
    """
    Estimate the pose of camera b relative to camera a by minimising the reprojection error of all
    marker corners in both cameras, using a GTSAM factor graph.

    The unknowns are the pose X of camera b in camera a's frame, and, for every marker observation, the
    pose P_i of camera a in that marker's frame. Camera a sees the marker at P_i, camera b at P_i * X.
    The marker geometry is known, so the scale of the solution is set by marker_size.

    :param detections_a: One entry per frame pair: marker id -> 4x2 pixel corners as seen by camera a
    :param detections_b: As above for camera b. Entry i holds the same marker ids as entry i of detections_a
    :param k_a: 3x3 intrinsics of camera a. Images are assumed to be already undistorted
    :param k_b: 3x3 intrinsics of camera b
    :param marker_size: Side length of the markers in metres
    :return: (R, t) such that a point expressed in camera b's frame, X_b, is expressed in camera a's
      frame as X_a = R @ X_b + t. i.e. the pose of camera b in camera a's frame.
      R is 3x3, t has shape (3,)
    """
    corners = marker_object_corners(marker_size)
    k_a = np.asarray(k_a, dtype=np.float64)
    k_b = np.asarray(k_b, dtype=np.float64)

    # Gather observations present in both cameras
    observations = []  # (pixels_a, pixels_b)
    for det_a, det_b in zip(detections_a, detections_b):
        for marker_id in sorted(det_a.keys() & det_b.keys()):
            observations.append((np.asarray(det_a[marker_id], dtype=np.float64).reshape(4, 2),
                                 np.asarray(det_b[marker_id], dtype=np.float64).reshape(4, 2)))
    if not observations:
        raise ValueError("No markers seen by both cameras")

    def solve_pnp(pixels, k):
        """Pose of the marker in the camera frame -> pose of the camera in the marker frame"""
        ok, rvec, tvec = cv2.solvePnP(corners, pixels, k, None, flags=cv2.SOLVEPNP_IPPE_SQUARE)
        if not ok:
            raise ValueError("solvePnP failed")
        marker_in_cam = _pose3_from_rt(Rotation.from_rotvec(rvec[:, 0]).as_matrix(), tvec[:, 0])
        return marker_in_cam.inverse()

    graph = gtsam.NonlinearFactorGraph()
    initial = gtsam.Values()
    x_key = gtsam.symbol('x', 0)
    # The reprojection noise is robustified so that the odd bad detection doesn't dominate
    noise = gtsam.noiseModel.Robust.Create(gtsam.noiseModel.mEstimator.Huber.Create(1.345),
                                           gtsam.noiseModel.Isotropic.Sigma(8, 1.0))

    # Initial guess for X from the first observation: X = P_a^-1 * P_b, where P_a, P_b are the
    # poses of the cameras in the marker frame
    pose_a0 = solve_pnp(observations[0][0], k_a)
    pose_b0 = solve_pnp(observations[0][1], k_b)
    initial.insert(x_key, pose_a0.between(pose_b0))

    for i, (pix_a, pix_b) in enumerate(observations):
        p_key = gtsam.symbol('p', i)
        initial.insert(p_key, solve_pnp(pix_a, k_a))

        def factor_a(this, values, jacobians, pix_a=pix_a, p_key=p_key):
            pose = values.atPose3(p_key)
            err = _reprojection_residual(pose, corners, k_a, pix_a)
            if jacobians is not None:
                jacobians[0] = _numerical_jacobians(lambda p: _reprojection_residual(p, corners, k_a, pix_a), [pose])[0]
            return err

        def factor_b(this, values, jacobians, pix_b=pix_b, p_key=p_key):
            pose_p = values.atPose3(p_key)
            pose_x = values.atPose3(x_key)

            def residual(p, x):
                return _reprojection_residual(p.compose(x), corners, k_b, pix_b)

            if jacobians is not None:
                jacobians[0], jacobians[1] = _numerical_jacobians(residual, [pose_p, pose_x])
            return residual(pose_p, pose_x)

        graph.add(gtsam.CustomFactor(noise, [p_key], factor_a))
        graph.add(gtsam.CustomFactor(noise, [p_key, x_key], factor_b))

    # Each reprojection factor is 8-dimensional; the noise model above is built for that
    params = gtsam.LevenbergMarquardtParams()
    params.setMaxIterations(100)
    result = gtsam.LevenbergMarquardtOptimizer(graph, initial, params).optimize()
    x = result.atPose3(x_key)
    return x.rotation().matrix(), np.asarray(x.translation()).reshape(3)
