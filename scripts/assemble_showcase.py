#!/usr/bin/env python3
"""Build the narrated introduction and result GIF from verified native capture."""
import asyncio,json,subprocess
from pathlib import Path
import edge_tts

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'.evodsh/showcase'
OUT=ROOT/'media'
capture=json.loads((WORK/'capture.json').read_text())

def ff(*args):
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y',*map(str,args)],check=True)

def duration(path):
    return float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(path)],text=True))

def ass_time(t):
    n=round(t*100);return f'{n//360000}:{n//6000%60:02}:{n//100%60:02}.{n%100:02}'

def srt_time(t):
    n=round(t*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'

async def voices():
    for i,shot in enumerate(capture['shots']):
        path=WORK/f'voice-{i:02}.mp3'
        if not path.exists() or path.stat().st_size<1000:
            for attempt in range(3):
                try:
                    await asyncio.wait_for(edge_tts.Communicate(shot['caption'],'zh-CN-XiaoxiaoNeural',rate='+5%').save(str(path)),timeout=45)
                    break
                except Exception:
                    path.unlink(missing_ok=True)
                    if attempt==2:raise
                    await asyncio.sleep(20)
            await asyncio.sleep(15)
        print('Narrated',shot['id'],flush=True)

asyncio.run(voices())
segments=[];timeline=[];srt=[];time=0
header='''[Script Info]
ScriptType: v4.00+
PlayResX: 1600
PlayResY: 1000
WrapStyle: 0
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Noto Sans CJK SC,27,&H00FFFFFF,&H00FFFFFF,&H90100D0B,&H90100D0B,0,0,0,0,100,100,0,0,3,7,0,2,65,65,23,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
for i,shot in enumerate(capture['shots']):
    audio=WORK/f'voice-{i:02}.mp3';length=max(shot['duration']+(.9 if shot['track']=='native' else 0),duration(audio)+.7)
    caption=shot['caption'];subtitle=WORK/f'caption-{i:02}.ass'
    subtitle.write_text(header+f'Dialogue: 0,0:00:00.00,{ass_time(length)},Caption,,0,0,0,,{caption}\n')
    inputs=['-loop','1','-framerate','25','-i',ROOT/shot['source']] if shot['track']=='image' else ['-ss',str(max(0,shot['start']-.9)),'-i',ROOT/capture['native']]
    output=WORK/f'segment-{i:02}.mp4'
    ff(*inputs,'-i',audio,'-t',str(length),'-vf',f'fps=25,tpad=stop_mode=clone:stop_duration=10,ass={subtitle},format=yuv420p',
       '-af','apad','-c:v','libx264','-threads','4','-preset','veryfast','-crf','20','-c:a','aac','-b:a','128k','-ar','48000',output)
    segments.append(output);srt.extend([str(i+1),f'{srt_time(time)} --> {srt_time(time+length)}',caption+'\n'])
    timeline.append(dict(id=shot['id'],start=round(time,3),duration=round(length,3),caption=caption,kind=shot['track']))
    time+=length;print('Encoded',shot['id'],flush=True)
(WORK/'concat.txt').write_text(''.join(f"file '{p}'\n" for p in segments))
ff('-f','concat','-safe','0','-i',WORK/'concat.txt','-c','copy','-movflags','+faststart',OUT/'gyy-evodsh-rsi.mp4')
ff('-i',OUT/'gyy-evodsh-rsi.mp4','-c:v','libvpx-vp9','-threads','4','-row-mt','1','-crf','34','-b:v','0','-c:a','libopus','-b:a','96k',OUT/'gyy-evodsh-rsi.webm')
ff('-framerate','8','-i',WORK/'gif/%03d.png','-vf','palettegen=stats_mode=diff',WORK/'palette.png')
ff('-framerate','8','-i',WORK/'gif/%03d.png','-i',WORK/'palette.png','-lavfi','paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle','-loop','0',OUT/'rsi-effect.gif')
(OUT/'gyy-evodsh-rsi.srt').write_text('\n'.join(srt))
(WORK/'timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2)+'\n')
(OUT/'index.html').write_text('''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Gyy · EvoDSH</title><style>body{margin:36px auto;max-width:1100px;padding:0 20px;background:#11151e;color:#edf1f7;font:17px/1.8 -apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei",Arial,"Noto Sans CJK SC",sans-serif}video,img{width:100%;border-radius:14px}a{color:#edaccc}h1{font-size:30px}</style><h1>Gyy · EvoDSH</h1><p>让工作流从执行中学习。</p><video controls preload="metadata" poster="poster.png"><source src="gyy-evodsh-rsi.webm" type="video/webm"><source src="gyy-evodsh-rsi.mp4" type="video/mp4"></video><p><a href="gyy-evodsh-rsi.mp4" download>下载介绍视频</a> · <a href="rsi-effect.gif" download>下载效果动图</a></p><img src="rsi-effect.gif" alt="两项留出任务的 RSI 工作流改进实测"></html>''')
print('Video and GIF ready; duration',round(time,1),'seconds.')
