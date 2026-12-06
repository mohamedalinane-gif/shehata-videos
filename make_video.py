"""Build a Short from clips + Egyptian TTS + Arabic captions.
Usage: python make_video.py script.json
"""
import asyncio, json, subprocess, sys, pathlib
import edge_tts

OUT = pathlib.Path("out"); OUT.mkdir(exist_ok=True)
VOICES = {"shakir": "ar-EG-ShakirNeural", "salma": "ar-EG-SalmaNeural"}

def run(*a): subprocess.run(a, check=True)

def dur(p):
    r = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
        "-of","csv=p=0",str(p)],capture_output=True,text=True,check=True)
    return float(r.stdout.strip())

async def tts(text, voice, path, rate="+0%", pitch="+0Hz"):
    for attempt in range(4):
        try:
            await edge_tts.Communicate(text, VOICES.get(voice, voice), rate=rate, pitch=pitch).save(str(path))
            return
        except Exception as e:
            print("tts retry", attempt, type(e).__name__)
            await asyncio.sleep(2)
    raise RuntimeError("tts failed")

def wrap(t, n=22):
    words, lines, cur = t.split(), [], ""
    for w in words:
        if len(cur)+len(w)+1 > n and cur: lines.append(cur); cur = w
        else: cur = (cur+" "+w).strip()
    return "\n".join(lines+[cur])

def main(cfg_path):
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    parts = []
    for i, s in enumerate(cfg["scenes"]):
        clip = pathlib.Path("clips")/s["clip"]
        mp3 = OUT/f"s{i}.mp3"; txt = OUT/f"s{i}.txt"; seg = OUT/f"s{i}.mp4"
        asyncio.run(tts(s.get("speak", s["text"]), s.get("voice","shakir"), mp3, s.get("rate","+0%"), s.get("pitch","+0Hz")))
        lines = wrap(s["text"]).split("\n")
        d = max(dur(mp3), 1.0) + 0.3
        vf = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280"
        for j, ln in enumerate(lines):
            lf = OUT/f"s{i}_{j}.txt"; lf.write_text(ln, encoding="utf-8")
            y = 1280 - 180 - (len(lines)-j)*64
            vf += (f",drawtext=textfile={lf}:fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
                   f"fontcolor=white:fontsize=44:borderw=4:bordercolor=black:x=(w-text_w)/2:y={y}:text_shaping=1")
        run("ffmpeg","-y","-stream_loop","-1","-i",str(clip),"-i",str(mp3),
            "-t",f"{d:.2f}","-vf",vf,"-map","0:v","-map","1:a",
            "-c:v","libx264","-pix_fmt","yuv420p","-r","30","-c:a","aac","-ar","44100","-ac","2",str(seg))
        parts.append(seg)
    lst = OUT/"list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    run("ffmpeg","-y","-f","concat","-safe","0","-i",str(lst),"-c","copy",str(OUT/"final.mp4"))
    print("done: out/final.mp4")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "script.json")
