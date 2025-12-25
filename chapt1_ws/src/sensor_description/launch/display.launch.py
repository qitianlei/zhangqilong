#!/usr/bin/env python3

import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch.actions import DeclareLaunchArgument

def generate_launch_description():
    # 获取包路径
    pkg_path = get_package_share_directory('sensor_description')
    
    # 定义启动参数
    use_rviz = LaunchConfiguration('use_rviz', default='true')
    
    # URDF文件路径
    urdf_file = os.path.join(pkg_path, 'urdf', 'sensor_robot.urdf')
    
    # 读取URDF文件或使用默认
    if os.path.exists(urdf_file):
        with open(urdf_file, 'r') as f:
            robot_description = f.read()
    else:
        # 简单的默认URDF
        robot_description = '''
        <robot name="sensor_robot">
          <link name="base_link">
            <visual>
              <geometry>
                <box size="0.3 0.2 0.1"/>
              </geometry>
              <material name="blue">
                <color rgba="0.0 0.0 0.8 1.0"/>
              </material>
            </visual>
          </link>
        </robot>
        '''
    
    # 创建节点
    nodes = [
        # 声明启动参数
        DeclareLaunchArgument(
            'use_rviz',
            default_value='true',
            description='是否启动RViz'
        ),
        
        # 机器人状态发布器
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[{
                'robot_description': robot_description,
                'use_sim_time': False
            }]
        ),
        
        # 关节状态发布器
        Node(
            package='joint_state_publisher',
            executable='joint_state_publisher',
            name='joint_state_publisher',
            output='screen'
        ),
        
        # RViz2（有条件启动）
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            output='screen',
            condition=IfCondition(use_rviz)
        )
    ]
    
    return LaunchDescription(nodes)