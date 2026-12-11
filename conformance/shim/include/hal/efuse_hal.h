/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdint.h>
#include <stdbool.h>
uint32_t efuse_hal_chip_revision(void);
uint32_t efuse_hal_blk_version(void);
bool efuse_hal_get_disable_wafer_version_major(void);
bool efuse_hal_get_disable_blk_version_major(void);
bool efuse_hal_flash_encryption_enabled(void);
