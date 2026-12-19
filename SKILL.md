---
name: anime-portrait-rig
description: 在 Blender 中按视频、设定图或已有工程逐部件建立或修正二次元头模。适用于头壳、眼窝眼睑、眼内件、鼻、口、耳、眉睫、发型的造型与拓扑，也支持后续绑定、视线和眨眼返修。
---

# 参考驱动的二次元头模

新建先做几何，不从材质或绑定开始。已有工程只改反馈指向的部件；存副本，保留已经认可的造型、镜头、键、权重和动作。只要方案时给出部件、操作顺序和依赖，不把计划当成完成。

## 主建模链

1. **锁参考**：[阶段建模与基线](references/build-stages.md)。提取同一阶段的正、斜、侧/局部，冻结图像、裁切和相机。把「可见」「估计」「自行设计」分开。正面能给落点，不能单独决定深度。
2. **做无发头壳**：[颅形、面颊、下颌](references/build-head.md)。用可数的低模截面定顶骨、后枕、眉线、颧宽、下颌和颏，再给眼口留施工面。先调整截面，不靠统一缩放补比例。
3. **做脸皮结构**：[眼眶/睑缘](references/build-orbits.md)、[鼻/口](references/build-nose-mouth.md)、[耳/肩颈](references/build-ears-neck.md)。处理真实深度，再接布线。空眼窝和侧面鼻廓先成立，眼白、墨线和着色不进入这道门。
4. **装附着件**：[眼白/虹膜/眉睫](references/build-eye-parts.md)。眼裂决定可见眼白，虹膜跟眼表，睫毛跟睑缘，眉单独可调。斜侧不对先分辨相机、深度和横向落点，不先整眼平移。
5. **装外观或绑定**：裸头通过后再按需求做[发型与附件](references/build-hair.md)或[骨架与驱动](references/rig.md)。遇眼下斜向三角、眼白穿虹膜或闭眼修复，走[眼区专项](references/eyes.md)，不要重做全头。

仅返修时，从最早失配的组件开始，并重检其下游接口。例如内眼角改动后重投眼白、重接睫线，但不移动已对齐的瞳心，除非参考确实要求它移动。改拓扑后显式迁移/重建形态键、权重、UV 和驱动；顶点数相同不代表同序。

## 证据与工具

- 用 [V5 示例说明](references/build-stages.md#视频复刻实例-v5)区分原片操作、近似实现和仍未过关的部位。新头像重新量比例，不套 V5 或 Lyra 的坐标、眼间距或面数。
- 有源片时可运行 `python scripts/frames.py 原视频.mp4 新目录 --times 5 17 25 30 46 56 127`（示例秒数仅用于该片，需 FFmpeg/ffprobe）。脚本标签是请求时刻；真正验收以选定图像为准。
- 用[验证与交付](references/validation.md)重开 `.blend`，对比固定机位灰模、基础笼和阶段图。用 `python scripts/check_evidence.py --plan face eyes` 生成辅助清单；清单完整不等于几何或视觉通过。保留[原部位总览](references/modeling.md)和[原 Lyra 回归](references/lyra.md)。
