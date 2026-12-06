# DEVON 2231-1-104 1:1 外部实体与腰部快拆夹具 CAD 接口与验收规范

## 1. 运行环境（严禁安装依赖、严禁 git commit/push）
- Python 解释器：`./.venv/bin/python`（已预装 `build123d 0.14.0`、`cadquery-ocp-novtk 8.0.1.1.0`、`ezdxf`、`matplotlib`、`trimesh`、`scipy`、`numpy`）
- 环境变量：`MPLCONFIGDIR=/tmp/mpl`
- 唯一尺寸基准：`specs/measurements.json`（坐标系：原点在 `104×70 mm` 软垫底面中心，`+X` 朝前开关/指形头侧，`-X` 朝后握把/出线侧，`+Y` 朝左 DEVON 字样侧，`-Y` 朝右铭牌侧，`+Z` 朝上顶盖/机器人连接板侧）
- 参考视觉资料：`images/fixture_iso.jpg`、`images/fixture_exploded.jpg`、`calibration/ortho_*.png`

## 2. 必须生成的交付文件（接口文件名不可更改）
1. `cad/build_all.py`：单入口参数化 `build123d` 脚本，读取 `specs/measurements.json` 生成全部 STEP 文件与 2D 图纸。
2. `cad/devon_2231_body.step`：DEVON 2231-1-104 **1:1 外部实体模型**（不画内部电机/轴承/线路；封闭实体，SolidWorks 2018 可直接无损打开）：
   - 黑色软垫：`104.0 × 70.0 × 5.5 mm`（`Z=0..5.5`，R2 倒圆），底面 4 个沉头螺钉孔（`X=±30.5, Y=±17.2`，Ø8.5 深 3.5）+ 前端 2 个指形附件安装槽（`X=+30.0, Y=±6.3`）。
   - 压铸铝底板：`104.0 × 70.0 mm`（`Z=5.5..9.5`，周边凸筋至 `Z=14.5`，R3 倒圆）+ 前后钢丝砂纸夹（`X=±47`，最高 `Z=21.5`）+ 4 根减振立柱（`X=±26, Y=±20, Z=12..19`）。
   - 红色下裙边：`Z=18.5..46.5`，`X=-43.5..+45.0`，`Y=±26.5`（R8 圆角），含 `Z=27..30` 环向阶梯凸筋（外扩至 `90.5×55.5`）、左侧 DEVON 凹框（`X=-25..+27, Z=31.5..44.0`, 深 1.2）、右侧铭牌凹框（`X=-28..+28, Z=31.5..44.0`, 深 0.8）。
   - 下肩收窄斜坡：`Z=46.5..57.0`，由下裙边平滑 loft/斜坡过渡至腰部。
   - **腰部夹持区**：`Z=57.0..87.5`（高 30.5 mm），`X=-33.0..+28.0`（长 61.0 mm），宽度前窄后宽（前端 39.5 mm、中部 42.0 mm、后端 43.0 mm，R8 圆角）；含前端 `2×3` 进风百叶槽（`Z=70..81`）、左右两侧各 3 条装饰凹槽（`Z=60..74`）。
   - **顶部弧形握把罩**：`Z=87.5..118.0`，`X=-36.0..+38.0`，最宽 `58.0 mm`，拱顶平缓区 `X=-24..+14, Y=±22`；含前端翘板开关（`X=+38, Z=91..105, W=16`）、顶部前排弧形散热格栅（`X=23.5..32.5`）、**3 颗顶部沉头十字螺钉孔**（`(16.5, ±14.0)` 与 `(-45.5, 0.0)`，Ø8.5 mm 沉孔）。
   - **后部横向握把与护线套**：握把 `X=-33..-74`（宽 44→32 mm，`Z=82..111`，末端下垂握钩至 `Z=77.5`），每侧下部 5 条散热槽 + 上部 3 条小槽；黑色锥形护线套 `X=-74..-111`（中心 `Z=94`，Ø24→Ø13）。
3. `cad/robot_mounting_plate_ref.step`：精确 1:1 还原客户 `机器侧连接板.SLDPRT`（外径 Ø78.0 mm，左右切平边 `Y=±31.5 mm` 宽 63.0 mm，厚 12.0 mm），水平放置在夹具顶桥上表面（中心 `X=-4.0, Y=0.0`），带：
   - 4× M6 贯通螺纹底孔（Ø5.0 mm）在 `(X=-4.0±22.275, Y=±22.275)`；
   - 顶面（机器人侧）中心 Ø25.0×深 4.0 定位止口 + 3× M4 沉头孔（`Y=+14.5, X_local=-20/0/+20`）+ 2× M5 沉头孔（`Y=-6.0, X_local=-19/+19`）。
4. `cad/fixture_fixed_saddle.step`：Part 1 固定主座（6061-T6 铝合金整体 CNC）：
   - 顶桥板与 `robot_mounting_plate_ref` 下表面贴合，带 **4× Ø6.6 mm 通孔 + 下侧 Ø11.0 沉孔/扳手工艺槽**（坐标精确同轴于 `X=-4.0±22.275, Y=±22.275`），换机时永不拆卸；与连接板背面 5 个机器人孔零干涉。
   - 右侧（`-Y` 侧）一体式腰部抱爪伸入右侧腰部凹槽（`Z=57.5..87.5`，内壁相对腰部外表面留 2.0 mm 防振垫厚度空间），带前/后腰部圆角止口与下肩托台 + 顶部拱面定位座，实现 6 自由度重复定位。
   - **无倒扣约束（极重要）**：为保证拆下左侧压盖后打磨机可沿 `+Y` 方向直接水平抽出，固定主座所有腰部挡块不得越过 `Y=-2.0 mm`，顶桥下侧亦不得在 `+Y` 侧向下钩住顶盖边缘！
   - 左侧（`+Y` 侧）与压盖对接面设 **2× Ø5.0 mm H7 定位销孔** + **2× M6 螺纹安装孔**（确保 5 mm 内六角扳手可无阻操作）。
5. `cad/fixture_removable_jaw.step`：Part 2 左侧腰部可拆压盖（6061-T6 铝合金）：
   - 嵌套在左侧腰部凹槽内（内壁留 2.0 mm 防振垫位），外表面不超过 `Y=+34.5 mm`（整套夹具总宽 ≤ 69.0 mm）。
   - 仅通过 **2 颗 M6×25 内六角圆柱头防松螺钉**（沉头埋入不外凸）+ **2 根 Ø5 定位销**锁紧到固定主座。
   - 拧下这 2 颗螺丝取下压盖后，即可沿 `+Y` 抽出旧机、插入新机。
6. `cad/fixture_liners.step`：Part 3 防振缓冲垫组（2.0 mm 厚 Shore 70A 聚氨酯/硅胶），分别嵌入固定主座右侧腰部内腔、可拆压盖左侧腰部内腔及顶桥顶部接触垫位（与机身表面留 0.1 mm 名义装配间隙以避免静态干涉误报）。
7. `cad/fixture_fasteners.step`：标准紧固件实体（4× M6 连接板螺钉、2× M6×25 快拆螺钉 + 防松垫圈、2× Ø5×14 定位销），精确装配在对应孔位中。
8. `cad/assembly_complete.step`：含上述全部零件的完整多体装配体 STEP AP214（带部件名称与颜色区分）。
9. `cad/assembly_fixture_only.step`：仅含夹具（主座 + 压盖 + 垫片 + 紧固件）的装配体 STEP AP214。
10. `drawings/fixture_2d_drawings.dxf` 与 `drawings/fixture_2d_overview.pdf`：包含主视图、左视图、俯视图的 2D 工程图，清晰标注总长/总宽/总高、4×M6 连接孔距 `44.55×44.55 mm`、2×M6 快拆螺丝位、2×Ø5 定位销位、腰部内腔尺寸、材料（6061-T6 硬质阳极氧化 + Shore 70A 防振垫）及技术要求（250 Hz 振动防松、加工前卡尺复核实物腰部尺寸）。
11. `tests/verify_cad.py`：全自动校验测试脚本。

## 3. 必须通过的定量验收标准（全部由 `tests/verify_cad.py` 自动断言）
1. 所有 `.step` 文件均可被 `build123d.import_step` 正常重新读取，且 `is_valid() == True`、`solid_count >= 1`、`volume > 0`。
2. 静态干涉体积严格等于 `0.0 mm³`：
   - `devon_2231_body` vs `fixture_fixed_saddle` == 0.0
   - `devon_2231_body` vs `fixture_removable_jaw` == 0.0
   - `fixture_fixed_saddle` vs `fixture_removable_jaw` == 0.0
   - `robot_mounting_plate_ref` vs `fixture_fixed_saddle` == 0.0
   - `robot_mounting_plate_ref` vs `fixture_removable_jaw` == 0.0
   - `robot_mounting_plate_ref` vs `devon_2231_body` == 0.0
3. 夹具外包络尺寸约束：
   - 夹具本体（`fixture_fixed_saddle` + `fixture_removable_jaw`）Y 方向总宽 **≤ 69.0 mm**（严格小于底板 70.0 mm）；
   - X 方向总长 **≤ 92.0 mm**（严格小于底板 104.0 mm）；
   - Z 方向最低点 **≥ 54.0 mm**（远高于底板振动区及砂纸夹 `Z ≤ 24.0 mm`）。
4. 孔位精准同轴：固定主座 4×M6 孔心与连接板 4×M6 孔心偏差 ≤ 0.001 mm。
5. **侧面抽拉换机路径仿真测试**：移去 `fixture_removable_jaw`（及其垫片/2 颗快拆螺钉）后，将 `devon_2231_body` 沿 `+Y` 方向从 `dy = 0 mm` 平移至 `dy = 80 mm`（步长 5 mm），每一步与 `fixture_fixed_saddle` 和 `robot_mounting_plate_ref` 的布尔交集体积均严格等于 `0.0 mm³`。
6. 运行 `MPLCONFIGDIR=/tmp/mpl ./.venv/bin/python tools/render_and_verify.py .` 成功生成 `renders/verify_sander_body.png`、`renders/verify_full_assembly.png` 及 `renders/verification_report.json`。
