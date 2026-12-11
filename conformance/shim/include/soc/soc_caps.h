/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
/* Only the capabilities the modelled code reads. Every SOC_* flag that is left undefined is off. */
#define SOC_EFUSE_SECURE_BOOT_KEY_DIGESTS 3
