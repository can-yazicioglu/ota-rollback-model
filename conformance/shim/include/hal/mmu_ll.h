/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
#include <stdint.h>
#define MMU_LL_END_DROM_ENTRY_VADDR 0x3C7F0000
void mmu_ll_set_page_size(uint32_t mmu_id, uint32_t size);
