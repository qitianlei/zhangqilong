import cv2
import sys
import os
import numpy as np

# 图片路径 (根据你报错的路径)
img_path = "calibration_data/part1_lidar_0mm/pose_9_camera.bmp"

if not os.path.exists(img_path):
    print(f"❌ 找不到文件: {img_path}")
    print("请确认你已经运行过实验，并且该路径下有图片生成。")
    sys.exit(1)

print(f"Loading image: {img_path}")
img = cv2.imread(img_path)
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

# 定义增强检测的参数
flags = cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE | cv2.CALIB_CB_FILTER_QUADS

print("\n--- 开始暴力匹配测试 ---")
print("正在尝试不同的角点组合...\n")

found_any = False

# 尝试从 10x10 到 3x3 的所有可能组合
for r in range(10, 2, -1):
    for c in range(10, 2, -1):
        pattern = (r, c)
        ret, corners = cv2.findChessboardCorners(gray, pattern, flags)
        
        if ret:
            print(f"✅ 成功检测到角点! 匹配参数 Pattern Size = {pattern}")
            print(f"   (这意味着代码里应该填: pattern_size = {pattern})")
            
            # 画出来验证
            debug_img = img.copy()
            cv2.drawChessboardCorners(debug_img, pattern, corners, ret)
            cv2.imwrite("debug_success.jpg", debug_img)
            print(f"   -> 已保存验证图片到: debug_success.jpg (请打开查看确认是否所有角点都覆盖了)")
            found_any = True
            break # 找到最大的匹配通常就是对的，跳出内层
    if found_any:
        break

if not found_any:
    print("\n❌ 所有尝试均失败。")
    print("可能原因：")
    print("1. 图片实在太模糊或太小")
    print("2. 边缘没有留白（Quiet Zone）")
    print("3. 标定板在图中的占比太小")
else:
    print("\n✅ 诊断结束。请根据上面的结果修改 calibration_data_collector.py 中的 pattern_size。")