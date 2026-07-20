# robot_comm

Reusable serial communication module for the sorting robot.

This package has no PyQt dependency. It can be used by:

- PC_Control_Debugger
- newpcsoftware if it later needs v2 serial communication
- RDK X5 runtime code

## Modules

- `protocol.py`
  - Packs v2 command frames.
  - Parses ACK / STATUS / NACK frames.
  - Provides protocol constants, CRC16, state names, error names.

- `stream_parser.py`
  - Extracts valid 16-byte status frames from a noisy serial byte stream.
  - Handles split frames and garbage bytes before frame headers.

- `serial_client.py`
  - Optional pyserial client for non-GUI runtimes such as RDK X5.

## RDK X5 Example

```python
from robot_comm.serial_client import RobotSerialClient
from robot_comm.protocol import ProtocolPacker

client = RobotSerialClient("/dev/ttyUSB0", baudrate=115200, device_id=1)
client.open()

client.send_status_query()
for frame in client.read_frames():
    print(frame.state_name, frame.error_name, frame.x, frame.y, frame.z)

client.send_xy_move(120, 80)

while True:
    for frame in client.read_frames():
        if frame.command == ProtocolPacker.CMD_STATUS and frame.state_name == "DONE":
            print("XY move finished")
            client.close()
            raise SystemExit
```

## Frame Format

See `../串口通信接口文档_v2.txt` for the full STM32 interface document.
