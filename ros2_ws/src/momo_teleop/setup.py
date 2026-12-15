from glob import glob
import os

from setuptools import find_packages, setup

package_name = 'momo_teleop'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        # Install launch files and the RViz config into share/momo_teleop
        # so that `ros2 launch` and get_package_share_directory() can find them
        (os.path.join('share', package_name, 'launch'), glob('launch/*launch.py')),
        (os.path.join('share', package_name, 'rviz'), glob('rviz/*.rviz')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Kacper Janeczek',
    maintainer_email='79025905+hoodie1337@users.noreply.github.com',
    description='Keyboard teleop publishing Twist on /cmd_vel, plus a turtlesim + RViz2 demo',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            # command_name = package.module:function  ->  ros2 run momo_teleop keyboard_teleop
            'keyboard_teleop = momo_teleop.keyboard_teleop:main',
            'pose_to_tf = momo_teleop.pose_to_tf:main',
        ],
    },
)
