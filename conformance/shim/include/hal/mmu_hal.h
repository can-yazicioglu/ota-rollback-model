/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdint.h>
typedef enum { MMU_TARGET_FLASH0 = 1, MMU_TARGET_PSRAM0 = 2 } mmu_target_t;
void mmu_hal_unmap_all(void);
void mmu_hal_map_region(uint32_t mmu_id, mmu_target_t mem_type, uint32_t vaddr, uint32_t paddr, uint32_t len, uint32_t *out_len);
