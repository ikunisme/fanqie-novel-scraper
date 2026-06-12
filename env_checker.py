"""
环境检测模块
检测 Python 环境和依赖库，自动安装缺失的库
"""

import subprocess
import sys
import importlib
from typing import List, Tuple


# 需要的依赖库列表
REQUIRED_PACKAGES = [
    ('requests', 'requests'),
    ('parsel', 'parsel'),
    ('fontTools', 'fonttools'),
    ('tqdm', 'tqdm'),
]


def check_python_version(min_version: Tuple[int, int] = (3, 8)) -> Tuple[bool, str]:
    """
    检查 Python 版本是否满足最低要求

    Returns:
        (是否满足, 当前版本字符串)
    """
    current = sys.version_info[:2]
    version_str = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    if current >= min_version:
        return True, version_str
    return False, version_str


def check_package(package_name: str) -> bool:
    """
    检查指定的包是否已安装

    Args:
        package_name: 包名（import 使用的名称）

    Returns:
        是否已安装
    """
    try:
        importlib.import_module(package_name)
        return True
    except ImportError:
        return False


def install_package(package_name: str) -> Tuple[bool, str]:
    """
    使用 pip 安装指定的包

    Args:
        package_name: pip 安装使用的包名

    Returns:
        (是否成功, 错误信息)
    """
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", package_name],
            capture_output=True,
            text=True,
            timeout=120
        )
        if result.returncode == 0:
            return True, ""
        return False, result.stderr
    except subprocess.TimeoutExpired:
        return False, "安装超时"
    except Exception as e:
        return False, str(e)


def check_and_install_dependencies(progress_callback=None) -> Tuple[bool, List[str]]:
    """
    检查并安装所有依赖

    Args:
        progress_callback: 进度回调函数，接收 (当前步骤, 总步骤, 消息)

    Returns:
        (是否全部成功, 失败的包列表)
    """
    failed_packages = []
    total = len(REQUIRED_PACKAGES)

    for i, (import_name, pip_name) in enumerate(REQUIRED_PACKAGES):
        if progress_callback:
            progress_callback(i + 1, total, f"检查 {import_name}...")

        if check_package(import_name):
            if progress_callback:
                progress_callback(i + 1, total, f"{import_name} 已安装")
            continue

        # 需要安装
        if progress_callback:
            progress_callback(i + 1, total, f"正在安装 {pip_name}...")

        success, error = install_package(pip_name)

        if success:
            if progress_callback:
                progress_callback(i + 1, total, f"{pip_name} 安装成功")
        else:
            failed_packages.append(pip_name)
            if progress_callback:
                progress_callback(i + 1, total, f"{pip_name} 安装失败: {error}")

    return len(failed_packages) == 0, failed_packages


def get_missing_packages() -> List[str]:
    """
    获取缺失的包列表

    Returns:
        缺失的包名列表
    """
    missing = []
    for import_name, pip_name in REQUIRED_PACKAGES:
        if not check_package(import_name):
            missing.append(pip_name)
    return missing


if __name__ == "__main__":
    # 测试环境检测
    print("Python 版本:", sys.version)
    print()

    print("检查依赖...")
    success, failed = check_and_install_dependencies(
        progress_callback=lambda cur, total, msg: print(f"[{cur}/{total}] {msg}")
    )

    print()
    if success:
        print("所有依赖已就绪！")
    else:
        print(f"以下依赖安装失败: {', '.join(failed)}")
