/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#define ESP_CHIP_REV_ABOVE(rev, min_rev) ((min_rev) <= (rev))
#define ESP_EFUSE_BLK_REV_ABOVE(blk_rev, min_blk_rev) ((min_blk_rev) <= (blk_rev))
