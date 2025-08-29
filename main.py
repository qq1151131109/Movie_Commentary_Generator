#!/usr/bin/env python3
"""
影视解说视频自动生成主程序
"""

import os
import sys
import json
import asyncio
import argparse
from pathlib import Path
from typing import Optional
from loguru import logger

# 添加项目根目录到Python路径
sys.path.append(str(Path(__file__).parent))

from config import config, INPUT_DIR, OUTPUT_DIR, TEMP_DIR
from utils import setup_logger
from core import (
    VideoAnalyzer, 
    SubtitleProcessor, 
    ScriptGenerator, 
    NarrationType,
    VoiceSynthesizer, 
    VideoEditor
)


class VideoNarrator:
    """影视解说视频生成器主类"""
    
    def __init__(self):
        self.video_analyzer = VideoAnalyzer()
        self.subtitle_processor = SubtitleProcessor()
        self.script_generator = ScriptGenerator()
        self.voice_synthesizer = VoiceSynthesizer()
        self.video_editor = VideoEditor()
        
        logger.info("影视解说生成器初始化完成")
    
    async def process_video(
        self,
        video_path: str,
        subtitle_path: str = None,
        narration_type: NarrationType = NarrationType.SHORT_DRAMA,
        output_path: str = None,
        add_subtitles: bool = True,
        custom_requirements: str = None
    ) -> str:
        """
        完整的视频处理流程
        
        Args:
            video_path: 输入视频路径
            subtitle_path: 字幕文件路径（可选）
            narration_type: 解说类型
            output_path: 输出路径（可选）
            add_subtitles: 是否添加字幕
            custom_requirements: 自定义要求
            
        Returns:
            str: 生成的解说视频路径
        """
        logger.info("=" * 60)
        logger.info("开始影视解说视频生成流程")
        logger.info("=" * 60)
        
        try:
            # 1. 验证输入文件
            if not os.path.exists(video_path):
                raise FileNotFoundError(f"视频文件不存在: {video_path}")
            
            # 获取视频基础信息
            video_info = self.video_editor.get_video_info(video_path)
            logger.info(f"视频信息: {video_info}")
            
            # 2. 视频帧分析
            logger.info("步骤1: 分析视频内容")
            video_analysis = await self.video_analyzer.process_video(video_path)
            
            # 3. 处理字幕（如果提供）
            subtitle_data = {"dialogue_segments": [], "key_moments": [], "summary": {}}
            if subtitle_path and os.path.exists(subtitle_path):
                logger.info("步骤2: 处理字幕文件")
                subtitle_data = self.subtitle_processor.process_subtitle_file(subtitle_path)
            else:
                logger.info("步骤2: 未提供字幕文件，跳过字幕处理")
            
            # 4. 生成解说文案
            logger.info("步骤3: 生成解说文案")
            script_data = await self.script_generator.generate_narration_script(
                video_analysis=video_analysis,
                subtitle_data=subtitle_data,
                narration_type=narration_type,
                custom_requirements=custom_requirements
            )
            
            # 调整文案时机
            script_data = self.script_generator.calculate_narration_timing(
                script_data, 
                video_info.get("duration", 60.0)
            )
            
            # 5. 生成解说音频
            logger.info("步骤4: 合成解说语音")
            audio_result = await self.voice_synthesizer.process_narration_audio(
                script_data, 
                video_info.get("duration")
            )
            
            # 6. 视频剪辑和合成
            logger.info("步骤5: 视频剪辑和合成")
            final_video_path = self.video_editor.process_complete_video(
                video_path=video_path,
                audio_segments=audio_result["audio_segments"],
                add_subtitles=add_subtitles,
                output_path=output_path
            )
            
            # 7. 保存处理结果
            await self._save_processing_results(
                video_path, 
                script_data, 
                audio_result, 
                final_video_path
            )
            
            logger.info("=" * 60)
            logger.success(f"解说视频生成完成: {final_video_path}")
            logger.info("=" * 60)
            
            return final_video_path
            
        except Exception as e:
            logger.error(f"视频处理失败: {str(e)}")
            raise
        finally:
            # 清理临时文件
            self._cleanup_temp_files()
    
    async def _save_processing_results(
        self, 
        video_path: str, 
        script_data: dict, 
        audio_result: dict, 
        final_video_path: str
    ):
        """保存处理结果到JSON文件"""
        try:
            results = {
                "input_video": str(video_path),
                "output_video": str(final_video_path),
                "script_data": script_data,
                "audio_summary": {
                    "total_segments": audio_result["total_segments"],
                    "total_duration": audio_result["total_audio_duration"],
                    "voice_settings": audio_result["voice_settings"]
                },
                "processing_timestamp": asyncio.get_event_loop().time()
            }
            
            # 保存到输出目录
            results_file = OUTPUT_DIR / "processing_results.json"
            with open(results_file, 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            
            logger.info(f"处理结果已保存: {results_file}")
            
        except Exception as e:
            logger.warning(f"保存处理结果失败: {str(e)}")
    
    def _cleanup_temp_files(self):
        """清理临时文件"""
        try:
            self.voice_synthesizer.cleanup_temp_files()
            self.video_editor.cleanup_temp_files()
            logger.info("临时文件清理完成")
        except Exception as e:
            logger.warning(f"临时文件清理失败: {str(e)}")


def create_sample_files():
    """创建示例文件和说明"""
    
    # 创建示例配置文件
    env_example = """# 影视解说生成器环境配置示例
# 复制此文件为 .env 并填入你的API密钥

# OpenAI 配置 (选择其一)
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini

# Gemini 配置 (选择其一)
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash-exp

# TTS 配置
TTS_VOICE=zh-CN-XiaoyiNeural
TTS_RATE=+0%
TTS_PITCH=+0Hz

# 输出配置
OUTPUT_VIDEO_QUALITY=medium
"""
    
    env_file = Path(".env.example")
    if not env_file.exists():
        env_file.write_text(env_example, encoding='utf-8')
        logger.info(f"创建配置示例文件: {env_file}")
    
    # 创建使用说明
    readme_content = """# 影视解说视频生成器

## 使用方法

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 配置API密钥
复制 `.env.example` 为 `.env` 并填入你的API密钥

### 3. 准备素材
- 将原始视频放入 `data/input/` 目录
- 如果有字幕文件(.srt)，也放入同一目录

### 4. 运行生成
```bash
# 基础使用
python main.py --video data/input/your_video.mp4

# 带字幕文件
python main.py --video data/input/your_video.mp4 --subtitle data/input/your_subtitle.srt

# 指定解说类型
python main.py --video data/input/your_video.mp4 --type entertainment

# 自定义要求
python main.py --video data/input/your_video.mp4 --requirements "重点突出搞笑元素，语调活泼"
```

### 5. 输出文件
生成的解说视频将保存在 `data/output/` 目录中

## 解说类型
- `short_drama`: 短剧解说（默认）
- `documentary`: 纪录片解说  
- `entertainment`: 娱乐解说

## 注意事项
- 确保视频格式支持（推荐MP4）
- 首次运行可能需要下载字体文件
- 生成时间取决于视频长度和API响应速度
"""
    
    readme_file = Path("README.md")
    if not readme_file.exists():
        readme_file.write_text(readme_content, encoding='utf-8')
        logger.info(f"创建使用说明文件: {readme_file}")


async def main():
    """主函数"""
    
    # 设置命令行参数
    parser = argparse.ArgumentParser(description="影视解说视频自动生成工具")
    parser.add_argument("--video", "-v", help="输入视频文件路径")
    parser.add_argument("--subtitle", "-s", help="字幕文件路径（可选）")
    parser.add_argument("--output", "-o", help="输出文件路径（可选）")
    parser.add_argument("--type", "-t", choices=["short_drama", "documentary", "entertainment"], 
                       default="short_drama", help="解说类型")
    parser.add_argument("--no-subtitles", action="store_true", help="不添加字幕到视频中")
    parser.add_argument("--requirements", "-r", help="自定义解说要求")
    parser.add_argument("--init", action="store_true", help="初始化项目（创建示例文件）")
    
    args = parser.parse_args()
    
    # 初始化项目
    if args.init:
        create_sample_files()
        print("项目初始化完成！请查看 README.md 了解使用方法。")
        return
    
    # 检查必需参数
    if not args.video:
        print("错误: 请指定输入视频文件 (--video)")
        parser.print_help()
        sys.exit(1)
    
    try:
        # 设置日志
        setup_logger(log_file=str(OUTPUT_DIR / "video_narrator.log"))
        
        # 验证配置
        config.validate()
        
        # 创建生成器实例
        narrator = VideoNarrator()
        
        # 转换解说类型
        narration_type = NarrationType(args.type)
        
        # 处理视频
        result_path = await narrator.process_video(
            video_path=args.video,
            subtitle_path=args.subtitle,
            narration_type=narration_type,
            output_path=args.output,
            add_subtitles=not args.no_subtitles,
            custom_requirements=args.requirements
        )
        
        print(f"\n✅ 解说视频生成成功！")
        print(f"📁 输出文件: {result_path}")
        print(f"📊 处理日志: {OUTPUT_DIR / 'video_narrator.log'}")
        
    except KeyboardInterrupt:
        logger.info("用户中断操作")
        print("\n❌ 操作已取消")
    except Exception as e:
        logger.error(f"程序执行失败: {str(e)}")
        print(f"\n❌ 执行失败: {str(e)}")
        print("📝 请查看日志文件获取详细错误信息")
        sys.exit(1)


if __name__ == "__main__":
    # 创建必要的目录
    INPUT_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    
    # 运行主程序
    asyncio.run(main())