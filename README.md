# 影视解说视频生成器 🎬

一个基于AI的自动化影视解说视频生成工具，能够智能分析视频内容，生成专业解说文案，合成语音，并制作最终的解说视频。

## ✨ 主要特性

- 🤖 **智能视频分析**: 使用Gemini等视觉大模型理解视频画面
- 📝 **专业文案生成**: 内置多种解说风格模板，生成高质量解说文案  
- 🎵 **高质量语音合成**: 支持Edge TTS和MiniMax TTS双引擎
- 🎞️ **自动视频剪辑**: 智能匹配画面与解说，添加字幕
- 📱 **多平台适配**: 支持抖音、快手等平台的视频规格

## 🚀 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <your-repo>
cd video_narrator

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置API密钥

```bash
# 复制配置文件
cp .env.example .env

# 编辑 .env 文件，添加你的API密钥
# 至少需要配置 OPENAI_API_KEY 或 GEMINI_API_KEY 其中之一
```

### 3. 准备素材

将要处理的视频文件放入 `data/input/` 目录：
- 支持MP4、AVI、MOV等常见格式
- 可选：提供对应的SRT字幕文件

### 4. 运行生成

```bash
# 初始化项目（首次运行）
python main.py --init

# 基础使用
python main.py --video data/input/your_video.mp4

# 带字幕文件
python main.py --video data/input/movie.mp4 --subtitle data/input/movie.srt

# 指定解说类型为娱乐向
python main.py --video data/input/funny_video.mp4 --type entertainment

# 自定义解说要求
python main.py --video data/input/drama.mp4 --requirements "重点突出情感冲突，语调深沉"

# 不添加字幕到视频中
python main.py --video data/input/video.mp4 --no-subtitles
```

## 📋 命令行参数

| 参数 | 简写 | 说明 | 默认值 |
|------|------|------|--------|
| `--video` | `-v` | 输入视频文件路径 | **必需** |
| `--subtitle` | `-s` | 字幕文件路径(.srt) | 可选 |
| `--output` | `-o` | 输出文件路径 | 自动生成 |
| `--type` | `-t` | 解说类型 | `short_drama` |
| `--requirements` | `-r` | 自定义解说要求 | 无 |
| `--no-subtitles` | | 不在视频中添加字幕 | `False` |
| `--init` | | 初始化项目文件 | `False` |

## 🎭 解说类型

### 1. 短剧解说 (`short_drama`)
- **特点**: 节奏紧凑，悬念十足
- **适用**: 都市剧、言情剧、职场剧等
- **风格**: 黄金开场、情感放大、个性吐槽

### 2. 纪录片解说 (`documentary`) 
- **特点**: 客观专业，富有深度
- **适用**: 历史、科学、自然类内容
- **风格**: 逻辑清晰、知识丰富、启发思考

### 3. 娱乐解说 (`entertainment`)
- **特点**: 轻松幽默，互动性强  
- **适用**: 搞笑视频、综艺片段等
- **风格**: 网络热梗、活泼吐槽、引发讨论

## 📁 项目结构

```
video_narrator/
├── config/              # 配置管理
│   ├── __init__.py
│   └── settings.py
├── core/                # 核心功能模块  
│   ├── video_analyzer.py    # 视频帧分析
│   ├── subtitle_processor.py # 字幕处理
│   ├── script_generator.py   # 解说文案生成
│   ├── voice_synthesizer.py  # 语音合成
│   └── video_editor.py      # 视频剪辑合成
├── prompts/             # 提示词模板
│   └── narration_prompts.py
├── utils/               # 工具函数
│   └── logger.py
├── data/                # 数据目录
│   ├── input/           # 输入文件
│   ├── output/          # 输出文件  
│   └── temp/            # 临时文件
├── main.py              # 主程序入口
├── requirements.txt     # 依赖包列表
└── README.md           # 项目说明
```

## ⚙️ 配置说明

### 多API提供商支持 🆕
项目现已支持多种LLM API提供商，系统会自动按优先级选择可用的API：

#### 文案生成优先级
1. **OpenAI** - GPT-4等模型，高质量文案生成
2. **DeepSeek** - 高性价比中文大模型
3. **OpenRouter** - 多模型聚合平台，免费+付费模型
4. **阿里千问** - 国产大模型，中文理解能力强
5. **Gemini** - Google多模态模型（备用）

#### 视频分析优先级  
1. **Gemini** - 专业视觉理解，免费额度高
2. **OpenRouter** - 支持视觉的高性能模型
3. **阿里千问** - 多模态版本
4. **OpenAI** - GPT-4V等视觉模型

### 快速配置
在`.env`文件中配置至少一个API密钥即可使用：
```bash
# 推荐组合：DeepSeek文案生成 + Gemini视频分析
DEEPSEEK_API_KEY=your_deepseek_key
GEMINI_API_KEY=your_gemini_key

# 或使用OpenRouter聚合多个模型
OPENROUTER_API_KEY=your_openrouter_key
```

### TTS配置  
- **Edge TTS**: 免费，声音自然，支持多种中文声音
- **MiniMax TTS**: 商业级品质，语音更专业，需要API密钥
- **引擎选择**: 在`.env`中设置`TTS_ENGINE=edge_tts`或`TTS_ENGINE=minimax`
- **语音调节**: 支持语速、音调等参数调整

#### MiniMax TTS 可用声音
- `female-tianmei-jingpin`: 甜美女声-精品 (推荐)
- `male-qinlang`: 亲朗男声
- `female-shaonv`: 少女女声  
- `male-yingqi`: 英气男声

### 输出质量
- **高质量** (`high`): 8000k码率，适合最终发布
- **中等质量** (`medium`): 4000k码率，平衡质量和文件大小 
- **低质量** (`low`): 2000k码率，快速预览

## 🔧 技术架构

### 核心流程
1. **视频帧提取** → 按间隔提取关键帧
2. **AI视觉理解** → 分析画面内容和情节
3. **字幕解析** → 提取对话和关键时刻
4. **文案生成** → 基于模板生成解说文案
5. **语音合成** → TTS生成解说音频
6. **视频合成** → 剪辑合并生成最终视频

### 依赖技术
- **视频处理**: MoviePy + FFmpeg
- **AI服务**: OpenAI API + Gemini API  
- **语音合成**: Edge TTS + MiniMax TTS
- **图像处理**: Pillow + OpenCV
- **音频处理**: pydub

## 📈 使用建议

### 视频素材要求
- **时长**: 建议1-10分钟，过长会增加处理时间
- **画质**: 720p以上，画面清晰
- **内容**: 剧情明确，有对话或字幕更佳

### 提升解说效果
1. **提供字幕文件**: 大幅提升文案质量
2. **选择合适类型**: 根据内容选择解说风格  
3. **自定义要求**: 明确解说重点和语调
4. **多次尝试**: 可以用不同参数生成多个版本

### 成本控制
- **使用Gemini**: 免费额度足够一般使用
- **控制视频长度**: 长视频消耗更多token
- **批量处理**: 一次处理多个短视频更经济

## 🐛 常见问题

### Q: 提示API密钥错误
A: 检查 `.env` 文件配置，确保API密钥正确且有余额

### Q: 视频处理失败  
A: 检查视频格式和编码，建议使用H.264编码的MP4文件

### Q: 生成的解说不理想
A: 尝试提供字幕文件，或使用`--requirements`参数自定义要求

### Q: 语音合成速度慢
A: Edge TTS依赖网络，检查网络连接或尝试更换TTS声音

### Q: 临时文件占用空间大
A: 程序会自动清理，也可以手动删除`data/temp/`目录

## 📝 更新日志

### v1.1.0 (最新)
- 🆕 **多API提供商支持**: OpenAI、DeepSeek、千问、OpenRouter、Gemini
- 🆕 **智能API优选**: 自动按优先级选择可用API，提高稳定性
- 🆕 **MiniMax TTS集成**: 高质量商业语音合成
- 🔧 **配置系统优化**: 支持.env环境变量，配置更简便
- 🔧 **错误处理增强**: 更好的容错机制和重试策略

### v1.0.0
- ✅ 完整的视频解说生成流程
- ✅ 多种解说风格支持
- ✅ 高质量语音合成
- ✅ 自动字幕添加
- ✅ 命令行界面

## 🤝 贡献指南

欢迎提交Issue和Pull Request来改进项目！

## 📄 许可证

MIT License - 详见 LICENSE 文件

## 🙏 致谢  

本项目参考了[NarratoAI](https://github.com/linyqh/NarratoAI)等开源项目，感谢开源社区的贡献！