#ifndef APP_STATE_H
#define APP_STATE_H

#include <stdbool.h>
#include <stdint.h>

#include "protocol.h"

typedef void (*AppTxCallback_t)(const uint8_t *data, uint16_t len);

typedef struct
{
    uint8_t device_id;
    uint8_t state;
    uint8_t error;
    bool homed;
    bool busy;
    bool estop;
    uint8_t last_seq;
    AppTxCallback_t tx;
} AppContext_t;

void app_init(AppContext_t *app, uint8_t device_id);
void app_set_tx_callback(AppContext_t *app, AppTxCallback_t tx);
void app_handle_command(AppContext_t *app, const PcCommand_t *cmd);
void app_on_motion_done(AppContext_t *app);
void app_on_motion_error(AppContext_t *app, uint8_t error);
uint8_t app_make_flags(const AppContext_t *app);
void app_send_status(AppContext_t *app, uint8_t reply_cmd, uint8_t seq, uint8_t state, uint8_t error);

#endif

