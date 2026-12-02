# -*- coding: utf-8 -*-
"""Peggy 答辩视频音频转文字 (faster_whisper, CPU int8)"""
import os
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

from faster_whisper import WhisperModel

AUDIO = r"d:\work\VIVOSkinExpe\deepskin\_transcribe_peggy\peggy_defence_audio.wav"
OUT_TXT = r"d:\work\VIVOSkinExpe\deepskin\_transcribe_peggy\peggy_defence_transcript.txt"
OUT_SRT = r"d:\work\VIVOSkinExpe\deepskin\_transcribe_peggy\peggy_defence_transcript.srt"

MODEL = "medium"   # small / medium / large-v3
COMPUTE = "int8"   # CPU 加速

print(f"[1/3] 加载模型 {MODEL} ...")
model = WhisperModel(MODEL, device="cpu", compute_type=COMPUTE)

print("[2/3] 开始转写 ...")
segments, info = model.transcribe(
    AUDIO,
    language="zh",
    beam_size=5,
    vad_filter=True,
    vad_parameters=dict(min_silence_duration_ms=500),
)
print(f"检测语言: {info.language}  概率: {info.language_probability:.3f}")
print(f"音频时长: {info.duration:.1f} 秒")

def fmt_ts(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

lines_txt = []
blocks_srt = []
for i, seg in enumerate(segments, start=1):
    text = seg.text.strip()
    if not text:
        continue
    start = seg.start
    end = seg.end
    lines_txt.append(f"[{fmt_ts(start).replace(',', '.')} - {fmt_ts(end).replace(',', '.')}] {text}")
    blocks_srt.append(
        f"{i}\n{fmt_ts(start)} --> {fmt_ts(end)}\n{text}\n"
    )
    print(f"  {fmt_ts(start)} -> {fmt_ts(end)}  {text}")

print(f"[3/3] 写文件 ...")
with open(OUT_TXT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines_txt))
with open(OUT_SRT, "w", encoding="utf-8") as f:
    f.write("\n".join(blocks_srt))

print(f"完成! 共 {len(lines_txt)} 段")
print(f"TXT: {OUT_TXT}")
print(f"SRT: {OUT_SRT}")
