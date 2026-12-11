/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include "esp_err.h"
void esp_restart(void) __attribute__((noreturn));
