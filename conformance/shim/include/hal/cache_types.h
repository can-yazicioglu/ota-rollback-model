/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdint.h>
typedef uint32_t cache_bus_mask_t;
typedef enum { CACHE_TYPE_DATA, CACHE_TYPE_INSTRUCTION, CACHE_TYPE_ALL } cache_type_t;
