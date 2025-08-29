# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

这是一个基于AI的影视解说视频自动生成器，能够分析视频内容，生成专业解说文案，合成语音，并制作最终的解说视频。项目采用模块化设计，支持多种LLM API提供商，专注于本地化部署和高质量解说效果。

## Development Commands

### Project Setup
```bash
# 安装依赖
pip install -r requirements.txt

# 初始化项目（创建示例文件和目录结构）
python main.py --init

# 配置环境变量（复制.env.example为.env并填入API密钥）
cp .env.example .env
# 编辑.env文件添加至少一个API密钥
```

### Running and Testing
```bash
# 运行API集成测试
python test_apis.py

# 基础视频处理
python main.py --video data/input/video.mp4

# 完整参数示例
python main.py --video data/input/video.mp4 --subtitle data/input/video.srt --type short_drama --requirements "语调紧张，突出悬疑"

# 查看所有命令行选项
python main.py --help
```

### Configuration Validation
```bash
# 验证配置是否正确
python -c "from config import config; config.validate(); print('✅ 配置验证通过')"

# 查看当前API配置
python -c "from config import config; print(f'LLM: {config.get_llm_config()}')"
```

## Architecture Overview

### Core Processing Pipeline
1. **VideoAnalyzer** (`core/video_analyzer.py`): 提取关键帧并使用视觉LLM分析内容
2. **SubtitleProcessor** (`core/subtitle_processor.py`): 解析SRT字幕文件，提取对话和时间戳
3. **ScriptGenerator** (`core/script_generator.py`): 使用LLM根据视频分析和字幕生成解说文案
4. **VoiceSynthesizer** (`core/voice_synthesizer.py`): 将文案转换为语音（支持Edge TTS和MiniMax TTS）
5. **VideoEditor** (`core/video_editor.py`): 合成最终的解说视频

### Multi-Provider LLM System
项目核心特色是智能多API提供商支持系统：

- **文案生成优先级**: OpenAI → DeepSeek → OpenRouter → 千问 → Gemini
- **视频分析优先级**: Gemini → OpenRouter → 千问 → OpenAI  
- **自动切换**: 系统会按优先级自动选择可用API，单个失败时自动切换
- **配置中心**: `config/settings.py`中的`get_llm_config()`和`get_vision_llm_config()`方法

### Configuration Management
- **环境变量**: 使用`.env`文件管理API密钥，通过`python-dotenv`加载
- **配置类**: `Config`类集中管理所有配置项，支持多提供商动态选择
- **验证系统**: 内置配置验证，确保至少有一个可用的LLM API

### Data Flow
```
视频文件 → 帧提取 → AI分析 → 文案生成 → 语音合成 → 视频合成 → 输出文件
    ↓           ↓        ↓        ↓        ↓        ↓
  关键帧    视觉理解   解说脚本   音频片段   时间同步   最终视频
```

## Key Implementation Details

### Async Processing
所有AI API调用都是异步的，使用`asyncio`和`tenacity`进行重试处理。主要异步方法：
- `VideoAnalyzer.analyze_video_content()`
- `ScriptGenerator.generate_narration_script()`
- `VoiceSynthesizer.synthesize_text()`

### Error Handling & Retry
- 使用`tenacity`库实现指数退避重试
- LLM调用失败时自动切换到下一个可用提供商
- 完整的日志记录系统（使用loguru）

### Narration Templates
支持三种解说风格，模板定义在`prompts/narration_prompts.py`：
- **SHORT_DRAMA**: 短剧解说，黄金开场+悬念建构
- **DOCUMENTARY**: 纪录片解说，客观专业
- **ENTERTAINMENT**: 娱乐解说，轻松幽默

### File Management
- **输入目录**: `data/input/` - 放置原始视频和字幕文件
- **输出目录**: `data/output/` - 生成的解说视频
- **临时目录**: `data/temp/` - 中间处理文件，程序结束后自动清理
- **日志文件**: 保存在`data/output/video_narrator.log`

## Environment Variables Required

必需配置至少一个LLM API密钥：
```bash
# 文案生成（选择一个）
OPENAI_API_KEY=sk-xxx
DEEPSEEK_API_KEY=sk-xxx  
QWEN_API_KEY=sk-xxx
OPENROUTER_API_KEY=sk-xxx

# 视频分析（推荐Gemini，免费额度高）
GEMINI_API_KEY=xxx

# TTS配置
TTS_ENGINE=minimax  # 或 edge_tts
MINIMAX_API_KEY=xxx  # 如果使用MiniMax TTS
```

## Common Development Patterns

### Adding New LLM Provider
1. 在`config/settings.py`中添加新的API配置项
2. 更新`get_llm_config()`和`get_vision_llm_config()`方法的优先级逻辑
3. 在`ScriptGenerator`和`VideoAnalyzer`中添加新提供商的处理逻辑

### Adding New Narration Style
1. 在`prompts/narration_prompts.py`中定义新的模板
2. 在`NarrationType`枚举中添加新类型
3. 更新`ScriptGenerator._get_prompt_template()`方法

### Debugging API Issues
- 使用`test_apis.py`脚本测试各个模块
- 检查`data/output/video_narrator.log`日志文件
- 验证`.env`文件中的API密钥配置

## 基于NarratoAI项目优化

本项目基于开源项目NarratoAI（存放在`reference/NarratoAI/`）进行简化和优化：
- 移除了Web界面和复杂部署需求
- 专注于解说效果和本地化使用
- 增强了多API提供商支持和容错能力
- 优化了模块化架构和配置管理