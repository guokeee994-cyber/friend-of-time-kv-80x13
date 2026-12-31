"""Build and check the revised 80:13 films at review size (3840 x 624)."""
from pathlib import Path
import argparse
from fractions import Fraction
import hashlib
import json
import os
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'output'
MOVIES = {'film': ('KV-80x13-film.mp4', 550),
          'ending': ('KV-80x13-ending.mp4', 117),
          'loop': ('KV-80x13-loop.mp4', 750)}
CUTS = (0, 57, 85, 117, 145, 174, 291, 339, 383, 433, 492, 510, 549)
SIZE = (3840, 624)
FPS = 25


def job(*args):
    print('>', *args, flush=True)
    subprocess.run([sys.executable, '-B', '-X', 'utf8', *args], check=True, cwd=ROOT)


def check_files():
    table = json.loads((ROOT / 'inputs.json').read_text('utf-8'))
    problems = []
    for name, expected in table.items():
        path = ROOT / name
        if not path.is_file():
            problems.append('缺少 ' + name)
        else:
            with path.open('rb') as src:
                if hashlib.file_digest(src, 'sha256').hexdigest() != expected:
                    problems.append('已修改 ' + name)
    if problems:
        raise SystemExit('\n'.join(problems) + '\n如有意更换素材，请先检查尺寸和坐标，然后使用 --edited。')
    print(f'已核对 {len(table)} 份源素材与参数。', flush=True)


def check_device(mode):
    import moderngl
    ctx = moderngl.create_standalone_context(require=410)
    try:
        info = ctx.info
        print('GPU', info['GL_RENDERER'], info['GL_VERSION'], flush=True)
        need = 7680 if mode == 'loop' else 15360
        if info['GL_MAX_TEXTURE_SIZE'] < need:
            raise SystemExit(f'显卡无法创建 {need} 像素宽的纹理。')
        if mode in ('all','loop') and info['GL_MAX_TEXTURE_IMAGE_UNITS'] < 14:
            raise SystemExit('循环渲染需要至少 14 个片段纹理单元。')
    finally:
        ctx.release()


def src(n):
    return OUT / ('intro' if n < 433 else 'end') / f'{n:03d}.png'


def encode(name):
    import imageio_ffmpeg
    filename, count = MOVIES[name]
    start = 550 - count
    for i in range(start, 550):
        with src(i).open('rb') as fp:
            buf = fp.read(26)
        if buf[:8] != b'\x89PNG\r\n\x1a\n' or struct.unpack('>II', buf[16:24]) != SIZE or buf[24:] != b'\x08\x02':
            raise RuntimeError(f'第 {i} 帧格式错误，预期 RGB8、3840 × 624。')
    temp = OUT / (filename + '.partial.mp4')
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-v', 'error', '-nostdin', '-xerror', '-y',
           '-framerate', str(FPS), '-f', 'image2pipe', '-vcodec', 'png', '-threads', '3', '-i', 'pipe:0',
           '-map_metadata', '-1', '-an', '-filter_threads', '3',
           '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p,setsar=1',
           '-c:v', 'libx264', '-threads:v', '6', '-preset', 'fast', '-qp', '10', '-g', '250',
           '-x264-params', 'scenecut=0:open-gop=0:aq-mode=0:ipratio=1:pbratio=1:threads=6',
           '-force_key_frames', ','.join(str((i - start)/FPS) for i in CUTS if i >= start and (not start or i != 492)),
           '-bsf:v', 'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0',
           '-color_range', 'tv', '-colorspace', 'bt709', '-color_trc', 'bt709', '-color_primaries', 'bt709',
           '-video_track_timescale', '12800', '-movflags', '+faststart+write_colr', str(temp)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as writer:
        for i in range(start, 550):
            writer.stdin.write(src(i).read_bytes())
        writer.stdin.close()
        if writer.wait() != 0:
            raise RuntimeError('视频编码失败')
    inspect(temp, count)
    temp.replace(OUT / filename)


def inspect(path, count):
    import av
    first = last = None
    n = 0
    with av.open(str(path)) as reader:
        if len(reader.streams) != 1:
            raise ValueError(f'{path.name} 流数量异常')
        st, = reader.streams.video
        ctx = getattr(st, 'cctx', None) or st.codec_context
        if ((ctx.width, ctx.height) != SIZE or st.average_rate != FPS or
            st.duration * st.time_base != Fraction(count, FPS) or
            (ctx.name,ctx.pix_fmt,ctx.colorspace,ctx.color_primaries,ctx.color_trc) != ('h264','yuv420p',1,1,1)):
            raise ValueError(f'{path.name} 视频规格不符')
        ctx.thread_type = 'AUTO'
        ctx.thread_count = 4
        for i, frame in enumerate(reader.decode(video=0)):
            if frame.pts * frame.time_base != Fraction(i, FPS):
                raise ValueError(f'{path.name} 第 {i} 帧时间戳不连续')
            if i in (0, count - 1):
                pix = frame.to_ndarray(format='yuv420p').tobytes()
                if i == 0:
                    first = pix
                else:
                    last = pix
            n += 1
    if n != count or (count == 750 and first != last):
        raise ValueError(f'{path.name} 帧数或循环接点错误')
    print(path.name, count, '帧已验证。', flush=True)
    return first, last


def verify():
    summary = {}
    anchor = None
    for mode, (filename, count) in MOVIES.items():
        path = OUT / filename
        start, last = inspect(path, count)
        if anchor is not None and anchor != last:
            raise ValueError('演绎尾帧与循环接点不同，请检查底图、标题和两次渲染的编码参数。')
        anchor = last
        with path.open('rb') as src_file:
            summary[mode] = {'filename':filename, 'frames':count, 'seconds':count/FPS,
                             'bytes':path.stat().st_size, 'sha256':hashlib.file_digest(src_file, 'sha256').hexdigest()}
    summary['common_yuv_sha256'] = hashlib.sha256(anchor).hexdigest()
    (OUT / 'verified.json').write_text(json.dumps(summary, indent=2)+'\n', 'utf8')
    print('演绎尾帧、末镜尾帧和循环首尾逐像素一致。')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', nargs='?', default='all', choices=['all','film','ending','loop','verify','encode','check'])
    parser.add_argument('--edited', action='store_true', help='允许修改后的资产和参数')
    opt = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    if opt.mode == 'verify':
        verify()
        return
    if opt.mode == 'encode':
        encode('film')
        encode('ending')
        return
    if not opt.edited:
        check_files()
    check_device(opt.mode)
    if opt.mode == 'check':
        return
    if opt.mode in ('all','film'):
        job('intro/run.py')
    if opt.mode in ('all','film','ending'):
        job('end/run.py')
    if opt.mode in ('all','film'):
        encode('film')
    if opt.mode in ('all','ending'):
        encode('ending')
    if opt.mode in ('all','loop'):
        job('loop/run.py')
        path = OUT / 'loop.mp4'
        inspect(path,750)
        path.replace(OUT / MOVIES['loop'][0])
    if opt.mode == 'all':
        verify()
    print('输出目录', OUT)


if __name__ == '__main__':
    main()
