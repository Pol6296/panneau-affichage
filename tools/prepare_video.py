#!/usr/bin/env python3
"""Create a playback copy while preserving the original video."""
import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def prepare(source, output, height):
    source, output = source.resolve(strict=True), output.absolute()
    if output.suffix.lower() != '.mp4' or output.exists() or output.is_symlink():
        raise ValueError('Choisissez un nouveau fichier de sortie .mp4.')
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        raise ValueError('FFmpeg est requis sur le poste de préparation.')
    width = 1920 if height == 1080 else 1280
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        staged = Path(temp) / 'video.mp4'
        size = f"scale=w='min(iw,{width})':h='min(ih,{height})':force_original_aspect_ratio=decrease:force_divisible_by=2"
        subprocess.run([
            ffmpeg, '-nostdin', '-i', str(source), '-map', '0:v:0', '-map', '0:a:0?',
            '-vf', size, '-r', '25', '-c:v', 'libx264', '-preset', 'veryfast',
            '-crf', '23', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-movflags',
            '+faststart', str(staged),
        ], check=True)
        os.link(staged, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--height', type=int, choices=(720, 1080), default=1080)
    args = parser.parse_args()
    try:
        prepare(args.source, args.output, args.height)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f'Conversion échouée : {exc}\n')
