# Lyra 示例与回归

原视频约 133 秒。下表是取帧记录，不能从跳切推断未展示的操作。截图中的绿线、眼下过渡以及后续 Wink 返修单独记录。

| 时间 | 可观察证据 | 在本作品中的处理 |
| --- | --- | --- |
| 0:01、0:10、0:19、0:31.7 | 从盒形头坯到分区头壳、眼眶、鼻中线、口环 | 用连续水平截面生成基础网格，再开眼口并建立支撑环 |
| 0:47.3、1:01.8 | 耳的立体内凹、眼周体积 | 独立耳轮和内耳，眼眶内留回折 |
| 1:06.3、1:19.1、1:34、1:41.5、1:50.1 | 上睫带、眼尾分叉、眉与眼内件 | 按部位单独建网格，绑定同侧闭眼 |
| 2:01.9、2:04.5、2:07 | 皮肤与虹膜明暗、裸头上色 | 眼白、虹膜、两片高光分离，UV 收窄补偿 |
| 2:09.5、2:12.9 | 紫粉大卷与单片镜成品 | 后脑发束走向、月牙夹、星形坠和高领披肩自行补全。面板及控制器属后续制作 |

## 运行示例

在 Skill 目录执行下列命令。需要 Blender 4.3.2 或经过等效验证的版本与系统 Python 3，示例用 Blender 自带的 NumPy。输出目录须为新目录，脚本复制示例代码后运行独立 Blender 进程。此约定仅用于防止示例覆盖旧工程。

```sh
python scripts/rebuild.py ./lyra-run --stills
```

1. [建模脚本](../examples/lyra/build_lyra.py) 从空场景生成 Lyra_v3.blend。[拓扑测试](../examples/lyra/verify_lyra.py) 验证路径、面片和双眼闭合。
2. [绑定脚本](../examples/lyra/bind_lyra.py) 输出 Lyra_Rig_v5.blend 和 Lyra_Wink_v5.blend。[动作测试](../examples/lyra/verify_rig.py) 复查两份文件、分侧控制和逐帧相交。带 `--stills` 时还会得到第 16 和 52 帧。
3. 在 Skill 目录用下列命令对重建结果检查每一帧的眼层相交和相机方向的深度。检查器不会保存工程。详见[检测边界](lyra-validation.md)。

```sh
blender -b ./lyra-run/Lyra_Wink_v5.blend --python-exit-code 1 -P scripts/inspect_model.py -- examples/lyra/inspect.json --all --out ./lyra-run/check.json
```

4. 需要成片时在输出目录运行下列命令。新角色应按实际起始帧和帧率替换。

```sh
blender -b Lyra_Wink_v5.blend -o //frames/f_#### -s 1 -e 120 -a
ffmpeg -n -framerate 30 -start_number 1 -i frames/f_%04d.png -frames:v 120 -an -c:v libx264 -crf 14 -pix_fmt yuv420p -vf scale=out_color_matrix=bt709 -colorspace bt709 -color_primaries bt709 -color_trc bt709 -movflags +faststart wink.mp4
```

## 本例数值的适用边界

- 头高约 2.558，宽约 2.131，眼裂宽约 0.654。颏底 z = −0.013，口线 z ≈ 0.266，鼻尖 z ≈ 0.555，眼裂中心 z ≈ 0.848，眉峰 z ≈ 1.33。换角色从参考重新测量。
- 主头皮肤基础网格有 3,928 点、3,833 面。眼下每侧 46 个三角面，四条选中边连接五点。眼窝内部回折留下 96 条设计边界。不要将整张脸的三角化统计当成眼下证据。
- 角色正面朝 −Y，+X 为角色左。虹膜为 48 面扇，眼白为 160 个三角面，单侧两片高光。横移近似式用带符号的 x，闭眼目标眼白增加 0.0105 深度、高光减 0.004。数值依赖此处的眼宽、面形、单位及坐标轴。
- 23 根骨骼中有 12 根参与蒙皮。276 个网格，共 81,219 个基础顶点。模型只含头部及肩颈。面板随 Root，发梢和链条使用手工跟随。视图 01 为成品，02 为独立副本，03 共享面部数据。详见 [骨架](rig.md)。
- 30 fps 下输出第 1–120 帧，第 121 帧与起点同姿势。第 16 和 100 帧复查横移时的眼白缺口，第 36、42、52 帧看开眼、半闭与全闭，第 65 帧看回程。第 45–59 帧角色右眼闭合。
- 若改比例、环线、物体名、镜头或控制范围，先改构造参数和测试配置。专用测试中对固定数值、选择状态、相机和动作的断言不能直接套到新角色。参考 [通用检查](lyra-validation.md)。

[基础分区图](../examples/lyra/zones.jpg) · [Wink 成品](../examples/lyra/hero.jpg) · [控制器](../examples/lyra/controls.jpg)
