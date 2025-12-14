import os
import subprocess
import glob
import time
import datetime
import shutil
import google.generativeai as genai
from google.api_core import retry
from faster_whisper import WhisperModel

# ==================== 核心配置区 ====================
# 1. API 配置
API_KEY = "xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"  # <--- 已填入你的 Key
PROXY_URL = "http://127.0.0.1:7897"

# 2. 模型配置
WHISPER_SIZE = "large-v3"   # 本地显卡听写模型

# ⚠️ 关键修改建议：你的截图显示 2.5-flash 每天限制 20 次
# 如果你要批量处理大量视频，建议改回 "gemini-1.5-flash" (每天 1500 次)
GEMINI_MODEL = "gemini-2.5-flash" 

# 3. 文件路径管理
URL_LIST_FILE = "urls.txt"
HISTORY_FILE = "history_log.txt"

# 4. 输出目录 (脚本会自动创建)
DIR_TRANSCRIPTS = "output/transcripts" # 存放原始 txt
DIR_NOTES = "output/notes"             # 存放最终 md

# 5. 开关
DELETE_AUDIO = True  # 转录后删除 m4a 音频
# ===================================================

# --- 环境初始化 ---
# 设置代理 (确保能连上 Google)
os.environ["http_proxy"] = PROXY_URL
os.environ["https_proxy"] = PROXY_URL
os.environ["HTTP_PROXY"] = PROXY_URL
os.environ["HTTPS_PROXY"] = PROXY_URL

# 初始化 Google API
genai.configure(api_key=API_KEY)
gemini_model = genai.GenerativeModel(
    model_name=GEMINI_MODEL,
    system_instruction="你是一位精通计算机科学的技术书籍主编。你的任务是将语音转录文本重构为Obsidian风格的深度研读笔记。"
)

def log(msg):
    print(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] {msg}")

def ensure_dirs():
    """创建必要的输出目录"""
    os.makedirs(DIR_TRANSCRIPTS, exist_ok=True)
    os.makedirs(DIR_NOTES, exist_ok=True)

def get_pending_urls():
    if not os.path.exists(URL_LIST_FILE): return []
    with open(URL_LIST_FILE, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip() and not line.startswith("#")]

def update_url_list(current_url):
    """从列表中移除已处理的 URL"""
    lines = get_pending_urls()
    remaining = [u for u in lines if u != current_url]
    with open(URL_LIST_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(remaining) + "\n")

def download_audio(url):
    """Step 1: 下载音频"""
    log(f"⬇️ 开始下载: {url}")
    existing_files = set(glob.glob("*.m4a"))
    
    try:
        subprocess.run(["BBDown", url, "--audio-only"], check=True, stdout=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        log(f"❌ 下载失败，跳过: {url}")
        return None

    # 找出新文件
    current_files = set(glob.glob("*.m4a"))
    new_files = list(current_files - existing_files)
    if not new_files:
        # 可能是之前存在的
        all_m4a = glob.glob("*.m4a")
        return max(all_m4a, key=os.path.getmtime) if all_m4a else None
    return new_files[0]

def transcribe_audio(whisper_model, audio_file):
    """Step 2: 显卡转录"""
    base_name = os.path.splitext(audio_file)[0]
    # 先检查归档目录里有没有
    archived_txt = os.path.join(DIR_TRANSCRIPTS, base_name + ".txt")
    if os.path.exists(archived_txt):
        log(f"⏩ 文稿已存在于归档目录，直接跳过转录: {base_name}")
        return base_name, archived_txt
    
    # 检查当前目录有没有
    local_txt = base_name + ".txt"
    if os.path.exists(local_txt):
        log(f"⏩ 文稿已存在于根目录: {local_txt}")
        return base_name, local_txt

    log(f"🎙️ Whisper 转录中: {audio_file}")
    try:
        segments, _ = whisper_model.transcribe(audio_file, beam_size=5)
        with open(local_txt, "w", encoding="utf-8") as f:
            f.write(f"Source: {audio_file}\n\n")
            for segment in segments:
                # 格式: [00:12:30] 文本
                timestamp = str(datetime.timedelta(seconds=int(segment.start)))
                f.write(f"[{timestamp}] {segment.text}\n")
        return base_name, local_txt
    except Exception as e:
        log(f"❌ 转录失败: {e}")
        return None, None

def generate_note(txt_path, base_name):
    """Step 3: Gemini 整理笔记 (Callout 风格)"""
    final_md_path = os.path.join(DIR_NOTES, f"{base_name}_Note.md")
    
    if os.path.exists(final_md_path):
        log(f"⏩ 笔记已存在: {final_md_path}")
        return True

    log(f"🧠 Gemini ({GEMINI_MODEL}) 正在阅读并重写: {base_name} ...")
    
    with open(txt_path, "r", encoding="utf-8") as f:
        raw_text = f.read()

    # === 针对你阅读体验优化的 Prompt ===
    # ⚠️ 修正点：这里的 prompt 变量必须缩进，属于函数内部
    prompt = f"""
    ### Role & Objective
    你是一位世界顶级的计算机科学技术书籍主编（风格类似于 O'Reilly 的 *Deep Dive* 系列）。
    我将提供一份技术讲座的【原始语音转录文本】。你的任务是将其重构为一份**结构严谨、逻辑闭环、细节详尽的 Markdown 技术研读笔记**。

    ### Target Audience
    面向计算机专业研究生及以上水平的读者。拒绝浅尝辄止，专注于底层原理、最佳实践和工程逻辑。

    ### Critical Instructions (必须严格遵守)
    1.  **结构化重构 (Structure)**:
        * 完全抛弃口语化的叙述顺序。根据技术逻辑重新组织章节（使用 H2/H3 标题）。
        * 如果是实操类，按“场景/问题 -> 解决方案 -> 原理分析”的逻辑展开。
        * 如果是理论类，按“架构总览 -> 核心组件 -> 交互流程”展开。

    2.  **去口语化与专业化 (Professionalism)**:
        * 剔除所有废话（"那个"、"然后"、"呃"）。
        * **术语修正**：确保所有专业术语（如 syscall, MMU, ABI, linker）使用准确的英文或中英对照,同时也不要使用过于专业的术语,我也只是一名研究生在读。

    3.  **代码与伪代码 (Code First)**:
        * 文本中提到的任何代码逻辑、配置文件、命令行操作，**必须**还原为 Markdown 代码块。
        * 如果讲师口述了代码逻辑但未念出完整代码，请根据上下文补充合理的伪代码或示例代码。

    4.  **深度还原 (Depth)**:
        * **不要概括**。如果讲师花了 5 分钟解释一个复杂的 Race Condition，你就要用足够的篇幅详细阐述该机制。
        * 保留关键参数的解释（如 `gcc -O2` vs `-O0` 的区别）。

    5.  **知识库友好 (Obsidian Friendly)**:
        * 在文档开头必须包含 YAML Frontmatter（见下方格式）。
        * 正文部分必须是流畅的、教科书级别的技术讲解，**绝对不包含**任何时间戳或口语。
    
    ### Output Format (Markdown)
    ---
    title: {{基于文本自动生成的精炼标题}}
    date: {{当前日期}}
    tags: [ {{根据内容自动生成的3-5个技术标签}} ]
    source: {{文件名}}
    summary: {{用一句话概括本文核心技术点}}
    ---

    ## 1. 核心概念解析
    ...
    ## 2. 工程实践与代码详解
    ...
    
    ### Input Text
    {raw_text}
    """
    
    try:
        response = gemini_model.generate_content(
            prompt, 
            request_options={"retry": retry.Retry(predicate=retry.if_transient_error)}
        )
        
        with open(final_md_path, "w", encoding="utf-8") as f:
            f.write(response.text)
            
        log(f"✅ 笔记生成完毕: {final_md_path}")
        print("⚡️ 极速冷却 15 秒...")
        time.sleep(15)
        return True
    except Exception as e:
        log(f"❌ Gemini 请求失败: {e}")
        return False

def main():
    ensure_dirs()
    
    # --- 阶段 1: 处理遗留的 .txt 文件 (比如你 ls 看到的那些) ---
    legacy_txts = glob.glob("*.txt")
    valid_legacy = [f for f in legacy_txts if f not in [URL_LIST_FILE, HISTORY_FILE, "requirements.txt"]]
    
    if valid_legacy:
        log(f"📂 发现 {len(valid_legacy)} 个遗留文稿，优先处理...")
        for txt_file in valid_legacy:
            base_name = os.path.splitext(txt_file)[0]
            if generate_note(txt_file, base_name):
                # 成功后，将 txt 移入归档目录
                target_txt = os.path.join(DIR_TRANSCRIPTS, os.path.basename(txt_file))
                if not os.path.exists(target_txt):
                    shutil.move(txt_file, target_txt)
                else:
                    os.remove(txt_file)
                log(f"📦 已归档文稿: {txt_file}")

    # --- 阶段 2: 处理新链接 ---
    urls = get_pending_urls()
    if not urls:
        log("🎉 所有任务 (遗留文件 & URL) 均已处理完毕！")
        return

    log(f"🚀 开始处理 {len(urls)} 个新链接...")
    
    # 加载 Whisper (只有需要下载时才加载，省显存)
    try:
        log("📦 加载 Whisper 模型...")
        whisper = WhisperModel(WHISPER_SIZE, device="cuda", compute_type="int8")
    except Exception as e:
        log(f"❌ Whisper 加载失败: {e}")
        return

    for url in urls:
        log(f"--- 任务: {url} ---")
        
        # 1. 下载
        audio_file = download_audio(url)
        if not audio_file: continue
        
        # 2. 转录
        base_name, txt_path = transcribe_audio(whisper, audio_file)
        if not txt_path: continue
        
        # 3. 整理笔记
        success = generate_note(txt_path, base_name)
        
        # 4. 清理与归档
        if success:
            # 移入归档
            target_txt = os.path.join(DIR_TRANSCRIPTS, os.path.basename(txt_path))
            if not os.path.exists(target_txt): # 防止重名报错
                shutil.move(txt_path, target_txt)
            else:
                os.remove(txt_path) # 如果归档里有了，直接删掉当前的
            
            # 删除音频
            if DELETE_AUDIO:
                os.remove(audio_file)
                log("🗑️ 音频已删除")
                
            # 移除 URL
            update_url_list(url)
            
            # 写日志
            with open(HISTORY_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.datetime.now()}] {base_name} | {url}\n")

    log("🎉 全部搞定！请查看 output/ 目录。")

if __name__ == "__main__":
    main()
