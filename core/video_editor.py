"""
视频剪辑和合成模块 - 基于MoviePy的视频编辑功能
"""

import os
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import subprocess
from moviepy import (
    VideoFileClip,
    AudioFileClip, 
    CompositeAudioClip,
    TextClip,
    CompositeVideoClip,
    concatenate_videoclips,
    concatenate_audioclips
)
from moviepy.video.tools.subtitles import SubtitlesClip
from loguru import logger
import tempfile

from config import config, OUTPUT_DIR, TEMP_DIR


class VideoEditor:
    """视频编辑器"""
    
    def __init__(self):
        # 确保输出目录存在
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        TEMP_DIR.mkdir(parents=True, exist_ok=True)
        logger.info("视频编辑器初始化完成")
    
    def load_video(self, video_path: str) -> VideoFileClip:
        """
        加载视频文件
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            VideoFileClip: 视频剪辑对象
        """
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"视频文件不存在: {video_path}")
        
        logger.info(f"加载视频文件: {video_path}")
        
        try:
            clip = VideoFileClip(video_path)
            logger.info(f"视频加载成功 - 时长: {clip.duration:.2f}s, 分辨率: {clip.size}")
            return clip
        except Exception as e:
            logger.error(f"视频文件加载失败: {str(e)}")
            raise
    
    def create_video_segments(self, video_clip: VideoFileClip, audio_segments: List[Dict]) -> List[Dict]:
        """
        根据音频片段创建对应的视频片段
        
        Args:
            video_clip: 原始视频剪辑
            audio_segments: 音频片段列表
            
        Returns:
            List[Dict]: 视频片段信息列表
        """
        logger.info(f"创建 {len(audio_segments)} 个视频片段")
        
        video_segments = []
        video_duration = video_clip.duration
        
        for i, audio_segment in enumerate(audio_segments):
            # 获取时间信息
            start_time = audio_segment.get("adjusted_start_time", audio_segment.get("original_start_time", 0))
            audio_duration = audio_segment.get("adjusted_duration", audio_segment["audio_duration"])
            
            # 确保不超过视频时长
            if start_time >= video_duration:
                start_time = max(0, video_duration - audio_duration)
            
            end_time = min(start_time + audio_duration, video_duration)
            actual_duration = end_time - start_time
            
            # 裁剪视频片段
            try:
                video_subclip = video_clip.subclipped(start_time, end_time)
                
                # 如果音频时长大于视频片段，需要循环播放视频
                if audio_duration > actual_duration:
                    loops_needed = int(audio_duration / actual_duration) + 1
                    looped_clips = [video_subclip] * loops_needed
                    looped_video = concatenate_videoclips(looped_clips)
                    video_subclip = looped_video.subclipped(0, audio_duration)
                
                segment_info = {
                    "segment_id": audio_segment["segment_id"],
                    "video_clip": video_subclip,
                    "start_time": start_time,
                    "end_time": end_time,
                    "duration": actual_duration,
                    "audio_path": audio_segment["audio_path"],
                    "narration_text": audio_segment["narration_text"]
                }
                
                video_segments.append(segment_info)
                logger.debug(f"视频片段{i+1}创建完成: {start_time:.2f}s - {end_time:.2f}s")
                
            except Exception as e:
                logger.error(f"创建视频片段{i+1}失败: {str(e)}")
                continue
        
        logger.info(f"成功创建 {len(video_segments)} 个视频片段")
        return video_segments
    
    def add_narration_audio(self, video_segments: List[Dict]) -> List[VideoFileClip]:
        """
        为视频片段添加解说音频
        
        Args:
            video_segments: 视频片段列表
            
        Returns:
            List[VideoFileClip]: 带有解说音频的视频片段
        """
        logger.info("为视频片段添加解说音频")
        
        processed_clips = []
        
        for segment in video_segments:
            try:
                video_clip = segment["video_clip"]
                audio_path = segment["audio_path"]
                
                if not os.path.exists(audio_path):
                    logger.warning(f"音频文件不存在: {audio_path}")
                    processed_clips.append(video_clip)
                    continue
                
                # 加载解说音频
                narration_audio = AudioFileClip(audio_path)
                
                # 获取原始视频音频（如果有的话）
                original_audio = video_clip.audio
                
                if original_audio is not None:
                    # 降低原始音频音量
                    original_audio = original_audio.with_volume_multiplied(0.3)  # 降到30%
                    
                    # 合并音频
                    composite_audio = CompositeAudioClip([original_audio, narration_audio])
                else:
                    # 只使用解说音频
                    composite_audio = narration_audio
                
                # 将合成音频添加到视频
                final_clip = video_clip.with_audio(composite_audio)
                processed_clips.append(final_clip)
                
                logger.debug(f"片段{segment['segment_id']}音频添加完成")
                
            except Exception as e:
                logger.error(f"片段{segment['segment_id']}音频添加失败: {str(e)}")
                # 添加原视频作为备用
                processed_clips.append(segment["video_clip"])
                continue
        
        logger.info(f"音频添加完成，共处理 {len(processed_clips)} 个片段")
        return processed_clips
    
    def create_subtitle_clip(self, subtitle_text: str, duration: float, video_size: Tuple[int, int]) -> TextClip:
        """
        创建字幕剪辑
        
        Args:
            subtitle_text: 字幕文本
            duration: 显示时长
            video_size: 视频尺寸
            
        Returns:
            TextClip: 字幕剪辑对象
        """
        try:
            # 字幕样式设置
            font_size = max(32, video_size[1] // 25)  # 根据视频高度调整字体大小
            
            text_clip = TextClip(
                text=subtitle_text,
                font="Arial-Unicode",  # 支持中文的字体
                font_size=font_size,
                color="white",
                stroke_color="black",
                stroke_width=2,
                method="caption",
                size=(video_size[0] * 0.8, None)  # 宽度为视频宽度的80%
            ).with_duration(duration).with_position(("center", "bottom")).with_margin(bottom=50)
            
            return text_clip
            
        except Exception as e:
            logger.error(f"创建字幕失败: {str(e)}")
            # 返回空的文本剪辑作为备用
            return TextClip("", duration=duration)
    
    def add_subtitles_to_segments(self, video_clips: List[VideoFileClip], audio_segments: List[Dict]) -> List[VideoFileClip]:
        """
        为视频片段添加字幕
        
        Args:
            video_clips: 视频片段列表
            audio_segments: 音频片段信息（包含解说文本）
            
        Returns:
            List[VideoFileClip]: 带有字幕的视频片段
        """
        logger.info("为视频片段添加字幕")
        
        clips_with_subtitles = []
        
        for i, (video_clip, audio_segment) in enumerate(zip(video_clips, audio_segments)):
            try:
                narration_text = audio_segment.get("narration_text", "")
                
                if not narration_text.strip():
                    clips_with_subtitles.append(video_clip)
                    continue
                
                # 创建字幕剪辑
                subtitle_clip = self.create_subtitle_clip(
                    narration_text, 
                    video_clip.duration, 
                    video_clip.size
                )
                
                # 合成视频和字幕
                final_clip = CompositeVideoClip([video_clip, subtitle_clip])
                clips_with_subtitles.append(final_clip)
                
                logger.debug(f"片段{i+1}字幕添加完成")
                
            except Exception as e:
                logger.error(f"片段{i+1}字幕添加失败: {str(e)}")
                clips_with_subtitles.append(video_clip)
                continue
        
        logger.info(f"字幕添加完成，共处理 {len(clips_with_subtitles)} 个片段")
        return clips_with_subtitles
    
    def merge_video_segments(self, video_clips: List[VideoFileClip], output_path: str = None) -> str:
        """
        合并视频片段为最终视频
        
        Args:
            video_clips: 视频片段列表
            output_path: 输出文件路径
            
        Returns:
            str: 输出视频文件路径
        """
        if not video_clips:
            raise ValueError("视频片段列表为空")
        
        if output_path is None:
            output_path = OUTPUT_DIR / "final_narration_video.mp4"
        
        logger.info(f"合并 {len(video_clips)} 个视频片段")
        
        try:
            # 合并所有视频片段
            final_video = concatenate_videoclips(video_clips, method="compose")
            
            # 设置输出参数
            output_params = {
                "codec": "libx264",
                "audio_codec": "aac",
                "temp_audiofile": str(TEMP_DIR / "temp_audio.m4a"),
                "remove_temp": True
            }
            
            # 根据质量设置调整参数
            if config.OUTPUT_VIDEO_QUALITY == "high":
                output_params.update({"bitrate": "8000k", "audio_bitrate": "320k"})
            elif config.OUTPUT_VIDEO_QUALITY == "medium":
                output_params.update({"bitrate": "4000k", "audio_bitrate": "192k"})
            else:  # low
                output_params.update({"bitrate": "2000k", "audio_bitrate": "128k"})
            
            # 导出最终视频
            final_video.write_videofile(str(output_path), **output_params)
            
            # 清理资源
            final_video.close()
            for clip in video_clips:
                clip.close()
            
            logger.info(f"视频合并完成: {output_path}")
            logger.info(f"最终视频时长: {final_video.duration:.2f}s")
            
            return str(output_path)
            
        except Exception as e:
            logger.error(f"视频合并失败: {str(e)}")
            raise
    
    def optimize_video_for_platform(self, input_path: str, platform: str = "general") -> str:
        """
        针对不同平台优化视频
        
        Args:
            input_path: 输入视频路径
            platform: 目标平台 (general/douyin/kuaishou/xiaohongshu)
            
        Returns:
            str: 优化后的视频路径
        """
        output_path = str(Path(input_path).parent / f"{Path(input_path).stem}_{platform}.mp4")
        
        # 不同平台的优化参数
        platform_configs = {
            "douyin": {
                "size": (720, 1280),  # 竖屏 9:16
                "fps": 30,
                "bitrate": "3000k"
            },
            "kuaishou": {
                "size": (720, 1280),  # 竖屏 9:16  
                "fps": 25,
                "bitrate": "2500k"
            },
            "xiaohongshu": {
                "size": (1080, 1350),  # 4:5
                "fps": 30,
                "bitrate": "4000k"
            },
            "general": {
                "size": (1920, 1080),  # 横屏 16:9
                "fps": 30,
                "bitrate": "4000k"
            }
        }
        
        config_params = platform_configs.get(platform, platform_configs["general"])
        
        try:
            logger.info(f"为{platform}平台优化视频")
            
            video = VideoFileClip(input_path)
            
            # 调整分辨率和帧率
            optimized_video = video.resized(config_params["size"]).with_fps(config_params["fps"])
            
            # 导出优化后的视频
            optimized_video.write_videofile(
                output_path,
                codec="libx264",
                bitrate=config_params["bitrate"],
                audio_codec="aac",
                audio_bitrate="192k"
            )
            
            optimized_video.close()
            video.close()
            
            logger.info(f"视频优化完成: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"视频优化失败: {str(e)}")
            return input_path  # 返回原始视频作为备用
    
    def process_complete_video(self, 
                              video_path: str, 
                              audio_segments: List[Dict], 
                              add_subtitles: bool = True,
                              output_path: str = None) -> str:
        """
        完整的视频处理流程
        
        Args:
            video_path: 原始视频路径
            audio_segments: 音频片段列表
            add_subtitles: 是否添加字幕
            output_path: 输出路径
            
        Returns:
            str: 最终视频文件路径
        """
        logger.info("开始完整视频处理流程")
        
        try:
            # 1. 加载原始视频
            original_video = self.load_video(video_path)
            
            # 2. 创建视频片段
            video_segments = self.create_video_segments(original_video, audio_segments)
            
            if not video_segments:
                raise ValueError("未能创建任何有效的视频片段")
            
            # 3. 添加解说音频
            clips_with_audio = self.add_narration_audio(video_segments)
            
            # 4. 添加字幕（可选）
            if add_subtitles:
                clips_with_subtitles = self.add_subtitles_to_segments(clips_with_audio, audio_segments)
                final_clips = clips_with_subtitles
            else:
                final_clips = clips_with_audio
            
            # 5. 合并为最终视频
            final_video_path = self.merge_video_segments(final_clips, output_path)
            
            # 6. 清理资源
            original_video.close()
            
            logger.info("视频处理流程完成")
            return final_video_path
            
        except Exception as e:
            logger.error(f"视频处理流程失败: {str(e)}")
            raise
    
    def cleanup_temp_files(self):
        """清理临时文件"""
        try:
            import shutil
            if TEMP_DIR.exists():
                for file in TEMP_DIR.glob("*"):
                    if file.is_file():
                        file.unlink()
                        logger.debug(f"删除临时文件: {file}")
            logger.info("临时文件清理完成")
        except Exception as e:
            logger.warning(f"清理临时文件失败: {str(e)}")
    
    def get_video_info(self, video_path: str) -> Dict:
        """
        获取视频基础信息
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            Dict: 视频信息
        """
        try:
            clip = VideoFileClip(video_path)
            info = {
                "duration": clip.duration,
                "fps": clip.fps,
                "size": clip.size,
                "format": Path(video_path).suffix.lower(),
                "file_size": os.path.getsize(video_path) / (1024 * 1024)  # MB
            }
            clip.close()
            return info
        except Exception as e:
            logger.error(f"获取视频信息失败: {str(e)}")
            return {}