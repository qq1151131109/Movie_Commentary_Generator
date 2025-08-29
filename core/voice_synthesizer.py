"""
语音合成模块 - 支持Edge TTS和MiniMax TTS的高质量中文语音生成
"""

import os
import asyncio
import tempfile
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import edge_tts
from pydub import AudioSegment
from loguru import logger
from tqdm import tqdm

from config import config, TEMP_DIR
from .minimax_tts import MinimaxTTS


class VoiceSynthesizer:
    """语音合成器 - 支持多种TTS引擎"""
    
    def __init__(self):
        self.engine = config.TTS_ENGINE
        self.voice = config.TTS_VOICE
        self.rate = config.TTS_RATE
        self.pitch = config.TTS_PITCH
        
        # 初始化对应的TTS引擎
        if self.engine == "minimax":
            self.minimax_tts = MinimaxTTS()
            logger.info(f"语音合成器初始化完成，使用MiniMax TTS")
        elif self.engine == "edge_tts":
            self.minimax_tts = None
            logger.info(f"语音合成器初始化完成，使用Edge TTS，声音: {self.voice}")
        else:
            raise ValueError(f"不支持的TTS引擎: {self.engine}")
        
        # 确保临时目录存在
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
    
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
        
        # 根据引擎类型选择不同的实现
        if self.engine == "minimax":
            return await self._synthesize_with_minimax(text, output_path)
        elif self.engine == "edge_tts":
            return await self._synthesize_with_edge_tts(text, output_path)
        else:
            raise ValueError(f"不支持的TTS引擎: {self.engine}")
    
    async def _synthesize_with_minimax(self, text: str, output_path: str = None) -> str:
        """使用MiniMax TTS合成语音"""
        if output_path is None:
            output_path = TEMP_DIR / f"minimax_tts_{hash(text) % 1000000}.mp3"
        
        return await self.minimax_tts.synthesize_text(text, output_path)
    
    async def _synthesize_with_edge_tts(self, text: str, output_path: str = None) -> str:
        """使用Edge TTS合成语音"""
        if output_path is None:
            output_path = TEMP_DIR / f"edge_tts_{hash(text) % 1000000}.wav"
        
        logger.debug(f"合成文本: {text[:50]}...")
        
        try:
            # 创建TTS通信对象
            communicate = edge_tts.Communicate(text, self.voice, rate=self.rate, pitch=self.pitch)
            
            # 保存音频
            await communicate.save(str(output_path))
            
            # 验证文件是否生成成功
            if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
                raise Exception("音频文件生成失败")
            
            logger.debug(f"语音合成完成: {output_path}")
            return str(output_path)
            
        except Exception as e:
            logger.error(f"语音合成失败: {str(e)}")
            raise
    
    async def synthesize_script_segments(self, script_data: Dict) -> List[Dict]:
        """
        为脚本片段批量合成语音
        
        Args:
            script_data: 脚本数据，包含script_segments
            
        Returns:
            List[Dict]: 包含音频路径的片段列表
        """
        if "script_segments" not in script_data:
            raise ValueError("脚本数据缺少segments信息")
        
        segments = script_data["script_segments"]
        logger.info(f"开始为 {len(segments)} 个脚本片段合成语音")
        
        audio_segments = []
        
        # 使用tqdm显示进度
        with tqdm(total=len(segments), desc="语音合成") as pbar:
            for i, segment in enumerate(segments):
                try:
                    # 获取文案文本
                    narration_text = segment.get("narration_text", "")
                    if not narration_text.strip():
                        logger.warning(f"片段{i+1}文案为空，跳过")
                        pbar.update(1)
                        continue
                    
                    # 生成音频文件路径
                    audio_filename = f"narration_segment_{i+1:03d}.wav"
                    audio_path = TEMP_DIR / audio_filename
                    
                    # 合成语音
                    generated_path = await self.synthesize_text(narration_text, audio_path)
                    
                    # 获取音频时长
                    audio_duration = self.get_audio_duration(generated_path)
                    
                    # 创建音频片段信息
                    audio_segment = {
                        "segment_id": segment.get("segment_id", i + 1),
                        "original_start_time": segment.get("start_time", 0.0),
                        "original_end_time": segment.get("end_time", 30.0),
                        "narration_text": narration_text,
                        "audio_path": generated_path,
                        "audio_duration": audio_duration,
                        "narration_type": segment.get("narration_type", "default"),
                        "emotion_tone": segment.get("emotion_tone", "neutral")
                    }
                    
                    audio_segments.append(audio_segment)
                    logger.debug(f"片段{i+1}语音合成完成，时长: {audio_duration:.2f}s")
                    
                except Exception as e:
                    logger.error(f"片段{i+1}语音合成失败: {str(e)}")
                    continue
                finally:
                    pbar.update(1)
                
                # 避免过快请求
                await asyncio.sleep(0.1)
        
        logger.info(f"语音合成完成，成功生成 {len(audio_segments)} 个音频片段")
        return audio_segments
    
    def get_audio_duration(self, audio_path: str) -> float:
        """获取音频文件时长"""
        try:
            # 根据文件扩展名选择合适的加载方法
            if audio_path.lower().endswith('.mp3'):
                audio = AudioSegment.from_mp3(audio_path)
            elif audio_path.lower().endswith('.wav'):
                # 对于MiniMax生成的文件，可能实际是MP3但扩展名是.wav
                try:
                    audio = AudioSegment.from_wav(audio_path)
                except:
                    # 如果WAV格式失败，尝试MP3格式
                    audio = AudioSegment.from_mp3(audio_path)
            else:
                # 尝试自动检测格式
                audio = AudioSegment.from_file(audio_path)
            
            return len(audio) / 1000.0  # 转换为秒
        except Exception as e:
            logger.warning(f"获取音频时长失败: {str(e)}")
            return 0.0
    
    def merge_audio_segments(self, audio_segments: List[Dict], output_path: str = None) -> str:
        """
        合并多个音频片段为完整的解说音频
        
        Args:
            audio_segments: 音频片段列表
            output_path: 输出文件路径
            
        Returns:
            str: 合并后的音频文件路径
        """
        if not audio_segments:
            raise ValueError("音频片段列表为空")
        
        if output_path is None:
            output_path = TEMP_DIR / "merged_narration.wav"
        
        logger.info(f"合并 {len(audio_segments)} 个音频片段")
        
        try:
            # 创建空的音频对象
            merged_audio = AudioSegment.empty()
            
            for i, segment in enumerate(audio_segments):
                audio_path = segment["audio_path"]
                
                if not os.path.exists(audio_path):
                    logger.warning(f"音频文件不存在: {audio_path}")
                    continue
                
                # 加载音频片段
                segment_audio = AudioSegment.from_wav(audio_path)
                
                # 添加到合并音频中
                merged_audio += segment_audio
                
                # 如果不是最后一个片段，添加短暂停顿
                if i < len(audio_segments) - 1:
                    pause = AudioSegment.silent(duration=500)  # 0.5秒停顿
                    merged_audio += pause
                
                logger.debug(f"已合并片段{i+1}: {audio_path}")
            
            # 导出合并后的音频
            merged_audio.export(str(output_path), format="wav")
            
            logger.info(f"音频合并完成: {output_path}")
            logger.info(f"合并后音频时长: {len(merged_audio) / 1000.0:.2f}s")
            
            return str(output_path)
            
        except Exception as e:
            logger.error(f"音频合并失败: {str(e)}")
            raise
    
    def adjust_audio_timing(self, audio_segments: List[Dict], total_video_duration: float) -> List[Dict]:
        """
        调整音频片段的时间安排，使其与视频时长匹配
        
        Args:
            audio_segments: 音频片段列表
            total_video_duration: 视频总时长
            
        Returns:
            List[Dict]: 调整后的音频片段列表
        """
        if not audio_segments:
            return audio_segments
        
        logger.info(f"调整音频时间安排，视频时长: {total_video_duration:.2f}s")
        
        # 计算总的音频时长
        total_audio_duration = sum(seg["audio_duration"] for seg in audio_segments)
        
        # 计算时间缩放因子
        if total_audio_duration > total_video_duration * 0.8:  # 音频占视频80%时长
            scale_factor = (total_video_duration * 0.8) / total_audio_duration
            logger.info(f"音频过长，缩放因子: {scale_factor:.2f}")
        else:
            scale_factor = 1.0
        
        # 重新分配时间
        current_time = 0.0
        for segment in audio_segments:
            adjusted_duration = segment["audio_duration"] * scale_factor
            
            segment["adjusted_start_time"] = current_time
            segment["adjusted_end_time"] = current_time + adjusted_duration
            segment["adjusted_duration"] = adjusted_duration
            
            current_time += adjusted_duration + 0.5  # 添加0.5秒间隔
        
        logger.info("音频时间调整完成")
        return audio_segments
    
    def create_silence(self, duration: float, output_path: str = None) -> str:
        """
        创建指定时长的静音音频
        
        Args:
            duration: 时长（秒）
            output_path: 输出路径
            
        Returns:
            str: 静音音频文件路径
        """
        if output_path is None:
            output_path = TEMP_DIR / f"silence_{duration:.1f}s.wav"
        
        # 创建静音
        silence = AudioSegment.silent(duration=int(duration * 1000))
        silence.export(str(output_path), format="wav")
        
        logger.debug(f"创建静音音频: {duration:.1f}s -> {output_path}")
        return str(output_path)
    
    async def process_narration_audio(self, script_data: Dict, total_video_duration: float = None) -> Dict:
        """
        完整的解说音频处理流程
        
        Args:
            script_data: 脚本数据
            total_video_duration: 视频总时长（可选）
            
        Returns:
            Dict: 音频处理结果
        """
        logger.info("开始解说音频处理流程")
        
        # 1. 为脚本片段合成语音
        audio_segments = await self.synthesize_script_segments(script_data)
        
        if not audio_segments:
            raise ValueError("没有成功生成任何音频片段")
        
        # 2. 调整音频时间（如果提供了视频时长）
        if total_video_duration:
            audio_segments = self.adjust_audio_timing(audio_segments, total_video_duration)
        
        # 3. 合并为完整音频
        merged_audio_path = self.merge_audio_segments(audio_segments)
        
        # 4. 计算统计信息
        total_segments = len(audio_segments)
        total_audio_duration = sum(seg["audio_duration"] for seg in audio_segments)
        
        result = {
            "audio_segments": audio_segments,
            "merged_audio_path": merged_audio_path,
            "total_segments": total_segments,
            "total_audio_duration": total_audio_duration,
            "voice_settings": {
                "voice": self.voice,
                "rate": self.rate,
                "pitch": self.pitch
            }
        }
        
        logger.info(f"解说音频处理完成，总时长: {total_audio_duration:.2f}s")
        return result
    
    def cleanup_temp_files(self, audio_segments: List[Dict] = None):
        """清理临时音频文件"""
        try:
            if audio_segments:
                for segment in audio_segments:
                    audio_path = segment.get("audio_path")
                    if audio_path and os.path.exists(audio_path):
                        os.remove(audio_path)
                        logger.debug(f"删除临时文件: {audio_path}")
            
            logger.info("临时文件清理完成")
        except Exception as e:
            logger.warning(f"清理临时文件失败: {str(e)}")
    
    @staticmethod
    def get_available_voices() -> List[str]:
        """获取可用的Edge TTS声音列表"""
        try:
            # 这是一些常用的中文声音
            chinese_voices = [
                "zh-CN-XiaoyiNeural",      # 晓伊 (女)
                "zh-CN-YunjianNeural",     # 云健 (男)  
                "zh-CN-YunxiNeural",       # 云希 (男)
                "zh-CN-YunxiaNeural",      # 云夏 (男)
                "zh-CN-YunyangNeural",     # 云扬 (男)
                "zh-CN-XiaohanNeural",     # 晓涵 (女)
                "zh-CN-XiaomoNeural",      # 晓墨 (女)  
                "zh-CN-XiaoqiuNeural",     # 晓秋 (女)
                "zh-CN-XiaoruiNeural",     # 晓睿 (女)
                "zh-CN-XiaoshuangNeural",  # 晓双 (女)
                "zh-CN-XiaoxuanNeural",    # 晓萱 (女)
                "zh-CN-XiaoyanNeural",     # 晓颜 (女)
                "zh-CN-XiaoyouNeural",     # 晓悠 (女)
                "zh-CN-XiaozhenNeural"     # 晓甄 (女)
            ]
            return chinese_voices
        except Exception as e:
            logger.error(f"获取声音列表失败: {str(e)}")
            return ["zh-CN-XiaoyiNeural"]  # 返回默认声音