Markdown

# 🚀 Video2Note Pipeline (Bilibili to Obsidian)

> **全自动视频笔记流水线**：一键将 Bilibili 技术视频转化为结构严谨、可读性极强的 Obsidian 深度研读笔记。
>
> **Automated Video-to-Note Pipeline**: Turn Bilibili tech talks into structured, high-quality Obsidian notes with one click.

![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)
![Whisper](https://img.shields.io/badge/ASR-Faster--Whisper-green.svg)
![Gemini](https://img.shields.io/badge/LLM-Gemini--2.5--Flash-orange.svg)
![Obsidian](https://img.shields.io/badge/Obsidian-Friendly-purple.svg)

## 📖 简介 (Introduction)

作为计算机专业的学生，我们经常需要通过视频学习硬核技术（如 CMake, Kernel, TEE 等）。但视频学习有两个痛点：
1. **检索难**：无法快速搜索视频内容的特定知识点。
2. **整理累**：手动暂停视频记笔记会打断心流。

本项目实现了一个**完全自动化**的流程：
`URLs` -> `BBDown下载` -> `Whisper本地转录` -> `Gemini云端重写` -> `Obsidian完美笔记`

## ✨ 核心特性 (Features)

* **⚡️ 混合算力架构**：
    * **听觉 (Ear)**: 使用本地显卡 (NVIDIA GPU) 运行 `faster-whisper (large-v3)`，零成本实现高精度转录。
    * **大脑 (Brain)**: 调用 Google Gemini 2.5 Flash 免费 API，利用其强大的逻辑归纳能力清洗口语废话。
* **📝 Obsidian 深度适配**：
    * 自动生成 YAML Frontmatter (Tags, Summary, Date)。
    * **沉浸式阅读体验**：正文完全去除时间戳干扰，保留教科书级的流畅感。
    * **精准溯源**：利用 Obsidian Callout 语法，在每个章节末尾折叠显示原始时间戳和引用。
* **🛡 工程化设计**：
    * **断点续传**：脚本中断后重启，会自动跳过已完成的步骤。
    * **速率保护**：针对 Gemini Free Tier 限制（RPM/RPD）内置智能冷却机制。
    * **自动归档**：自动将原始音频删除，将中间文稿和最终笔记分类归档。

## 🛠 技术栈 (Tech Stack)

* **Download**: [BBDown](https://github.com/nilaoda/BBDown) (Bilibili Downloader)
* **ASR**: [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (Implementation of OpenAI's Whisper)
* **LLM**: Google Generative AI SDK (`gemini-2.5-flash` / `1.5-flash`)
* **Environment**: Python 3.10+, CUDA 11/12

## 🚀 快速开始 (Quick Start)

### 1. 环境准备
确保你安装了 FFmpeg 和 NVIDIA 驱动。

```bash
# 克隆仓库
git clone [https://github.com/你的用户名/Video2Note-Pipeline.git](https://github.com/你的用户名/Video2Note-Pipeline.git)
cd Video2Note-Pipeline

# 安装依赖
pip install -r requirements.txt
```
### 2. 配置 API Key
打开 `ultimate_pipeline.py`，填入你的 Google Gemini API Key：

```python
API_KEY = "AIzaSy..."  # Get form [https://aistudio.google.com/](https://aistudio.google.com/)
PROXY_URL = "[http://127.0.0.1:7897](http://127.0.0.1:7897)" # 你的本地代理端口
```

### 3. 添加任务
在 `urls.txt` 中粘贴你要处理的 Bilibili 视频链接（一行一个）：

```
[https://www.bilibili.com/video/BV1](https://www.bilibili.com/video/BV1)...
[https://www.bilibili.com/video/BV2](https://www.bilibili.com/video/BV2)...
```

### 4. 运行流水线

```bash
# 推荐使用国内镜像源加速 HuggingFace 模型下载
HF_ENDPOINT=[https://hf-mirror.com](https://hf-mirror.com) python3 ultimate_pipeline.py
```

## 📂 输出示例 (Output Example)
脚本运行结束后，目录结构如下：

```
output/
├── transcripts/       # 原始语音转录稿 (归档备查)
│   └── IPADS新人培训.txt
└── notes/            # 最终生成的 Obsidian 笔记
    └── IPADS新人培训_Note.md
```
笔记效果预览：

> **1. CMake 核心概念**
> CMake 是一个跨平台的构建系统生成器... (正文流畅无干扰)
>
> [!quote] Source Ref 🕒 Time: [05:30] 💡 Context: 讲师在此处对比了 Makefile 与 CMake 的区别。

## ⚠️ 注意事项 (Notes)
* **显存要求**：`large-v3` 模型需要约 4-6GB 显存。如果显存不足，请在代码中将 `WHISPER_SIZE` 改为 `medium` 或 `small`。
* **API 配额**：默认使用 `gemini-2.5-flash` (每日限制 20 次请求)。如需批量处理大量视频，建议改回 `gemini-1.5-flash` (每日 1500 次)。

## 📄 License
MIT License
# b-md-
