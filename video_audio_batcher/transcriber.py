"""Transcribe MP3/audio files to text with Alibaba Cloud DashScope ASR.

Two Alibaba Cloud paths are supported:

* Local files use ``dashscope.audio.asr.Recognition`` with the
  ``paraformer-realtime-v2`` model. Alibaba's SDK accepts local files for this
  non-streaming recognition path, which is convenient for personal MP3 files.
* HTTP/HTTPS URLs use ``dashscope.audio.asr.Transcription`` with the
  ``paraformer-v2`` recorded-file model, which is better suited for long files
  that are already hosted on OSS or another public URL.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from dataclasses import dataclass
from http import HTTPStatus
from pathlib import Path
from typing import Any, Iterable, Sequence
from urllib import request
from urllib.parse import urlparse

DEFAULT_AUDIO_EXTENSIONS = (".mp3", ".wav", ".m4a", ".aac", ".amr", ".ogg", ".flac")
DEFAULT_LOCAL_MODEL = "paraformer-realtime-v2"
DEFAULT_URL_MODEL = "paraformer-v2"
DEFAULT_SAMPLE_RATE = 16000


@dataclass(frozen=True)
class Transcript:
    """A transcription result for one source."""

    source: str
    text: str
    raw: Any


def is_url(value: str) -> bool:
    """Return whether *value* is an HTTP/HTTPS URL."""

    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def ensure_dashscope_installed() -> None:
    """Raise a helpful error if the DashScope SDK is unavailable."""

    if importlib.util.find_spec("dashscope") is None:
        raise RuntimeError("找不到 dashscope SDK。请先运行: pip install dashscope")


def configure_dashscope_api_key(api_key: str | None) -> None:
    """Configure the DashScope SDK API key.

    The SDK reads ``DASHSCOPE_API_KEY`` automatically in many setups, but setting
    it explicitly here makes ``--api-key`` and ``ALIYUN_DASHSCOPE_API_KEY`` work
    consistently across environments.
    """

    selected_key = api_key or os.getenv("DASHSCOPE_API_KEY") or os.getenv("ALIYUN_DASHSCOPE_API_KEY")
    if not selected_key:
        raise RuntimeError(
            "缺少阿里百炼 DashScope API Key。请设置 DASHSCOPE_API_KEY，或通过 --api-key 传入。"
        )

    import dashscope

    dashscope.api_key = selected_key


def normalize_language_hints(language_hints: Sequence[str] | None) -> list[str] | None:
    """Normalize language hints for DashScope API calls."""

    if not language_hints:
        return None
    normalized = [hint.strip() for hint in language_hints if hint.strip()]
    return normalized or None


def audio_format_from_path(path: Path) -> str:
    """Infer DashScope audio format from a file suffix."""

    suffix = path.suffix.lower().lstrip(".")
    if suffix == "m4a":
        return "aac"
    if suffix == "oga":
        return "ogg"
    return suffix or "mp3"


def audio_format_from_url(url: str) -> str:
    """Infer DashScope audio format from a URL path."""

    suffix = Path(urlparse(url).path).suffix.lower().lstrip(".")
    if suffix == "m4a":
        return "aac"
    if suffix == "oga":
        return "ogg"
    return suffix or "mp3"


def find_audio_files(input_path: Path, extensions: Sequence[str], recursive: bool) -> list[Path]:
    """Find local audio files in a file or directory input."""

    input_path = input_path.expanduser().resolve()
    wanted = {ext.lower() if ext.startswith(".") else f".{ext.lower()}" for ext in extensions}

    if input_path.is_file():
        return [input_path] if input_path.suffix.lower() in wanted else []
    if not input_path.is_dir():
        raise FileNotFoundError(f"输入路径不存在: {input_path}")

    iterator = input_path.rglob("*") if recursive else input_path.iterdir()
    return sorted(path for path in iterator if path.is_file() and path.suffix.lower() in wanted)


def transcript_target(source: Path | str, output_dir: Path, suffix: str = ".txt") -> Path:
    """Build the text output path for a local path or URL source."""

    output_dir = output_dir.expanduser().resolve()
    if isinstance(source, Path):
        name = source.stem
    else:
        parsed_name = Path(urlparse(source).path).stem
        name = parsed_name or "transcript"
    return output_dir / f"{name}{suffix}"


def extract_text_from_sentence(sentence: Any) -> str:
    """Extract text from a DashScope Recognition sentence payload."""

    if sentence is None:
        return ""
    if isinstance(sentence, str):
        return sentence
    if isinstance(sentence, dict):
        text = sentence.get("text")
        if isinstance(text, str):
            return text
        sentences = sentence.get("sentences") or sentence.get("sentence")
        if isinstance(sentences, list):
            return "\n".join(filter(None, (extract_text_from_sentence(item) for item in sentences)))
    if isinstance(sentence, list):
        return "\n".join(filter(None, (extract_text_from_sentence(item) for item in sentence)))
    return str(sentence)


def extract_text_from_recorded_result(result_json: Any) -> str:
    """Extract transcript text from a recorded-file transcription JSON payload."""

    if isinstance(result_json, dict):
        transcripts = result_json.get("transcripts")
        if isinstance(transcripts, list):
            return "\n".join(
                transcript.get("text", "")
                for transcript in transcripts
                if isinstance(transcript, dict) and transcript.get("text")
            )
        text = result_json.get("text")
        if isinstance(text, str):
            return text
    if isinstance(result_json, list):
        return "\n".join(filter(None, (extract_text_from_recorded_result(item) for item in result_json)))
    return ""


def transcribe_local_file(
    audio_file: Path,
    model: str,
    sample_rate: int,
    language_hints: Sequence[str] | None,
) -> Transcript:
    """Transcribe a local audio file with DashScope Recognition."""

    from dashscope.audio.asr import Recognition

    audio_file = audio_file.expanduser().resolve()
    if not audio_file.is_file():
        raise FileNotFoundError(f"音频文件不存在: {audio_file}")

    recognition_kwargs: dict[str, Any] = {
        "model": model,
        "format": audio_format_from_path(audio_file),
        "sample_rate": sample_rate,
        "callback": None,
    }
    normalized_hints = normalize_language_hints(language_hints)
    if normalized_hints:
        recognition_kwargs["language_hints"] = normalized_hints

    recognition = Recognition(**recognition_kwargs)
    result = recognition.call(str(audio_file))
    if result.status_code != HTTPStatus.OK:
        raise RuntimeError(f"识别失败: {audio_file} - {getattr(result, 'message', result)}")

    sentence = result.get_sentence()
    text = extract_text_from_sentence(sentence)
    return Transcript(source=str(audio_file), text=text, raw=sentence)


def load_transcription_json(transcription_url: str) -> Any:
    """Download and decode a DashScope recorded-file transcription result."""

    with request.urlopen(transcription_url) as response:
        return json.loads(response.read().decode("utf-8"))


def transcribe_url(
    audio_url: str,
    model: str,
    language_hints: Sequence[str] | None,
) -> Transcript:
    """Transcribe a public audio URL with DashScope recorded-file transcription."""

    from dashscope.audio.asr import Transcription

    if not is_url(audio_url):
        raise ValueError(f"不是有效的 HTTP/HTTPS URL: {audio_url}")

    kwargs: dict[str, Any] = {"model": model, "file_urls": [audio_url]}
    normalized_hints = normalize_language_hints(language_hints)
    if normalized_hints:
        kwargs["language_hints"] = normalized_hints

    task_response = Transcription.async_call(**kwargs)
    if task_response.status_code != HTTPStatus.OK:
        raise RuntimeError(f"提交识别任务失败: {audio_url} - {getattr(task_response, 'message', task_response)}")

    task_id = task_response.output.task_id
    transcription_response = Transcription.wait(task=task_id)
    if transcription_response.status_code != HTTPStatus.OK:
        raise RuntimeError(
            f"等待识别任务失败: {audio_url} - {getattr(transcription_response, 'message', transcription_response)}"
        )

    results = transcription_response.output.get("results", [])
    if not results:
        raise RuntimeError(f"识别任务未返回结果: {audio_url}")

    first_result = results[0]
    if first_result.get("subtask_status") and first_result.get("subtask_status") != "SUCCEEDED":
        raise RuntimeError(f"识别子任务失败: {audio_url} - {first_result}")

    result_json = load_transcription_json(first_result["transcription_url"])
    text = extract_text_from_recorded_result(result_json)
    return Transcript(source=audio_url, text=text, raw=result_json)


def write_transcript(transcript: Transcript, target: Path, include_source_header: bool = False) -> None:
    """Write a transcript to disk."""

    target.parent.mkdir(parents=True, exist_ok=True)
    content = transcript.text.strip()
    if include_source_header:
        content = f"来源: {transcript.source}\n\n{content}"
    target.write_text(f"{content}\n", encoding="utf-8")


def transcribe_sources(
    sources: Iterable[Path | str],
    output_dir: Path,
    local_model: str,
    url_model: str,
    sample_rate: int,
    language_hints: Sequence[str] | None,
    include_source_header: bool,
) -> tuple[int, int]:
    """Transcribe local paths/URLs and write text files."""

    success_count = 0
    failure_count = 0

    for source in sources:
        try:
            if isinstance(source, Path):
                print(f"识别本地音频: {source}")
                transcript = transcribe_local_file(source, local_model, sample_rate, language_hints)
            else:
                print(f"识别音频 URL: {source}")
                transcript = transcribe_url(source, url_model, language_hints)

            target = transcript_target(source, output_dir)
            write_transcript(transcript, target, include_source_header)
            print(f"已写入: {target}")
        except (FileNotFoundError, RuntimeError, ValueError, OSError) as exc:
            failure_count += 1
            print(f"失败: {source} - {exc}", file=sys.stderr)
        else:
            success_count += 1

    return success_count, failure_count


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command line options."""

    parser = argparse.ArgumentParser(
        prog="aliyun-mp3-transcriber",
        description="调用阿里云百炼 DashScope 语音识别接口，把 MP3/音频转成文字。",
    )
    parser.add_argument("input", help="本地 MP3/音频文件、包含音频的目录，或 HTTP/HTTPS 音频 URL")
    parser.add_argument("-o", "--output", type=Path, default=Path("transcripts"), help="文字稿输出目录")
    parser.add_argument("-r", "--recursive", action="store_true", help="输入为目录时递归扫描子目录")
    parser.add_argument("--api-key", help="阿里百炼 DashScope API Key；也可设置 DASHSCOPE_API_KEY")
    parser.add_argument("--local-model", default=DEFAULT_LOCAL_MODEL, help="本地文件识别模型")
    parser.add_argument("--url-model", default=DEFAULT_URL_MODEL, help="URL 录音文件识别模型")
    parser.add_argument("--sample-rate", type=int, default=DEFAULT_SAMPLE_RATE, help="本地文件识别采样率参数")
    parser.add_argument("--language-hints", nargs="+", default=["zh", "en"], help="语种提示，例如 zh en yue ja")
    parser.add_argument("--extensions", nargs="+", default=DEFAULT_AUDIO_EXTENSIONS, help="目录扫描的音频扩展名")
    parser.add_argument("--include-source-header", action="store_true", help="在输出文字稿顶部写入来源路径或 URL")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Program entry point."""

    args = parse_args(argv)

    try:
        ensure_dashscope_installed()
        configure_dashscope_api_key(args.api_key)

        if is_url(args.input):
            sources: list[Path | str] = [args.input]
        else:
            sources = find_audio_files(Path(args.input), args.extensions, args.recursive)

        if not sources:
            print("没有找到匹配的音频文件。")
            return 0

        success_count, failure_count = transcribe_sources(
            sources=sources,
            output_dir=args.output,
            local_model=args.local_model,
            url_model=args.url_model,
            sample_rate=args.sample_rate,
            language_hints=args.language_hints,
            include_source_header=args.include_source_header,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2

    print(f"完成: 成功 {success_count} 个，失败 {failure_count} 个。")
    return 1 if failure_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
