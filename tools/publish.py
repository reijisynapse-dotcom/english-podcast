"""episodes/*.json から docs/ (音声・RSS・一覧ページ・スクリプト) を作る。
使い方: sh tools/setup_voice.sh → python3 tools/publish.py
日本語の読みの確認: python3 tools/publish.py --yomi "確認したい文"
既にある MP3 は作り直さない。作り直すときは docs/audio/<日付>.mp3 を消す。
音声は最新の回から audio_keep_days 日分だけ配信する。古い回はスクリプトと参照記事だけ残す。

音声の順番: 日本語の要約 → Key words（英単語 → 日本語の意味 → 例文）→ 英語の対話（chapters）"""
import glob, io, json, os, re, subprocess, sys, tempfile, html
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"; AUDIO = DOCS / "audio"; EP = DOCS / "ep"
CFG = json.loads((ROOT / "tools/config.json").read_text())
READINGS = json.loads((ROOT / "tools/readings.json").read_text())
BASE = CFG["base_url"]; EN = CFG["english"]
VDIR = os.environ.get("VOICE_DIR") or str(Path.home() / ".cache/english-podcast-voice")
SR = 24000
_jp = _en = None
e = html.escape

def mmss(s): return f"{int(s)//60}:{int(s)%60:02d}"

# ---- 日本語 (VOICEVOX) ----
def jp():
    global _jp
    if _jp is None:
        from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile
        ort = Onnxruntime.load_once(filename=glob.glob(VDIR + "/ort/*/lib/libvoicevox_onnxruntime.so.*")[0])
        _jp = Synthesizer(ort, OpenJtalk(VDIR + "/dict/open_jtalk_dic_utf_8-1.11"))
        with VoiceModelFile.open(VDIR + "/" + CFG["voice"]["model"]) as m: _jp.load_voice_model(m)
    return _jp

def jp_query(text):
    for a, b in READINGS: text = text.replace(a, b)
    q = jp().create_audio_query(text.replace("「", "、").replace("」", "、"), CFG["voice"]["style_id"])
    q.speed_scale = CFG["voice"]["speed"]
    return q

def say_jp(text):
    import soundfile as sf, numpy as np
    out = []
    for sent in re.findall(r"[^。？！]+[。？！]?", text):
        if not sent.strip(): continue
        x, sr = sf.read(io.BytesIO(jp().synthesis(jp_query(sent), CFG["voice"]["style_id"])))
        if sr != SR: x = np.interp(np.arange(0, len(x), sr / SR), np.arange(len(x)), x)
        out.append(x); out.append(np.zeros(int(SR * 0.2)))
    return np.concatenate(out)

# ---- 英語 (Kokoro) ----
def en():
    global _en
    if _en is None:
        from kokoro_onnx import Kokoro
        _en = Kokoro(VDIR + "/kokoro-v1.0.onnx", VDIR + "/voices-v1.0.bin")
    return _en

def say_en(text, speaker, speed=None):
    x, sr = en().create(text, voice=EN["speakers"][speaker], speed=speed or EN["speed"], lang="en-us")
    assert sr == SR
    return x

def synth(ep, out):
    import numpy as np, soundfile as sf
    parts, t = [], 0.0
    def add(x):
        nonlocal t
        parts.append(x); t += len(x) / SR
    def gap(sec): add(np.zeros(int(SR * sec)))
    host = next(iter(EN["speakers"])); guest = list(EN["speakers"])[1]
    ep["marks"] = {"summary": 0.0}
    for para in ep["summary_ja"]:
        add(say_jp(para)); gap(0.4)
    gap(0.8); ep["marks"]["vocab"] = round(t, 2)
    add(say_en("Key words.", host)); gap(0.6)
    for v in ep["vocab"]:
        add(say_en(v["word"] + ".", host, EN["word_speed"])); gap(0.5)
        add(say_jp(v["ja"] + "。")); gap(0.4)
        add(say_en(v["example"], guest)); gap(0.9)
    gap(0.6)
    for ch in ep["chapters"]:
        ch["start"] = round(t, 2)
        for who, text in ch["lines"]:
            add(say_en(text, who)); gap(0.5)
        gap(0.9)
    audio = np.concatenate(parts); audio = audio / np.abs(audio).max() * 0.95
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "a.wav"; sf.write(wav, audio, SR)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav),
            "-af", "loudnorm=I=-16:TP=-1.5", "-ac", "1", "-ar", "44100", "-b:a", "64k",
            "-metadata", "title=" + ep["title"], str(out)], check=True)
    ep["duration"] = round(t, 1)

# ---- ページと RSS ----
def toc(ep):
    m = ep.get("marks", {})
    rows = [(m.get("summary", 0), "日本語の要約"), (m.get("vocab", 0), "Key words")]
    rows += [(c.get("start", 0), c["title"]) for c in ep["chapters"]]
    return rows

def vocab_html(ep):
    return "<ul>" + "".join(f"<li><b>{e(v['word'])}</b> … {e(v['ja'])}<br><i>{e(v['example'])}</i></li>" for v in ep["vocab"]) + "</ul>"

def refs_html(ep):
    h = []
    for c in ep["chapters"]:
        if c["refs"]:
            h.append(f"<p>{e(c['title'])}</p><ul>" + "".join(f'<li><a href="{e(u)}">{e(n)}</a></li>' for n, u in c["refs"]) + "</ul>")
    return "".join(h)

def notes(ep):
    h = ["<p>" + "<br>".join(f"{mmss(s)} {e(n)}" for s, n in toc(ep)) + "</p>",
         f'<p>Script（全文）: <a href="{BASE}ep/{ep["id"]}.html">{BASE}ep/{ep["id"]}.html</a></p>',
         "<p>Key words</p>" + vocab_html(ep), "<p>参照記事</p>" + refs_html(ep),
         f"<p>{e(CFG['description'])}</p><p>{e(CFG['voice_credit'])}</p>"]
    return "".join(h)

STYLE = """:root{color-scheme:light dark}body{max-width:680px;margin:0 auto;padding:20px 16px 48px;font:17px/1.8 -apple-system,"Hiragino Sans",sans-serif}
h1{font-size:22px}h2{font-size:18px}h3{font-size:16px;margin:24px 0 4px}section{border-top:1px solid #8886;padding:8px 0 16px}audio{width:100%}
a{overflow-wrap:anywhere}small{opacity:.75;display:block}.who{font-weight:600;opacity:.7;margin-right:.4em}p.l{margin:6px 0}"""

def page(title, body):
    return f"""<!DOCTYPE html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>{e(title)}</title><style>{STYLE}</style></head><body>{body}</body></html>"""

def script_page(ep, has_audio):
    b = [f'<p><a href="../index.html">← {e(CFG["show_title"])}</a></p><h1>{e(ep["title"])}</h1>']
    if has_audio: b.append(f'<audio controls preload="none" src="../audio/{ep["id"]}.mp3"></audio>')
    b.append("<h2>日本語の要約</h2>" + "".join(f"<p>{e(p)}</p>" for p in ep["summary_ja"]))
    b.append("<h2>Key words</h2>" + vocab_html(ep))
    b.append("<h2>Script</h2>")
    for c in ep["chapters"]:
        b.append(f"<h3>{mmss(c.get('start', 0))} {e(c['title'])}</h3>")
        b += [f'<p class="l" lang="en"><span class="who">{e(w)}</span>{e(t)}</p>' for w, t in c["lines"]]
    b.append("<h2>参照記事</h2>" + refs_html(ep) + f"<small>{e(CFG['voice_credit'])}</small>")
    return page(ep["title"], "".join(b))

def cover():
    out = DOCS / "cover.jpg"
    if out.exists(): return
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (3000, 3000), (24, 52, 92)); d = ImageDraw.Draw(im)
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    for text, size, y, color in [("Easy English", 380, 1050, (255, 255, 255)),
                                 ("Construction", 300, 1650, (255, 214, 120)), ("& AI News", 300, 2050, (255, 214, 120))]:
        d.text((1500, y), text, font=ImageFont.truetype(bold, size), fill=color, anchor="mm")
    im.save(out, quality=88)

def main():
    if sys.argv[1:2] == ["--yomi"]:
        for p in jp_query(sys.argv[2]).accent_phrases: print("".join(m.text for m in p.moras), end=" ")
        print(); return
    AUDIO.mkdir(parents=True, exist_ok=True); EP.mkdir(exist_ok=True); cover(); (DOCS / ".nojekyll").touch()
    eps, archived = [], []
    paths = sorted((ROOT / "episodes").glob("*.json"), reverse=True)
    oldest = date.fromisoformat(paths[0].stem[:10]) - timedelta(days=CFG["audio_keep_days"] - 1) if paths else date.today()
    for path in paths:
        ep = json.loads(path.read_text()); ep["id"] = path.stem
        mp3 = AUDIO / f"{path.stem}.mp3"
        if date.fromisoformat(path.stem[:10]) < oldest:
            mp3.unlink(missing_ok=True); archived.append(ep)
        else:
            if not mp3.exists() or "duration" not in ep:
                synth(ep, mp3)
                path.write_text(json.dumps({k: v for k, v in ep.items() if k != "id"}, ensure_ascii=False, indent=1))
            ep["size"] = mp3.stat().st_size; eps.append(ep)
        (EP / f"{ep['id']}.html").write_text(script_page(ep, ep in eps))
    items = []
    for ep in eps:
        url = f"{BASE}audio/{ep['id']}.mp3"; n = notes(ep)
        items.append(f"""<item><title>{e(ep['title'])}</title><guid isPermaLink="false">en-{ep['id']}</guid>
<pubDate>{ep['pubdate']}</pubDate><link>{BASE}ep/{ep['id']}.html</link>
<enclosure url="{url}" length="{ep['size']}" type="audio/mpeg"/>
<podcast:transcript url="{BASE}ep/{ep['id']}.html" type="text/html"/>
<itunes:duration>{int(ep['duration'])}</itunes:duration><itunes:explicit>false</itunes:explicit>
<description><![CDATA[{n}]]></description><content:encoded><![CDATA[{n}]]></content:encoded></item>""")
    (DOCS / "feed.xml").write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:podcast="https://podcastindex.org/namespace/1.0">
<channel><title>{e(CFG['show_title'])}</title><link>{BASE}</link><language>en</language>
<description>{e(CFG['description'] + ' ' + CFG['voice_credit'])}</description>
<itunes:author>{e(CFG['author'])}</itunes:author><itunes:image href="{BASE}cover.jpg"/>
<itunes:category text="Education"><itunes:category text="Language Learning"/></itunes:category><itunes:explicit>false</itunes:explicit><itunes:block>Yes</itunes:block>
{chr(10).join(items)}
</channel></rss>
""")
    li = lambda ep, a: (f'<section><h2>{e(ep["title"])}</h2>' + (f'<audio controls preload="none" src="audio/{ep["id"]}.mp3"></audio>' if a else "")
                        + f'<p><a href="ep/{ep["id"]}.html">Script・Key words・参照記事</a></p></section>')
    body = (f"<h1>{e(CFG['show_title'])}</h1><p>{e(CFG['description'])}</p>"
            f'<p>ポッドキャストアプリに追加するURL:<br><a href="feed.xml">{BASE}feed.xml</a></p>'
            + "".join(li(x, True) for x in eps) + "".join(li(x, False) for x in archived) + f"<small>{e(CFG['voice_credit'])}</small>")
    (DOCS / "index.html").write_text(page(CFG["show_title"], body))
    for ep in eps: print(ep["id"], mmss(ep["duration"]), f"{ep['size']/1e6:.1f}MB")
    print("episodes:", len(eps), "archived:", len(archived))

if __name__ == "__main__":
    main()
