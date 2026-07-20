# STM32 v2 Protocol Reference

这个目录是 STM32 端参考代码骨架，用来和 `RDK_Runtime_Sim/robot_comm`
保持同一套 v2 串口协议。

它不是完整 CubeMX 工程，而是建议你后续移植到 STM32 工程里的模块：

```text
protocol.h / protocol.c
  16 字节 v2 帧解析、CRC16、命令解码、状态帧打包。

app_state.h / app_state.c
  状态机示例、ACK/NACK/STATUS 回传、命令分发。
```

## STM32 接入顺序

1. 在 UART 接收中断或 DMA 空闲中断里，把收到的每个字节喂给：

```c
protocol_parser_push_byte(&parser, byte, &cmd)
```

2. 当返回 `PROTOCOL_PARSE_OK`，调用：

```c
app_handle_command(&app, &cmd);
```

3. 在 `app_state.c` 里把这些弱函数替换成真实运动控制：

```c
motion_start_home()
motion_start_xy()
motion_start_z()
servo_set_angle()
motion_get_x()
motion_get_y()
motion_get_z()
```

4. UART 发送函数接到：

```c
app_set_tx_callback(&app, your_uart_send_function);
```

## 回传约定

STM32 至少应该做到：

```text
收到合法命令 -> ACK
动作完成 -> STATUS/DONE
命令错误 -> NACK
硬件错误 -> STATUS/ERROR
```

RDK 端现在已经能识别：

```text
ACK
NACK
STATUS DONE
STATUS ERROR
timeout
```

