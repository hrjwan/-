from pathlib import Path
from unittest.mock import patch

from video_audio_batcher.transcriber import (
    Transcript,
    audio_format_from_path,
    extract_text_from_recorded_result,
    extract_text_from_sentence,
    find_audio_files,
    is_url,
    transcript_target,
    transcribe_sources,
    write_transcript,
)


def test_is_url_accepts_only_http_urls():
    assert is_url("https://example.com/a.mp3")
    assert is_url("http://example.com/a.mp3")
    assert not is_url("/tmp/a.mp3")
    assert not is_url("oss://bucket/a.mp3")


def test_audio_format_from_path_maps_m4a_to_aac():
    assert audio_format_from_path(Path("talk.m4a")) == "aac"
    assert audio_format_from_path(Path("talk.mp3")) == "mp3"


def test_find_audio_files_supports_recursive_scan(tmp_path):
    root_audio = tmp_path / "root.mp3"
    nested_dir = tmp_path / "nested"
    nested_audio = nested_dir / "clip.WAV"
    ignored = tmp_path / "notes.txt"

    nested_dir.mkdir()
    root_audio.write_text("fake audio")
    nested_audio.write_text("fake audio")
    ignored.write_text("not audio")

    assert find_audio_files(tmp_path, [".mp3", ".wav"], recursive=False) == [root_audio.resolve()]
    assert find_audio_files(tmp_path, [".mp3", ".wav"], recursive=True) == [
        nested_audio.resolve(),
        root_audio.resolve(),
    ]


def test_extract_text_from_sentence_handles_nested_payloads():
    payload = {"sentences": [{"text": "你好。"}, {"text": "欢迎使用。"}]}

    assert extract_text_from_sentence(payload) == "你好。\n欢迎使用。"


def test_extract_text_from_recorded_result_joins_transcripts():
    payload = {"transcripts": [{"text": "第一句。"}, {"text": "第二句。"}]}

    assert extract_text_from_recorded_result(payload) == "第一句。\n第二句。"


def test_write_transcript_can_include_source_header(tmp_path):
    target = tmp_path / "demo.txt"
    transcript = Transcript(source="demo.mp3", text="识别文本", raw={})

    write_transcript(transcript, target, include_source_header=True)

    assert target.read_text(encoding="utf-8") == "来源: demo.mp3\n\n识别文本\n"


def test_transcribe_sources_writes_local_transcript(tmp_path):
    source = tmp_path / "demo.mp3"
    source.write_text("fake audio")

    with patch("video_audio_batcher.transcriber.transcribe_local_file") as transcribe_local_file:
        transcribe_local_file.return_value = Transcript(source=str(source), text="本地识别文本", raw={})
        success_count, failure_count = transcribe_sources(
            sources=[source],
            output_dir=tmp_path / "out",
            local_model="paraformer-realtime-v2",
            url_model="paraformer-v2",
            sample_rate=16000,
            language_hints=["zh", "en"],
            include_source_header=False,
        )

    assert (success_count, failure_count) == (1, 0)
    assert (tmp_path / "out" / "demo.txt").read_text(encoding="utf-8") == "本地识别文本\n"


def test_transcribe_sources_writes_url_transcript(tmp_path):
    url = "https://example.com/demo.mp3"

    with patch("video_audio_batcher.transcriber.transcribe_url") as transcribe_url:
        transcribe_url.return_value = Transcript(source=url, text="URL 识别文本", raw={})
        success_count, failure_count = transcribe_sources(
            sources=[url],
            output_dir=tmp_path / "out",
            local_model="paraformer-realtime-v2",
            url_model="paraformer-v2",
            sample_rate=16000,
            language_hints=["zh", "en"],
            include_source_header=False,
        )

    assert (success_count, failure_count) == (1, 0)
    assert transcript_target(url, tmp_path / "out").read_text(encoding="utf-8") == "URL 识别文本\n"
