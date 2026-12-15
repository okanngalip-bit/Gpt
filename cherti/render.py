import argparse, json, subprocess
from pathlib import Path

def run(*args):
    subprocess.run(list(args), check=True)

def duration(path):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],text=True).strip())

def stamp(t):
    n=max(0,round(t*100))
    return f"{n//360000}:{n//6000%60:02d}:{n//100%60:02d}.{n%100:02d}"

def clean(s):
    return s.replace("\\","").replace("{","(").replace("}",")").replace("\n"," ")

def make_subs(audio, total):
    from faster_whisper import WhisperModel
    model=WhisperModel("small",device="cpu",compute_type="int8")
    segments,_=model.transcribe(str(audio),language="ru",word_timestamps=True,vad_filter=True)
    words=[w for seg in segments for w in (seg.words or []) if w.word.strip()]
    if not words:
        raise RuntimeError("No speech recognized; refusing to export without captions")
    groups=[]; batch=[]
    for w in words:
        if batch and (len(batch)>=4 or len(" ".join(x.word.strip() for x in batch+[w]))>33 or w.start-batch[-1].end>.35):
            groups.append(batch); batch=[]
        batch.append(w)
        if w.word.rstrip().endswith((".","!","?","…")):
            groups.append(batch); batch=[]
    if batch: groups.append(batch)
    header="""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 0
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Caption,DejaVu Sans,47,&H00FFFFFF,&H00FFFFFF,&H00141414,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,52,64,385,1
Style: Logo,DejaVu Sans,23,&H00FFFFFF,&H00FFFFFF,&H00242424,&H80000000,-1,0,0,0,100,100,1,0,1,2,1,8,35,35,78,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    events=[f"Dialogue: 0,0:00:00.00,{stamp(total)},Logo,,0,0,0,,ЧЕРТИ В ЧАРТЕ"]
    for i,g in enumerate(groups):
        for j,w in enumerate(g):
            start=w.start
            end=g[j+1].start if j+1<len(g) else min(total,w.end+.12,groups[i+1][0].start if i+1<len(groups) else total)
            if end<=start: continue
            text=" ".join(("{\\c&H00D8FF&}"+clean(x.word.strip())+"{\\c&HFFFFFF&}") if k==j else clean(x.word.strip()) for k,x in enumerate(g))
            events.append(f"Dialogue: 1,{stamp(start)},{stamp(end)},Caption,,0,0,0,,{text}")
    Path("captions.ass").write_text(header+"\n".join(events)+"\n",encoding="utf-8")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--game",default="game.mp4")
    p.add_argument("--voice",default="voice.mp3")
    p.add_argument("--output",default="output/cherti.mp4")
    args=p.parse_args()
    total=duration(args.voice)
    if total<=0 or total>300: raise ValueError("Voice must be 0–300 seconds")
    Path(args.output).parent.mkdir(parents=True,exist_ok=True)
    make_subs(args.voice,total)
    run("ffmpeg","-hide_banner","-loglevel","error","-y","-stream_loop","-1","-i",args.game,"-i",args.voice,"-map","0:v:0","-map","1:a:0","-vf","scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=60,ass=captions.ass","-af","loudnorm=I=-16:TP=-1.5:LRA=11","-t",str(total),"-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-movflags","+faststart",args.output)
    run("ffprobe","-v","error","-show_entries","stream=codec_name,width,height:format=duration,size","-of","json",args.output)
    Path(args.output).parent.joinpath("credits.txt").write_text("Gameplay: GTA 5 Mega Ramp Stunts — Orbital - No Copyright Gameplay (per DocuForge catalog). https://www.youtube.com/watch?v=weAUrmRLpnk\nCreative Commons Attribution (per catalog; verify original license)\nCatalog: https://github.com/Prixeree/docuforge-assets\nEdits: cropped, muted, captions and narration added. Check original license before publishing; include attribution in post description.\n",encoding="utf-8")
if __name__=="__main__":
    main()
