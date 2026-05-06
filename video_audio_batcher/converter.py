"""Batch convert video files to audio with ffmpeg.

The module intentionally shells out to ffmpeg instead of depending on a Python
media library. ffmpeg supports many codecs and containers, so this wrapper keeps
Python code focused on file discovery, output naming, and safe process handling.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

DEFAULT_VIDEO_EXTENSIONS = (
    ".mp4",
    ".mkv",
    ".avi",
    ".mov",
    ".wmv",
    ".flv",
    ".webm",
    ".m4v",
    ".mpeg",
    ".mpg",
    ".3gp",
)

SUPPORTED_AUDIO_FORMATS = ("mp3", "m4a", "wav", "flac", "ogg")


@dataclass(frozen=True)
class ConversionJob:
    """A single video-to-audio conversion plan."""

    source: Path
    target: Path


def normalize_extensions(extensions: Iterable[str]) -> tuple[str, ...]:
    """Normalize extension strings to lowercase dot-prefixed values."""

    normalized: list[str] = []
    for extension in extensions:
        cleaned = extension.strip().lower()
        if not cleaned:
            continue
        if not cleaned.startswith("."):
            cleaned = f".{cleaned}"
        normalized.append(cleaned)
    return tuple(dict.fromkeys(normalized))


def find_video_files(input_path: Path, extensions: Sequence[str], recursive: bool) -> list[Path]:
    """Return video files under *input_path* matching *extensions*.

    If *input_path* is a file, it is returned when its suffix matches. If it is a
    directory, files are scanned either directly or recursively based on
    *recursive*.
    """

    input_path = input_path.expanduser().resolve()
    wanted = set(normalize_extensions(extensions))

    if input_path.is_file():
        return [input_path] if input_path.suffix.lower() in wanted else []

    if not input_path.is_dir():
        raise FileNotFoundError(f"输入路径不存在: {input_path}")

    iterator = input_path.rglob("*") if recursive else input_path.iterdir()
    return sorted(path for path in iterator if path.is_file() and path.suffix.lower() in wanted)


def build_jobs(
    files: Iterable[Path],
    input_root: Path,
    output_dir: Path,
    audio_format: str,
    keep_structure: bool,
) -> list[ConversionJob]:
    """Build conversion jobs with deterministic output paths."""

    output_dir = output_dir.expanduser().resolve()
    input_root = input_root.expanduser().resolve()
    jobs: list[ConversionJob] = []

    for source in files:
        source = source.resolve()
        if keep_structure and input_root.is_dir():
            relative_parent = source.parent.relative_to(input_root)
            target_parent = output_dir / relative_parent
        else:
            target_parent = output_dir
        jobs.append(ConversionJob(source=source, target=target_parent / f"{source.stem}.{audio_format}"))

    return jobs


def ffmpeg_command(
    job: ConversionJob,
    audio_format: str,
    audio_bitrate: str,
    overwrite: bool,
    ffmpeg_binary: str,
) -> list[str]:
    """Create an ffmpeg command for a conversion job."""

    command = [ffmpeg_binary, "-hide_banner", "-loglevel", "error"]
    command.append("-y" if overwrite else "-n")
    command.extend(["-i", str(job.source), "-vn"])

    if audio_format == "mp3":
        command.extend(["-codec:a", "libmp3lame", "-b:a", audio_bitrate])
    elif audio_format == "m4a":
        command.extend(["-codec:a", "aac", "-b:a", audio_bitrate])
    elif audio_format == "ogg":
        command.extend(["-codec:a", "libvorbis", "-b:a", audio_bitrate])
    elif audio_format in {"wav", "flac"}:
        command.extend(["-codec:a", audio_format])

    command.append(str(job.target))
    return command


def ensure_ffmpeg(ffmpeg_binary: str) -> None:
    """Raise a helpful error if ffmpeg cannot be found."""

    if shutil.which(ffmpeg_binary) is None:
        raise RuntimeError(
            f"找不到 {ffmpeg_binary!r}。请先安装 ffmpeg，或用 --ffmpeg 指定可执行文件路径。"
        )


def convert_jobs(
    jobs: Iterable[ConversionJob],
    audio_format: str,
    audio_bitrate: str,
    overwrite: bool,
    dry_run: bool,
    ffmpeg_binary: str,
) -> tuple[int, int]:
    """Run conversion jobs and return ``(success_count, failure_count)``."""

    success_count = 0
    failure_count = 0

    for job in jobs:
        if job.target.exists() and not overwrite:
            print(f"跳过已存在文件: {job.target}")
            continue

        command = ffmpeg_command(job, audio_format, audio_bitrate, overwrite, ffmpeg_binary)
        print(f"转换: {job.source} -> {job.target}")

        if dry_run:
            print("预览命令:", " ".join(command))
            success_count += 1
            continue

        job.target.parent.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(command, check=True)
        except subprocess.CalledProcessError as exc:
            failure_count += 1
            print(f"失败: {job.source} (ffmpeg 退出码 {exc.returncode})", file=sys.stderr)
        else:
            success_count += 1

    return success_count, failure_count


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse command line options."""

    parser = argparse.ArgumentParser(
        prog="video-audio-batcher",
        description="批量把视频文件转换成音频文件，需要本机已安装 ffmpeg。",
    )
    parser.add_argument("input", type=Path, help="视频文件或包含视频的目录")
    parser.add_argument("-o", "--output", type=Path, default=Path("audio_output"), help="音频输出目录")
    parser.add_argument(
        "-f",
        "--format",
        choices=SUPPORTED_AUDIO_FORMATS,
        default="mp3",
        help="输出音频格式",
    )
    parser.add_argument("-b", "--bitrate", default="192k", help="有损格式音频码率，例如 128k、192k、320k")
    parser.add_argument("-r", "--recursive", action="store_true", help="递归扫描子目录")
    parser.add_argument("--keep-structure", action="store_true", help="在输出目录中保留输入目录结构")
    parser.add_argument("--overwrite", action="store_true", help="覆盖已存在的输出文件")
    parser.add_argument("--dry-run", action="store_true", help="只打印将要执行的 ffmpeg 命令，不实际转换")
    parser.add_argument(
        "--extensions",
        nargs="+",
        default=DEFAULT_VIDEO_EXTENSIONS,
        help="要扫描的视频扩展名，例如 .mp4 .mkv .mov",
    )
    parser.add_argument("--ffmpeg", default="ffmpeg", help="ffmpeg 可执行文件名或路径")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """Program entry point."""

    args = parse_args(argv)

    try:
        files = find_video_files(args.input, args.extensions, args.recursive)
        if not files:
            print("没有找到匹配的视频文件。")
            return 0

        if not args.dry_run:
            ensure_ffmpeg(args.ffmpeg)

        jobs = build_jobs(files, args.input, args.output, args.format, args.keep_structure)
        success_count, failure_count = convert_jobs(
            jobs=jobs,
            audio_format=args.format,
            audio_bitrate=args.bitrate,
            overwrite=args.overwrite,
            dry_run=args.dry_run,
            ffmpeg_binary=args.ffmpeg,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2

    print(f"完成: 成功 {success_count} 个，失败 {failure_count} 个。")
    return 1 if failure_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
