from typing import Optional, Dict, List, Tuple

import cv2
import numpy as np

import rclpy
from sensor_msgs.msg import Image, CameraInfo
from tactical_frog.srv import SetTransform
import time
from message_filters import Subscriber, ApproximateTimeSynchronizer

from .utils import CalNode

# Detections for one camera in one frame: marker id -> 4x2 array of corner pixel coordinates
Detections = Dict[int, np.ndarray]


class CalibratorAruco(CalNode):
    """
    Collects synchronised views of ArUco markers from two cameras, to be used to determine the
    pose relationship between them. Only markers visible in both cameras in the same frame pair
    are stored.
    """

    def __init__(self):
        super().__init__('calibrate_aruco')
        self.ns_a = self.get_initial_param("ns_a", "a")
        self.ns_b = self.get_initial_param("ns_b", "b")
        dict_name = self.get_initial_param("aruco_dict", "DICT_4X4_50",
                                           description="Name of cv2.aruco predefined dictionary")
        self.marker_size = self.get_initial_param("marker_size", 0.05,
                                                  description="Side length of the ArUco markers in metres")
        self.min_interval = self.get_initial_param("min_interval", 0.5,
                                                   description="Minimum time between stored frames in seconds")

        self.aruco_dict = cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, dict_name))
        self.aruco_params = cv2.aruco.DetectorParameters()
        self.aruco_detector = cv2.aruco.ArucoDetector(self.aruco_dict, self.aruco_params)

        self.image_a = Subscriber(self, Image, f"{self.ns_a}/image_raw")
        self.image_b = Subscriber(self, Image, f"{self.ns_b}/image_raw")
        self.ci_a = self.create_subscription(CameraInfo, f"{self.ns_a}/camera_info",
                                             lambda x: self.store_ci("a", x), 1)
        self.ci_b = self.create_subscription(CameraInfo, f"{self.ns_b}/camera_info",
                                             lambda x: self.store_ci("b", x), 1)
        self.synced_imgs = ApproximateTimeSynchronizer([self.image_a, self.image_b], 10, 0.03)
        self.synced_imgs.registerCallback(self.images_in)
        self.debug_pub_a = self.create_publisher(Image, f"{self.ns_a}/aruco_debug", 1)
        self.debug_pub_b = self.create_publisher(Image, f"{self.ns_b}/aruco_debug", 1)
        self.dynamic_tf2_client = self.create_client(SetTransform, "set_transform")

        # One entry per stored frame pair; both dicts contain the same set of marker ids
        self.detections_a: List[Detections] = []
        self.detections_b: List[Detections] = []
        self.ts = time.time()
        self.camera_infos: Dict[str, Optional[CameraInfo]] = {"a": None, "b": None}

    def store_ci(self, channel: str, msg: CameraInfo):
        self.camera_infos[channel] = msg

    def get_marker_object_corners(self) -> np.ndarray:
        """
        Corners of a single marker in its own frame (4x3), in the order returned by the ArUco detector
        (top-left, top-right, bottom-right, bottom-left), centred on the marker with z=0.
        """
        h = self.marker_size / 2
        return np.array([[-h, h, 0],
                         [h, h, 0],
                         [h, -h, 0],
                         [-h, -h, 0]], dtype=np.float32)

    def detect_markers(self, image: np.ndarray) -> Detections:
        """
        Find ArUco markers in the image
        :param image: mono or BGR cv2 image
        :return: dict of marker id -> 4x2 array of corner pixel coordinates
        """
        corners, ids, _rejected = self.aruco_detector.detectMarkers(image)
        if ids is None:
            return {}
        return {int(i): c.reshape(4, 2) for i, c in zip(ids.flatten(), corners)}

    def publish_debug(self, publisher, image: np.ndarray, detections: Detections, header):
        """Publish a BGR copy of the image with detected markers outlined and labelled with their ids"""
        if publisher.get_subscription_count() == 0:
            return
        debug = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        if detections:
            ids = np.array(list(detections.keys()), dtype=np.int32).reshape(-1, 1)
            corners = [c.reshape(1, 4, 2).astype(np.float32) for c in detections.values()]
            cv2.aruco.drawDetectedMarkers(debug, corners, ids)
        msg = self.bridge.cv2_to_imgmsg(debug, "bgr8")
        msg.header = header
        publisher.publish(msg)

    def on_start_calibration(self):
        self.detections_a = []
        self.detections_b = []

    def on_finish_calibration(self, result):
        # TODO: calibration not implemented yet. self.detections_a/b hold the collected
        # marker corners (matching ids per frame pair) and self.camera_infos the intrinsics.
        self.get_logger().info(f"Collected {len(self.detections_a)} frame pairs")
        result.success = False
        result.message = "Calibration not implemented"

    def images_in(self, msg_a: Image, msg_b: Image):
        now = time.time()
        if self.calibrating and now < self.ts + self.min_interval:
            # still publish debug images between captures, but skip storing
            store = False
        else:
            store = self.calibrating
        if not store and self.debug_pub_a.get_subscription_count() == 0 \
                and self.debug_pub_b.get_subscription_count() == 0:
            return
        img_a = self.bridge.imgmsg_to_cv2(msg_a, "mono8")
        img_b = self.bridge.imgmsg_to_cv2(msg_b, "mono8")
        det_a = self.detect_markers(img_a)
        det_b = self.detect_markers(img_b)
        self.publish_debug(self.debug_pub_a, img_a, det_a, msg_a.header)
        self.publish_debug(self.debug_pub_b, img_b, det_b, msg_b.header)
        if not store:
            return
        common = sorted(set(det_a) & set(det_b))
        if not common:
            return
        self.ts = now
        self.detections_a.append({i: det_a[i] for i in common})
        self.detections_b.append({i: det_b[i] for i in common})
        self.publish_progress(len(self.detections_a))


def main(args=None):
    rclpy.init(args=args)
    cal = CalibratorAruco()
    rclpy.spin(cal)
    rclpy.shutdown()


if __name__ == '__main__':
    main()
