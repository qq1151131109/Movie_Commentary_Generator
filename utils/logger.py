"""
日志配置
"""

import sys
from loguru import logger
from pathlib import Path

def setup_logger(log_level: str = "INFO", log_file: str = None):
    """
    设置全局日志配置
    
    Args:
        log_level: 日志级别
        log_file: 日志文件路径（可选）
    """
    # 移除默认配置
    logger.remove()
    
    # 控制台输出配置
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        level=log_level,
        colorize=True
    )
    
    # 文件输出配置
    if log_file:
        log_path = Path(log_file).parent
        log_path.mkdir(parents=True, exist_ok=True)
        
        logger.add(
            log_file,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function} - {message}",
            level=log_level,
            rotation="100 MB",
            retention="7 days",
            encoding="utf-8"
        )

# 默认初始化
setup_logger()