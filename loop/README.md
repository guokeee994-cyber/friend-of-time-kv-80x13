# 02 · 动态 KV 循环 · 80∶13

取自 V8 R2 的 1226_v1 循环工程，使用 12 月 30 日晚更新的超宽图层。输出 3840 × 624，25 帧/秒，30 秒，750 帧，无声。采用 H.264 High、YUV 4∶2∶0、BT.709。标题和表盘保持固定，笔触、细线与色块按各自的时间表循环。

## 运行

保留同级的 [assets](../assets) 目录和本目录内的 data、shaders 文件夹。先按交接包的总说明安装 [依赖](../requirements.txt)。请在包含 loop 的工程根目录运行。

```sh
python -B loop/run.py
```

默认写入 `output/loop.mp4`。程序检查三张原稿的合成关系，完成渲染和编码后解码全部 750 帧，确认第 0 帧和第 749 帧一致，再替换同名输出。要另存并对比已有的交付小样，可使用下面的命令，把路径改为本机的文件位置。

```sh
python -B loop/run.py --output output/loop-check.mp4 --reference "reference.mp4"
```

`--output` 和 `--reference` 可单独使用。对比会核对每一帧解码后的 YUV 数据。其他显卡、驱动或编码器版本可能带来少量像素差异。对比出现差异时程序列出首处差异的帧号，仍会保留新视频。

工程使用 Python 3.12、NumPy、SciPy、OpenCV、ModernGL、glcontext、imageio-ffmpeg。要求桌面版 OpenGL 4.1 或以上，至少 14 个片元纹理单元，纹理宽度至少 7680。使用 imageio-ffmpeg 自带的 FFmpeg。运行时无需外部仓库或网络。

## 修改入口

| 位置 | 内容 |
| --- | --- |
| [score.py](score.py) | BRUSH 控制大笔触，PULSE 和 LINES 控制十字与线条，CUES 决定彩点半速闪动的中心帧。BRUSH、PULSE 与 LINES 沿用原始 500 帧时标，CUES 使用成片 750 帧时标。 |
| [materials.py](materials.py) | 笔路、笔宽、纤维时间、点线贴图与纸张颜色。 |
| [register.py](register.py) | 适配新版图稿的笔触坐标、表盘保护范围与标题固定区域。 |
| [renderer.py](renderer.py) 和 [shaders](shaders) | OpenGL 4.1 绘制、刷毛纹理、笔触与点线合成。[corner.py](corner.py) 延续右上方蓝色干笔的纤维走向。 |
| [run.py](run.py) | 新版内圈蓝色垂锋的 3 像素透色处理、H.264 参数和逐帧校验。 |
| [data/accents/cards.json](data/accents/cards.json) | 40 组装饰线与色块。每组 PNG 包含颜色和透明度，文件名带 t 的 PNG 保存路径进度。keyart.png 供笔路校准。 |
| [data](data) | brush.npz 存放裁切后的刷毛坐标、笔触分组与原刻度遮罩。register.npz 存放新版到原版的坐标映射。hours.json 记录新版罗马刻度框。paper.png 为纸张纹理，loop_ground.png 为去除装饰线与色块后的新版底图。 |

[透明标题](../assets/KV_Title.png) 与 [无标题底图](../assets/kv_NoTitle.png) 合成后须与 [完整 KV](../assets/1230晚-kv全屏净版.png) 一致。若以后移动笔触、色块或刻度，还需同步调整坐标映射、贴图、固定区域和去装饰底图。

## 复现记录

在 Apple M4、macOS、OpenGL 4.1 上，独立副本重渲的 750 帧与 02 小样逐帧解码完全一致。MP4 共 14,349,361 字节，文件 SHA-256 为 `ba1797a376800212259d7f5b61617d7c478e5b13427b3fde8a31acaa51438ff3`。
