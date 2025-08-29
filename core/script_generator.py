"""
解说文案生成模块 - 基于LLM的智能文案创作
"""

import json
import asyncio
from typing import Dict, List, Optional, Union
from dataclasses import dataclass
from enum import Enum
import openai
import google.generativeai as genai
import requests
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

from config import config
from prompts.narration_prompts import (
    SHORT_DRAMA_NARRATION_PROMPT,
    DOCUMENTARY_NARRATION_PROMPT, 
    ENTERTAINMENT_NARRATION_PROMPT
)


class NarrationType(Enum):
    """解说类型枚举"""
    SHORT_DRAMA = "short_drama"
    DOCUMENTARY = "documentary"
    ENTERTAINMENT = "entertainment"


@dataclass
class ScriptSegment:
    """解说脚本片段"""
    segment_id: int
    start_time: float
    end_time: float
    narration_text: str
    narration_type: str
    emotion_tone: str
    key_points: List[str]


class ScriptGenerator:
    """解说脚本生成器"""
    
    def __init__(self):
        self.llm_config = config.get_llm_config()
        self._setup_client()
    
    def _setup_client(self):
        """初始化LLM客户端"""
        provider = self.llm_config["provider"]
        
        if provider in ["openai", "deepseek", "qwen", "openrouter"]:
            # OpenAI兼容的API
            self.client = openai.OpenAI(
                api_key=self.llm_config["api_key"],
                base_url=self.llm_config.get("base_url", "https://api.openai.com/v1")
            )
            self.model_name = self.llm_config["model"]
            logger.info(f"已配置 {provider.upper()} 客户端: {self.model_name}")
            
        elif provider == "gemini":
            genai.configure(api_key=self.llm_config["api_key"])
            self.client = genai.GenerativeModel(self.llm_config["model"])
            self.model_name = self.llm_config["model"]
            logger.info(f"已配置 Gemini 客户端: {self.model_name}")
            
        else:
            raise ValueError(f"不支持的LLM提供商: {provider}")
    
    def _get_prompt_template(self, narration_type: NarrationType) -> str:
        """获取对应类型的提示词模板"""
        prompt_map = {
            NarrationType.SHORT_DRAMA: SHORT_DRAMA_NARRATION_PROMPT,
            NarrationType.DOCUMENTARY: DOCUMENTARY_NARRATION_PROMPT,
            NarrationType.ENTERTAINMENT: ENTERTAINMENT_NARRATION_PROMPT
        }
        return prompt_map.get(narration_type, SHORT_DRAMA_NARRATION_PROMPT)
    
    def _prepare_prompt_data(self, video_analysis: Dict, subtitle_data: Dict) -> Dict:
        """准备提示词所需的数据"""
        
        # 处理视频分析数据
        video_summary = "无视频分析数据"
        if video_analysis and "batch_results" in video_analysis:
            video_summary = "\n".join(video_analysis["batch_results"])
        
        # 处理字幕数据
        subtitle_text = "无字幕数据"
        if subtitle_data and "dialogue_segments" in subtitle_data:
            segments = subtitle_data["dialogue_segments"][:20]  # 限制长度
            subtitle_text = "\n".join([
                f"{seg['timestamp']}: {seg['text']}" 
                for seg in segments
            ])
        
        # 处理关键时刻
        key_moments_text = "无关键时刻"
        if subtitle_data and "key_moments" in subtitle_data:
            moments = subtitle_data["key_moments"][:10]  # 限制长度
            key_moments_text = "\n".join([
                f"{moment['timestamp']:.1f}s: {moment['text']} ({moment['reason']})"
                for moment in moments
            ])
        
        return {
            "video_analysis": video_summary,
            "subtitle_content": subtitle_text,
            "key_moments": key_moments_text
        }
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    async def _generate_with_llm(self, prompt: str) -> str:
        """调用LLM生成内容"""
        try:
            provider = self.llm_config["provider"]
            
            if provider in ["openai", "deepseek", "qwen", "openrouter"]:
                # 对于OpenRouter，添加特殊的headers
                extra_headers = {}
                if provider == "openrouter":
                    extra_headers = {
                        "HTTP-Referer": "https://github.com/anthropics/claude-code",
                        "X-Title": "Video Narrator"
                    }
                
                response = await asyncio.to_thread(
                    self.client.chat.completions.create,
                    model=self.model_name,
                    messages=[
                        {"role": "system", "content": "你是专业的影视解说文案创作专家。"},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.7,
                    max_tokens=4000,
                    extra_headers=extra_headers if extra_headers else None
                )
                return response.choices[0].message.content
                
            elif provider == "gemini":
                response = await asyncio.to_thread(
                    self.client.generate_content,
                    prompt,
                    generation_config=genai.types.GenerationConfig(
                        temperature=0.7,
                        max_output_tokens=4000
                    )
                )
                return response.text
                
        except Exception as e:
            logger.error(f"LLM调用失败 ({provider}): {str(e)}")
            raise
    
    def _parse_script_response(self, response_text: str) -> Dict:
        """解析LLM返回的脚本内容"""
        try:
            # 尝试提取JSON部分
            response_text = response_text.strip()
            
            # 寻找JSON代码块
            if "```json" in response_text:
                start = response_text.find("```json") + 7
                end = response_text.find("```", start)
                json_text = response_text[start:end].strip()
            elif "```" in response_text:
                start = response_text.find("```") + 3
                end = response_text.find("```", start)
                json_text = response_text[start:end].strip()
            else:
                # 尝试直接解析
                json_text = response_text
            
            # 解析JSON
            script_data = json.loads(json_text)
            logger.info("成功解析脚本JSON数据")
            return script_data
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON解析失败: {str(e)}")
            logger.debug(f"原始响应: {response_text}")
            
            # 返回备用格式
            return {
                "script_segments": [{
                    "segment_id": 1,
                    "start_time": 0.0,
                    "end_time": 30.0,
                    "narration_text": "解析失败，使用默认文案",
                    "narration_type": "default",
                    "emotion_tone": "neutral",
                    "key_points": []
                }],
                "overall_theme": "解析错误",
                "parse_error": str(e),
                "raw_response": response_text
            }
    
    def _validate_script_segments(self, script_data: Dict) -> Dict:
        """验证和修正脚本片段"""
        if "script_segments" not in script_data:
            logger.warning("脚本数据缺少segment信息")
            return script_data
        
        segments = script_data["script_segments"]
        valid_segments = []
        
        for i, segment in enumerate(segments):
            # 确保必需字段存在
            if not isinstance(segment, dict):
                continue
            
            # 修正缺失的字段
            validated_segment = {
                "segment_id": segment.get("segment_id", i + 1),
                "start_time": float(segment.get("start_time", 0.0)),
                "end_time": float(segment.get("end_time", 30.0)),
                "narration_text": str(segment.get("narration_text", "")),
                "narration_type": segment.get("narration_type", "default"),
                "emotion_tone": segment.get("emotion_tone", "neutral"),
                "key_points": segment.get("key_points", [])
            }
            
            # 验证时间逻辑
            if validated_segment["end_time"] <= validated_segment["start_time"]:
                validated_segment["end_time"] = validated_segment["start_time"] + 15.0
            
            # 验证文案长度
            if len(validated_segment["narration_text"]) < 5:
                logger.warning(f"片段{i+1}文案过短: {validated_segment['narration_text']}")
                continue
            
            valid_segments.append(validated_segment)
        
        script_data["script_segments"] = valid_segments
        logger.info(f"验证完成，保留 {len(valid_segments)} 个有效片段")
        return script_data
    
    async def generate_narration_script(
        self,
        video_analysis: Dict,
        subtitle_data: Dict,
        narration_type: NarrationType = NarrationType.SHORT_DRAMA,
        custom_requirements: str = None
    ) -> Dict:
        """
        生成解说文案
        
        Args:
            video_analysis: 视频分析结果
            subtitle_data: 字幕处理结果
            narration_type: 解说类型
            custom_requirements: 自定义要求
            
        Returns:
            Dict: 解说脚本数据
        """
        logger.info(f"开始生成{narration_type.value}类型解说文案")
        
        # 1. 获取提示词模板
        prompt_template = self._get_prompt_template(narration_type)
        
        # 2. 准备数据
        prompt_data = self._prepare_prompt_data(video_analysis, subtitle_data)
        
        # 3. 填充模板
        filled_prompt = prompt_template.format(**prompt_data)
        
        # 4. 添加自定义要求
        if custom_requirements:
            filled_prompt += f"\n\n# 额外要求\n{custom_requirements}"
        
        logger.debug(f"生成的提示词长度: {len(filled_prompt)} 字符")
        
        # 5. 调用LLM生成
        response = await self._generate_with_llm(filled_prompt)
        
        # 6. 解析响应
        script_data = self._parse_script_response(response)
        
        # 7. 验证和修正
        script_data = self._validate_script_segments(script_data)
        
        # 8. 添加元数据
        script_data.update({
            "narration_type": narration_type.value,
            "generation_timestamp": asyncio.get_event_loop().time(),
            "model_used": self.model_name,
            "total_segments": len(script_data.get("script_segments", []))
        })
        
        logger.info(f"解说文案生成完成，共{script_data['total_segments']}个片段")
        return script_data
    
    def calculate_narration_timing(self, script_data: Dict, total_video_duration: float) -> Dict:
        """
        计算和调整解说时机
        
        Args:
            script_data: 脚本数据
            total_video_duration: 视频总时长
            
        Returns:
            Dict: 调整后的脚本数据
        """
        if "script_segments" not in script_data:
            return script_data
        
        segments = script_data["script_segments"]
        if not segments:
            return script_data
        
        logger.info(f"调整解说时机，视频总时长: {total_video_duration:.1f}s")
        
        # 计算平均每个片段的时长
        avg_duration = total_video_duration / len(segments)
        
        # 重新分配时间
        for i, segment in enumerate(segments):
            start_time = i * avg_duration
            end_time = min(start_time + avg_duration, total_video_duration)
            
            segment["start_time"] = round(start_time, 2)
            segment["end_time"] = round(end_time, 2)
            segment["duration"] = round(end_time - start_time, 2)
        
        logger.info("解说时机调整完成")
        return script_data