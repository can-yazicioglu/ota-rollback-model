/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdint.h>
#include "hal/cache_types.h"
#define CACHE_LL_LEVEL_EXT_MEM 1
#define CACHE_LL_LEVEL_INT_MEM 0
#define CACHE_LL_ID_ALL 2
cache_bus_mask_t cache_ll_l1_get_bus(uint32_t cache_id, uint32_t vaddr_start, uint32_t len);
void cache_ll_l1_enable_bus(uint32_t cache_id, cache_bus_mask_t mask);
