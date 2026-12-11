/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include "esp_flash.h"
esp_err_t esp_flash_set_dangerous_write_protection(esp_flash_t *chip, const bool protect);
