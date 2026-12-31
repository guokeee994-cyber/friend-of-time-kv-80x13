# 时间的朋友 · 80∶13 KV 演绎与动态循环

**12 月 30 日晚版**　3840 × 624 · 25 帧/秒 · H.264 · BT.709 · 无声

## 直接看片

从下表下载可直接播放、剪辑的小样。无需登录 GitHub，也无需安装渲染环境。

| 文件 | 时长 | 内容 |
| --- | ---: | --- |
| [完整演绎 MP4](https://github.com/guokeee994-cyber/friend-of-time-kv-80x13/releases/download/v1.0.0/KV-80x13-film.mp4) | 22 秒 | 表盘、笔触转场、近景、转弯、俯拍、穿字、落版，共 550 帧 |
| [独立末镜 MP4](https://github.com/guokeee994-cyber/friend-of-time-kv-80x13/releases/download/v1.0.0/KV-80x13-ending.mp4) | 4.68 秒 | 完整演绎的第 433–549 帧，适合替换旧版片尾 |
| [动态循环 MP4](https://github.com/guokeee994-cyber/friend-of-time-kv-80x13/releases/download/v1.0.0/KV-80x13-loop.mp4) | 30 秒 | 固定标题，外围笔触、十字线和彩点循环，共 750 帧 |

在 25 fps 时间线上，将完整演绎与循环直接硬切，在第 22 秒开始循环。只换末镜时，从原演绎第 433 帧（17 秒 18 帧，按 0 起算）替换到结束。无需再在完整演绎与循环之间插入独立末镜。

## 下载可编辑工程

[下载 v1.0.0 工程 ZIP](https://github.com/guokeee994-cyber/friend-of-time-kv-80x13/archive/refs/tags/v1.0.0.zip) · [查看发布文件](https://github.com/guokeee994-cyber/friend-of-time-kv-80x13/releases/tag/v1.0.0)

工程使用 Python 和 OpenGL，包含原始 15360 × 2496 图层、时钟底片、纹理、笔路、机位、时间表和着色器。下载后完整解压，保留全部目录。没有私库、Git LFS 或外接素材盘依赖。此版本按 80∶13 小样尺寸渲染，未提供全屏播放母版。

### 快速启动

1. 安装 64 位 Python 3.12。已安装 uv 也可以。首次启动联网安装依赖，后续可离线渲染。请在本机可写目录下解压，建议保留 5 GB 以上可用空间。
2. **Windows** 双击 `Start-Windows.cmd`。**macOS** 打开 `Start-Mac.command`，也可以在终端进入工程目录运行 `sh Start-Mac.command`。
3. 选择 `1` 生成全部小样，也可选择 `2` 完整演绎、`3` 末镜、`4` 循环、`5` 核验三条视频、`6` 检查素材和显卡。输出在 `output/`，重算前请另存需要保留的同名文件。

建议在支持桌面 OpenGL 4.1 Core 或更高版本的设备运行。完整工程要求最大纹理宽度至少 15360 像素、至少 14 个片元纹理单元。单独渲染循环时，纹理宽度至少 7680 像素。使用 imageio-ffmpeg 自带的 FFmpeg。实测环境为 Apple M4 和 Python 3.12，Windows 启动入口尚未在实机验证。

### 用命令行

在解压目录运行。下列示例使用 macOS，Windows 可把 `python3.12` 换为 `py -3.12`。

```sh
python3.12 start.py check
python3.12 start.py all
```

上面两步会在工程内建立独立的 `.venv`。已装好 [requirements.txt](requirements.txt) 的环境也可以直接运行以下命令。

```sh
python -B render.py film
python -B render.py ending
python -B render.py loop
python -B render.py verify
```

## 制作入口

| 路径 | 用途 |
| --- | --- |
| [intro](intro/README.md) | 第 0–432 帧，表盘补宽和转绘、笔锋近景、低机位、转弯与收笔 |
| [end](end/README.md) | 第 433–549 帧，俯拍拉远、细线与色块、标题穿镜、落地轻震和定帧 |
| [loop](loop/README.md) | V8 R2 的 30 秒循环，沿用 1226_v1 的半速彩点节奏，适配新版笔路与色块位置 |
| [assets](assets) | 12 月 30 日晚的透明标题、无标题底图、完整落版图 |
| [render.py](render.py) | 镜头串联、编码及逐帧解码核对 |
| [inputs.json](inputs.json) | 原始素材与参数文件的 SHA-256，供换机校验 |

两条工程共用新版落版。前段沿用 80∶13 V7 R15 原镜头。第 492 帧起穿过字缝，第 510 帧落地，第 530 帧起定帧。新版同步调整了内圈笔路、刻度、左下色块和线条的绘制位置。

修改资产或参数后，在已安装依赖的环境使用 `python -B render.py all --edited` 可跳过初始文件摘要检查。保留三张图的尺寸与合成关系。改变元素位置时还要调整对应的遮罩、坐标和补底层。只改编码且前段和末镜帧均在时可运行 `python -B render.py encode`。

核验通过后，`output/verified.json` 包含三个视频的摘要和接点帧摘要。不同显卡、驱动和编码器可能导致跨机器的文件摘要变化，核验以本次渲染的时间戳、帧数及接点像素为准。
