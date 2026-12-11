/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdint.h>
#include "hal/cache_types.h"
void cache_hal_disable(uint32_t level, cache_type_t type);
void cache_hal_enable(uint32_t level, cache_type_t type);
