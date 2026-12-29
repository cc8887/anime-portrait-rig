# 二次元头像重建与表情绑定

本目录是一份独立的 Codex Skill。入口为 [SKILL.md](SKILL.md)。用同一份头模制作正面、侧面与表情，先查无发大形和眼口运动，再做最终外观。可直接看[七角度复核样例](assets/examples/inspection/Review.html)。

## 眉弓和眼球的局部返修

[眉弓、眼眶和眼球位置](references/orbit-fit.md)按素模、去发、带发三层区分暗弧、眉线高度和眼球前凸。用[曲面与测量工具](scripts/orbit_fit.py)拟合分区后收量，分开调节眉弓过渡与眼下支撑，再从实际网格复测。下例适用于带视线、眨眼和独立眼件的联合修改。只贴眉线时用 `brow` 并按需加 `retest`。

```sh
python3 scripts/plan_parts.py face orbit brow sclera iris lashes --tags ref profile layers keys blink look retest
python3 -m unittest discover -s tests -p 'test_orbit_fit.py'
```

## 从中性参考到原画动作

新角色在生成前先写[比例设计表](assets/templates/dimensions.csv)。[局部修改后复测](references/retest.md)说明如何按实际头高重切侧脸，分别测量颈根、发束和领口，以及用皮肤外缘复核肩肘腕。保留前后证据，`check_evidence.py` 会重读文件、比较机位和逐项容差。独立试验只共享原始素材与事先约定的目标，按组重新测量。

单幅插画新建角色先读[中性多视图](references/neutral.md)。让同一角色保持头正、平视、眉口放松的状态，分别从正、侧、后、顶观察。全身常用双臂斜向下的 A Pose。已有图组直接标定，缺图时按需要用 Image Gen 补充全身或头部设定。校准正侧可用[测量表副本](assets/templates/sheets.csv)，另留斜侧复核。

绑定并摆出动作初稿后，执行[原画机位拟合](references/artwork-fit.md)。固定原图相机和画幅，按范围调整躯干、头姿、手势、衣发、眼口和外观，用初稿与候选对比判断是否保留。可用[锚点表](assets/templates/artwork.csv)和[Blender 工具](scripts/artwork_fit.py)分组复测像素误差。`posed` 已包含此阶段，已有模型只需匹配指定画面时可单用 `artfit`。原始角色项目与独立实验分开保存。

```sh
python3 scripts/sheet_check.py 我的测量.csv
python3 scripts/plan_parts.py rig lips --tags ref artfit keys
python3 scripts/plan_parts.py bare hair bust body hands clothes ribbon rig --tags ref sheets apose posed botharms profile cel layers blink look mouth motion independent
```

学习已有示例时可打开[当前分层试建工程](assets/examples/amber/Portrait.blend)，在姿态模式下拉 Blink 或 Mouth，按 Alt G 复位。可对照[通用试建转面](assets/examples/amber-views.jpg)、[张口和闭眼](assets/examples/amber-poses.jpg)与[栗棕短发 V3 复建图](assets/examples/bob-sheet.png)。

复盘原视频时使用[94 步分步工程](assets/examples/Steps.blend)与[星涡历史研究头](assets/examples/HeadStudy.blend)。历史研究头保留当时的点序、分区和原貌，口角与鼻颊有[已记录的检查警告](measurements/HeadStudy-audit.json)，仅用于研究和对照。新角色从分层试建或手工布线开始。

## 按部件编写 Blender 脚本

优先使用这次的分层建模流程。先读[21 项部件索引](references/components/README.md)选择可编辑区域、关联复核和源码。验收表由部件与标签共同决定，日常建模不需要安装 DSPy。历史 [Lyra](references/lyra.md) 仅供旧工程回归。旧的 `scripts/rebuild.py` 专用于 Lyra，新任务使用 `scripts/portrait.py`。

```sh
python3 scripts/plan_parts.py nose lips --tags ref profile keys
python3 scripts/plan_parts.py orbit iris lashes --tags blink look layers uv
python3 -m unittest discover -s tests -v
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/blender_rest.py
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/blender_artwork.py
```

[编程工具](scripts/mesh_ops.py)提供局部深度位移、等长环桥接、曲面移视、闭眼插值、相对键同步和两条对角线检查。原画适配与专例保留各自的独立实现，避免把一套固定点序误用到其他脸上。

### 有姿态的单图与上半身

从[同一原画的两套建模实现](references/implementation-review.md)提取的步骤已并入各部件。先拆开[姿态与中性脸](references/input.md)，再按需选择[分层动画着色](references/cel.md)、[发束](references/components/hair.md)、[衣装](references/components/clothes.md)、[双手](references/components/hands.md)和[饰结挂点](references/components/ribbon.md)。完整示例可删去超出本次委托的部件和标签。

```sh
python3 scripts/plan_parts.py bare hair rig bust clothes hands ribbon --tags ref posed botharms cel layers look blink mouth motion
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/blender_components.py
```

[mesh_ops.py](scripts/mesh_ops.py) 增加局部深度反算、眼口共用界环和二次视线位移。[eye_keys.py](scripts/eye_keys.py) 可在新的曲面虹膜和亮斑上创建修正驱动。[surface.py](scripts/surface.py) 提供可切换色带、反壳、定向遮蔽与贴面笔触。使用 `python3 scripts/portrait.py mouth` 按[分区检查说明](references/validation.md)逐帧检查牙舌与口腔。上述方法供按角色编程时调用，`draft` 和 `replay` 的生成范围保持原样。使用随包练习头前注意[旧动作的内壁接触](references/tested.md)。

## 按认可版本返修脸型

当外观参考与绑定工程来自不同版本时，先读[脸部造型设计](references/face-design.md)。`likeness` 计划会复核参照版、返修起点和成品三组读数。对鼻底退坡、眼尾角度、上下睑曲率、下颌收束和颏底分项记录，保留实际三视图供判断。

## 使用方式

将整个 `anime-portrait-rig` 目录放在项目的 `.agents/skills/` 下，或个人的 `~/.agents/skills/` 下。确保目录内直接是 `SKILL.md`，避免重复套一层。让客户端重新发现技能。也可以保留文件夹位置，直接指定阅读其中的 SKILL.md。

> 请用 $anime-portrait-rig 根据这组设定图做头像。先对正面和侧面，另留一个角度验证。眉眼、虹膜、嘴角和牙舌都要能调。交付带绑定的 Blender 工程、透明转面图和修改记录。

> 请用 $anime-portrait-rig 修这份头像的侧脸。正面眼距和表情要保留。先查鼻尖是否牵动面颊，再比较上下唇与下巴。同机位给出修前和修后图。

无需用户整理文件名或执行以下命令。执行者在解压后的技能目录运行，输出放到技能目录之外。每次选一个新目录，原文件保持不变。脚本按 Blender 4.3.2、Python 3.12 验证。普通输入需要 NumPy 与 Pillow，PSD 另需 psd-tools，视频取帧需要 FFmpeg 和 ffprobe。命令以系统 Python 启动 Blender。Blender 未在 PATH 时把 `--blender "/实际路径/blender"` 放在子命令前。脚本使用后台模式，关闭自动运行，不要直接在用户已打开的场景执行内部脚本。

如需准备基础 Python 依赖，在独立的 Python 环境执行 `python3 -m pip install -r requirements.txt`。使用 PSD 时再执行 `python3 -m pip install psd-tools`。Blender 自带的 bpy 和 NumPy 由 Blender 后台进程加载。

## 按任务选择入口

### 1　新建头像

可用[16 层 PSD 模板](assets/examples/Parts.psd)、[透明 PNG](assets/examples/layers) 或[正面合成示意](assets/examples/Front.png)对照绘制。下列两条是可分别运行的样例。把第一条的输入换成实际透明图层目录或像素层 PSD 即可。拿到普通合成图时先按[采集说明](references/input.md)标定，用第二种格式记录。

```sh
python3 scripts/portrait.py draft assets/examples/layers ../jobs/amber
python3 scripts/portrait.py draft assets/examples/traces.json ../jobs/traced
```

`draft` 输出星涡拓扑的可编辑裸头初稿。会生成眼窗、口腔、牙弓、舌体、耳、眉睫、虹膜和表情绑定。自定义发型、特定画风的眼角、侧脸曲率及用户表情仍须按参考精修。PNG / PSD 里的虹膜可作为真实贴图。描点 JSON 只给几何引导和基础色。脚本不会理解任意扁平图片的语义。遇到非人头型、眼口位置极端或大幅不对称时，按 [11 个部位](references/parts.md)重新布线。

| 产物 | 用途 |
|---|---|
| `measurement/art.json`、`measurement/plates/` | 图层边界、原画到工作坐标的映射、警告及贴图。 |
| `Stages.blend`、`stages.csv` | 在 1–16 帧逐步查看独立网格。前期是结构示意，后期从当前装配取样。参考[16 阶段示例](measurements/DraftStages.csv)。 |
| `geometry/stage_01.npz` 至 `stage_16.npz` | 重开阶段文件后导出的世界坐标与连接关系。只记录生成网格。 |
| `Portrait.blend`、`poses/`、`textures/` | 可编辑工程、姿态预览与虹膜副本。动作编辑器加载名字含 Performance 的测试动作。 |
| `fit.json`、`contours.csv`、`checks.json` | 初始配准、逐行轮廓和重开后的拓扑、贴图及驱动检查。 |
| `review/Review.html`、`audit.json`、`depth.csv`、`visual.csv` | 后三份也在 review 子目录。查看七角度、记录人工复核及修正。 |
| `logs/` | 每个任务的独立日志，失败时保留已经生成的文件。 |

读取第 10 阶段的第一个面，索引为零起点。

```python
import numpy as np
with np.load("../jobs/amber/geometry/stage_10.npz", allow_pickle=False) as g:
    a, b = g["offsets"][:2]
    print(g["xyz"].shape, g["edges"].shape, g["indices"][a:b])
```

### 2　已有工程和返修

```sh
python3 scripts/portrait.py audit ../jobs/amber/Portrait.blend ../jobs/neutral -- --render both
python3 scripts/portrait.py audit ../jobs/amber/Portrait.blend ../jobs/open -- --action "01  |  Performance • 282f" --frame 27 --frames 1,40,52,80,91,105,215,216,217,245,263,282 --angles 0,45,90 --render color
```

外部工程显式传 `--head "主脸物体名" --skin 0`，按需重复 `--oral "牙齿对象"` 和 `--hide "头发集合"`。取样使用世界坐标，需预先对正。传 `--frames all` 时确认动作确实已载入。观察图只渲染 `--frame` 指定的一帧。详细范围和误报处理见[验收与返修](references/validation.md)。

### 3　从视频和多视图取得证据

```sh
python3 scripts/frames.py ../input/process.mp4 ../jobs/keyframes --count 18
python3 scripts/solve.py assets/examples/observations.csv ../jobs/points
```

第二条演示已知正交相机下的同名点求解。低秩的点留空，保留角度的残差单独输出。示例点是数值演示，没有参与生成栗棕短发。

### 4　复盘原视频中的 94 步

在 [Steps.blend](assets/examples/Steps.blend) 中按[步骤表](measurements/Steps.csv)的“配图取样帧”定位，进入编辑模式检查布线，切换步骤前回物体模式。时间线第 1–3825 帧覆盖 94 个独立的等效重建快照。需要逐顶点研究时运行以下命令。

```sh
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/steps.py -- ../jobs/video-study
```

导出 `index.csv` 与 94 份 NPZ，字段与通用试建的 16 阶段相同。旧研究的[原片标志点](measurements/Landmarks.csv)按 0 起算帧号，[表演通道](measurements/Channels.csv)里的源片帧号按 1 起算。两种文件都不代表原作者工程的真实内部数据。比较拓扑时先核对边界环和对应关系。[旧方案对照](references/compare.md)解释了为何需要分开校准五官和头部截面。

### 5　重建栗棕短发 V3 专例

```sh
python3 scripts/portrait.py replay ../jobs/bob --deliverables
```

从脚本生成 V3 的主脸、颈肩、编发、虹膜、27 根骨骼、8 个姿态资产与 150 帧演示，检查整个演示的外层皮肤和口内部件。加 `--deliverables` 输出 GLB、内嵌离线查看器、23 个渲染、Sheet.png、Overlay.png 及特写测量。初始 `fit.json` 先于截面和鼻唇重塑，最终检查用 `profile-check.json` 和 `feature-check.json`。GLB 保留四个表情目标，骨骼面板只在 Blender 原生工程中。复现脚本不依赖之前工作区的工程文件。专例和普通试建的点位及动作有差异。

### 6　快速查阅

[输入与标定](references/input.md) · [结构与修形](references/shape.md) · [逐部位操作](references/parts.md) · [绑定与表演](references/performance.md) · [验收](references/validation.md) · [验证记录](references/tested.md)

```sh
python3 scripts/portrait.py --help
python3 scripts/portrait.py draft --help
```

`draft` 与 `replay` 可在命令末尾加 `--render none` 跳过七角度渲染，保留几何检查。重建专例使用 `--deliverables` 时仍会输出专例渲染。`--strict` 放在子命令之后、输入之前，产生自动诊断警告时保留报告并返回 2。输入假设和美术判断仍需阅读记录。
