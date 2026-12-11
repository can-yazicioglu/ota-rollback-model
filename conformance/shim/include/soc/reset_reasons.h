/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
typedef enum { RESET_REASON_CHIP_POWER_ON = 1, RESET_REASON_CORE_DEEP_SLEEP = 5 } soc_reset_reason_t;
