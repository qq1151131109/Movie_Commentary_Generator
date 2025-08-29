"""
项目配置管理
"""

import os
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv

# 项目根目录
ROOT_DIR = Path(__file__).parent.parent.absolute()

# 加载环境变量
load_dotenv(ROOT_DIR / '.env')

# 数据目录配置
DATA_DIR = ROOT_DIR / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"
TEMP_DIR = DATA_DIR / "temp"

class Config:
    """项目配置类"""
    
    # 基础配置
    PROJECT_NAME = "Video Narrator"
    VERSION = "1.0.0"
    
    # API 配置 (从环境变量读取)
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.0-flash-exp")
    
    # DeepSeek API 配置
    DEEPSEEK_API_KEY: Optional[str] = os.getenv("DEEPSEEK_API_KEY")
    DEEPSEEK_BASE_URL: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    DEEPSEEK_MODEL: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    
    # 阿里千问 API 配置
    QWEN_API_KEY: Optional[str] = os.getenv("QWEN_API_KEY")
    QWEN_BASE_URL: str = os.getenv("QWEN_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    QWEN_MODEL: str = os.getenv("QWEN_MODEL", "qwen-turbo")
    
    # OpenRouter API 配置
    OPENROUTER_API_KEY: Optional[str] = os.getenv("OPENROUTER_API_KEY")
    OPENROUTER_BASE_URL: str = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
    OPENROUTER_FREE_MODEL: str = os.getenv("OPENROUTER_FREE_MODEL", "deepseek/deepseek-r1-0528:free")
    OPENROUTER_PREMIUM_MODEL: str = os.getenv("OPENROUTER_PREMIUM_MODEL", "google/gemini-2.5-flash")
    
    # 视频处理配置
    FRAME_INTERVAL: int = 3  # 关键帧提取间隔（秒）
    VISION_BATCH_SIZE: int = 10  # 视觉模型批处理大小
    
    # TTS 配置
    TTS_ENGINE: str = os.getenv("TTS_ENGINE", "edge_tts")  # TTS引擎
    TTS_VOICE: str = os.getenv("TTS_VOICE", "zh-CN-XiaoyiNeural")  # Edge TTS 声音
    TTS_RATE: str = os.getenv("TTS_RATE", "+0%")  # 语速
    TTS_PITCH: str = os.getenv("TTS_PITCH", "+0Hz")  # 音调
    
    # MiniMax TTS 配置
    MINIMAX_API_KEY: Optional[str] = os.getenv("MINIMAX_API_KEY")
    MINIMAX_BASE_URL: str = os.getenv("MINIMAX_BASE_URL", "https://api.minimaxi.com/v1/text_to_speech")
    MINIMAX_VOICE_ID: str = os.getenv("MINIMAX_VOICE_ID", "female-tianmei-jingpin")
    MINIMAX_SPEED: float = float(os.getenv("MINIMAX_SPEED", "1.0"))
    
    # 输出配置
    OUTPUT_VIDEO_QUALITY: str = "medium"  # low, medium, high
    OUTPUT_RESOLUTION: tuple = (1920, 1080)  # 输出分辨率
    
    @classmethod
    def validate(cls):
        """验证必需的配置项"""
        missing_configs = []
        
        # 验证LLM配置 - 至少需要一个可用的API
        available_llms = []
        if cls.OPENAI_API_KEY:
            available_llms.append("OpenAI")
        if cls.GEMINI_API_KEY:
            available_llms.append("Gemini")
        if cls.DEEPSEEK_API_KEY:
            available_llms.append("DeepSeek")
        if cls.QWEN_API_KEY:
            available_llms.append("Qwen")
        if cls.OPENROUTER_API_KEY:
            available_llms.append("OpenRouter")
            
        if not available_llms:
            missing_configs.append("至少需要配置一个LLM API密钥 (OpenAI/Gemini/DeepSeek/Qwen/OpenRouter)")
        
        # 验证TTS配置
        if cls.TTS_ENGINE == "minimax" and not cls.MINIMAX_API_KEY:
            missing_configs.append("使用MiniMax TTS需要配置 MINIMAX_API_KEY")
        elif cls.TTS_ENGINE not in ["edge_tts", "minimax"]:
            missing_configs.append(f"不支持的TTS引擎: {cls.TTS_ENGINE}")
            
        if missing_configs:
            raise ValueError(f"缺少必需配置: {', '.join(missing_configs)}")
    
    @classmethod
    def get_llm_config(cls) -> dict:
        """获取LLM配置 - 按优先级自动选择可用的API"""
        
        # 优先级顺序：OpenAI > DeepSeek > OpenRouter > Qwen > Gemini
        # 注意：Gemini主要用于视频分析，文案生成优先使用其他API
        
        if cls.OPENAI_API_KEY:
            return {
                "provider": "openai",
                "api_key": cls.OPENAI_API_KEY,
                "base_url": cls.OPENAI_BASE_URL,
                "model": cls.OPENAI_MODEL
            }
        elif cls.DEEPSEEK_API_KEY:
            return {
                "provider": "deepseek",
                "api_key": cls.DEEPSEEK_API_KEY,
                "base_url": cls.DEEPSEEK_BASE_URL,
                "model": cls.DEEPSEEK_MODEL
            }
        elif cls.OPENROUTER_API_KEY:
            return {
                "provider": "openrouter",
                "api_key": cls.OPENROUTER_API_KEY,
                "base_url": cls.OPENROUTER_BASE_URL,
                "model": cls.OPENROUTER_FREE_MODEL  # 优先使用免费模型
            }
        elif cls.QWEN_API_KEY:
            return {
                "provider": "qwen",
                "api_key": cls.QWEN_API_KEY,
                "base_url": cls.QWEN_BASE_URL,
                "model": cls.QWEN_MODEL
            }
        elif cls.GEMINI_API_KEY:
            return {
                "provider": "gemini",
                "api_key": cls.GEMINI_API_KEY,
                "model": cls.GEMINI_MODEL
            }
        else:
            raise ValueError("未配置可用的LLM服务")
    
    @classmethod
    def get_vision_llm_config(cls) -> dict:
        """获取视觉LLM配置 - 专门用于视频分析"""
        
        # 视觉模型优先级：Gemini > OpenRouter > Qwen > OpenAI
        if cls.GEMINI_API_KEY:
            return {
                "provider": "gemini",
                "api_key": cls.GEMINI_API_KEY,
                "model": cls.GEMINI_MODEL
            }
        elif cls.OPENROUTER_API_KEY:
            # 使用支持视觉的模型
            return {
                "provider": "openrouter",
                "api_key": cls.OPENROUTER_API_KEY,
                "base_url": cls.OPENROUTER_BASE_URL,
                "model": cls.OPENROUTER_PREMIUM_MODEL  # 视觉任务使用高性能模型
            }
        elif cls.QWEN_API_KEY:
            return {
                "provider": "qwen",
                "api_key": cls.QWEN_API_KEY,
                "base_url": cls.QWEN_BASE_URL,
                "model": cls.QWEN_MODEL
            }
        elif cls.OPENAI_API_KEY:
            return {
                "provider": "openai",
                "api_key": cls.OPENAI_API_KEY,
                "base_url": cls.OPENAI_BASE_URL,
                "model": cls.OPENAI_MODEL
            }
        else:
            # 回退到通用LLM配置
            return cls.get_llm_config()

# 全局配置实例
config = Config()