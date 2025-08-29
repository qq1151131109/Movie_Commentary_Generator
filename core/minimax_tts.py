"""
MiniMax TTS语音合成模块
"""

import os
import json
import base64
import asyncio
import requests
from pathlib import Path
from typing import Dict, Optional
from loguru import logger

from config import config, TEMP_DIR


class MinimaxTTS:
    """MiniMax TTS语音合成器"""
    
    def __init__(self):
        self.api_key = config.MINIMAX_API_KEY
        self.base_url = config.MINIMAX_BASE_URL
        self.voice_id = config.MINIMAX_VOICE_ID
        self.speed = config.MINIMAX_SPEED
        
        if not self.api_key:
            raise ValueError("未配置MiniMax API密钥，请在.env文件中设置MINIMAX_API_KEY")
        
        # 确保临时目录存在
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        logger.info(f"MiniMax TTS初始化完成，使用声音: {self.voice_id}")
    
    async def synthesize_text(self, text: str, output_path: str = None) -> str:
        """
        合成单段文本为语音
        
        Args:
            text: 要合成的文本
            output_path: 输出文件路径，如果为None则使用临时文件
            
        Returns:
            str: 生成的音频文件路径
        """
        if not text or not text.strip():
            raise ValueError("文本内容不能为空")
        
        # 生成输出路径
        if output_path is None:
            output_path = TEMP_DIR / f"minimax_tts_{hash(text) % 1000000}.mp3"
        
        logger.debug(f"MiniMax合成文本: {text[:50]}...")
        
        try:
            # 准备请求数据
            request_data = {
                "model": "speech-01",
                "text": text,
                "voice_id": self.voice_id,
                "speed": self.speed,
                "vol": 1.0,  # 音量
                "pitch": 0,   # 音调
                "audio_sample_rate": 32000,  # 采样率
                "bitrate": 128000,  # 比特率
                "format": "mp3",  # 输出格式
                "channel": 1  # 单声道
            }
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # 异步调用API
            response = await asyncio.to_thread(
                self._make_request, 
                request_data, 
                headers
            )
            
            # 处理响应
            if response.status_code == 200:
                # 检查响应内容类型
                content_type = response.headers.get('content-type', '').lower()
                
                if 'audio' in content_type or 'mp3' in content_type:
                    # 直接返回的是音频数据
                    with open(output_path, 'wb') as f:
                        f.write(response.content)
                    logger.debug(f"直接保存音频数据，大小: {len(response.content)} bytes")
                else:
                    # 尝试解析JSON格式
                    try:
                        response_data = response.json()
                        
                        # 检查是否有音频数据
                        if "audio_file" in response_data:
                            audio_data = base64.b64decode(response_data["audio_file"])
                            with open(output_path, 'wb') as f:
                                f.write(audio_data)
                        elif "data" in response_data and "audio" in response_data["data"]:
                            audio_data = base64.b64decode(response_data["data"]["audio"])
                            with open(output_path, 'wb') as f:
                                f.write(audio_data)
                        else:
                            # 如果JSON中没有音频数据，尝试直接保存响应内容
                            with open(output_path, 'wb') as f:
                                f.write(response.content)
                            logger.debug("JSON中未找到音频数据，直接保存响应内容")
                    except json.JSONDecodeError:
                        # 如果不是JSON，直接保存为音频文件
                        with open(output_path, 'wb') as f:
                            f.write(response.content)
                        logger.debug("响应非JSON格式，直接保存为音频文件")
                
                # 验证文件是否生成成功
                if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
                    raise Exception("音频文件生成失败")
                
                logger.debug(f"MiniMax语音合成完成: {output_path}")
                return str(output_path)
            else:
                error_msg = f"MiniMax API调用失败: {response.status_code} - {response.text}"
                logger.error(error_msg)
                raise Exception(error_msg)
                
        except Exception as e:
            logger.error(f"MiniMax语音合成失败: {str(e)}")
            raise
    
    def _make_request(self, data: Dict, headers: Dict) -> requests.Response:
        """发起HTTP请求"""
        logger.debug(f"发送请求到: {self.base_url}")
        logger.debug(f"请求数据: {data}")
        
        response = requests.post(
            self.base_url,
            json=data,
            headers=headers,
            timeout=60  # 60秒超时
        )
        
        logger.debug(f"响应状态码: {response.status_code}")
        logger.debug(f"响应内容: {response.text[:500]}...")  # 只显示前500字符
        
        return response
    
    def get_available_voices(self) -> Dict[str, str]:
        """获取可用的声音列表"""
        # MiniMax支持的部分声音ID（根据文档）
        voices = {
            "female-tianmei-jingpin": "甜美女声-精品",
            "female-tianmei": "甜美女声",
            "male-qinlang": "亲朗男声",
            "female-shaonv": "少女女声",
            "male-yingqi": "英气男声",
            "female-chengshu": "成熟女声",
            "male-chengshu": "成熟男声",
            "female-wennuan": "温暖女声",
            "male-zhonghou": "中厚男声",
            "female-zhigang": "直刚女声"
        }
        return voices
    
    def set_voice(self, voice_id: str):
        """设置声音ID"""
        available_voices = self.get_available_voices()
        if voice_id not in available_voices:
            logger.warning(f"声音ID '{voice_id}' 可能不受支持，建议使用: {list(available_voices.keys())}")
        
        self.voice_id = voice_id
        logger.info(f"MiniMax声音设置为: {voice_id}")
    
    def set_speed(self, speed: float):
        """设置语速 (0.5-2.0)"""
        if not 0.5 <= speed <= 2.0:
            raise ValueError("语速必须在0.5-2.0之间")
        
        self.speed = speed
        logger.info(f"MiniMax语速设置为: {speed}")
    
    async def test_connection(self) -> bool:
        """测试MiniMax API连接"""
        try:
            test_text = "这是一个语音合成测试。"
            test_path = TEMP_DIR / "minimax_test.mp3"
            
            await self.synthesize_text(test_text, test_path)
            
            # 清理测试文件
            if test_path.exists():
                test_path.unlink()
            
            logger.info("MiniMax API连接测试成功")
            return True
            
        except Exception as e:
            logger.error(f"MiniMax API连接测试失败: {str(e)}")
            return False