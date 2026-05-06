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

## 开发与测试

```bash
python -m pytest
```
