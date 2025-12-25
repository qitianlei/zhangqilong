#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
# 引入 PointCloud2
from sensor_msgs.msg import Image, LaserScan, PointCloud2
from sensor_msgs_py import point_cloud2
from gazebo_msgs.srv import SetEntityState
from cv_bridge import CvBridge
import cv2
import os
import time
import numpy as np
from geometry_msgs.msg import Pose
from scipy.spatial.transform import Rotation as R

class CalibrationDataCollector(Node):
    def __init__(self):
        super().__init__('calibration_data_collector')
        # 参数设置
        self.declare_parameter('data_folder', 'calibration_data')
        self.output_dir = self.get_parameter('data_folder').get_parameter_value().string_value
        # 接收角点噪声标准差 (默认 0.0)
        self.declare_parameter('corner_noise_stddev', 0.0)
        self.corner_noise_stddev = self.get_parameter('corner_noise_stddev').get_parameter_value().double_value
        self.get_logger().info(f"Output Dir: {self.output_dir}")
        self.get_logger().info(f"Corner Noise Stddev: {self.corner_noise_stddev} px")
        # 话题设置
        self.image_topic = '/right_camera/image_raw'
        # self.scan_topic = '/right_laser_controller/out'
        self.scan_topic = '/right_scan'
        # 标定板名称
        self.target_model_name = 'v_checkerboard' 
        
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)
            
        # 1. 订阅图像
        self.image_sub = self.create_subscription(
            Image, self.image_topic, self.image_callback, qos_profile_sensor_data)
        
        # 2. 订阅激光 (尝试 PointCloud2，因为你的URDF是32线雷达)
        # 如果你确定是单线雷达，可以改回 LaserScan
        self.scan_sub = self.create_subscription(
            LaserScan, self.scan_topic, self.scan_callback, qos_profile_sensor_data)
            
        self.get_logger().info(f'Subscribed to Image: {self.image_topic}')
        self.get_logger().info(f'Subscribed to PointCloud2: {self.scan_topic}')
            
        self.client = self.create_client(SetEntityState, '/set_entity_state')
        
        self.bridge = CvBridge()
        self.current_image = None
        self.current_scan = None # 这里将存储 PointCloud2 消息
        
         # === 优化的10个标定姿态 ===
        # 机器人传感器在 (0,0,1.0)
        # 基础位置设在前方 2.5m, 高度 1.1m
        self.poses = []
        base_x = 2
        base_y = 0.0
        base_z = 1.2
        
        # === 优化的10组姿态 (针对侧装单线雷达) ===
        # 核心约束：Y轴偏移必须极小，否则激光扫不到板子
        # 格式: Roll, Pitch, Yaw (度), X, Y, Z (mm)
        transform_data = [
            [0,    0,   0,    0,    0,    0],   # 1. 基准
            [20,   0,   0,    0,    0,    0],   # 2. 抬头
            [0,    20,  0,    0,    0,    0],   # 3. 低头
            [0,    0,   20,  -200,   0,    0],   # 4. 近
            [10,    20,   0,   200,   0,    0],   # 5. 远
            [0,    20,   10,    0,    0,   70],  # 6. 高
            [10,    20,   10,    0,    0,  -150],  # 7. 低
            [10,    20,   -20,  -150,   20,   70], # 8. 复合1
            [-10,    20,   5,   100,  -20,  -50], # 9. 复合2
            [-10,    -20,   -5,    0,    0,    50]   # 10. 大角度
        ]
        
        deg2rad = np.pi / 180.0
        
        for row in transform_data:
            r_deg, p_deg, y_deg, tx_mm, ty_mm, tz_mm = row
            
            pose = Pose()
            
            # 位置变换 (mm -> m)
            # 叠加到基础位置上
            pose.position.x = base_x + (tx_mm / 1000.0)
            pose.position.y = base_y + (ty_mm / 1000.0)
            pose.position.z = base_z + (tz_mm / 1000.0)
            
            # 角度转换
            roll = r_deg * deg2rad
            pitch = p_deg * deg2rad
            yaw = y_deg * deg2rad
            
            q = R.from_euler('xyz', [roll, pitch, yaw]).as_quat()
            pose.orientation.x = q[0]
            pose.orientation.y = q[1]
            pose.orientation.z = q[2]
            pose.orientation.w = q[3]
            
            self.poses.append(pose)

    def image_callback(self, msg):
        self.current_image = msg

    def scan_callback(self, msg):
        self.current_scan = msg

    def wait_for_service(self):
        while not self.client.wait_for_service(timeout_sec=1.0):
            self.get_logger().info('waiting for /set_entity_state service...')

    def save_data(self, index):
        if self.current_image is None or self.current_scan is None:
            missing = []
            if self.current_image is None: missing.append("Image")
            if self.current_scan is None: missing.append("Laser")
            self.get_logger().warn(f"Missing data: {', '.join(missing)}")
            return False

        try:
            # === A. 图像处理与角点加噪 ===
            cv_image = self.bridge.imgmsg_to_cv2(self.current_image, "bgr8")
            
            # 1. 保存原始无噪图片 (作为参考)
            img_filename = os.path.join(self.output_dir, f'pose_{index}_camera.bmp')
            cv2.imwrite(img_filename, cv_image)

            # 2. 检测角点
            gray = cv2.cvtColor(cv_image, cv2.COLOR_BGR2GRAY)
            pattern_size = (10, 10) 
            
            # === 修改开始 ===
            # 使用 Sector-Based (SB) 算法，对仿真锯齿和倾斜更鲁棒
            # 需要 OpenCV 4.0+ (ROS 2 默认环境通常都满足)
            sb_flags = cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_EXHAUSTIVE | cv2.CALIB_CB_ACCURACY
            ret, corners = cv2.findChessboardCornersSB(gray, pattern_size, sb_flags)
            # === 修改结束 ===
            if ret:
                # 3. 添加高斯噪声
                # corners 形状为 (N, 1, 2)
                noise = np.random.normal(0, self.corner_noise_stddev, corners.shape).astype(np.float32)
                noisy_corners = corners + noise
                
                # 4. 保存角点文件 (.txt)
                corners_filename = os.path.join(self.output_dir, f'pose_{index}_corners.txt')
                with open(corners_filename, 'w') as f:
                    f.write(f"# Corners with noise stddev={self.corner_noise_stddev} px\n")
                    f.write(f"# Pattern: 9x9\n")
                    f.write("# Format: u v\n")
                    for pt in noisy_corners:
                        u, v = pt[0]
                        f.write(f"{u:.4f} {v:.4f}\n")
                
                self.get_logger().info(f"  -> Saved {len(noisy_corners)} noisy corners.")
                
                # (可选) 调试图：把加了噪声的点画出来看看
                debug_img = cv_image.copy()
                cv2.drawChessboardCorners(debug_img, pattern_size, noisy_corners, ret)
                cv2.imwrite(os.path.join(self.output_dir, f'pose_{index}_corners_debug.jpg'), debug_img)
            else:
                self.get_logger().error(f"  -> Corner detection failed for pose {index}!")
                self.get_logger().error(f"     Please check image: {img_filename}")
                # 即使角点失败，也继续保存激光数据吗？通常不需要，直接返回 False
                return False

            # 准备数据处理
            msg = self.current_scan
            angles = np.arange(msg.angle_min, msg.angle_max, msg.angle_increment)
            
            count = len(msg.ranges)
            if len(angles) > count:
                angles = angles[:count]
            elif len(angles) < count:
                angles = np.linspace(msg.angle_min, msg.angle_max, count, endpoint=False)
            
            points = []
            polar_data = []  # 存储极坐标 (Angle, Range)
            range_only_data = [] # 存储仅距离 (Range)
            
            for i, r in enumerate(msg.ranges):
                if msg.range_min < r < msg.range_max:
                    # 单线雷达 Z=0 (在激光坐标系下)
                    x = r * np.cos(angles[i])
                    y = r * np.sin(angles[i])
                    z = 0.0
                    points.append((x, y, z))
                    
                    # 收集极坐标数据 (Angle, Range)
                    polar_data.append((angles[i], r))
                    
                    # 收集纯距离数据
                    range_only_data.append(r*1000)

            # 2. 保存点云 (PCD)
            pcd_filename = os.path.join(self.output_dir, f'pose_{index}_laser.pcd')
            with open(pcd_filename, 'w') as f:
                f.write("# .PCD v0.7 - Point Cloud Data file format\n")
                f.write("VERSION 0.7\n")
                f.write("FIELDS x y z\n")
                f.write("SIZE 4 4 4\n")
                f.write("TYPE F F F\n")
                f.write("COUNT 1 1 1\n")
                f.write(f"WIDTH {len(points)}\n")
                f.write("HEIGHT 1\n")
                f.write("VIEWPOINT 0 0 0 1 0 0 0\n")
                f.write(f"POINTS {len(points)}\n")
                f.write("DATA ascii\n")
                for p in points:
                    f.write(f"{p[0]:.4f} {p[1]:.4f} {p[2]:.4f}\n")
            

            # 5. 保存 纯距离数据 log 
            range_filename = os.path.join(self.output_dir, f'pose_{index}_laser_range.log')
            with open(range_filename, 'w') as f:
                # f.write(f"# Timestamp: {msg.header.stamp.sec}.{msg.header.stamp.nanosec}\n")
                # f.write("# Format: Range(m)\n")
                for dist in range_only_data:
                    f.write(f"{dist:.1f}\n")

            self.get_logger().info(f'Saved Pair {index}: PNG & PCD & XYZ & Polar & Range')
            return True
            
        except Exception as e:
            self.get_logger().error(f'Error saving data: {str(e)}')
            return False

    def run_calibration_sequence(self):
        self.wait_for_service()
        self.get_logger().info("Starting sequence in 3 seconds...")
        time.sleep(3)
        
        for i, pose in enumerate(self.poses):
            idx = i + 1
            self.get_logger().info(f'--- Moving to Pose {idx}/10 ---')
            
            req = SetEntityState.Request()
            req.state.name = self.target_model_name
            req.state.pose = pose
            req.state.reference_frame = 'world'
            
            future = self.client.call_async(req)
            rclpy.spin_until_future_complete(self, future)
            
            result = future.result()
            if not result.success:
                self.get_logger().error(f'Failed to move checkerboard! Reason: {result.status_message}')
                continue
            else:
                self.get_logger().info(f'Successfully moved checkerboard.')

            time.sleep(2.0)  # 等待稳定
            
            self.current_image = None 
            self.current_scan = None
            
            timeout = time.time() + 2.0
            while time.time() < timeout:
                rclpy.spin_once(self, timeout_sec=0.1)
                if self.current_image is not None and self.current_scan is not None:
                    break
            
            if self.save_data(idx):
                self.get_logger().info(f'Data {idx} collected.')
            else:
                self.get_logger().warn(f'Failed to collect data {idx}')

def main(args=None):
    rclpy.init(args=args)
    collector = CalibrationDataCollector()
    
    try:
        collector.run_calibration_sequence()
        print("\nCalibration sequence completed.")
    except KeyboardInterrupt:
        pass
    finally:
        collector.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()