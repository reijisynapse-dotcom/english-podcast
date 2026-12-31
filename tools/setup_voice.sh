#!/bin/sh
# 音声の生成に必要なファイルを公式リリースから取得し、ハッシュを確認して入れる。
# 英語: Kokoro-82M (Apache License 2.0) の ONNX 版 (kokoro-onnx, MIT)
# 日本語: VOICEVOX (青山龍星)  利用規約: https://voicevox.hiroshiba.jp/term/  https://github.com/VOICEVOX/voicevox_vvm
set -eu
DIR="${VOICE_DIR:-$HOME/.cache/english-podcast-voice}"
mkdir -p "$DIR/ort" "$DIR/dict"
DIR=$(cd "$DIR" && pwd)
cd "$DIR"
GH=https://github.com
case "$(uname -m)" in
  x86_64)
    WHL=voicevox_core-0.17.0-cp310-abi3-manylinux_2_34_x86_64.whl
    WHL_SHA=74891252a53749a679d327e5b52737bae2107d47ccda9abc3d69071d34792965
    ORT=voicevox_onnxruntime-linux-x64-1.17.3.tgz
    ORT_SHA=72b5287fdd48dc833a9929f6e9e3826e793b54ce1202181be93f63823a222f58 ;;
  aarch64|arm64)
    WHL=voicevox_core-0.17.0-cp310-abi3-manylinux_2_34_aarch64.whl
    WHL_SHA=8ef5ab8166c870ed9aa7bdcbf2f8e06338fb99921d630e59304698c439f10067
    ORT=voicevox_onnxruntime-linux-arm64-1.17.3.tgz
    ORT_SHA=276eedc007b694324f59bc35c2cf9041724eb786608437a649f096edea3943a9 ;;
  *) echo "未対応のCPU: $(uname -m)"; exit 1 ;;
esac
get() { [ -f "$2" ] || curl -sSfL --retry 3 -o "$2" "$1"; echo "$3  $2" | sha256sum -c -; }
get $GH/VOICEVOX/voicevox_core/releases/download/0.17.0/$WHL $WHL $WHL_SHA
get $GH/VOICEVOX/onnxruntime-builder/releases/download/voicevox_onnxruntime-1.17.3/$ORT $ORT $ORT_SHA
get $GH/r9y9/open_jtalk/releases/download/v1.11.1/open_jtalk_dic_utf_8-1.11.tar.gz dict.tar.gz fe6ba0e43542cef98339abdffd903e062008ea170b04e7e2a35da805902f382a
get $GH/VOICEVOX/voicevox_vvm/releases/download/0.16.4/15.vvm 15.vvm 1caa2a42417f6b9bbb1a3c8ec1370724d7e153862b4d12f8c317c4e37cea786f
K=$GH/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
get $K/kokoro-v1.0.onnx kokoro-v1.0.onnx 7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5
get $K/voices-v1.0.bin voices-v1.0.bin bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d
rm -rf ort; mkdir ort
tar -xzf "$ORT" -C ort
tar -xzf dict.tar.gz -C dict
cd /
pip install --break-system-packages -q "$DIR/$WHL" kokoro-onnx==0.6.1 wordfreq==3.1.1 soundfile numpy pillow
command -v ffmpeg >/dev/null || { echo "ffmpeg が必要です"; exit 1; }
echo "voice ready: $DIR"
