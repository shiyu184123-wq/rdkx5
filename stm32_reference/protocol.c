#include "protocol.h"

#include <string.h>

void protocol_parser_init(ProtocolParser_t *parser)
{
    parser->length = 0;
}

ProtocolParseResult_t protocol_parser_push_byte(ProtocolParser_t *parser, uint8_t byte, PcCommand_t *out_cmd)
{
    if (parser->length == 0)
    {
        if (byte != PROTOCOL_HEADER_1)
        {
            return PROTOCOL_PARSE_NONE;
        }
        parser->buffer[parser->length++] = byte;
        return PROTOCOL_PARSE_NONE;
    }

    if (parser->length == 1)
    {
        if (byte != PROTOCOL_HEADER_2)
        {
            parser->length = (byte == PROTOCOL_HEADER_1) ? 1 : 0;
            parser->buffer[0] = byte;
            return PROTOCOL_PARSE_NONE;
        }
        parser->buffer[parser->length++] = byte;
        return PROTOCOL_PARSE_NONE;
    }

    parser->buffer[parser->length++] = byte;
    if (parser->length < PROTOCOL_FRAME_SIZE)
    {
        return PROTOCOL_PARSE_NONE;
    }

    parser->length = 0;

    uint16_t expected_crc = protocol_crc16(parser->buffer, PROTOCOL_BODY_SIZE);
    uint16_t actual_crc = (uint16_t)parser->buffer[14] | ((uint16_t)parser->buffer[15] << 8);
    if (expected_crc != actual_crc)
    {
        return PROTOCOL_PARSE_BAD_CRC;
    }

    if (!protocol_decode_command(parser->buffer, out_cmd))
    {
        return PROTOCOL_PARSE_NONE;
    }

    return PROTOCOL_PARSE_OK;
}

bool protocol_decode_command(const uint8_t frame[PROTOCOL_FRAME_SIZE], PcCommand_t *out_cmd)
{
    if (frame[0] != PROTOCOL_HEADER_1 || frame[1] != PROTOCOL_HEADER_2)
    {
        return false;
    }

    memset(out_cmd, 0, sizeof(*out_cmd));
    out_cmd->device_id = frame[2];
    out_cmd->cmd = frame[3];
    out_cmd->seq = frame[4];
    out_cmd->flags = frame[5];

    switch (out_cmd->cmd)
    {
    case CMD_XY_MOVE:
        out_cmd->x = protocol_read_i16_le(&frame[6]);
        out_cmd->y = protocol_read_i16_le(&frame[8]);
        break;

    case CMD_Z_MOVE:
        out_cmd->z = protocol_read_i16_le(&frame[6]);
        break;

    case CMD_HOME:
        break;

    case CMD_SERVO_ANGLE:
        out_cmd->angle = frame[6];
        out_cmd->speed = frame[7];
        out_cmd->hold_ms = protocol_read_u16_le(&frame[8]);
        break;

    case CMD_STATUS_QUERY:
        break;

    default:
        break;
    }

    return true;
}

void protocol_build_status_frame(uint8_t frame[PROTOCOL_FRAME_SIZE],
                                 uint8_t device_id,
                                 uint8_t reply_cmd,
                                 uint8_t seq,
                                 uint8_t state,
                                 uint8_t error,
                                 uint8_t flags,
                                 int16_t x,
                                 int16_t y,
                                 int16_t z)
{
    frame[0] = PROTOCOL_HEADER_1;
    frame[1] = PROTOCOL_HEADER_2;
    frame[2] = device_id;
    frame[3] = reply_cmd;
    frame[4] = seq;
    frame[5] = state;
    frame[6] = error;
    frame[7] = flags;
    protocol_write_i16_le(&frame[8], x);
    protocol_write_i16_le(&frame[10], y);
    protocol_write_i16_le(&frame[12], z);

    uint16_t crc = protocol_crc16(frame, PROTOCOL_BODY_SIZE);
    frame[14] = (uint8_t)(crc & 0xFF);
    frame[15] = (uint8_t)(crc >> 8);
}

uint16_t protocol_crc16(const uint8_t *data, uint16_t len)
{
    uint16_t crc = 0xFFFF;

    for (uint16_t i = 0; i < len; i++)
    {
        crc ^= data[i];
        for (uint8_t j = 0; j < 8; j++)
        {
            if (crc & 0x0001)
            {
                crc = (crc >> 1) ^ 0xA001;
            }
            else
            {
                crc >>= 1;
            }
        }
    }

    return crc;
}

int16_t protocol_read_i16_le(const uint8_t *p)
{
    return (int16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}

uint16_t protocol_read_u16_le(const uint8_t *p)
{
    return (uint16_t)p[0] | ((uint16_t)p[1] << 8);
}

void protocol_write_i16_le(uint8_t *p, int16_t value)
{
    uint16_t raw = (uint16_t)value;
    p[0] = (uint8_t)(raw & 0xFF);
    p[1] = (uint8_t)(raw >> 8);
}

