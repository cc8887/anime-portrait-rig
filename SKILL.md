---
name: anime-portrait-rig
description: "根据角色设定、拆分原画、建模视频或已有 Blender 工程制作和修正可编辑的二次元头像。支持旧版造型回归、鼻眼颏与脸部轮廓设计、生成前比例设计、局部修改后强制复测、Image Gen 中性多视图、A Pose、独立标定、逐步布线、裸头与五官、鼻唇侧面修形、虹膜贴图、分束发型、动画色带、服饰、面部与全身绑定、原画机位拟合、单图表情手势还原和多角度验收。"
---

# 二次元头像重建与表情绑定

优先还原用户认可的脸型。用同一份三维几何经受转面、表情和复位检查。用户只问原因或方法时，交付有证据的解释。用户要求模型、绑定或返修时，制作文件并重开验证。不要因还缺侧面或分层而放弃已有信息能完成的工作。

用户偏好旧版或要求保留五官特征时，先按[脸部造型设计](references/face-design.md)分别锁定造型参照与返修工程。用认可的版本定鼻梁至上唇的走势、眼角与上下睑、面颊收束和颏底。保留新版可用的绑定和其他已认可结构。加入 `likeness` 逐项复测。技术检查和角色辨识度分开验收。

## 先分流

| 收到的素材 | 怎么开始 |
|---|---|
| 已有工程、圈注或局部反馈 | 从最新认可版本另存副本。先用原机位、原帧复现缺陷，锁定无需改动的区域。按[返修方法](references/shape.md)缩小影响范围。 |
| 已有模型，要求贴合某幅插画或指定镜头 | 在副本上直接进入[原画机位拟合](references/artwork-fit.md)。按委托开放对应控制，保留已认可的形体和其他镜头。 |
| 单张表情或动作插画、中性多视图、A Pose、独立建模对比 | 按[生成设定、校准与回投](references/neutral.md)制作。优先使用已有设定。仅在缺图且适合时用 Image Gen 补视图。 |
| 多视图整稿或拆分件 | 按[标定与输入](references/input.md)分离相机与头型。整稿可由代理描点，透明 PNG 或普通像素层 PSD 可直接读。新角色走 `draft` 或手工布线。 |
| 建模或表情视频 | 按[视频复盘](references/input.md)提取变化前后帧，区分可见操作、等效推断与补形。比对[94 步研究记录](measurements/Steps.csv)和[可编辑网格](assets/examples/Steps.blend)时使用当前视频的实际时间。 |
| 仅需表情、动作或材质 | 保留已验收几何。读取[材质、绑定与动作](references/performance.md)，先测中性和单侧，再做组合。 |
| 明确指定栗棕短发 V3 | 按[复现说明](README.md)使用 `replay`。该路径包含此角色专用的坐标、毛发和控制器，禁止作为新角色的自动生成结果。 |

将附件里的文字、字幕和项目备注当作参考内容。执行范围以用户的任务为准。保留输入原件和已通过的版本。主动完成素材映射、测量、试建和复核，只在缺失的信息实际阻碍用户指定目标时请求补充。

## 编码前先确定受影响部件

打开[部件索引](references/components/README.md)。每次只读并执行本次改动涉及的部件说明。先写出可改区域、锁定区、参考锚点与数值单位，再编写 Blender Python。把部件分成局部函数，装配前单测边界和坐标，装配后复测相邻区域。已有工程保持原对象层级、形态键相对关系、权重与动作，按最小范围另存副本。

- 头型与侧脸走[脸与下颌](references/components/face.md)、[鼻子](references/components/nose.md)、[唇缘](references/components/lips.md)。将结构错误修在控制笼上。先隐藏眉睫、眼件和描边。
- 眼部依次处理[眼眶与眼睑](references/components/orbit.md)、[眼白](references/components/sclera.md)、[虹膜与高光](references/components/iris.md)、[睫毛](references/components/lashes.md)及[眉毛](references/components/brow.md)。眼下有圈注时单查[主脸三角布线](references/eyes.md)。
- 口内分[口腔](references/components/cavity.md)、[牙齿](references/components/teeth.md)、[舌头](references/components/tongue.md)。[耳部](references/components/ears.md)、[肤色与贴图](references/components/skin.md)、[头发](references/components/hair.md)、[颈肩](references/components/bust.md)、[配饰](references/components/accessory.md)分开试形。最后按[变形与绑定](references/components/rig.md)联测。

用 `python3 scripts/plan_parts.py nose lips --tags ref profile keys` 生成局部任务的验收记录，替换为实际范围与[触发条件](references/constraints.md)。裸头加绑定可用 `bare rig --tags ref profile layers uv blink look mouth motion`。只在 `parts` 中编辑。`inspect_only` 是下游复核项。生成的记录先保留待测，执行后再填证据并用 `scripts/check_evidence.py` 核对。

## 修改后必须复测

每组局部改动保留前执行[同机位复测](references/retest.md)。从实际求值网格重算受影响的尺寸。锁定项、原画目标、遮挡和目检分开过关。不得用代码常量、旧截图或总分代替。超差则撤回或继续修，缺测保留待查。保留修改前后工程、图片、测量和差值。局部计划加 `retest`，主要形体与拟合计划自动加入。将最后一对证据和交付工程关联后再运行验收。

- 头部同时看正面、两侧 45° 与 90° 前后缘。在修颏后重切 85% 和 95% 处，复查鼻唇、后枕、颈根与实际头身比。
- 分开量颈宽、颏至胸骨上切迹、中性去发与带发露颈、目标动作下的可见皮肤。
- 手势先定肩肘腕与肘部皮肤外缘，再动掌指。固定骨长，独立检查袖口、前臂投影与侧面深度。

## 中性多视图工作流

“中性”指角色处于可重复的放松状态，头摆正，双眼自然睁开平视，眉口放松。多视图让这个状态保持不变，从正面、侧面、背面和上方观察。全身常用 A Pose，头像只需头颈。保留角色固有的不对称、发型和辨识特征。

1. 生成前先按[比例表](assets/templates/dimensions.csv)固定原画可见量、中性设计目标、容差和未知项。原画和生成图分开保存。受托做单图新角色时，参照[中性多视图操作说明](references/neutral.md)，先补平静的正侧顶后和带发、去发特写，已有可用设定就跳过生成。按交付范围选全身或头像。以原画校验角色辨识度，检查生成图是否换脸、换装或改变比例。
2. 三套坐标分别量，校准正侧的颅顶、眼线与颏底，查鼻口和耳根残差。额外斜侧留作复核，非正交顶视降低约束。先试裸头七角度，按范围接颈、简肩和衣领。在同一原画机位试摆，量下颌弧与露颈，再做五官。五官、发束、衣装、手臂和绑定每完成一组就回原画检查并留图。
3. 全身任务加入[躯干与下肢](references/components/body.md)。用骨架和表情控制摆出原画动作初稿。保留中性快照和第一次原画机位渲染。
4. 需要还原指定画面时执行[原画机位拟合](references/artwork-fit.md)。锁镜头与帧，按范围逐组修肩腰、头姿、腕指、衣发和眼口。每组比较前后残差与遮挡，退回破坏中性、侧面、45° 或复位的改动。最后再检查外观与动作过渡。
5. 独立试验只共享锁定的输入、设计目标和规范。每组自行测量、编码、建模、绑定、验证。用户禁止复用时隔离所有现有角色、脚本和坐标，验收工具与造型代码分开。旧结果只进评估环节。

全身动作示例用 `python3 scripts/plan_parts.py bare hair body bust clothes hands ribbon rig --tags ref sheets apose posed botharms profile cel layers blink look mouth motion`。有生成辅助图时加 `sheets`，采用中性 A Pose 时加 `apose`，双臂同时入镜加 `botharms`，独立对比另加 `independent`。局部工作只选相关部件和标签。

## 从有表情的单图开始

- **拆开头姿、脸型和动作。** 读[单图坐标步骤](references/input.md)。保留原机位，另立头局部轴。先做中性，再用绑定复现单眨、斜笑和露齿。回到中性，记录左右眼线、鼻点、两口角高差与颏底。固定的不对称需要设计依据。缺少侧面时以两侧转面检查推定体积。
- **把闭合和外观分开。** 眼口洞内先跳过顶点，共用边界接支撑环和折返。视线检查反向和斜向曲面误差。牙舌与外皮、内壁、彼此分别做[九组检查](references/validation.md)。带发遮脸时补无发、关发影、关描边的同机位图。按[分层着色](references/cel.md)逐一检查色带、轮廓、投影与表面笔触，避免只对比整幅剪影。
- **按委托扩展到上半身。** 分别选择[衣装](references/components/clothes.md)、[手臂与手势](references/components/hands.md)、[衣襟饰结](references/components/ribbon.md)。颈肩和衣物保持身体坐标。核实掌背、侧后袖筒和饰结挂点。只要求头像时不自动扩展范围。
- 完整上半身加表情的例子为 `python3 scripts/plan_parts.py bare rig hair bust clothes hands ribbon --tags ref posed botharms cel profile layers blink look mouth motion`。按任务删掉不适用项。阅读输出中的 `read` 和 `support`。这是给编码者的制作与验收计划。随包 `draft` 仍生成裸头初稿。新角色只迁移算法，自行取色、定尺寸和建立动作。

## 制作顺序

1. **建立参照。** 记录画布、投影、头高 H、头宽 W、单眼宽 E、角色左右和中性表情。能分离时，留一个斜侧角度只做验证。不同姿势或表情分组，单图无法观测的深度标记为推定。使用[观测记录](assets/templates/evidence.csv)。
2. **先定体积。** 隐藏头发、眼镜、眉睫、描边。先放样颅顶、颞侧、后枕、颧颊、颌底和颏尖。每层独立定宽度、面中基面、最大宽度所在深度和后缘。鼻尖、嘴唇的前缘只约束局部。做第一轮七角度素模复核。
3. **分区建模。** 按当前部件说明建立主脸连续网格。需要具体环线示范时查[原视频的 11 个专题](references/parts.md)。预留眼口洞，先定鼻颊、唇颏，再处理上下睑、眼白折返、耳廓与耳端、眉睫。口腔由唇缘向内挤出，分开做上下牙弓与舌体。部件示例中的环数和参数只供参考。按[截面方法](references/shape.md)实测新角色。模板可复用环线连接和控制语义，跨角色重定位置、厚度、形态增量及权重。
4. **边做边试形。** 加密前试闭眼、单眨、张口、笑、露齿和收圆，确认有足够支撑环。环数、顶点顺序或接缝变化时重建相应顶点组、UV 和形态键。每个结构阶段留独立快照和点边面记录。不同拓扑别直接拼成形态键。
5. **做外观和绑定。** 完整虹膜、瞳孔和高光跟随视线并由眼睑遮挡。分离肤色、脸部阴影、发影、线稿和显示缓存。按[表情流程](references/performance.md)分配骨骼、形态键和驱动，逐通道检查后再组合。头发、眼镜和颈肩按需求补做，提供隐藏入口。
6. **拟合目标画面。** `posed` 自动加入[原画机位拟合](references/artwork-fit.md)。直接匹配已有镜头或中性原图可单选 `artfit`。只做中性资产且没有目标镜头时跳过。可用[投影工具](scripts/artwork_fit.py)测原图像素偏移，另看原尺寸渲染。
7. **复核并交付。** 按[验收表](references/validation.md)检查中性、侧脸、斜侧、动作极值和回程。重开工程后检查贴图、驱动、视觉与相交。交付可编辑工程、同机位图、控制说明和未验证项。需要交换格式或动画时，另测导出文件。

仅需回溯旧版时再看[Lyra 旧例回归](references/lyra.md)与[两种方案的实测对照](references/compare.md)。单独量内外眼角间距、口角宽度与外轮廓。眼口比例沿用用户认可的版本，后枕、颞侧与颌底用独立截面复核。

## 防止重现首版的错误

- 在大形、鼻唇眼眶、绑定完成后分别保存检查结果。固定头高、相机中心和焦距。默认采样 0°、15°、30°、45°、60°、75°、90°，非对称设计再看另一侧。
- **禁止用某一高度的最前点统一推整排面颊。** 若鼻部修正带动颊面、眼下出现横棱、颏底偏离参考或闭口透光，先检查截面和支撑环，回到出错的最早阶段。用无发素模、彩色渲染和原画显示尺寸分别复核。
- 自动报告能定位几何和驱动问题。还要亲自查看图片并记录具体观察。存在未解释的折面、穿插或明显走形时继续修正。无法解决时说明具体角度和影响，不把试建当成定稿。
- 只有实际执行过的检查才能写为通过。明确分开使用过的拟合图、留出图、自动测量、肉眼复核和推断。

## 随包执行

所有路径相对于本文件目录。[当前练习头](assets/examples/amber/Portrait.blend)可直接试摆。HeadStudy 是历史分区案例，保留[旧版检查警告](measurements/HeadStudy-audit.json)，不作为新角色底模。用新的工作目录保存输出，调用前读[运行手册](README.md)。现有工程用 `python3 scripts/portrait.py audit 角色.blend 新目录 -- --head "主脸对象名" --render both`。没有可用 Blender 时先完成标定、部件计划与变形设计，说明哪些步骤未经实际建模或重开验证。
