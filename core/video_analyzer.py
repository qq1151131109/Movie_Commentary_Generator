"""
视频帧分析模块 - 提取关键画面并理解内容
"""

import os
import base64
import asyncio
from io import BytesIO
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from PIL import Image
import google.generativeai as genai
import openai
from moviepy import VideoFileClip
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from config import config


class VideoAnalyzer:
    """视频分析器 - 提取关键帧并使用AI理解内容"""
    
    def __init__(self):
        self.llm_config = config.get_vision_llm_config()
        self._setup_client()
    
    def _setup_client(self):
        """初始化AI客户端"""
        provider = self.llm_config["provider"]
        
        if provider == "gemini":
            genai.configure(api_key=self.llm_config["api_key"])
            self.model = genai.GenerativeModel(self.llm_config["model"])
            logger.info(f"已配置 Gemini 客户端: {self.llm_config['model']}")
            
        elif provider in ["openai", "openrouter", "qwen"]:
            # OpenAI兼容的多模态API
            self.client = openai.OpenAI(
                api_key=self.llm_config["api_key"],
                base_url=self.llm_config.get("base_url", "https://api.openai.com/v1")
            )
            self.model_name = self.llm_config["model"]
            logger.info(f"已配置 {provider.upper()} 客户端: {self.model_name}")
            
        else:
            raise ValueError(f"暂不支持的视觉LLM提供商: {provider}")
    
    def extract_key_frames(self, video_path: str, interval: int = None) -> List[Tuple[float, Image.Image]]:
        """
        从视频中提取关键帧
        
        Args:
            video_path: 视频文件路径
            interval: 帧提取间隔（秒），默认使用配置值
            
        Returns:
            List[Tuple[float, Image.Image]]: (时间戳, 图像) 的列表
        """
        if interval is None:
            interval = config.FRAME_INTERVAL
            
        logger.info(f"开始从视频提取关键帧: {video_path}")
        
        frames = []
        
        try:
            with VideoFileClip(video_path) as clip:
                duration = clip.duration
                logger.info(f"视频时长: {duration:.2f}秒")
                
                # 计算提取时间点
                timestamps = []
                current_time = 0
                while current_time < duration:
                    timestamps.append(current_time)
                    current_time += interval
                
                # 提取帧
                for timestamp in timestamps:
                    try:
                        # 获取指定时间点的帧
                        frame_array = clip.get_frame(timestamp)
                        # 转换为PIL图像
                        pil_image = Image.fromarray(frame_array)
                        frames.append((timestamp, pil_image))
                        logger.debug(f"提取帧: {timestamp:.2f}s")
                    except Exception as e:
                        logger.warning(f"提取帧失败 {timestamp:.2f}s: {str(e)}")
                        continue
                
            logger.info(f"成功提取 {len(frames)} 个关键帧")
            return frames
            
        except Exception as e:
            logger.error(f"视频帧提取失败: {str(e)}")
            raise
    
    def _image_to_base64(self, image: Image.Image) -> str:
        """将PIL图像转换为base64字符串"""
        buffer = BytesIO()
        image.save(buffer, format='JPEG', quality=85)
        img_bytes = buffer.getvalue()
        return base64.b64encode(img_bytes).decode('utf-8')
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def _analyze_frames_batch(self, frames_batch: List[Tuple[float, Image.Image]], prompt: str) -> str:
        """
        批量分析视频帧
        
        Args:
            frames_batch: 帧数据批次
            prompt: 分析提示词
            
        Returns:
            str: 分析结果
        """
        try:
            provider = self.llm_config["provider"]
            
            if provider == "gemini":
                # Gemini API处理
                content = [prompt]
                
                for timestamp, image in frames_batch:
                    # 调整图像尺寸以减少token使用
                    image = image.convert('RGB')
                    if image.size[0] > 1024 or image.size[1] > 1024:
                        image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                    
                    content.append(image)
                    content.append(f"[时间戳: {timestamp:.2f}s]")
                
                response = await asyncio.to_thread(self.model.generate_content, content)
                return response.text
                
            elif provider in ["openai", "openrouter", "qwen"]:
                # OpenAI兼容API处理
                messages = [{"role": "system", "content": "你是专业的视频内容分析专家。"}]
                
                # 构建用户消息
                user_content = [{"type": "text", "text": prompt}]
                
                for timestamp, image in frames_batch:
                    # 调整图像尺寸
                    image = image.convert('RGB')
                    if image.size[0] > 1024 or image.size[1] > 1024:
                        image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
                    
                    # 转换为base64
                    base64_image = self._image_to_base64(image)
                    user_content.extend([
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_image}"
                            }
                        },
                        {"type": "text", "text": f"[时间戳: {timestamp:.2f}s]"}
                    ])
                
                messages.append({"role": "user", "content": user_content})
                
                # 添加OpenRouter特殊headers
                extra_headers = {}
                if provider == "openrouter":
                    extra_headers = {
                        "HTTP-Referer": "https://github.com/anthropics/claude-code",
                        "X-Title": "Video Narrator"
                    }
                
                response = await asyncio.to_thread(
                    self.client.chat.completions.create,
                    model=self.model_name,
                    messages=messages,
                    temperature=0.3,
                    max_tokens=4000,
                    extra_headers=extra_headers if extra_headers else None
                )
                return response.choices[0].message.content
                
        except Exception as e:
            logger.error(f"帧分析API调用失败 ({provider}): {str(e)}")
            raise
    
    async def analyze_video_content(self, frames: List[Tuple[float, Image.Image]]) -> Dict:
        """
        分析视频内容，提取剧情信息
        
        Args:
            frames: 提取的关键帧列表
            
        Returns:
            Dict: 视频分析结果
        """
        logger.info(f"开始分析 {len(frames)} 个视频帧")
        
        # 分析提示词
        analysis_prompt = """
请分析这些视频帧，提供以下信息：

1. **场景描述**: 描述每个时间戳对应的主要场景和画面内容
2. **人物信息**: 识别出现的主要角色及其特征
3. **情节要点**: 根据画面推测可能的剧情发展
4. **视觉亮点**: 标记重要的视觉元素（特效、转场、关键动作等）
5. **情感氛围**: 分析画面传达的情感基调

请按时间顺序整理分析结果，每个时间戳对应一段描述。
保持客观描述，重点关注视觉可见的内容。

输出格式：
```json
{
    "overall_summary": "整体视频内容概述",
    "frame_analysis": [
        {
            "timestamp": 0.0,
            "scene_description": "场景描述",
            "characters": ["角色列表"],
            "plot_points": ["情节要点"],
            "visual_highlights": ["视觉亮点"],
            "emotional_tone": "情感基调"
        }
    ]
}
```
"""
        
        # 分批处理帧数据
        batch_size = config.VISION_BATCH_SIZE
        all_results = []
        
        for i in range(0, len(frames), batch_size):
            batch = frames[i:i + batch_size]
            logger.info(f"处理批次 {i//batch_size + 1}/{(len(frames) + batch_size - 1)//batch_size}")
            
            try:
                result = await self._analyze_frames_batch(batch, analysis_prompt)
                all_results.append(result)
                
                # 避免API限频
                await asyncio.sleep(1)
                
            except Exception as e:
                logger.error(f"批次分析失败: {str(e)}")
                continue
        
        # 整合分析结果
        combined_analysis = {
            "total_frames": len(frames),
            "batch_results": all_results,
            "analysis_summary": "视频帧分析完成"
        }
        
        logger.info("视频内容分析完成")
        return combined_analysis
    
    async def process_video(self, video_path: str) -> Dict:
        """
        完整的视频处理流程
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            Dict: 完整的视频分析结果
        """
        logger.info(f"开始处理视频: {video_path}")
        
        # 检查文件存在性
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        # 1. 提取关键帧
        frames = self.extract_key_frames(video_path)
        
        if not frames:
            raise ValueError("未能提取到有效的视频帧")
        
        # 2. 分析视频内容
        analysis_result = await self.analyze_video_content(frames)
        
        # 3. 保存分析结果
        analysis_result.update({
            "video_path": video_path,
            "total_frames_extracted": len(frames),
            "frame_timestamps": [t for t, _ in frames]
        })
        
        logger.info("视频处理完成")
        return analysis_result