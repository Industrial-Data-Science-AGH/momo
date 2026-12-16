from setuptools import find_packages, setup

package_name = 'momo_teleop'

setup(
    name=package_name,
    version='0.1.0',
    packages=find_packages(),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['launch/teleop.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='essa',
    description='Keyboard teleoperation publishing Twist on /cmd_vel',
    license='Apache-2.0',
    entry_points={
        'console_scripts': ['teleop_node = momo_teleop.teleop_node:main'],
    },
)
