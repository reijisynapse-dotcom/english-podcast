# Easy English: Construction & AI News

AIの公開ニュースを毎回1つ、やさしい英語（TOEIC 500点前後、CEFR A2〜B1）の約3分の対話で紹介する、個人向けの英語学習ポッドキャストです。台本はAIが作成し、合成音声で読み上げます。

- 配信フィード: `docs/feed.xml`
- 台本・重要語句・参照記事: `episodes/<日付>.json`（Web表示は `docs/ep/<日付>.html`）
- 編集方針と毎日の手順: `EDITORIAL.md`
- 英語のレベル確認: `python3 tools/level.py episodes/<日付>.json`
- 生成: `sh tools/setup_voice.sh` → `python3 tools/publish.py`
- レベルや話す速さの設定: `tools/config.json`
- GitHub Pages の公開元: `main` ブランチの `/docs`

## 音声

- 英語: Kokoro-82M（Apache License 2.0、https://huggingface.co/hexgrad/Kokoro-82M）。ONNX版の kokoro-onnx（MIT）で生成。話者は af_heart（Emma）と am_michael（Mike）。
- 日本語: VOICEVOX:青山龍星
  - ソフトウェア利用規約: https://voicevox.hiroshiba.jp/term/
  - 音声モデル・音声ライブラリの規約: https://github.com/VOICEVOX/voicevox_vvm
- 生成に使うファイルはリポジトリに含めず、`tools/setup_voice.sh` で取得する
