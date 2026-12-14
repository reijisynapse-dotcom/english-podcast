"""台本の英語が設定したレベルに合っているかを確認する。
使い方: python3 tools/level.py episodes/<日付>.json
- 形式の確認（必須の項目、話者名）
- 一文の長さ（平均と、上限を超える文）
- 難しい語（出現頻度が低い語。Key words に入れた語、固有名詞、数字は除く）
- 英語部分の語数と、おおよその長さ
問題があれば終了コード 1 を返す。"""
import json, re, sys
from pathlib import Path
from wordfreq import zipf_frequency

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "tools/config.json").read_text())
LV = CFG["level"]; SPEAKERS = set(CFG["english"]["speakers"])
WPM = 120  # english.speed 0.75 でのおおよその毎分語数（間の時間を含む）

def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]

def words(s):
    return re.findall(r"[A-Za-z][A-Za-z'\-]*", s)

def main(path):
    ep = json.loads(Path(path).read_text()); errs = []
    for k in ["date", "title", "pubdate", "summary_ja", "vocab", "chapters"]:
        if k not in ep: errs.append(f"項目がありません: {k}")
    if errs: print("\n".join(errs)); sys.exit(1)
    if len(ep["vocab"]) != LV["vocab_count"]: errs.append(f"Key words は{LV['vocab_count']}語にする（今は{len(ep['vocab'])}語）")
    lo, hi = LV["summary_chars"]; n = sum(map(len, ep["summary_ja"]))
    if not lo <= n <= hi: errs.append(f"日本語の要約は{lo}〜{hi}字にする（今は{n}字）")
    for v in ep["vocab"]:
        for k in ["word", "ja", "example"]:
            if not v.get(k): errs.append(f"Key words の {k} が空: {v}")
    known = set()
    for v in ep["vocab"]:
        for w in words(v["word"]): known.add(w.lower())
    lines = []
    for c in ep["chapters"]:
        for k in ["id", "title", "refs", "lines"]:
            if k not in c: errs.append(f"chapter {c.get('id')} に {k} がない")
        for who, text in c.get("lines", []):
            if who not in SPEAKERS: errs.append(f"話者名が違う: {who}（{', '.join(SPEAKERS)} のどれか）")
            lines.append(text)
    sents = [s for t in lines for s in sentences(t)] + [v["example"] for v in ep["vocab"]]
    lens = [len(words(s)) for s in sents]
    total = sum(len(words(t)) for t in lines)
    longs = [(n, s) for n, s in zip(lens, sents) if n > LV["max_words_per_sentence"]]
    rare = {}
    for s in sents:
        ws = words(s)
        for i, w in enumerate(ws):
            lw = w.lower().strip("'-")
            if lw in known or (w[0].isupper() and i > 0) or w.isupper(): continue
            base = re.sub(r"(ies|es|s|ed|ing|'s)$", "", lw)
            if max(zipf_frequency(lw, "en"), zipf_frequency(base, "en")) < LV["rare_zipf"]:
                rare[lw] = rare.get(lw, 0) + 1
    avg = sum(lens) / max(len(lens), 1)
    print(f"英語の語数: {total}（約{total / WPM:.1f}分）  文の数: {len(sents)}  平均 {avg:.1f}語/文（目標 {LV['target_avg_words']}前後）")
    lo, hi = LV["english_words"]
    if not lo <= total <= hi: errs.append(f"英語は{lo}〜{hi}語にする（今は{total}語）")
    if avg > LV["target_avg_words"] + 2: errs.append(f"平均の文の長さが長い: {avg:.1f}語")
    for n, s in longs: print(f"  長い文（{n}語）: {s}")
    if len(longs) > max(2, len(sents) // 20): errs.append(f"上限 {LV['max_words_per_sentence']}語を超える文が多い: {len(longs)}文")
    if rare:
        print("  難しい語（Key words 以外）: " + ", ".join(f"{w}×{n}" for w, n in sorted(rare.items(), key=lambda x: -x[1])))
    if len(rare) > 8: errs.append(f"難しい語が多い: {len(rare)}語。易しい語に言い換えるか、本文で説明する")
    for v in ep["vocab"]:
        hits = sum(len(re.findall(r"\b" + re.escape(v["word"].lower()), t.lower())) for t in lines)
        if hits < 2: errs.append(f"Key word「{v['word']}」の本文での使用が{hits}回（2回以上使う）")
    if errs: print("\n".join("NG: " + x for x in errs)); sys.exit(1)
    print("OK")

if __name__ == "__main__":
    main(sys.argv[1])
