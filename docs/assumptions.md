# Assumptions

Everything the model takes for granted. A property proved here holds only where these assumptions hold. Each one marks a place where the real system could fail in a way this model cannot see.

## The layers below the modelled code

1. **The ROM loader and the first-stage bootloader are intact.** The model starts at the second-stage bootloader's selection of an application. It assumes the ROM code that loads the second-stage bootloader works as documented.
2. **Image parsing, hashing and signature checking are correct.** The model treats an image as a readable app description, a flag for a valid signature and a flag for being loadable. It does not model the SHA-256 digest, the RSA or ECDSA signature check, or the image header parser. It assumes `esp_image_verify` accepts an image if and only if the image is well formed and, under secure boot, correctly signed.
3. **The eFuse field can only gain bits.** The secure version is the number of set bits of a write-only eFuse field (`efuse.c` lines 44 to 51). The model assumes a burned bit can never be cleared and that a write only ever adds bits, as the hardware guarantees.
4. **Flash is byte-addressable with erase-before-write.** An erase sets a sector to all ones, a program only clears bits. A torn operation leaves each bit at its old or its new value. The model assumes nothing else can change flash.
5. **No fault injection below the modelled functions.** The model does not cover glitching that skips an instruction, voltage or clock attacks, or the anti-fault-injection checks in the code (the `ESP_FAULT_ASSERT` calls). It assumes the processor executes the modelled C faithfully.

## The flash contents and the OTA data

6. **The partition table is fixed and valid:** two OTA application slots (three in the three-slot extension) and one OTA data partition of two sectors, no test partition. The minimum set has no factory partition, as anti-rollback requires. The extension adds a factory partition on the rows without anti-rollback. The model does not cover a corrupt or rewritten partition table.
6a. **The factory partition is intact (extension only).** Where a factory partition is present it holds a fixed signed and loadable image that no step changes, and that the E3 adversary does not rewrite. So a result that a factory partition guarantees availability is a result under this assumption. An adversary who can also erase or rewrite the factory partition is not modelled.
7. **An incomplete sequence number never matches an incomplete CRC.** A torn write of the `ota_seq` field, or of the CRC field, leaves an entry that the code reads as a CRC mismatch. The model assumes the torn bytes do not by accident satisfy the CRC (`docs/model.md`, section 6). A CRC is 32 bits, so a chance match has probability about 2 to the power -32.
8. **An erased entry is never read as belonging to a slot.** `esp_ota_get_state_partition` (`ota.c` lines 1282 to 1314) does not test for an erased sequence number before it computes a slot, so an erased entry whose CRC field happened to hold the CRC of `0xFFFFFFFF` would be read as slot 0. The model assumes this does not happen. The erased CRC field is all ones, which is not that value.

## Scope of the application behaviour

9. **One OTA operation at a time.** The model does not cover two concurrent `esp_ota_begin` handles or writes interleaved from two tasks.
10. **The application confirms or rejects with reboot.** The model covers `esp_ota_mark_app_valid_cancel_rollback` and `esp_ota_mark_app_invalid_rollback_and_reboot`, the update of the other slot, and the switch to the other slot. It does not cover `esp_ota_mark_app_invalid_rollback` (reject without reboot), the test-app partition, or the deep-sleep fast-boot path.
11. **A diagnostic that the application runs while its state is pending is not modelled.** The model lets a pending application confirm, reject or be reset, in every order, rather than modelling what the application checks.

## Bounds

12. **Small bounds stand for the general case.** Secure versions range over {0, 1, 2}, the adversary writes sequence numbers 1 to 4, and the environments allow at most one image corruption (E2). `docs/model.md`, section 8, argues why these bounds are enough to separate the behaviour the model is about. A property could still fail only at a larger bound. The stretch inductive invariant for S1 (phase 5) would remove the bound on versions for that one property.
