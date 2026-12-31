"""Create an isolated environment, then launch the selected review render."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENV = ROOT / '.venv'
BIN = ENV / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python3')


def run(*cmd):
    subprocess.run([str(s) for s in cmd], cwd=ROOT, check=True)


def main():
    if sys.version_info[:2] != (3,12):
        raise SystemExit('请先安装 64 位 Python 3.12，或用 uv 启动。')
    choices = {'1':'all', '2':'film', '3':'ending', '4':'loop', '5':'verify', '6':'check'}
    if len(sys.argv)>1:
        option=sys.argv[1]
    else:
        print('时间的朋友  ·  80∶13  ·  1230 晚版')
        print('1  全部渲染      2  完整演绎      3  演绎末镜')
        print('4  动态循环      5  验收三条视频  6  检查素材和显卡')
        print('渲染会更新 output 里的同名文件。如需保留旧结果，请先移走。')
        option = input('请输入序号，直接回车渲染全部  ').strip() or '1'
    mode=choices.get(option,option)
    if mode not in choices.values():
        raise SystemExit('没有这个选项。')
    if not BIN.is_file():
        run(sys.executable, '-m','venv',ENV)
    marker = ENV / '.installed'
    digest = hashlib.sha256((ROOT / 'requirements.txt').read_bytes()).hexdigest()
    if not marker.is_file() or marker.read_text().strip()!=digest:
        print('首次运行，正在安装本工程的依赖。', flush=True)
        run(BIN,'-m','pip','--disable-pip-version-check','install','--only-binary=:all:','-r','requirements.txt')
        marker.write_text(digest+'\n')
    run(BIN,'-B','-X','utf8','render.py',mode)
    if not sys.argv[1:] and mode not in ('check','verify'):
        if sys.platform == 'darwin':
            run('open',ROOT / 'output')
        elif sys.platform == 'win32':
            os.startfile(str(ROOT / 'output'))


if __name__=='__main__':
    try:
        main()
    except subprocess.CalledProcessError as e:
        print('运行中断。请查看上方错误及 README 中的环境要求。', file=sys.stderr)
        sys.exit(e.returncode or 1)
