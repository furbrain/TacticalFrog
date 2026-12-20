from launch import LaunchDescription
from launch.actions import TimerAction
from launch_ros.actions import ComposableNodeContainer
from launch_ros.descriptions import ComposableNode
from ament_index_python.packages import get_package_share_directory
import os

# Camera model detected at boot by raspbian/detect_hardware.py (exported by ros_env.sh)
FOUND_CAM = os.environ.get('FOUND_CAM', '')

COMMON_PARAMS = {
    'SyncFrames': 10,   # should match between client and server
    'orientation': 180,
    'format': "RGB888",
}

# Per-model config. 'cameras' entries: (namespace, libcamera camera path, SyncMode (2=client/left, 1=server/right))
CAMERA_MODELS = {
    'B0444': {  # Arducam IMX462 pivariety
        'env': {
            'LIBCAMERA_RPI_TUNING_FILE': os.path.join(
                get_package_share_directory('tactical_frog'), 'config/imx462_beta.json'),
            'LIBCAMERA_LOG_LEVELS': '*:WARN',  # logs per-frame AGC exposure/gain
        },
        'params': {
            'FrameDurationLimits': [100000, 100000],  # 10fps
            'width': 640,
            'height': 480,
            'ScalerCrop': [240, 0, 1440, 1080],
        },
        'cameras': [
            ('left', '/base/axi/pcie@1000120000/rp1/i2c@70000/arducam_pivariety@c', 2),
            ('right', '/base/axi/pcie@1000120000/rp1/i2c@88000/arducam_pivariety@c', 1),
        ],
    },
    'B0568': {  
        'env': {
            'LIBCAMERA_RPI_TUNING_FILE': os.path.join(
                get_package_share_directory('tactical_frog'), 'config/imx335.json'),
            'LIBCAMERA_LOG_LEVELS': '*:WARN',
        },
        'params': {
            'FrameDurationLimits': [100000, 100000],  # 10fps
            'width': 640,
            'height': 480,
            # No scaler crop needed - narrower FOV
        },
        'cameras': [
            ('left', '/base/axi/pcie@1000120000/rp1/i2c@70000/imx335@1a', 2),
            ('right', '/base/axi/pcie@1000120000/rp1/i2c@88000/imx335@1a', 1),
        ],
    },
}

REMAPPINGS = [('~/'+x,x) for x in ('image_raw', 'image_raw/compressed', 'camera_info', 'set_camera_info')]

# Both cameras MUST run in the same process. The Arducam Pi IPA reads each
# camera's compressed tuning blob from the camera MCU over raw /dev/i2c-N during
# libcamera CameraManager::start(), for *every* camera in the system. Two
# camera_node processes therefore read both MCUs concurrently, interleave their
# I2C transactions, and abort with "Exception during zlib decompression".
# camera_ros shares one CameraManager between components in a process, so the
# IPA initialisation happens once, serially.


def make_camera_component(namespace, camera_path, sync_mode, params):
    return ComposableNode(
        package='camera_ros',
        plugin='camera::CameraNode',
        name='camera',
        namespace=namespace,
        parameters=[{
            'camera': camera_path,
            'SyncMode': sync_mode,
            'frame_id': namespace,
            'camera_info_url': f'file://${{ROS_HOME}}/camera_info/{namespace}.yaml',
        }, params],
        remappings=REMAPPINGS,
    )


def generate_launch_description():
    model = CAMERA_MODELS.get(FOUND_CAM)
    if model is None:
        raise RuntimeError(
            f"Unsupported or undetected camera FOUND_CAM={FOUND_CAM!r}; expected one of {sorted(CAMERA_MODELS)}")
    params = {**COMMON_PARAMS, **model['params']}
    return LaunchDescription([
        ComposableNodeContainer(
            package='rclcpp_components',
            executable='component_container',
            name='camera_container',
            namespace='',
            composable_node_descriptions=[
                make_camera_component(namespace, camera_path, sync_mode, params)
                for namespace, camera_path, sync_mode in model['cameras']
            ],
            additional_env=model['env'],
            output='screen',
        )
    ])
