"""Render the 80:13 V7 R15 opening at 3840 × 624, 25 fps, zero-based F000–432."""
from pathlib import Path
import argparse
import subprocess
import sys
import time

import cv2 as cv
import imageio_ffmpeg
import numpy as np

HERE = Path(__file__).resolve().parent
SRC = HERE / 'src'
OUT = HERE.parent / 'output' / 'intro'
WIDTH, HEIGHT = 3840, 624
PARTS = {'clock': (0, 85), 'insert': (85, 174), 'turn': (174, 433)}


def read_clock():
    # The original 11,520-wide source defines the central 2,880 pixels of the gate.
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), '-v', 'error', '-nostdin', '-xerror',
        '-threads', '4', '-i', str(SRC / 'v6/结尾时钟.mp4'), '-map', '0:v:0', '-an',
        '-filter_threads', '3', '-vf',
        'scale=2880:624:flags=lanczos:in_color_matrix=bt709:out_range=full,format=bgr24',
        '-fps_mode', 'passthrough', '-pix_fmt', 'bgr24', '-f', 'rawvideo', 'pipe:1',
    ]
    frames = np.empty((81, HEIGHT, 2880, 3), 'uint8')
    with subprocess.Popen(command, stdout=subprocess.PIPE) as pipe:
        for index, frame in enumerate(frames):
            if pipe.stdout.readinto(memoryview(frame).cast('B')) != frame.nbytes:
                raise EOFError(f'Clock source ended at {index}')
        if pipe.stdout.read(1) or pipe.wait():
            raise RuntimeError('Expected exactly 81 clock source frames.')
    return frames


def clock():
    sys.path.insert(0, str(SRC / 'v7/工程/r3_clock'))
    import extend
    import transition

    centre = read_clock()
    # The tracked extensions require two off-time dial patches (48 and 80).
    extend.frame = centre.__getitem__

    def expanded(index):
        image = centre[index]
        return np.hstack((extend.wing(index, image, True), image, extend.wing(index, image, False)))

    return transition.Transition(expanded)


def project(part):
    if part == 'clock':
        return clock()
    import compat41  # noqa: F401  Registers the original sampler units for GL 4.1.
    sys.path.insert(0, str(SRC / 'kv标题/工程/full'))
    import camera

    renderer = camera.Inserts() if part == 'insert' else camera.Turns()
    print('OpenGL', renderer.ctx.info['GL_RENDERER'], renderer.ctx.info['GL_VERSION'], flush=True)
    return renderer


def render(part, ids):
    start = time.monotonic()
    r = project(part)
    cv.setNumThreads(3)
    for k, index in enumerate(ids):
        image = r.frame(index)
        if hasattr(r, 'ctx'):
            status = r.ctx.error
            if status != 'GL_NO_ERROR':
                raise RuntimeError(f'F{index}: {status}')
        if image.shape != (HEIGHT, WIDTH, 3) or image.dtype != np.uint8:
            raise ValueError(f'Invalid frame F{index}')
        path = OUT / f'{index:03d}.png'
        temp = path.with_suffix('.tmp.png')
        ok, encoded = cv.imencode('.png', image, [cv.IMWRITE_PNG_COMPRESSION, 1])
        if not ok:
            raise RuntimeError(f'Cannot encode {path.name}')
        temp.write_bytes(encoded.tobytes())
        temp.replace(path)
        if k % 20 == 0 or index == ids[-1]:
            print(part, f'F{index:03d}', f'{time.monotonic()-start:.2f}s', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frames', type=int, nargs='+', help='Render only these zero-based frames')
    parser.add_argument('--part', choices=PARTS, help='Limit rendering to one sequence')
    args = parser.parse_args()
    ids = sorted(set(args.frames)) if args.frames else list(range(433))
    if min(ids) < 0 or max(ids) > 432:
        parser.error('Use frame numbers 0 to 432.')
    OUT.mkdir(exist_ok=True, parents=True)
    if args.part:
        lo, hi = PARTS[args.part]
        chosen = [i for i in ids if lo <= i < hi]
        if not chosen:
            parser.error(f'No selected frames in {args.part}')
        render(args.part, chosen)
        return
    # Isolate the two GPU contexts and release decoded frames between sequences.
    for part, (lo, hi) in PARTS.items():
        chosen = [str(i) for i in ids if lo <= i < hi]
        if chosen:
            subprocess.run([sys.executable, '-B', str(HERE / 'run.py'), '--part', part,
                            '--frames', *chosen], check=True)


if __name__ == '__main__':
    main()
