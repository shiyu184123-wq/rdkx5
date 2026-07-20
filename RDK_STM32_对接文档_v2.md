# RDK X5 与 STM32 对接文档 v2

本文档对应当前项目：

```text
F:/RDK_Runtime_Sim
```

目标是让后续 STM32 嵌入式代码可以直接按当前 RDK 端协议、状态机和错误处理方式实现。

---

## 1. 当前系统职责划分

### RDK X5 端

RDK X5 负责：

```text
摄像头图像采集
YOLO 识别形状/种类
HSV 判断颜色
像素坐标 -> 机械坐标
分配储物盒
按步骤发送运动命令
等待 STM32 ACK / DONE / ERROR
更新 display_state.json
记录 sort_run 日志
```

### STM32 端

STM32 负责：

```text
解析 RDK 串口命令
执行 HOME / XY / Z / SERVO 动作
维护当前位置和状态
执行安全保护
向 RDK 回传 ACK / NACK / STATUS
```

STM32 不做视觉识别，也不做分盒逻辑。

---

## 2. 当前 RDK 端关键文件

```text
main.py
  程序入口，支持 virtual/serial 后端切换。

robot_comm/
  protocol.py        v2 协议打包与回传解析
  stream_parser.py   串口字节流切帧
  serial_client.py   真实串口客户端，后续 RDK/PC 都可用

control/
  robot_controller.py     高层动作接口，负责发送命令并等待 DONE
  task_state_machine.py   分拣流程状态机
  contest_policy.py       比赛策略：unknown/低颜色分/无盒位/硬件错误处理
  display_state.py        输出 display_state.json
  bin_manager.py          color+shape -> box_id

sim/
  virtual_stm32.py   虚拟 STM32
  fault_config.py    故障注入配置

stm32_reference/
  protocol.h/.c      STM32 端协议解析参考
  app_state.h/.c     STM32 状态机参考
```

---

## 3. 串口参数

```text
波特率：115200
数据位：8
停止位：1
校验位：None
帧长：固定 16 字节
字节序：Little Endian
```

RDK/PC 端真实串口运行示例：

```bash
python main.py --mode sim --backend serial --serial-port COM3 --baudrate 115200
```

RDK X5 上示例：

```bash
python main.py --mode image \
  --backend serial \
  --serial-port /dev/ttyUSB0 \
  --baudrate 115200 \
  --model /home/sunrise/best.pt \
  --image /home/sunrise/test.jpg
```

---

## 4. RDK 下发帧格式

固定 16 字节：

```text
Byte0   0x55
Byte1   0xAA
Byte2   Device_ID
Byte3   Command
Byte4   Seq
Byte5   Flags
Byte6   Data0
Byte7   Data1
Byte8   Data2
Byte9   Data3
Byte10  Data4
Byte11  Data5
Byte12  Data6
Byte13  Data7
Byte14  CRC_L
Byte15  CRC_H
```

CRC：

```text
CRC16-Modbus
初值：0xFFFF
多项式：0xA001
覆盖 Byte0~Byte13
CRC_L 在前，CRC_H 在后
```

---

## 5. 命令码

```c
#define CMD_XY_MOVE       0x01
#define CMD_Z_MOVE        0x02
#define CMD_HOME          0x03
#define CMD_SERVO_ANGLE   0x04
#define CMD_STATUS_QUERY  0x05
```

---

## 6. 命令数据区定义

### 6.1 XY_MOVE

```text
Command = 0x01
Flags = 0x00

Data0 = X_L
Data1 = X_H
Data2 = Y_L
Data3 = Y_H
Data4~7 = 0
```

`X/Y` 类型为 `int16_t`，单位建议为 mm。

### 6.2 Z_MOVE

```text
Command = 0x02
Flags = 0x00

Data0 = Z_L
Data1 = Z_H
Data2~7 = 0
```

`Z` 类型为 `int16_t`，单位建议为 mm。

### 6.3 HOME

```text
Command = 0x03
Flags = axis_mask
Data0~7 = 0
```

轴掩码：

```c
#define AXIS_X    0x01
#define AXIS_Y    0x02
#define AXIS_Z    0x04
#define AXIS_ALL  0x07
```

当前 RDK 默认发送 `AXIS_ALL`。

### 6.4 SERVO_ANGLE

```text
Command = 0x04
Flags = 0x00

Data0 = angle
Data1 = speed
Data2 = hold_L
Data3 = hold_H
Data4~7 = 0
```

当前 RDK 主要使用 `angle`。

角度来自：

```text
data/runtime_params.json
```

默认：

```json
{
  "claw_open_angle": 30,
  "claw_close_angle": 150
}
```

### 6.5 STATUS_QUERY

```text
Command = 0x05
Flags = 0x00
Data0~7 = 0
```

STM32 收到后应立即回 `CMD_STATUS`。

---

## 7. STM32 回传帧格式

STM32 回传也固定 16 字节：

```text
Byte0   0x55
Byte1   0xAA
Byte2   Device_ID
Byte3   Reply_Command
Byte4   Seq
Byte5   State
Byte6   Error
Byte7   Flags
Byte8   X_L
Byte9   X_H
Byte10  Y_L
Byte11  Y_H
Byte12  Z_L
Byte13  Z_H
Byte14  CRC_L
Byte15  CRC_H
```

RDK 当前支持三类回传：

```c
#define CMD_ACK     0x80
#define CMD_STATUS  0x81
#define CMD_NACK    0x7F
```

建议：

```text
收到合法命令并接受执行 -> 回 ACK
命令拒绝或参数错误 -> 回 NACK
动作完成 -> 回 STATUS，State=STATE_DONE
硬件错误 -> 回 STATUS，State=STATE_ERROR
状态查询 -> 回 STATUS
```

`Seq` 必须原样返回 RDK 下发帧中的 `Seq`。

---

## 8. 状态码

```c
#define STATE_BOOT    0x00
#define STATE_IDLE    0x01
#define STATE_MOVING  0x02
#define STATE_HOMING  0x03
#define STATE_GRAB    0x04
#define STATE_DONE    0x05
#define STATE_ERROR   0xE0
#define STATE_ESTOP   0xE1
```

RDK 判断动作完成依赖：

```text
Reply_Command == CMD_STATUS
State == STATE_DONE
```

RDK 判断硬件错误依赖：

```text
Reply_Command == CMD_STATUS
State == STATE_ERROR
```

---

## 9. 错误码

```c
#define ERR_NONE         0x00
#define ERR_CHECKSUM     0x01
#define ERR_UNKNOWN_CMD  0x02
#define ERR_NOT_HOMED    0x03
#define ERR_OUT_OF_RANGE 0x04
#define ERR_BUSY         0x05
#define ERR_X_TIMEOUT    0x06
#define ERR_Y_TIMEOUT    0x07
#define ERR_Z_TIMEOUT    0x08
#define ERR_HOMING_FAIL  0x09
```

RDK 收到 `NACK` 时会记录：

```text
hardware_error:<action>:nack:<ERROR_NAME>
```

RDK 收到 `STATUS/ERROR` 时会记录：

```text
hardware_error:<action>:error_status:<ERROR_NAME>
```

RDK 超时会记录：

```text
hardware_error:<action>:timeout_ack
hardware_error:<action>:timeout_done
```

---

## 10. 回传 Flags

```c
#define FLAG_HOMED  0x01
#define FLAG_BUSY   0x02
#define FLAG_ESTOP  0x04
```

建议 STM32 每次回传都正确填写。

---

## 11. RDK 当前动作顺序

每次运行开始：

```text
HOME
SERVO_OPEN
```

每个目标：

```text
XY_MOVE 到目标坐标
Z_MOVE 到 pick_z
SERVO_CLOSE
Z_MOVE 到 safe_z
XY_MOVE 到储物盒坐标
SERVO_OPEN
Z_MOVE 到 safe_z
```

参数来自：

```text
data/runtime_params.json
```

当前默认：

```json
{
  "safe_z": 0,
  "pick_z": 45,
  "claw_open_angle": 30,
  "claw_close_angle": 150,
  "motion_timeout_s": 3.0,
  "servo_timeout_s": 1.0
}
```

---

## 12. RDK 等待规则

`RobotController` 发送每条命令后会等待：

```text
ACK
然后 STATUS/DONE
```

如果收到：

```text
NACK
STATUS/ERROR
超时
```

会认为该动作失败。

默认比赛策略：

```text
stop_on_hardware_error = true
```

所以硬件动作失败后，RDK 会停止本轮。

配置位置：

```text
data/contest_policy.json
```

---

## 13. STM32 端建议实现流程

### 13.1 UART 接收

建议用中断或 DMA 接收字节流。

每收到一个字节：

```c
ProtocolParseResult_t ret;
PcCommand_t cmd;

ret = protocol_parser_push_byte(&parser, rx_byte, &cmd);

if (ret == PROTOCOL_PARSE_OK)
{
    app_handle_command(&app, &cmd);
}
else if (ret == PROTOCOL_PARSE_BAD_CRC)
{
    app_send_status(&app, CMD_NACK, app.last_seq, app.state, ERR_CHECKSUM);
}
```

### 13.2 命令处理

参考：

```text
stm32_reference/app_state.c
```

建议 STM32 处理：

```text
设备 ID 不匹配 -> 忽略
busy 时收到非 STATUS_QUERY -> NACK ERR_BUSY
未回零收到 XY_MOVE -> NACK ERR_NOT_HOMED
坐标越界 -> NACK ERR_OUT_OF_RANGE
未知命令 -> NACK ERR_UNKNOWN_CMD
合法命令 -> ACK，然后执行动作
动作完成 -> STATUS DONE
动作失败 -> STATUS ERROR
```

---

## 14. STM32 端需要替换的函数

参考代码里有弱函数：

```c
motion_start_home(uint8_t axis_mask)
motion_start_xy(int16_t x, int16_t y)
motion_start_z(int16_t z)
servo_set_angle(uint8_t angle)
motion_get_x(void)
motion_get_y(void)
motion_get_z(void)
```

你需要在真实 STM32 工程中实现它们。

动作完成后调用：

```c
app_on_motion_done(&app);
```

动作失败后调用：

```c
app_on_motion_error(&app, ERR_Z_TIMEOUT);
```

---

## 15. 调试阶段推荐顺序

### 第一阶段：只测协议

STM32 不接电机，只做：

```text
收到命令 -> ACK -> 延时 -> STATUS DONE
```

RDK/PC 运行：

```bash
python main.py --mode sim --backend serial --serial-port COM3 --baudrate 115200
```

### 第二阶段：测状态查询

让 STM32 支持：

```text
CMD_STATUS_QUERY
```

RDK 应能收到：

```text
STATUS + 当前 X/Y/Z + flags
```

### 第三阶段：逐轴接入

顺序：

```text
HOME
X
Y
Z
SERVO
XY 联动
单件 pick/place
多件分拣
```

### 第四阶段：故障测试

STM32 人为回：

```text
NACK ERR_BUSY
NACK ERR_OUT_OF_RANGE
STATUS ERROR ERR_Z_TIMEOUT
```

检查 RDK 是否正确停止并写入日志。

---

## 16. RDK 日志输出

动作日志：

```text
logs/sort_run_YYYYMMDD_HHMMSS.csv
```

显示状态：

```text
logs/display_state.json
```

如果 STM32 失败，日志里会出现：

```text
result=error
reason=hardware_error:Z_MOVE:nack:ERR_Z_TIMEOUT
```

---

## 17. 注意事项

1. STM32 必须回 `ACK` 和最终 `STATUS/DONE`，否则 RDK 会超时。
2. `Seq` 必须原样返回。
3. CRC 必须覆盖 Byte0~Byte13。
4. 坐标建议单位统一为 mm。
5. STM32 必须做越界保护，不能只依赖 RDK。
6. 未回零前建议拒绝 XY 运动。
7. Z 轴应有独立安全高度和超时保护。
8. 急停应优先在硬件/STM32 侧实现。

