#!/usr/bin/env python3
import subprocess
import time
import os
import signal
import sys

def run_single_test(stddev_lidar, stddev_corner, folder_name):
    print(f"\n[Experiment] Target: {folder_name}")
    print(f"  -> Params: LiDAR={stddev_lidar*1000:.1f}mm, CornerNoise={stddev_corner:.2f}px")

    # 1. 启动仿真: 强制相机噪声为 0.0
    launch_cmd = [
        "ros2", "launch", "sensor_description", "gazebo_sim.launch.py",
        f"lidar_noise_stddev:={stddev_lidar}",
        "camera_noise_stddev:=0.0" 
    ]
    sim_process = subprocess.Popen(launch_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    print("  -> Sim launching... waiting 10s...")
    time.sleep(10) 

    # 2. 运行采集: 传入 corner_noise_stddev
    collect_cmd = [
        "ros2", "run", "sensor_description", "calibration_data_collector.py",
        "--ros-args", 
        "-p", f"data_folder:={folder_name}",
        "-p", f"corner_noise_stddev:={stddev_corner}"
    ]
    
    print("  -> Collecting data...")
    result = subprocess.run(collect_cmd)
    
    # 3. 清理
    print("  -> Stopping sim...")
    sim_process.send_signal(signal.SIGINT) 
    try:
        sim_process.wait(timeout=10)
    except:
        sim_process.kill()
        
    subprocess.run(["pkill", "-9", "-f", "gzserver"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-9", "-f", "gzclient"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["pkill", "-9", "-f", "robot_state_publisher"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if result.returncode != 0:
        print(f"[ERROR] Failed for {folder_name}")
        sys.exit(1)
    
    time.sleep(5)

def run_experiment():
    base_dir = "calibration_data"
    if not os.path.exists(base_dir): os.makedirs(base_dir)

    # === 实验 1: 变激光噪声 (0-20mm)，固定角点噪声 (0.5px) ===
    print("\n=== PART 1: Variable LiDAR Noise ===")
    laser_noise_range = range(0, 21, 2)
    fixed_corner_noise = 0.5
    
    for mm in laser_noise_range:
        stddev_lidar = mm / 1000.0
        folder_name = os.path.join(base_dir, f"part1_lidar_{mm}mm")
        run_single_test(stddev_lidar, fixed_corner_noise, folder_name)

    # === 实验 2: 固定激光噪声 (0mm)，变角点噪声 (0-2.0px) ===
    # 如果需要运行，请取消注释
    
    print("\n=== PART 2: Variable Corner Noise ===")
    fixed_lidar = 0.0
    for i in range(0, 11): 
        px = i * 0.5
        folder_name = os.path.join(base_dir, f"part2_corner_{px:.1f}px")
        run_single_test(fixed_lidar, px, folder_name)
    

    print("\nAll experiments completed!")

if __name__ == "__main__":
    try:
        run_experiment()
    except KeyboardInterrupt:
        pass