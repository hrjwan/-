# video-audio-batcher

一个基于 `ffmpeg` 的批量视频转音频命令行程序。它可以扫描单个视频文件或目录，把常见视频格式批量转换成 MP3、M4A、WAV、FLAC 或 OGG。

## 准备工作

1. 安装 Python 3.10 或更高版本。
2. 安装 `ffmpeg`，并确保 `ffmpeg` 命令在系统 `PATH` 中可用。

## 快速使用

```bash
python -m video_audio_batcher ./videos -o ./audio -f mp3 -r
```

这条命令会递归扫描 `./videos`，把视频转换成 MP3 并输出到 `./audio`。

## 常用参数

| 参数 | 说明 |
| --- | --- |
| `input` | 输入视频文件，或包含视频的目录。 |
| `-o, --output` | 输出目录，默认是 `audio_output`。 |
| `-f, --format` | 输出格式：`mp3`、`m4a`、`wav`、`flac`、`ogg`，默认是 `mp3`。 |
| `-b, --bitrate` | 有损格式码率，例如 `128k`、`192k`、`320k`，默认是 `192k`。 |
| `-r, --recursive` | 递归扫描子目录。 |
| `--keep-structure` | 在输出目录中保留输入目录结构。 |
| `--overwrite` | 覆盖已存在的输出文件。 |
| `--dry-run` | 只打印将执行的命令，不实际转换。 |
| `--extensions` | 自定义要扫描的视频扩展名，例如 `.mp4 .mkv .mov`。 |
| `--ffmpeg` | 指定 `ffmpeg` 可执行文件路径。 |

## 示例

转换单个文件：

```bash
python -m video_audio_batcher ./demo.mp4 -o ./audio
```

递归转换目录，并保留目录结构：

```bash
python -m video_audio_batcher ./videos -o ./audio -r --keep-structure
```

转换为 M4A，使用 256k 码率，并覆盖旧文件：

```bash
python -m video_audio_batcher ./videos -o ./audio -f m4a -b 256k --overwrite
```

预览将执行的命令：

```bash
python -m video_audio_batcher ./videos -o ./audio -r --dry-run
```

## MP3 转文字（阿里云 DashScope）

如果你想把已有的 MP3 转成文字，可以使用新增的 `aliyun-mp3-transcriber` 命令。该命令调用阿里云百炼 DashScope 的 Paraformer 语音识别能力。

### 准备 API Key

1. 开通阿里云百炼 / DashScope，并获取 API Key。
2. 安装依赖：

```bash
pip install dashscope
```

3. 配置环境变量：

```bash
export DASHSCOPE_API_KEY="你的 API Key"
```

也可以不设置环境变量，改用命令行参数 `--api-key` 传入。

### 识别本地 MP3

```bash
python -m video_audio_batcher.transcriber ./audio/demo.mp3 -o ./transcripts
```

识别完成后会生成：

```text
./transcripts/demo.txt
```

### 批量识别目录中的 MP3

```bash
python -m video_audio_batcher.transcriber ./audio -o ./transcripts -r
```

### 识别公网 URL

阿里录音文件识别更适合长音频，但要求音频是公网可访问 URL，例如 OSS 文件 URL：

```bash
python -m video_audio_batcher.transcriber "https://example.com/demo.mp3" -o ./transcripts
```

### 常用参数

| 参数 | 说明 |
| --- | --- |
| `input` | 本地音频文件、音频目录，或 HTTP/HTTPS 音频 URL。 |
| `-o, --output` | 文字稿输出目录，默认是 `transcripts`。 |
| `-r, --recursive` | 输入为目录时递归扫描子目录。 |
| `--api-key` | 直接传入 DashScope API Key。 |
| `--language-hints` | 语种提示，例如 `zh en yue ja`。 |
| `--local-model` | 本地文件识别模型，默认 `paraformer-realtime-v2`。 |
| `--url-model` | URL 录音文件识别模型，默认 `paraformer-v2`。 |
| `--sample-rate` | 本地文件识别采样率参数，默认 `16000`。 |
| `--extensions` | 批量扫描的音频扩展名，默认包含 `.mp3 .wav .m4a .aac .amr .ogg .flac`。 |
| `--include-source-header` | 在文字稿开头写入来源文件或 URL。 |

## 开发与测试

```bash
python -m pytest
```
