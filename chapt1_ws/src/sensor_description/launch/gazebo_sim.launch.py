#!/usr/bin/env python3

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, AppendEnvironmentVariable
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch.substitutions import Command, FindExecutable, PathJoinSubstitution
from launch_ros.substitutions import FindPackageShare
from launch_ros.parameter_descriptions import ParameterValue

def generate_launch_description():
    # 1. 获取包路径
    pkg_path = get_package_share_directory('sensor_description')
    
    # 2. 自动配置 GAZEBO_MODEL_PATH 环境变量
    # 这样你就不用每次都在终端里手动 export 了
    # 我们将 install 目录下的 models 文件夹加入到 Gazebo 模型搜索路径中
    models_path = os.path.join(pkg_path, 'models')
    set_model_path_env = AppendEnvironmentVariable(
        'GAZEBO_MODEL_PATH',
        models_path
    )
    
    # 3. Gazebo 世界文件路径
    world_file = os.path.join(pkg_path, 'check_world', 'custom_room.world')
    
    # 4. 机器人描述 (URDF)
    robot_description_content = Command([
        PathJoinSubstitution([FindExecutable(name='xacro')]),
        ' ',
        PathJoinSubstitution([FindPackageShare('sensor_description'), 'urdf', 'robot.urdf.xacro'])
    ])
  
    # 5. 启动 Gazebo
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            PathJoinSubstitution([
                FindPackageShare('gazebo_ros'),
                'launch',
                'gazebo.launch.py'
            ])
        ]),
        launch_arguments={
            'world': world_file,
            'verbose': 'true'
        }.items()
    )
    
    # 6. 机器人状态发布器 (Robot State Publisher)
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            # 2. 使用 ParameterValue 强制指定类型为字符串 (关键修改)
            # 这避免了 ROS 2 尝试将其解析为 YAML 而报错
            'robot_description': ParameterValue(robot_description_content, value_type=str),
            'use_sim_time': True
        }]
    )

    # 7. 生成机器人 (Spawn Robot)
    spawn_robot = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=[
            '-topic', 'robot_description',
            '-entity', 'robot',
            '-x', '0.0',
            '-y', '0.0', 
            '-z', '0.0'
        ],
        output='screen'
    )

    # 8. 生成 V型标定板 (Spawn Checkerboard) - 新增部分
    # 注意：这里我们使用绝对路径找到 SDF 文件
    checkerboard_file = os.path.join(models_path, 'v_checkerboard', 'model.sdf')
    
    spawn_checkerboard = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        name='spawn_checkerboard',
        arguments=[
            '-entity', 'v_checkerboard',       # 名字必须叫 v_checkerboard，因为 Python 脚本要用
            '-file', checkerboard_file,        # 模型文件路径
            '-x', '4',                       # 位置 X
            '-y', '0.0',                       # 位置 Y
            '-z', '1.3'                        # 位置 Z
        ],
        output='screen'
    )
    
    # 9. 关节状态发布器
    joint_state_publisher = Node(
        package='joint_state_publisher',
        executable='joint_state_publisher',
        name='joint_state_publisher',
        output='screen',
        parameters=[{'use_sim_time': True}]
    )

    return LaunchDescription([
        set_model_path_env,    # 先设置环境变量
        gazebo,
        robot_state_publisher,
        joint_state_publisher,
        spawn_robot,
        spawn_checkerboard,    # 后加载标定板
    ])