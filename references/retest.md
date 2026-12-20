# 生成前定比例，修改后重测

先读用户指定的范围。已有工程以认可版为基线。新建从第一份能测量的灰模起留证据。只做局部时检查相邻结构，不扩建无关身体。纯咨询和没有改动模型的检查无需制造假版本。

## 生成前

1. 在原图标明尺寸、像素方向、侧别、动作、可见区与线宽。将歪头恢复到两眼基线坐标后，分别量眼线至下巴的垂距、左右颊缘、下颌弧、耳根、领口和肩线。眨眼用闭合弧作带误差的代理点。遮挡的长度保留范围。全身图另量肩峰、肘、腕、髋、膝、足底，半身图不可外推唯一头身比。
2. 复制[比例表](../assets/templates/dimensions.csv)。中性裸头从颅顶至颏底为 H。发际到颏是脸长，另存眼线至颏。头身比按赤足底到颅顶除以 H，另记鞋底。用 %H 表示水平和竖向尺寸。设计值、直接观测、推定、不可测分列。给每项设目标和容差，来源可为原图、真实设定或委托设计。只填适用项。生成前保存只读版本。独立对比时共享设计量和不确定性，不共享原图描点。
3. 将适用的数值、单位、发量与鞋底定义写入生成提示。每张中性图重新量取，另存读数和取舍。先复核颅顶、视角、裁切和颈部开口。只对可靠观测校准。不能因生成图或候选偏离就放宽容差。指定共用旧图时保留该组输入。

## 每次局部修改

一轮指准备保留的一组同目的修改。允许在副本中探索参数。每次决定保留前要重新求值、复拍、记录。先留上一版，记录受影响部件和锁定项。模型、相机与证据一起归档。修改器、权重、驱动、材质遮挡、控制值和几何同样适用。已经完成的相关部位都复查。后续新增部件时按新范围重拍一对基线和候选。

| 改动 | 强制联测 |
|---|---|
| 颅面、鼻唇、颏底、眼眶、头轴 | 实测 H、头宽与深度、眼高、85% 和 95% 宽度、正面和双侧 45°、90° 前后缘，七角度看局部折面。复查颏至颈根、头身比。 |
| 颈部、发束、衣领、头姿或锁骨 | 在中性和目标帧各做去发保留衣领、正常带发两遍。查颈横截面、肩宽、领口和暴露皮肤。头发、发影、描边分离。 |
| 躯干、肩肘腕、掌指、衣袖 | 对每条受影响的手臂重投关节和整段长度，再比皮肤肘缘、袖口、指尖、掌背和侧面深度。改父骨重算全部下游。 |
| 眼口、绑定、外观 | 核对局部极值及其邻接件、无遮挡视图和目标机位。动画看进入、极值、退出、复位。闭眼分查眼白和虹膜，开口查牙舌内壁。 |

**保留条件**　固定标尺和机位，禁止对候选单独平移缩放。对批准的锁定区域设相对基线允许漂移量，另列直接来自原画的目标。要求适用项全部在界内且目视无新增缺陷。任何超差、漏测或证据失效都不能标为通过。退回前版或留作待修草稿，按残差缩小改动，重测直到合格。确有冲突时保留证据、量级和未通过项。无独立侧面时只报告设计一致性。变更目标或相机必须说明依据，重测基线。

## 从实际网格取数

在不回存的进程中运行[截面工具](../scripts/head_sections.py)。主脸须为独立头壳，排除耳、眼片、头发、衣领、描线和口内突出的独立件。合并网格先在临时副本按顶点组或材质分出主脸。局部轴 +Z 上，−Y 前。保留同一轴原点，不随下巴重新定位。脚本关闭反向 Solidify 描边并用渲染细分级别，其他渲染专用修改器和遮罩自行核实。

```sh
blender -b --disable-autoexec 角色.blend --python-exit-code 1 -P scripts/head_sections.py -- 主脸对象 sections.json --axes FACE_AXES --frame 1
```

输出 H 是世界单位，W、W85、W95、depth 为 %H。逐层取网格边与水平面真实交点，extremes 两列为横坐标最小和最大值，单位 %H。正角度朝画面左，前缘取较小端，负角度反之。分开比对鼻唇颏与后枕，可按相同高度的最大绝对残差记 front45、back45、front90、back90，取两侧较差者。使用独立标定的轮廓，或局部返修前已认可轮廓。另查颏下曲线与耳根。没有侧面参考时写明假设，不能用候选给自己定目标。

## 保存和验收

[复测工具](../scripts/retest.py)只验证输入证据和阈值。必须另行量测并看图，程序无法判别图片内容是否正确。使用 UTF-8 JSON，文件名可改，所有组都能追加自定义量。先生成方案，再给每个版本单独保存测量和图。最小局部例子如下，数字仅演示结构。

```json
{"groups":[],"limits":{"edge_px":[0,2]},"unseen":{}}
```

```json
{"values":{"edge_px":1.2},"lock":{"frame":1,"camera":"固定正交轴","scale":3,"size":[600,600]},"views":{"detail":"local.png"},"review":"侧看末端保持贴合，未见悬浮","visual_ok":true}
```

以上依次为 limits.json 和某版 data.json。limits 中每项为 [目标, 绝对容差]，values 填相同单位的实测。误差量以零为目标。不可见的观测从 limits 移到 unseen，写具体原因，不得卸掉实际可测的结构项。每组必须有实测值。lock 保存实测相机矩阵、画幅、投影、帧和标尺，可用[原画投影](artwork-fit.md)工具的 lock。跟随头部的机位记录相对头轴变换。views 按下表填写相对 data.json 的路径。每版的图都需要保留，同一版可共用有标签的多视图拼图。所有组都要 detail。

| groups 按需组合 | limits 与 values 必需键 | 附加视图 |
|---|---|---|
| head | H W W85 W95 depth front45 back45 front90 back90 | front oblique side |
| neck | neck_width notch rest_clear rest_visible | bare_collar dressed |
| pose | art_error，按原图可见关键点最差误差 | art |
| neck 和 pose 同时用 | 另加 pose_height pose_width pose_clear_width | bare_art |
| arm.L 或 arm.R | 每侧加同名前缀，如 arm.L.shoulder，后缀为 shoulder elbow wrist forearm skin cuff bone | arms arm_side |
| motion | return_error，适用的回程最大偏差，单向动作改用独立恢复测试 | mid return |

肩肘腕三项为各关节投影误差。forearm 为前臂投影长度，skin 为肘部外缘误差，cuff 为袖缘误差，bone 为中性至动作骨长最大漂移。颈部定义见[颈肩](components/bust.md)。可另加头身比和颏下切线等项目。两手可见时加标签 `botharms` 并填两侧。不同单位不得混成总分。

```sh
python3 scripts/retest.py stamp limits.json a/Model.blend a/data.json a/stamp.json
python3 scripts/retest.py stamp limits.json b/Model.blend b/data.json b/stamp.json
python3 scripts/retest.py check a/stamp.json b/stamp.json b/Model.blend > delta.json
```

第一次 stamp 在修改前执行。相机与目标相同，基线可超差，候选必须逐项合格。check 退出 0 表示该轮量化与已填目检通过，1 有退步或超差，2 为输入无效或证据失效。每次保留的修改都把前后记录、差值和理由附在[验收表](../assets/templates/acceptance.md)。最终重新打开提交文件复测，计划 JSON 的 retest 对象中填 before、after 两份 stamp 路径及 model 最终工程路径，均相对计划 JSON。再运行 `python3 scripts/check_evidence.py 计划.json`。标为通过却没有成对记录时仍待查，实际文件已变或超差时失败。单独一次通过不代表整体验收通过。
