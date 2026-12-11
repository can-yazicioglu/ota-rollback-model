/* Host shim for the conformance check: logging is not modelled, every log macro is empty. */
#pragma once
#include <stdint.h>
#include "sdkconfig.h"
typedef enum { ESP_LOG_NONE, ESP_LOG_ERROR, ESP_LOG_WARN, ESP_LOG_INFO, ESP_LOG_DEBUG, ESP_LOG_VERBOSE } esp_log_level_t;
#define ESP_LOG_ATTR_TAG(tag, str) static const char *tag __attribute__((unused)) = str
#define ESP_LOG_ATTR_STR(str) (str)
#define ESP_LOG_NOP(tag, ...) do { (void)(tag); } while (0)
#define ESP_LOGE(tag, ...) ESP_LOG_NOP(tag)
#define ESP_LOGW(tag, ...) ESP_LOG_NOP(tag)
#define ESP_LOGI(tag, ...) ESP_LOG_NOP(tag)
#define ESP_LOGD(tag, ...) ESP_LOG_NOP(tag)
#define ESP_LOGV(tag, ...) ESP_LOG_NOP(tag)
#define ESP_EARLY_LOGE(tag, ...) ESP_LOG_NOP(tag)
#define ESP_EARLY_LOGW(tag, ...) ESP_LOG_NOP(tag)
#define ESP_EARLY_LOGI(tag, ...) ESP_LOG_NOP(tag)
#define ESP_EARLY_LOGD(tag, ...) ESP_LOG_NOP(tag)
#define ESP_EARLY_LOGV(tag, ...) ESP_LOG_NOP(tag)
#define ESP_DRAM_LOGE(tag, ...) ESP_LOG_NOP(tag)
#define ESP_DRAM_LOGW(tag, ...) ESP_LOG_NOP(tag)
#define ESP_DRAM_LOGI(tag, ...) ESP_LOG_NOP(tag)
#define ESP_LOG_BUFFER_HEX(tag, buf, len) ESP_LOG_NOP(tag)
#define ESP_LOG_BUFFER_HEXDUMP(tag, buf, len, level) ESP_LOG_NOP(tag)
