# RDK Runtime Sim

这个项目用于提前编写和验证未来 RDK X5 上的比赛运行时逻辑。

当前重点：

- 初赛只处理颜色和种类/形状。
- 复用 `robot_comm` v2 串口协议。
- 默认使用 `VirtualSTM32` 仿真 STM32，不会误动真实设备。
- 后续可通过 `--backend serial` 切换到真实 STM32 串口。

## 基础运行

```bash
pip install -r requirements.txt
python main.py --mode sim
```

## 使用自训练 YOLO 模型 + 真实图片

当前采用方案 B：

```text
YOLO 只识别形状/种类
HSV 阈值识别颜色
最终类别 = color + shape
```

单张图片并执行动作仿真：

```bash
python main.py --mode image ^
  --model F:/yolo/runs/train-3/weights/best.pt ^
  --image F:/RDK_Runtime_Sim/sim/sample_frames/test.jpg
```

图片文件夹并执行动作仿真：

```bash
python main.py --mode folder ^
  --model F:/yolo/runs/train-3/weights/best.pt ^
  --image-folder F:/RDK_Runtime_Sim/sim/sample_frames
```

只检查视觉结果，不执行动作：

```bash
python main.py --mode vision-folder ^
  --model F:/yolo/runs/train-3/weights/best.pt ^
  --image-folder F:/RDK_Runtime_Sim/sim/sample_frames
```

## 真实串口后端

默认后端是虚拟 STM32：

```text
--backend virtual
```

接真实 STM32 时使用：

```bash
python main.py --mode sim ^
  --backend serial ^
  --serial-port COM3 ^
  --baudrate 115200
```

RDK X5 上串口通常类似：

```bash
python main.py --mode image \
  --backend serial \
  --serial-port /dev/ttyUSB0 \
  --baudrate 115200 \
  --model /home/sunrise/best.pt \
  --image /home/sunrise/test.jpg
```

注意：真实串口后端会真的发送运动命令。接机械前请先确认 STM32 固件、急停、回零和坐标限位都已经可靠。

## 可选参数

```text
--conf 0.5                 YOLO 置信度阈值
--iou 0.45                 YOLO NMS IoU 阈值
--dedupe-iou 0.5           软件层二次 IoU 去重阈值
--color-center-ratio 0.6   颜色识别只取 bbox 中心区域比例
--no-vis                   不保存检测框可视化图片
--backend virtual|serial   使用虚拟 STM32 或真实串口
--serial-port COM3         PC 串口号或 RDK 上的 /dev/ttyUSB0
--baudrate 115200          串口波特率
--serial-timeout 0.1       串口读取超时
```

调试建议：

```text
重框多：先试 --conf 0.6 --iou 0.3 --dedupe-iou 0.4
颜色吃到背景：先试 --color-center-ratio 0.5
颜色 unknown：查看 CSV 的 score_* 和 color_scores_json，再调整 data/color_thresholds.json
```

## 输出文件

视觉诊断：

```text
logs/vision_report_YYYYMMDD_HHMMSS.csv
logs/vision_vis_YYYYMMDD_HHMMSS/*.jpg
```

动作运行：

```text
logs/sort_run_YYYYMMDD_HHMMSS.csv
logs/display_state.json
```

`display_state.json` 可作为后续 RDK HDMI 屏幕 UI 的数据源。

## 配置文件

```text
data/color_thresholds.json   HSV 颜色阈值
data/contest_policy.json     比赛运行策略
data/runtime_params.json     Z 高度、夹爪角度、超时等动作参数
data/bin_positions.json      6 个储物盒坐标
data/sim_fault.json          虚拟 STM32 故障注入配置
```

## STM32 参考代码

项目内提供了 STM32 端 v2 协议参考骨架：

```text
stm32_reference/protocol.h
stm32_reference/protocol.c
stm32_reference/app_state.h
stm32_reference/app_state.c
```

这些文件用于移植到后续 CubeMX/HAL 工程中，负责：

```text
16 字节帧解析
CRC16 校验
命令解码
ACK/NACK/STATUS 回传
状态机命令分发
```

默认比赛策略：

```text
color == unknown：跳过，不分配储物盒
color_score < 0.3：跳过，不抓取
超过 6 类无盒位：跳过，记录 no_box
最多分拣 12 件
硬件动作失败：停止本轮
```

## 虚拟 STM32 故障仿真

```bash
python main.py --mode sim ^
  --fault-enabled ^
  --fault-command Z_MOVE ^
  --fault-mode nack ^
  --fault-error ERR_Z_TIMEOUT
```

故障模式：

```text
--fault-mode nack          STM32 回 NACK
--fault-mode error_status  STM32 回 STATUS/ERROR
--fault-mode timeout       STM32 不回包，模拟串口或固件卡死
--fault-repeat             每次匹配命令都故障；默认只故障一次
```

## 主流程

```text
Detector 产生目标
  -> CoordinateMapper 转机械坐标
  -> TargetSelector 选择目标
  -> ContestPolicy 判断是否跳过
  -> BinManager 分配储物盒
  -> TaskStateMachine 执行动作序列
  -> RobotController 发送 robot_comm v2 协议命令
  -> VirtualSTM32 或真实 STM32 回 ACK / DONE / ERROR
```
