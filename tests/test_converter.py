from pathlib import Path
from unittest.mock import patch

from video_audio_batcher.converter import (
    ConversionJob,
    build_jobs,
    convert_jobs,
    ffmpeg_command,
    find_video_files,
    normalize_extensions,
)


def test_normalize_extensions_adds_dots_and_deduplicates():
    assert normalize_extensions(["MP4", ".mkv", " mp4 ", ""]) == (".mp4", ".mkv")


def test_find_video_files_supports_recursive_scan(tmp_path):
    root_video = tmp_path / "root.mp4"
    nested_dir = tmp_path / "nested"
    nested_video = nested_dir / "clip.MOV"
    text_file = tmp_path / "notes.txt"

    nested_dir.mkdir()
    root_video.write_text("fake video")
    nested_video.write_text("fake video")
    text_file.write_text("not video")

    assert find_video_files(tmp_path, [".mp4", ".mov"], recursive=False) == [root_video.resolve()]
    assert find_video_files(tmp_path, [".mp4", ".mov"], recursive=True) == [
        nested_video.resolve(),
        root_video.resolve(),
    ]


def test_build_jobs_can_keep_directory_structure(tmp_path):
    input_root = tmp_path / "videos"
    output_root = tmp_path / "audio"
    source = input_root / "course" / "lesson.mp4"
    source.parent.mkdir(parents=True)
    source.write_text("fake video")

    jobs = build_jobs([source], input_root, output_root, "mp3", keep_structure=True)

    assert jobs == [ConversionJob(source=source.resolve(), target=output_root.resolve() / "course" / "lesson.mp3")]


def test_ffmpeg_command_selects_mp3_codec():
    job = ConversionJob(source=Path("video.mp4"), target=Path("audio.mp3"))

    command = ffmpeg_command(job, "mp3", "192k", overwrite=True, ffmpeg_binary="ffmpeg")

    assert command == [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        "video.mp4",
        "-vn",
        "-codec:a",
        "libmp3lame",
        "-b:a",
        "192k",
        "audio.mp3",
    ]


def test_convert_jobs_dry_run_does_not_call_subprocess(tmp_path):
    source = tmp_path / "video.mp4"
    target = tmp_path / "audio.mp3"
    source.write_text("fake video")
    job = ConversionJob(source=source, target=target)

    with patch("video_audio_batcher.converter.subprocess.run") as run:
        success_count, failure_count = convert_jobs([job], "mp3", "192k", False, True, "ffmpeg")

    run.assert_not_called()
    assert (success_count, failure_count) == (1, 0)
