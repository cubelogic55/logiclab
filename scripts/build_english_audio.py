import asyncio
import glob
import hashlib
import json
import os
import subprocess
import tempfile
import edge_tts

VOICE_A = "en-US-AriaNeural"   # 여행자 (자연스러운 미국 여성)
VOICE_B = "en-US-GuyNeural"    # 직원/상대방 (자연스러운 미국 남성)

async def synth_dialogue(lines, out_mp3):
    with tempfile.TemporaryDirectory() as tmp:
        concat_list = os.path.join(tmp, "list.txt")
        silence = os.path.join(tmp, "silence.mp3")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "0.35", "-q:a", "9", silence],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        parts = []
        for idx, ln in enumerate(lines):
            voice = VOICE_B if ln.get("speaker") == "B" else VOICE_A
            part_path = os.path.join(tmp, f"p_{idx}.mp3")
            comm = edge_tts.Communicate(ln["en"], voice)
            await comm.save(part_path)
            parts.append(part_path)
            if idx < len(lines) - 1:
                parts.append(silence)
        with open(concat_list, "w", encoding="utf-8") as f:
            for p in parts:
                f.write(f"file '{p}'\n")
        subprocess.run(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c:a", "libmp3lame", "-b:a", "48k", out_mp3],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

async def main():
    os.makedirs("audio", exist_ok=True)
    for path in sorted(glob.glob("english_*.json")):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        changed = False
        for day, item in data.get("days", {}).items():
            for q in item.get("listen", {}).get("questions", []):
                lines = q.get("lines")
                if not lines:
                    continue
                sig = hashlib.md5(json.dumps([l["en"] for l in lines], ensure_ascii=False).encode()).hexdigest()[:10]
                rel_url = f"./audio/en_{sig}.mp3"
                disk_path = os.path.join("audio", f"en_{sig}.mp3")
                if not os.path.exists(disk_path):
                    print(f"Generating {disk_path}...")
                    await synth_dialogue(lines, disk_path)
                if q.get("audioUrl") != rel_url:
                    q["audioUrl"] = rel_url
                    changed = True
        if changed:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"Updated {path}")

if __name__ == "__main__":
    asyncio.run(main())
