# 编程建模部件索引

先选择本次可改区域。工具把有联动的相邻部件列入 `inspect_only`，只做复查。若发现相邻部件也需返修，先查用户锁定项，再区分移动附着点和重新设计邻域。完整裸头用 `bare`，它只包含前 13 项。颈肩、发型、衣装、手势、饰结、眼镜、绑定按委托增加。工具选出的阅读范围与验收范围不同，动鼻尖就要看面颊，但不会因此取得改眼距的要求。

| 可改部件 | 代码入口与技法 | 优先复核 |
|---|---|---|
| [face](face.md) | 截面放样、面中与后枕分离、颏底转折 | 七角度裸头，颌底到耳根 |
| [nose](nose.md) | 前侧皮肤掩码、横竖两向衰减、鼻线重投 | 鼻尖、面颊和上唇 |
| [orbit](orbit.md) | 眶肩、睑缘、内翻环与闭合轨迹 | 单眨、眼下支撑与夹面 |
| [sclera](sclera.md) | 连续眼白或独立眼表 | 眼角穿透和眼层前后次序 |
| [iris](iris.md) | 曲面整盘、极坐标 UV、瞳孔与亮斑 | 视线正负方向和遮挡 |
| [lashes](lashes.md) | 睑缘弧长采样与截面扫掠 | 半闭睫线和挑尖 |
| [brow](brow.md) | 独立眉弧、眉骨和投影 | 单侧抬眉、斜侧贴合 |
| [lips](lips.md) | 唇缘折返、嘴角支撑、唇颏曲率 | 闭口漏光和笑口下缘 |
| [cavity](cavity.md) | 内唇挤出、后壁与颌空间 | 斜侧张口、内壁法线 |
| [teeth](teeth.md) | 上下牙弓、回收与父级 | 牙带宽度、穿唇 |
| [tongue](tongue.md) | 扁圆截面、舌根与舌尖 | 收圆、牙舌间距 |
| [ears](ears.md) | 耳轮、耳甲、耳端厚度 | 耳后转折和发束 |
| [skin](skin.md) | 点色、UV、发影与描边 | 裸头渲染和色彩空间 |
| [hair](hair.md) | 发底、弧长截面和编发相位 | 顶背视和转头 |
| [bust](bust.md) | 颅底、颈根与领口 | 颈部权重和肩线 |
| [clothes](clothes.md) | 肩腰截面、受力褶谷和褶脊、袖口内折、裙褶相位 | 袖背、上臂和缝线深度 |
| [hands](hands.md) | 肘腕掌连续放样、指根排序、指腹圆收与接触阴影 | 拇指方向、卷指、掌背、指间负形 |
| [ribbon](ribbon.md) | 衣面采深、回折、结芯、布袢与纽扣 | 贴合、层次、侧视支点 |
| [accessory](accessory.md) | 镜框、镜片、镜腿与挂点 | 睫毛净距和刚性跟随 |
| [rig](rig.md) | 控制骨、权重、相对形态键与驱动 | 极值、组合及归零 |
| [body](body.md) | 中性体轴、骨盆、关节、下肢与脚 | 腰胯、骨长、落脚和衣物余量 |

## 从观察到代码

| 拿到的参考或问题 | 路径 |
|---|---|
| 平静图组、全身 A Pose 或独立测试 | 按需选 `sheets`、`apose` 或 `independent`，先读[校准与动作](../neutral.md)，全身加 `body` |
| 歪头、单眨、斜笑 | 加 `posed`，先做[局部坐标反算](../input.md)，绑定后执行[原画机位拟合](../artwork-fit.md) |
| 已有角色对齐指定画面 | 用 `artfit`，按[同机位对比与回退](../artwork-fit.md)限定可调部件和保留区 |
| 原画有大色块、逆光、描线 | 加 `cel`，见[分层着色](../cel.md)，先拆分材质影响再动几何 |
| 眉下深弧、眼窝过深、虹膜贴近鼻根或远眼过窄 | [眉弓与眼球分层测量](../orbit-fit.md)，区分眉线、皮肤和眼表 |
| 正向转眼通过，反向不贴合 | [视线修正键](iris.md)与[绑定工具](../../scripts/eye_keys.py) |
| 嘴唇闭合但牙舌卡进内壁 | [口腔九组检查](../validation.md)，区别外皮、内壁和口内件 |
| 了解为什么加这些约束 | [同一幅画的两种实现](../implementation-review.md)，仅供方法复盘 |

## 编码前选范围

```sh
python3 scripts/plan_parts.py nose lips --tags ref profile keys
python3 scripts/plan_parts.py hair skin --tags ref cel
python3 scripts/plan_parts.py hands clothes ribbon --tags ref cel
python3 scripts/plan_parts.py bare hair rig bust clothes hands ribbon --tags ref posed cel layers look blink mouth motion
python3 scripts/plan_parts.py orbit iris lashes --tags cheek blink look layers uv
python3 scripts/plan_parts.py bare rig --tags ref profile layers uv blink look mouth motion
```

`read` 列出可改部件的具体说明，`support` 列出需要的共用方法。模型或人来判断语义，再把可改部件与触发条件传给工具。细节标签见[检查条件表](../constraints.md)。`mouth` 代表会影响开闭口的整体操作，单独改唇线可只选 `lips`。若脸部改动作用于有键的工程，加入 `keys`。改变面角、环数或对应关系时加 `retopo`。纹理和独立几何同时存在时加 `uv layers`。表情动作加 `motion`，输出视频加 `video`，仅检查成片不要虚构源工程证据。

把标准输出保存到新的 JSON。完成一次检查后在该编号中填入 `pass` 和 `proof`。后者写版本、帧、视角、测量和证据路径。运行 `python3 scripts/check_evidence.py 记录.json`。返回 2 表示待查，1 表示有失败项，0 表示计划中的所有检查都有通过记录。该脚本只核对记录，另用[几何验收](../validation.md)和同机位图验证。没有实测时保持空值。

## 代码共用约定

所有传给 [mesh_ops.py](../../scripts/mesh_ops.py) 的坐标都在同一头部局部空间中，+X 指正视画面右方，−Y 朝前，+Z 朝上。模板的 `h` 由上往下，左右按角色。Blender 坐标与原画像素先统一单位。不要把绘图坐标或变形求值后的世界坐标直接回写控制笼。

```python
# Blender 后台，已将技能 scripts 目录加入 sys.path。
# head 为单用户主脸，mask 从批准的鼻区、材质和前侧皮肤求交得到。
from mesh_ops import profile_delta, translate_rest
import numpy as np
keys = head.data.shape_keys
rest = keys.reference_key.data if keys else head.data.vertices
p = np.array([tuple(v.co) for v in rest])
delta = profile_delta(p, (cx, cz), (rx, rz), advance, mask)
translate_rest(head, delta)
```

`mask` 和半径必须按本角色设定。小范围静态调整只需移动对应的基础坐标与各键绝对坐标，保持原相对位移。曲面变形较大时对每个目标独立重拟合。若环顺序变更，改用显式映射。取样哪些顶点就写回同一批顶点，不能把 BVH 三角面号当成控制笼编号。每部件保留输入元数据、控制笼、修改脚本和至少一张能暴露失败的图片。
