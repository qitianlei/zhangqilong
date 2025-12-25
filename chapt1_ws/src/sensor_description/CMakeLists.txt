cmake_minimum_required(VERSION 3.8)
project(sensor_description)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# find dependencies
find_package(ament_cmake REQUIRED)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_copyright_FOUND TRUE)
  set(ament_cmake_cpplint_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

# 1. 安装 launch, urdf, models 等资源文件
install(DIRECTORY launch urdf check_world models
  DESTINATION share/${PROJECT_NAME}
)

# 2. [关键修复] 安装 Python 脚本到 lib/<package_name> 目录，使其可被 ros2 run 找到
install(PROGRAMS 
  scripts/calibration_data_collector.py
  scripts/auto_run_experiment.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()