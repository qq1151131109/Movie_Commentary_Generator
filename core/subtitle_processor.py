"""
字幕处理模块 - SRT解析和时间戳匹配
"""

import re
import os
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
from pathlib import Path
import pysrt
from loguru import logger


@dataclass
class SubtitleEntry:
    """字幕条目数据类"""
    index: int
    start_time: float  # 秒
    end_time: float   # 秒 
    text: str
    duration: float   # 持续时间


class SubtitleProcessor:
    """字幕处理器"""
    
    def __init__(self):
        pass
    
    def load_srt_file(self, srt_path: str) -> List[SubtitleEntry]:
        """
        加载并解析SRT字幕文件
        
        Args:
            srt_path: SRT文件路径
            
        Returns:
            List[SubtitleEntry]: 字幕条目列表
        """
        if not os.path.exists(srt_path):
            raise FileNotFoundError(f"字幕文件不存在: {srt_path}")
        
        logger.info(f"加载字幕文件: {srt_path}")
        
        try:
            # 使用pysrt解析SRT文件
            subs = pysrt.open(srt_path, encoding='utf-8')
            
            entries = []
            for sub in subs:
                # 转换时间为秒
                start_seconds = self._time_to_seconds(sub.start)
                end_seconds = self._time_to_seconds(sub.end)
                duration = end_seconds - start_seconds
                
                # 清理文本
                clean_text = self._clean_subtitle_text(sub.text)
                
                if clean_text.strip():  # 只保留非空字幕
                    entry = SubtitleEntry(
                        index=sub.index,
                        start_time=start_seconds,
                        end_time=end_seconds,
                        text=clean_text,
                        duration=duration
                    )
                    entries.append(entry)
            
            logger.info(f"成功加载 {len(entries)} 条字幕")
            return entries
            
        except Exception as e:
            logger.error(f"解析SRT文件失败: {str(e)}")
            raise
    
    def _time_to_seconds(self, time_obj) -> float:
        """将pysrt时间对象转换为秒数"""
        return (time_obj.hours * 3600 + 
                time_obj.minutes * 60 + 
                time_obj.seconds + 
                time_obj.milliseconds / 1000.0)
    
    def _clean_subtitle_text(self, text: str) -> str:
        """清理字幕文本"""
        # 移除HTML标签
        text = re.sub(r'<[^>]+>', '', text)
        
        # 移除特殊字符和控制字符
        text = re.sub(r'[\r\n]+', ' ', text)
        text = re.sub(r'\s+', ' ', text)
        
        # 移除常见的字幕标记
        text = re.sub(r'^\d+\s*', '', text)  # 移除开头的数字
        text = re.sub(r'\[.*?\]', '', text)  # 移除方括号内容
        text = re.sub(r'\(.*?\)', '', text)  # 移除圆括号内容（可选）
        
        return text.strip()
    
    def merge_short_subtitles(self, entries: List[SubtitleEntry], min_duration: float = 2.0) -> List[SubtitleEntry]:
        """
        合并过短的字幕条目
        
        Args:
            entries: 原始字幕条目列表
            min_duration: 最小持续时间（秒）
            
        Returns:
            List[SubtitleEntry]: 合并后的字幕条目列表
        """
        if not entries:
            return entries
        
        logger.info(f"合并短字幕，最小时长: {min_duration}s")
        
        merged = []
        current_entry = entries[0]
        
        for i in range(1, len(entries)):
            next_entry = entries[i]
            
            # 如果当前条目太短且与下一条目时间接近，则合并
            if (current_entry.duration < min_duration and 
                next_entry.start_time - current_entry.end_time < 1.0):  # 1秒内
                
                # 合并文本和时间
                merged_text = current_entry.text + " " + next_entry.text
                merged_entry = SubtitleEntry(
                    index=current_entry.index,
                    start_time=current_entry.start_time,
                    end_time=next_entry.end_time,
                    text=merged_text.strip(),
                    duration=next_entry.end_time - current_entry.start_time
                )
                current_entry = merged_entry
            else:
                # 不合并，添加当前条目
                merged.append(current_entry)
                current_entry = next_entry
        
        # 添加最后一个条目
        merged.append(current_entry)
        
        logger.info(f"字幕合并完成: {len(entries)} -> {len(merged)} 条")
        return merged
    
    def extract_dialogue_segments(self, entries: List[SubtitleEntry]) -> List[Dict]:
        """
        提取对话片段，用于后续的剧情分析
        
        Args:
            entries: 字幕条目列表
            
        Returns:
            List[Dict]: 对话片段列表
        """
        segments = []
        
        for entry in entries:
            segment = {
                "start_time": entry.start_time,
                "end_time": entry.end_time,
                "duration": entry.duration,
                "text": entry.text,
                "timestamp": f"{self._seconds_to_timestamp(entry.start_time)} --> {self._seconds_to_timestamp(entry.end_time)}"
            }
            segments.append(segment)
        
        logger.info(f"提取 {len(segments)} 个对话片段")
        return segments
    
    def _seconds_to_timestamp(self, seconds: float) -> str:
        """将秒数转换为时间戳格式"""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"
    
    def find_key_moments(self, entries: List[SubtitleEntry], keywords: List[str] = None) -> List[Dict]:
        """
        根据关键词找出重要时刻
        
        Args:
            entries: 字幕条目列表
            keywords: 关键词列表（可选）
            
        Returns:
            List[Dict]: 关键时刻列表
        """
        if keywords is None:
            # 默认关键词（情感强烈的词汇）
            keywords = [
                "不是", "为什么", "怎么可能", "不可能", "什么", "天哪", 
                "我的", "你们", "他们", "爱", "恨", "死", "杀", 
                "钱", "救", "帮", "快", "等等", "住手", "别",
                "啊", "哎", "哇", "咦", "呜", "哼", "嗯"
            ]
        
        key_moments = []
        
        for entry in entries:
            # 检查是否包含关键词
            contains_keyword = any(keyword in entry.text for keyword in keywords)
            
            # 检查是否是较长的对话（可能是重要情节）
            is_long_dialogue = entry.duration > 3.0 or len(entry.text) > 20
            
            if contains_keyword or is_long_dialogue:
                moment = {
                    "timestamp": entry.start_time,
                    "end_time": entry.end_time,
                    "text": entry.text,
                    "reason": "关键词" if contains_keyword else "长对话",
                    "duration": entry.duration
                }
                key_moments.append(moment)
        
        logger.info(f"找到 {len(key_moments)} 个关键时刻")
        return key_moments
    
    def generate_subtitle_summary(self, entries: List[SubtitleEntry]) -> str:
        """
        生成字幕内容摘要
        
        Args:
            entries: 字幕条目列表
            
        Returns:
            str: 字幕摘要文本
        """
        if not entries:
            return ""
        
        # 提取所有文本
        all_text = " ".join([entry.text for entry in entries])
        
        # 基础统计
        total_duration = entries[-1].end_time - entries[0].start_time if entries else 0
        avg_duration = sum(entry.duration for entry in entries) / len(entries)
        
        # 生成摘要
        summary = {
            "total_entries": len(entries),
            "total_duration": total_duration,
            "average_subtitle_duration": avg_duration,
            "full_text": all_text,
            "start_time": entries[0].start_time if entries else 0,
            "end_time": entries[-1].end_time if entries else 0
        }
        
        logger.info(f"生成字幕摘要: {len(entries)}条字幕, 总时长{total_duration:.1f}s")
        return summary
    
    def process_subtitle_file(self, srt_path: str, merge_short: bool = True) -> Dict:
        """
        完整处理字幕文件的流程
        
        Args:
            srt_path: SRT文件路径
            merge_short: 是否合并短字幕
            
        Returns:
            Dict: 处理结果
        """
        logger.info(f"开始处理字幕文件: {srt_path}")
        
        # 1. 加载字幕
        entries = self.load_srt_file(srt_path)
        
        if not entries:
            raise ValueError("字幕文件为空或无法解析")
        
        # 2. 合并短字幕（可选）
        if merge_short:
            entries = self.merge_short_subtitles(entries)
        
        # 3. 提取对话片段
        dialogue_segments = self.extract_dialogue_segments(entries)
        
        # 4. 找出关键时刻
        key_moments = self.find_key_moments(entries)
        
        # 5. 生成摘要
        summary = self.generate_subtitle_summary(entries)
        
        result = {
            "subtitle_entries": entries,
            "dialogue_segments": dialogue_segments,
            "key_moments": key_moments,
            "summary": summary,
            "source_file": srt_path
        }
        
        logger.info("字幕处理完成")
        return result