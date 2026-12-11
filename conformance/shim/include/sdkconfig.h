/* Host configuration for the conformance check (docs/model.md, section 2).
 *
 * The build passes OTA_R, OTA_A and OTA_S (0 or 1) for one row of the configuration table.
 * Everything else is fixed: an ESP32-C3 target, logging off, no factory partition, no flash
 * encryption, no TEE and no deep sleep shortcut.
 */
#pragma once

#define CONFIG_IDF_TARGET_ESP32C3 1
#define CONFIG_IDF_TARGET "esp32c3"
#define CONFIG_IDF_TARGET_ARCH_RISCV 1
#define CONFIG_IDF_FIRMWARE_CHIP_ID 0x0005
#define CONFIG_BOOTLOADER_OFFSET_IN_FLASH 0x0
#define CONFIG_PARTITION_TABLE_OFFSET 0x8000
#define CONFIG_BOOTLOADER_LOG_LEVEL 0
#define CONFIG_LOG_MAXIMUM_LEVEL 0
#define CONFIG_LOG_DEFAULT_LEVEL 0
#define CONFIG_FREERTOS_UNICORE 1
#define CONFIG_ESP_SYSTEM_SINGLE_CORE_MODE 1

#if !defined(OTA_R) || !defined(OTA_A) || !defined(OTA_S)
#error "build with -DOTA_R=0|1 -DOTA_A=0|1 -DOTA_S=0|1"
#endif

#if OTA_R
#define CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE 1
#endif

#if OTA_A
#if !OTA_R
#error "anti-rollback needs rollback (Kconfig.app_rollback)"
#endif
#define CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK 1
#define CONFIG_BOOTLOADER_APP_SECURE_VERSION 0
#define CONFIG_BOOTLOADER_APP_SEC_VER_SIZE_EFUSE_FIELD 16
#endif

#if OTA_S
#define CONFIG_SECURE_BOOT 1
#define CONFIG_SECURE_BOOT_V2_ENABLED 1
#define CONFIG_SECURE_BOOT_V2_RSA_ENABLED 1
#define CONFIG_SECURE_SIGNED_APPS 1
#define CONFIG_SECURE_SIGNED_ON_BOOT 1
#define CONFIG_SECURE_SIGNED_ON_UPDATE 1
#endif
