#ifndef ROBOT_PROTOCOL_H
#define ROBOT_PROTOCOL_H

#include <stdbool.h>
#include <stdint.h>

#define PROTOCOL_HEADER_1 0x55
#define PROTOCOL_HEADER_2 0xAA
#define PROTOCOL_FRAME_SIZE 16
#define PROTOCOL_BODY_SIZE 14

#define DEVICE_ID_DEFAULT 0x01

#define CMD_XY_MOVE       0x01
#define CMD_Z_MOVE        0x02
#define CMD_HOME          0x03
#define CMD_SERVO_ANGLE   0x04
#define CMD_STATUS_QUERY  0x05

#define CMD_ACK           0x80
#define CMD_STATUS        0x81
#define CMD_NACK          0x7F

#define AXIS_X            0x01
#define AXIS_Y            0x02
#define AXIS_Z            0x04
#define AXIS_ALL          0x07

#define FLAG_HOMED        0x01
#define FLAG_BUSY         0x02
#define FLAG_ESTOP        0x04

typedef enum
{
    STATE_BOOT   = 0x00,
    STATE_IDLE   = 0x01,
    STATE_MOVING = 0x02,
    STATE_HOMING = 0x03,
    STATE_GRAB   = 0x04,
    STATE_DONE   = 0x05,
    STATE_ERROR  = 0xE0,
    STATE_ESTOP  = 0xE1,
} AppState_t;

typedef enum
{
    ERR_NONE         = 0x00,
    ERR_CHECKSUM     = 0x01,
    ERR_UNKNOWN_CMD  = 0x02,
    ERR_NOT_HOMED    = 0x03,
    ERR_OUT_OF_RANGE = 0x04,
    ERR_BUSY         = 0x05,
    ERR_X_TIMEOUT    = 0x06,
    ERR_Y_TIMEOUT    = 0x07,
    ERR_Z_TIMEOUT    = 0x08,
    ERR_HOMING_FAIL  = 0x09,
} AppError_t;

typedef enum
{
    PROTOCOL_PARSE_NONE = 0,
    PROTOCOL_PARSE_OK,
    PROTOCOL_PARSE_BAD_CRC,
} ProtocolParseResult_t;

typedef struct
{
    uint8_t device_id;
    uint8_t cmd;
    uint8_t seq;
    uint8_t flags;
    int16_t x;
    int16_t y;
    int16_t z;
    uint8_t angle;
    uint8_t speed;
    uint16_t hold_ms;
} PcCommand_t;

typedef struct
{
    uint8_t buffer[PROTOCOL_FRAME_SIZE];
    uint8_t length;
} ProtocolParser_t;

void protocol_parser_init(ProtocolParser_t *parser);
ProtocolParseResult_t protocol_parser_push_byte(ProtocolParser_t *parser, uint8_t byte, PcCommand_t *out_cmd);

uint16_t protocol_crc16(const uint8_t *data, uint16_t len);
bool protocol_decode_command(const uint8_t frame[PROTOCOL_FRAME_SIZE], PcCommand_t *out_cmd);
void protocol_build_status_frame(uint8_t frame[PROTOCOL_FRAME_SIZE],
                                 uint8_t device_id,
                                 uint8_t reply_cmd,
                                 uint8_t seq,
                                 uint8_t state,
                                 uint8_t error,
                                 uint8_t flags,
                                 int16_t x,
                                 int16_t y,
                                 int16_t z);

int16_t protocol_read_i16_le(const uint8_t *p);
uint16_t protocol_read_u16_le(const uint8_t *p);
void protocol_write_i16_le(uint8_t *p, int16_t value);

#endif

