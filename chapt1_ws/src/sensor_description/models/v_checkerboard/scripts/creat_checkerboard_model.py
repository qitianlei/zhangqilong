#!/usr/bin/env python3
import os
import cv2
import numpy as np
import math

# === 关键修改：使用脚本自身的路径来定位 ===
# 获取脚本当前所在的目录 (即 src/sensor_description/models/v_checkerboard/scripts)
current_script_dir = os.path.dirname(os.path.abspath(__file__))

# 向上一级找到 v_checkerboard 目录
model_root_dir = os.path.dirname(current_script_dir)

# 定义目标路径
materials_dir = os.path.join(model_root_dir, "materials")
scripts_dir = os.path.join(materials_dir, "scripts")
textures_dir = os.path.join(materials_dir, "textures")

print(f"脚本位置: {current_script_dir}")
print(f"模型根目录: {model_root_dir}")
print(f"准备生成到: {textures_dir}")

# === 1. 创建目录 ===
os.makedirs(scripts_dir, exist_ok=True)
os.makedirs(textures_dir, exist_ok=True)

# === 2. 生成高对比度棋盘格图片 ===
print(">>> 正在绘制 10x10 棋盘格图片...")
# 为了让每个格子正好是 100像素，我们将总分辨率设为 1000x1000
width = 1000
height = 1000
rows = 10  # 修改：10行
cols = 10  # 修改：10列
# 每个格子 50mm (0.05m)，总物理尺寸 0.5m
square_w = width // cols
square_h = height // rows

# 初始化为白色 (255)
img = np.ones((height, width), dtype=np.uint8) * 255

# 绘制黑色方块 (0)
for r in range(rows):
    for c in range(cols):
        if (r + c) % 2 == 1:
            start_x = int(c * width / cols)
            end_x = int((c + 1) * width / cols)
            start_y = int(r * height / rows)
            end_y = int((r + 1) * height / rows)
            cv2.rectangle(img, (start_x, start_y), (end_x, end_y), 0, -1)

# 添加边框确保对比明显
# cv2.rectangle(img, (0,0), (width-1, height-1), 0, 10)

texture_path = os.path.join(textures_dir, "checkerboard.png")
cv2.imwrite(texture_path, img)
print(f" [成功] 图片已保存: {texture_path}")

# === 3. 生成增强的材质文件 ===
print(">>> 正在生成材质文件...")
material_content = """
material VCheckerboard/Diffuse
{
  technique
  {
    pass
    {
      ambient 1.0 1.0 1.0 1.0
      diffuse 1.0 1.0 1.0 1.0
      specular 0.1 0.1 0.1 1.0 12.5

      texture_unit
      {
        texture checkerboard.png
        # 关键修改：开启各向异性过滤，减少倾斜视角下的锯齿和摩尔纹
        filtering anisotropic
        max_anisotropy 16
        scale 1.0 1.0
      }
    }
  }
}
"""
material_path = os.path.join(scripts_dir, "v_checkerboard.material")
with open(material_path, "w") as f:
    f.write(material_content)
print(f" [成功] 材质已保存: {material_path}")

# === 4. 更新 SDF 模型 (Gamma型结构 - 无穿模版) ===
print(">>> 正在生成 Gamma型 (无穿模拼接) SDF...")

# 几何逻辑调整 (拼接法):
# 厚度: 0.01m
#
# 1. 垂直板 (Vertical):
#    - 保持原尺寸: 0.5 x 0.5 x 0.01
#    - 位置: (0, 0, 0)
#    - 占据空间: X[-0.005, 0.005], Z[-0.25, 0.25]
#
# 2. 水平板 (Horizontal):
#    - 为了不穿模，让它从垂直板的"后面"开始延伸。
#    - 起始 X: 0.005 (紧贴垂直板背面)
#    - 长度: 0.49m (0.5 - 厚度0.01，保持总外径为0.5m)
#    - 中心 X: 0.005 + 0.49/2 = 0.25
#    - 顶部 Z 对齐: 垂直板顶 Z=0.25
#    - 中心 Z: 0.25 - 0.01/2 = 0.245
#
#    这样两块板子在 X=0.005 处接触，互不重叠。

# 几何逻辑调整 (分层法):
# 为了解决侧面纹理拉伸产生的条纹，我们将每个板子分为两部分：
# 1. 实体层 (Body): 纯白色，负责厚度和碰撞。
# 2. 贴图层 (Decal): 极薄 (0.0001m)，紧贴在实体层表面，只负责显示棋盘格。

# 几何逻辑调整:
# 为了消除垂直板顶部的白色实体在水平板面上露出的"白边"，
# 我们将垂直板的实体高度微调，使其略微低于水平板的底面。
#
# 1. 垂直板实体 (Body):
#    - 原高度: 0.5m. 顶面 Z=0.25.
#    - 新高度: 0.499m. 顶面 Z=0.2495.
#    - 中心 Z: -0.0005 (从0下移).
#    这样它的顶面比 Z=0.25 低 0.5mm，完全被水平板盖住。
#
# 2. 垂直板贴图 (Decal):
#    - 高度保持 0.5m，以保证视觉上还是满的。
#    - 但为了防止顶部穿模，也可以微调。鉴于它是贴在侧面(X轴)，高度(Z轴)的影响主要是顶部边缘。
#    - 既然有水平板盖着，贴图保持 0.5 高度没问题，它会插进水平板一点点，但因为是纹理层，通常没问题。
#
# 3. 水平板 (Horizontal):
#    - 保持原状。顶面 Z=0.25。

# 几何逻辑调整:
# 为了消除垂直板顶部的白色实体在水平板面上露出的"白边"，
# 我们将垂直板的实体高度微调，使其略微低于水平板的底面。
#
# 1. 垂直板实体 (Body):
#    - 原高度: 0.5m. 顶面 Z=0.25.
#    - 新高度: 0.499m. 顶面 Z=0.2495.
#    - 中心 Z: -0.0005 (从0下移).
#    这样它的顶面比 Z=0.25 低 0.5mm，完全被水平板盖住。
#
# 2. 垂直板贴图 (Decal):
#    - 高度保持 0.5m，以保证视觉上还是满的。
#    - 但为了防止顶部穿模，也可以微调。鉴于它是贴在侧面(X轴)，高度(Z轴)的影响主要是顶部边缘。
#    - 既然有水平板盖着，贴图保持 0.5 高度没问题，它会插进水平板一点点，但因为是纹理层，通常没问题。
#
# 3. 水平板 (Horizontal):
#    - 保持原状。顶面 Z=0.25。

# 几何逻辑调整:
# 为了消除垂直板顶部的白色实体在水平板面上露出的"白边"，
# 我们将垂直板的实体高度微调，使其略微低于水平板的底面。
#
# 1. 垂直板实体 (Body):
#    - 原高度: 0.5m. 顶面 Z=0.25.
#    - 新高度: 0.499m. 顶面 Z=0.2495.
#    - 中心 Z: -0.0005 (从0下移).
#    这样它的顶面比 Z=0.25 低 0.5mm，完全被水平板盖住。
#
# 2. 垂直板贴图 (Decal):
#    - 高度保持 0.5m，以保证视觉上还是满的。
#    - 但为了防止顶部穿模，也可以微调。鉴于它是贴在侧面(X轴)，高度(Z轴)的影响主要是顶部边缘。
#    - 既然有水平板盖着，贴图保持 0.5 高度没问题，它会插进水平板一点点，但因为是纹理层，通常没问题。
#
# 3. 水平板 (Horizontal):
#    - 保持原状。顶面 Z=0.25。

sdf_content = f"""<?xml version='1.0'?>
<sdf version='1.6'>
  <model name='v_checkerboard'>
    <static>false</static>
    <link name='link'>
      <gravity>0</gravity>
      <pose>0 0 0 0 0 0</pose>
      <inertial>
        <mass>0.1</mass>
        <inertia>
          <ixx>0.001</ixx><ixy>0</ixy><ixz>0</ixz>
          <iyy>0.001</iyy><iyz>0</iyz>
          <izz>0.001</izz>
        </inertia>
      </inertial>

      <!-- ========================================================== -->
      <!-- 垂直板 (Vertical Board) -->
      <!-- ========================================================== -->
      
      <!-- 1. 垂直板实体 (纯白) - 微调高度以隐藏白边 -->
      <visual name='visual_plane_vertical_body'>
        <!-- 高度由 0.5 减小到 0.499 -->
        <!-- 中心 Z 下移到 -0.0005 -->
        <pose>0 0 -0.0005 0 -1.570796 0</pose>
        <geometry>
          <box>
            <size>0.499 0.5 0.01</size>
          </box>
        </geometry>
        <material>
          <script>
            <uri>file://media/materials/scripts/gazebo.material</uri>
            <name>Gazebo/White</name>
          </script>
        </material>
      </visual>
      <collision name='collision_plane_vertical'>
        <pose>0 0 0 0 -1.570796 0</pose>
        <geometry>
          <box>
            <size>0.5 0.5 0.01</size>
          </box>
        </geometry>
      </collision>

      <!-- 2. 垂直板贴图 (棋盘格) -->
      <visual name='visual_plane_vertical_decal'>
        <!-- 保持原位覆盖 -->
        <pose>-0.0051 0 0 0 -1.570796 0</pose>
        <geometry>
          <box>
            <size>0.5 0.5 0.0001</size>
          </box>
        </geometry>
        <material>
          <script>
            <uri>model://v_checkerboard/materials/scripts</uri>
            <uri>model://v_checkerboard/materials/textures</uri>
            <name>VCheckerboard/Diffuse</name>
          </script>
        </material>
      </visual>

      <!-- ========================================================== -->
      <!-- 水平板 (Horizontal Board) -->
      <!-- ========================================================== -->

      <!-- 1. 水平板实体 (纯白) -->
      <visual name='visual_plane_horizontal_body'>
        <!-- 保持之前的位置: X=0.25, Z=0.245 -->
        <pose>0.24 0 0.245 0 0 0</pose>
        <geometry>
          <box>
            <size>0.49 0.5 0.01</size>
          </box>
        </geometry>
        <material>
          <script>
            <uri>file://media/materials/scripts/gazebo.material</uri>
            <name>Gazebo/White</name>
          </script>
        </material>
      </visual>
      <collision name='collision_plane_horizontal'>
        <pose>0.25 0 0.245 0 0 0</pose>
        <geometry>
          <box>
            <size>0.49 0.5 0.01</size>
          </box>
        </geometry>
      </collision>

      <!-- 2. 水平板贴图 (棋盘格) -->
      <visual name='visual_plane_horizontal_decal'>
        <pose>0.24 0 0.2501 0 0 0</pose>
        <geometry>
          <box>
            <size>0.49 0.5 0.0001</size>
          </box>
        </geometry>
        <material>
          <script>
            <uri>model://v_checkerboard/materials/scripts</uri>
            <uri>model://v_checkerboard/materials/textures</uri>
            <name>VCheckerboard/Diffuse</name>
          </script>
        </material>
      </visual>

    </link>
  </model>
</sdf>
"""
sdf_path = os.path.join(model_root_dir, "model.sdf")
with open(sdf_path, "w") as f:
    f.write(sdf_content)
print(f" [成功] SDF 已更新: {sdf_path}")
print("\n=== 重要: 请运行下面命令使更改生效 ===")
print("1. python3 src/sensor_description/models/v_checkerboard/scripts/creat_checkerboard_model.py")
print("2. cd ~/chapt1/chapt1_ws")
print("3. rm -rf build/sensor_description install/sensor_description")
print("4. colcon build --packages-select sensor_description")
print("5. source install/setup.bash")