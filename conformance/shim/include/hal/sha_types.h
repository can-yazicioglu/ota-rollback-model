/* Host shim for the conformance check. Hardware definitions are placeholders: the modelled
   functions never reach the code that uses them, and the harness stops at the first such call. */
#pragma once
typedef enum { SHA1 = 0, SHA2_224, SHA2_256, SHA2_384, SHA2_512, SHA2_512224, SHA2_512256, SHA2_512T, SHA_TYPE_MAX } esp_sha_type;
