/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdlib.h>
#include "sdkconfig.h"
#include "esp_attr.h"
#define ESP_FAULT_ASSERT(CONDITION) do { if (!(CONDITION)) abort(); } while (0)
