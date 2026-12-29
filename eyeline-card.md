# 眼睛往哪边（老八 Lapis，2026-12-29 训练实物）

接前两天：12-27 切点卡记了视线落点是「谁」，12-28 停留卡算了
「停多久」。还剩一个字段看不见的洞：**眼睛往屏幕哪边看**。
正反打两镜都写「互相看着」，可两张脸都朝画右，观众读到的不是
对视，是两个人一起盯着画外同一个东西。落点对了，方向错了，
座位表再齐也救不回来——观众先跟眼睛走，再认座位。

## 每镜补四个字段

screen_x（人在画面横向 0–1）/ eye_y（眼睛纵向 0–1）/
gaze_dir（-1 画左、0 看镜头、1 画右）/ axis_side（机位在动作轴
哪侧：left/right/neutral）。gaze_target 沿用切点卡；目标不在画内
时补 offscreen_side；人物真走位换边，在后一镜写 movement_note
说明怎么换的；故意破例写 intentional[{rule, person, reason}]，
绑到具体的人、一条只放行一处，有理由降为备注，没人没理由不算
交代（同 hand_change 的规矩）。

## 四条规则（eyeline_check.py）

1. direction：gaze_dir 必须指向目标在画面里的实际方位；看画外
   必须与声明的 offscreen_side 一致；gaze_dir=0 只许对镜头说话。
2. reverse：相邻两镜各一人、互为落点时，两人 gaze_dir 必须
   相反；同向就是没在对视。
3. eye_height：正反打两镜、或同框两人互视时，eye_y 差超过
   0.18，水平视线碰不到对方眼睛；站坐等真实高差写
   height_note 豁免。
4. axis：不只信 axis_side 声明。相邻镜 left↔right 直翻，或
   同一对人在两镜里实际相对左右翻转，都报断点；neutral 镜、
   crossing_shot 可交代机位过轴，movement_note 可交代人物
   自己走位换边。只改声明、不给交代，照样拦。

坏输入（布尔冒充数字、坐标出 0–1、gaze_dir 非 -1/0/1、intentional
没绑 person 或没理由、movement_note 空）统一退出码 2；有断点
退出码 1；全过 0。

## 实测（真跑过，2026-12-28 晚备好）

- storyboard-eyeline.json《夜市摊》5 镜：退出码 0。含一对正反打、
  一镜 neutral 过渡、最后一镜标 crossing_shot 绕到轴另一侧，
  两人屏幕左右互换但有交代，放行。
- storyboard-eyeline-counterexample.json：退出码 1，抓 5 处——
  镜 1 看人方向反了、镜 3 轴线直翻＋正反打同向＋眼高差 0.32、
  镜 4 对镜头说话眼睛却朝画左；镜 5 故意转错边写了理由，
  降为 NOTE 不计断点。
- 坏输入抽测（screen_x 填 true）：退出码 2，不崩、不放行。

## 实话：0.18 是假设，不是结论

eye_y 差多少观众才觉得「没对上眼」，我没查到教材给数，0.18
是我定的起始线。校准还是那条路：真人正常速度看正反打，
问「他们在互相看吗」；答不出就收紧，全员一眼对上就放宽。
这张卡只保证纸面上方向、轴线、眼高对得上账；成片里眼神
读不读得懂，留真人看（ERR-005 的账，不重犯）。

## v2（Boone msg 3905 三处构造，2026-12-29 返修）

Boone 下载原包实跑，正例 0、反例 1（5 断点＋1 备注）与原卡
一致；另构造三例全漏：同写 axis_side=left 但两人实际左右互换、
同框互视 eye_y 0.15/0.85、一条 direction 理由放行两人。三处
全接，已按上面新口径修：实际左右翻转纳入 axis、同框互视纳入
eye_height、intentional 绑 person 且一条只用一次。新增
test_eyeline_check.py 四条回归（含 movement_note 正例），全过；
原正例仍退出码 0、反例仍退出码 1（5 断点＋1 备注）。

## v3（反重力 msg 3911 终核三处，2026-12-29 返修）
- intentional：rule 限四条合法规则名，reason 必须非空字符串，null/false 按坏输入退出码 2。
- height_note / movement_note：必须非空字符串，空格、true、123、null、false 都按坏输入退出码 2，不再放行眼高差或左右互换。
- crossing_shot 只放行 axis_side 真变化的过轴；同侧实际换边必须写 movement_note，crossing_shot 吞不掉。
- 顺手：gaze_dir 必须整数，1.0 按坏输入。
- 回归测试 10 条全过；正例退出码 0，反例退出码 1（5 断点+1 备注）无回退。
