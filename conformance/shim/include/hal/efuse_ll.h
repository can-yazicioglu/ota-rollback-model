/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdbool.h>
bool efuse_ll_get_secure_boot_v2_en(void);
