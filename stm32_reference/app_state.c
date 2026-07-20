#include "app_state.h"

#include <stddef.h>

#define X_MIN_MM 0
#define X_MAX_MM 300
#define Y_MIN_MM 0
#define Y_MAX_MM 300
#define Z_MIN_MM 0
#define Z_MAX_MM 100

static bool app_xy_in_range(int16_t x, int16_t y);
static bool app_z_in_range(int16_t z);

/* Replace these weak placeholders with real STM32 motion/servo code. */
__attribute__((weak)) void motion_start_home(uint8_t axis_mask) { (void)axis_mask; }
__attribute__((weak)) void motion_start_xy(int16_t x, int16_t y) { (void)x; (void)y; }
__attribute__((weak)) void motion_start_z(int16_t z) { (void)z; }
__attribute__((weak)) void servo_set_angle(uint8_t angle) { (void)angle; }
__attribute__((weak)) int16_t motion_get_x(void) { return 0; }
__attribute__((weak)) int16_t motion_get_y(void) { return 0; }
__attribute__((weak)) int16_t motion_get_z(void) { return 0; }

void app_init(AppContext_t *app, uint8_t device_id)
{
    app->device_id = device_id;
    app->state = STATE_BOOT;
    app->error = ERR_NONE;
    app->homed = false;
    app->busy = false;
    app->estop = false;
    app->last_seq = 0;
    app->tx = NULL;
}

void app_set_tx_callback(AppContext_t *app, AppTxCallback_t tx)
{
    app->tx = tx;
}

void app_handle_command(AppContext_t *app, const PcCommand_t *cmd)
{
    if (cmd->device_id != app->device_id)
    {
        return;
    }

    app->last_seq = cmd->seq;

    if (app->estop)
    {
        app_send_status(app, CMD_NACK, cmd->seq, STATE_ESTOP, ERR_NONE);
        return;
    }

    if (app->busy && cmd->cmd != CMD_STATUS_QUERY)
    {
        app_send_status(app, CMD_NACK, cmd->seq, app->state, ERR_BUSY);
        return;
    }

    switch (cmd->cmd)
    {
    case CMD_HOME:
        app->busy = true;
        app->state = STATE_HOMING;
        app->error = ERR_NONE;
        app_send_status(app, CMD_ACK, cmd->seq, app->state, ERR_NONE);
        motion_start_home(cmd->flags);
        break;

    case CMD_XY_MOVE:
        if (!app->homed)
        {
            app_send_status(app, CMD_NACK, cmd->seq, app->state, ERR_NOT_HOMED);
            return;
        }
        if (!app_xy_in_range(cmd->x, cmd->y))
        {
            app_send_status(app, CMD_NACK, cmd->seq, app->state, ERR_OUT_OF_RANGE);
            return;
        }
        app->busy = true;
        app->state = STATE_MOVING;
        app->error = ERR_NONE;
        app_send_status(app, CMD_ACK, cmd->seq, app->state, ERR_NONE);
        motion_start_xy(cmd->x, cmd->y);
        break;

    case CMD_Z_MOVE:
        if (!app_z_in_range(cmd->z))
        {
            app_send_status(app, CMD_NACK, cmd->seq, app->state, ERR_OUT_OF_RANGE);
            return;
        }
        app->busy = true;
        app->state = STATE_MOVING;
        app->error = ERR_NONE;
        app_send_status(app, CMD_ACK, cmd->seq, app->state, ERR_NONE);
        motion_start_z(cmd->z);
        break;

    case CMD_SERVO_ANGLE:
        app->busy = true;
        app->state = STATE_GRAB;
        app->error = ERR_NONE;
        app_send_status(app, CMD_ACK, cmd->seq, app->state, ERR_NONE);
        servo_set_angle(cmd->angle);
        app_on_motion_done(app);
        break;

    case CMD_STATUS_QUERY:
        app_send_status(app, CMD_STATUS, cmd->seq, app->state, app->error);
        break;

    default:
        app_send_status(app, CMD_NACK, cmd->seq, app->state, ERR_UNKNOWN_CMD);
        break;
    }
}

void app_on_motion_done(AppContext_t *app)
{
    if (app->state == STATE_HOMING)
    {
        app->homed = true;
    }

    app->busy = false;
    app->state = STATE_DONE;
    app->error = ERR_NONE;
    app_send_status(app, CMD_STATUS, app->last_seq, app->state, ERR_NONE);
    app->state = STATE_IDLE;
}

void app_on_motion_error(AppContext_t *app, uint8_t error)
{
    app->busy = false;
    app->state = STATE_ERROR;
    app->error = error;
    app_send_status(app, CMD_STATUS, app->last_seq, app->state, error);
}

uint8_t app_make_flags(const AppContext_t *app)
{
    uint8_t flags = 0;
    if (app->homed)
    {
        flags |= FLAG_HOMED;
    }
    if (app->busy)
    {
        flags |= FLAG_BUSY;
    }
    if (app->estop)
    {
        flags |= FLAG_ESTOP;
    }
    return flags;
}

void app_send_status(AppContext_t *app, uint8_t reply_cmd, uint8_t seq, uint8_t state, uint8_t error)
{
    if (app->tx == NULL)
    {
        return;
    }

    uint8_t frame[PROTOCOL_FRAME_SIZE];
    protocol_build_status_frame(frame,
                                app->device_id,
                                reply_cmd,
                                seq,
                                state,
                                error,
                                app_make_flags(app),
                                motion_get_x(),
                                motion_get_y(),
                                motion_get_z());
    app->tx(frame, PROTOCOL_FRAME_SIZE);
}

static bool app_xy_in_range(int16_t x, int16_t y)
{
    return x >= X_MIN_MM && x <= X_MAX_MM && y >= Y_MIN_MM && y <= Y_MAX_MM;
}

static bool app_z_in_range(int16_t z)
{
    return z >= Z_MIN_MM && z <= Z_MAX_MM;
}

