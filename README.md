# 湖畔校园 · V20

[![湖畔的白色格栅立面，前景是水岸与倒影](renders/web/01-waterfront.png)](renders/01-waterfront.png)

**[Blender 主工程](Campus.blend) · [4K 原图](renders/) · [相机与灯光](Cinematography/shots.json) · [植被生成器](Tools/cultivar.py) · [实时漫游](Game/Engine)**

从南岸望向白色格栅，沿湖转过红砖礼堂，再降到草丛与花枝之间。开篇与末尾使用同一个 26 mm 机位，可以对照斜射日光和傍晚天光下的立面、山影与湖面反射。

## 影集

点击图片打开 **3840 × 2160、16 位 RGB PNG**。本页显示的是同一批成片的轻量预览。

| 02 · 湖区与院落　30 mm | 03 · 春日树坪　25 mm |
|:---:|:---:|
| [![鸟瞰湖湾、院落与步桥](renders/web/02-aerial.png)](renders/02-aerial.png) | [![树下的绣球与临水草坪](renders/web/03-spring.png)](renders/03-spring.png) |
| **04 · 红砖礼堂　31 mm** | **05 · 林荫路　35 mm** |
| [![弧形砖墙与水中倒影](renders/web/04-auditorium.png)](renders/04-auditorium.png) | [![通向远山的林荫路](renders/web/05-boulevard.png)](renders/05-boulevard.png) |
| **06 · 樱枝近景　34 mm** | **07 · 花境　35 mm** |
| [![前景花枝和远处的柳树](renders/web/06-bough.png)](renders/06-bough.png) | [![低机位观察绣球、草花与灌木](renders/web/07-hydrangea.png)](renders/07-hydrangea.png) |

[![08 · 暮色下的水岸，26 mm](renders/web/08-dusk.png)](renders/08-dusk.png)

## 打开工程

需要 **Blender 5.3.1** 和 **Git LFS**。主工程已打包贴图；只看校园时，先单独拉取主工程即可。

```bash
git lfs install
git -c lfs.fetchexclude="*" clone https://github.com/Xiamo-vip/School-Model.git
cd School-Model
git lfs pull --include="Campus.blend"
```

- **编辑与观察**：打开 [Campus.blend](Campus.blend)。时间轴 1–7 帧是原有的草坪、樱花与林下观察机位。影集是另一套相机，不会替换工程里的漫游路径。
- **实时漫游**：执行 `git lfs pull --include="Game/**"`，运行 `python Game/Engine/serve.py`。Windows 也可以双击 [Start.cmd](Game/Engine/Start.cmd)。使用支持 WebGL 2 和 BC 压缩纹理的硬件加速浏览器。WASD 移动，Q/E 升降，空格切换风动，R 复位。此模式使用简化建筑作背景。
- **下载全部资源**：执行 `git lfs pull`。若打开的不是模型而是几行 `oid sha256` 文本，说明下载到的是 LFS 指针。

## 复现拍摄

在仓库根目录执行，先出小样，再输出成片（不会覆盖仓库内的原图）。需要 Blender 可执行文件在 PATH 中。以下默认使用 NVIDIA OptiX；没有可用的 OptiX 设备时，在命令末尾加 `cpu`。

```bash
blender -b --factory-startup --disable-autoexec Campus.blend --python-exit-code 7 -P Cinematography/film.py -- previews 960 24 all
blender -b --factory-startup --disable-autoexec Campus.blend --python-exit-code 7 -P Cinematography/film.py -- output 3840 768 all
```

将 `all` 换成 `01-waterfront,08-dusk` 可只拍首尾两景。脚本跳过已存在的 PNG，重新拍摄时换一个输出目录。相机、材质、世界和合成调整仅在后台进程内生效，不回写主工程。

| 项目 | 成片设置 |
|:---|:---|
| 光学 | 36 mm 水平传感器，25–35 mm 镜头；建筑采用移轴构图，花枝单独设焦 |
| 光照 | 4K HDRI 配合定向日光；末图使用多重散射物理天空与环境补光 |
| 画面 | Cycles，AgX，自适应采样上限 768，最低 32，噪声阈值 0.011 |
| 降噪 | OpenImageDenoise，高质量模式，带反照率与法线，精确预滤波 |

[拍摄脚本](Cinematography/film.py) · [分镜参数](Cinematography/shots.json) · [成片校验记录](Cinematography/manifest.json)

## 植被与代码

V20 使用 29 种树型，保留 31,991 个树位。新增 187,829 个地被和灌木点位，包含短草块、苔草、草花、蕨类和坡地补植。点位按植株或草块统计，不按叶片统计。

| 入口 | 用途 |
|:---|:---|
| [Tools](Tools/) · [Cultivar.json](Tools/Cultivar.json) | 树冠、分枝、草地布点、几何节点、贴图、导出与检查脚本 |
| [Game](Game/) · [实例队列](Game/Engine/instances.mjs) | GLB、空间分块、屏幕误差选档、八向替身、抖动过渡与树干碰撞 |
| [着色器](Game/Engine/V20Foliage.hlsl) · [压缩纹理](Game/TexturesDX/) | 双面叶簇和风动；`_WIND` 依次存整体权重、枝条柔韧、叶尖颤动与相位 |
| [资源统计](Reports/Meshes.csv) · [参考素材](CREDITS.md) | 分档几何统计、纹理与第三方资源来源 |

**生成一个新树型**：调整参数文件副本中的种子、树高、冠宽、叶密度等，再把 `--spec` 指向副本。输出写入独立目录，不替换校园树木。

```bash
blender -b --factory-startup --disable-autoexec --python-exit-code 5 -P Tools/cultivar.py -- --spec Tools/Cultivar.json
```

**检查发布文件**：第一条使用 Python 3.11+ 标准库，校验主工程及全部成片。若此前只拉取了主工程，先运行 `git lfs pull --include="renders/*.png"`。布点检查另需 NumPy；最后两项需要 Node.js 18+ 和 Game 资源。

```bash
python -B Cinematography/verify.py
python -B Tools/Planting/verify.py
node Tools/test_stream.mjs
node Tools/test_instances.mjs
```

仓库提供可直接打开的主工程、成片复现脚本和漫游资源。Tools 中的历史工程组装、原始贴图处理和制作阶段验收脚本还依赖旧工程及本地工作缓存，不是打开此版本的前置步骤。

[项目许可](LICENSE) · [素材署名](CREDITS.md) · [three.js 许可](Game/Viewer/Three.LICENSE.txt)
