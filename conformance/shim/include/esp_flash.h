/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdbool.h>
#include "esp_err.h"
typedef struct esp_flash_t esp_flash_t;
extern esp_flash_t *esp_flash_default_chip;
