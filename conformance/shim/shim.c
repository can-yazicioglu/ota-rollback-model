/* Host shim for the conformance check. See shim.h for what it stands in for.
 *
 * Functions on the modelled path work on the simulated device in shim_dev. Functions that
 * the modelled path must never reach stop the step with SHIM_EXIT_UNREACHABLE, so that a
 * path the model does not describe shows up as a difference instead of being hidden.
 */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>

#include "shim.h"

#include "sdkconfig.h"
#include "esp_rom_spiflash.h"
#include "bootloader_flash_priv.h"
#include "bootloader_sha.h"
#include "esp_app_desc.h"
#include "esp_app_format.h"
#include "esp_efuse.h"
#include "esp_efuse_table.h"
#include "esp_err.h"
#include "esp_flash.h"
#include "esp_flash_partitions.h"
#include "esp_image_format.h"
#include "esp_partition.h"
#include "esp_rom_crc.h"
#include "esp_rom_sys.h"
#include "esp_secure_boot.h"
#include "esp_system.h"
#include "hal/cache_hal.h"
#include "hal/cache_ll.h"
#include "hal/efuse_hal.h"
#include "hal/efuse_ll.h"
#include "hal/mmu_hal.h"
#include "spi_flash_mmap.h"

shim_device_t *shim_dev;
jmp_buf shim_jmp;
volatile enum shim_exit shim_exit_reason;
const char *volatile shim_unreachable_name;
volatile int shim_loaded_slot = -1;
int shim_running_slot = -1;
int shim_cut_at = -1;
int shim_op_count;
unsigned shim_faults;

static char op_log[4096];
static size_t op_len;
static bool anomaly;

const shim_variant_t shim_variants[] = {
    { .seq_offset = 0, .undef_value = 0xFFFFFFFFu, .bad_seq = 1, .bad_crc_xor = 1,
      .erased_crc = 0xFFFFFFFFu, .label_byte = 0xFF },
    { .seq_offset = 2, .undef_value = 5, .bad_seq = 0x7FFFFFF0u, .bad_crc_xor = 0xFFFFFFFFu,
      .erased_crc = 0, .label_byte = 0x00 },
    { .seq_offset = 0x10000u, .undef_value = 0x80000000u, .bad_seq = 2, .bad_crc_xor = 0x00010000u,
      .erased_crc = 0x12345678u, .label_byte = 0x5A },
};
const int shim_variant_count = (int)(sizeof shim_variants / sizeof shim_variants[0]);

static const esp_partition_t partitions[3] = {
    { .flash_chip = NULL, .type = ESP_PARTITION_TYPE_DATA, .subtype = ESP_PARTITION_SUBTYPE_DATA_OTA,
      .address = SHIM_OTADATA_ADDR, .size = SHIM_OTADATA_SIZE, .erase_size = SHIM_SECTOR, .label = "otadata" },
    { .flash_chip = NULL, .type = ESP_PARTITION_TYPE_APP, .subtype = ESP_PARTITION_SUBTYPE_APP_OTA_0,
      .address = SHIM_SLOT_ADDR(0), .size = SHIM_SLOT_SIZE, .erase_size = SHIM_SECTOR, .label = "ota_0" },
    { .flash_chip = NULL, .type = ESP_PARTITION_TYPE_APP, .subtype = ESP_PARTITION_SUBTYPE_APP_OTA_1,
      .address = SHIM_SLOT_ADDR(1), .size = SHIM_SLOT_SIZE, .erase_size = SHIM_SECTOR, .label = "ota_1" },
};

static const esp_efuse_desc_t secure_version_desc = { .efuse_block = EFUSE_BLK0, .bit_start = 0,
                                                       .bit_count = SHIM_SECVER_BITS };
const esp_efuse_desc_t *ESP_EFUSE_SECURE_VERSION[] = { &secure_version_desc, NULL };
esp_flash_t *esp_flash_default_chip = NULL;

/* Control of a step ---------------------------------------------------------------------- */

static __attribute__((noreturn)) void stop(enum shim_exit why)
{
    shim_exit_reason = why;
    longjmp(shim_jmp, 1);
}

static __attribute__((noreturn)) void unreachable(const char *name)
{
    shim_unreachable_name = name;
    stop(SHIM_EXIT_UNREACHABLE);
}

#define UNREACHABLE() unreachable(__func__)

void shim_init(void)
{
    void *p = mmap(NULL, sizeof(shim_device_t), PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANONYMOUS, -1, 0);
    if (p == MAP_FAILED) {
        perror("mmap");
        exit(2);
    }
    shim_dev = p;
    const char *f = getenv("SHIM_FAULT");
    if (f != NULL && *f != '\0') {
        if (strcmp(f, "ignore_signature") == 0) {
            shim_faults = SHIM_FAULT_IGNORE_SIGNATURE;
        } else if (strcmp(f, "lost_burn") == 0) {
            shim_faults = SHIM_FAULT_LOST_BURN;
        } else if (strcmp(f, "skip_body") == 0) {
            shim_faults = SHIM_FAULT_SKIP_BODY;
        } else if (strcmp(f, "stale_read") == 0) {
            shim_faults = SHIM_FAULT_STALE_READ;
        } else {
            fprintf(stderr, "unknown SHIM_FAULT %s\n", f);
            exit(2);
        }
    }
}

void shim_begin_step(int cut_at)
{
    op_len = 0;
    op_log[0] = '\0';
    anomaly = false;
    shim_op_count = 0;
    shim_cut_at = cut_at;
    shim_exit_reason = SHIM_EXIT_NONE;
    shim_unreachable_name = NULL;
    shim_loaded_slot = -1;
}

const char *shim_ops(void)
{
    return op_len ? op_log : "-";
}

bool shim_anomaly(void)
{
    return anomaly;
}

static void log_op(const char *fmt, ...)
{
    if (op_len != 0 && op_len < sizeof op_log - 1) {
        op_log[op_len++] = ';';
    }
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(op_log + op_len, sizeof op_log - op_len, fmt, ap);
    va_end(ap);
    if (n < 0 || (size_t)n >= sizeof op_log - op_len) {
        fprintf(stderr, "operation log overflow\n");
        exit(2);
    }
    op_len += (size_t)n;
}

/* Every erase, program and burn is one operation. The power can be cut before any of them. */
static void begin_op(void)
{
    if (shim_cut_at >= 0 && shim_op_count == shim_cut_at) {
        stop(SHIM_EXIT_POWERLOSS);
    }
    shim_op_count++;
}

/* The simulated flash ------------------------------------------------------------------ */

static uint8_t *flash_ptr(uint32_t addr, uint32_t len)
{
    if (addr >= SHIM_OTADATA_ADDR && len <= SHIM_OTADATA_SIZE && addr - SHIM_OTADATA_ADDR <= SHIM_OTADATA_SIZE - len) {
        return shim_dev->otadata + (addr - SHIM_OTADATA_ADDR);
    }
    for (int k = 0; k < SHIM_NPART; k++) {
        uint32_t base = SHIM_SLOT_ADDR(k);
        if (addr >= base && len <= SHIM_SLOT_SIZE && addr - base <= SHIM_SLOT_SIZE - len) {
            return shim_dev->slot[k] + (addr - base);
        }
    }
    unreachable("flash access outside the modelled partitions");
}

static const char *state_name(uint32_t st)
{
    static const char *names[] = { "NEW", "PENDING", "VALID", "INVALID", "ABORTED" };
    return st <= 4 ? names[st] : "UNDEF";
}

static uint32_t crc_of_seq(uint32_t seq)
{
    return esp_rom_crc32_le(UINT32_MAX, (const uint8_t *)&seq, 4);
}

static void describe_entry(int i)
{
    esp_ota_select_entry_t e;
    memcpy(&e, shim_dev->otadata + (uint32_t)i * SHIM_SECTOR, sizeof e);
    if (e.ota_seq == UINT32_MAX) {
        log_op("ProgOd %d E - %s", i, state_name(e.ota_state));
    } else if (e.crc == crc_of_seq(e.ota_seq)) {
        log_op("ProgOd %d V %u %s", i, (unsigned)e.ota_seq, state_name(e.ota_state));
    } else {
        log_op("ProgOd %d B - %s", i, state_name(e.ota_state));
    }
}

static void flash_erase(uint32_t addr, uint32_t len)
{
    begin_op();
    uint8_t *p = flash_ptr(addr, len);
    memset(p, 0xFF, len);
    for (int i = 0; i < 2; i++) {
        if (addr == SHIM_OTADATA_ADDR + (uint32_t)i * SHIM_SECTOR && len == SHIM_SECTOR) {
            log_op("EraseOd %d", i);
            return;
        }
    }
    for (int k = 0; k < SHIM_SLOTS; k++) {
        if (addr == SHIM_SLOT_ADDR(k) && len == SHIM_SLOT_SIZE) {
            log_op("EraseSlot %d", k);
            return;
        }
    }
    log_op("Erase 0x%x 0x%x", (unsigned)addr, (unsigned)len);
}

static void flash_program(uint32_t addr, const void *src, uint32_t len)
{
    begin_op();
    uint8_t *p = flash_ptr(addr, len);
    const uint8_t *s = src;
    for (uint32_t j = 0; j < len; j++) {
        /* NOR flash programming can only clear bits */
        p[j] = (uint8_t)(p[j] & s[j]);
    }
    for (int i = 0; i < 2; i++) {
        if (addr == SHIM_OTADATA_ADDR + (uint32_t)i * SHIM_SECTOR && len == sizeof(esp_ota_select_entry_t)) {
            describe_entry(i);
            return;
        }
    }
    for (int k = 0; k < SHIM_SLOTS; k++) {
        if (addr == SHIM_SLOT_ADDR(k)) {
            esp_app_desc_t d;
            memcpy(&d, shim_dev->slot[k] + SHIM_DESC_OFFSET, sizeof d);
            if (d.magic_word == ESP_APP_DESC_MAGIC_WORD) {
                log_op("ProgHead %d %u", k, (unsigned)d.secure_version);
            } else {
                log_op("ProgHead %d ?", k);
            }
            return;
        }
        if (addr == SHIM_SLOT_ADDR(k) + SHIM_BODY_OFFSET) {
            log_op("ProgRest %d", k);
            return;
        }
    }
    log_op("Prog 0x%x 0x%x", (unsigned)addr, (unsigned)len);
}

static int slot_at(uint32_t addr, uint32_t size)
{
    for (int k = 0; k < SHIM_NPART; k++) {
        if (addr == SHIM_SLOT_ADDR(k) && size == SHIM_SLOT_SIZE) {
            return k;
        }
    }
    return -1;
}

/* Images: readable description, signature marker, completion marker. */
static bool image_desc(int k, esp_app_desc_t *d)
{
    const esp_image_header_t *h = (const esp_image_header_t *)shim_dev->slot[k];
    memcpy(d, shim_dev->slot[k] + SHIM_DESC_OFFSET, sizeof *d);
    return h->magic == ESP_IMAGE_HEADER_MAGIC && d->magic_word == ESP_APP_DESC_MAGIC_WORD;
}

static uint32_t word_at(int k, uint32_t off)
{
    uint32_t w;
    memcpy(&w, shim_dev->slot[k] + off, sizeof w);
    return w;
}

static bool image_complete(int k)
{
    esp_app_desc_t d;
    return image_desc(k, &d) && (word_at(k, SHIM_BODY_OFFSET) == SHIM_BODY_MARK || (shim_faults & SHIM_FAULT_SKIP_BODY));
}

__attribute__((unused)) static bool image_signed(int k)
{
    return word_at(k, SHIM_SIG_OFFSET) == SHIM_SIG_MARK || (shim_faults & SHIM_FAULT_IGNORE_SIGNATURE);
}

/* Setting up a device state ------------------------------------------------------------ */

void shim_clear_flash(void)
{
    memset(shim_dev->otadata, 0xFF, sizeof shim_dev->otadata);
    memset(shim_dev->slot, 0xFF, sizeof shim_dev->slot);
}

void shim_put_entry(int i, char kind, uint32_t seq, int st, const shim_variant_t *var)
{
    esp_ota_select_entry_t e;
    memset(&e, var->label_byte, sizeof e);
    e.ota_state = st <= 4 ? (uint32_t)st : var->undef_value;
    if (kind == 'E') {
        e.ota_seq = UINT32_MAX;
        e.crc = var->erased_crc;
    } else if (kind == 'B') {
        e.ota_seq = var->bad_seq;
        e.crc = crc_of_seq(var->bad_seq) ^ var->bad_crc_xor;
    } else {
        e.ota_seq = seq + var->seq_offset;
        e.crc = crc_of_seq(e.ota_seq);
    }
    memcpy(shim_dev->otadata + (uint32_t)i * SHIM_SECTOR, &e, sizeof e);
}

void shim_image_bytes(uint8_t *head, uint8_t *rest, uint32_t version, bool sig)
{
    memset(head, 0xFF, SHIM_SECTOR);
    memset(rest, 0xFF, SHIM_SECTOR);
    esp_image_header_t h;
    memset(&h, 0, sizeof h);
    h.magic = ESP_IMAGE_HEADER_MAGIC;
    h.segment_count = 1;
    memcpy(head, &h, sizeof h);
    esp_app_desc_t d;
    memset(&d, 0, sizeof d);
    d.magic_word = ESP_APP_DESC_MAGIC_WORD;
    d.secure_version = version;
    memcpy(head + SHIM_DESC_OFFSET, &d, sizeof d);
    uint32_t sig_mark = SHIM_SIG_MARK, body_mark = SHIM_BODY_MARK;
    if (sig) {
        memcpy(head + SHIM_SIG_OFFSET, &sig_mark, sizeof sig_mark);
    }
    memcpy(rest, &body_mark, sizeof body_mark);
}

void shim_put_image(int k, uint32_t version, bool sig, bool complete)
{
    uint8_t head[SHIM_SECTOR], rest[SHIM_SECTOR];
    shim_image_bytes(head, rest, version, sig);
    memcpy(shim_dev->slot[k], head, SHIM_SECTOR);
    if (complete) {
        memcpy(shim_dev->slot[k] + SHIM_BODY_OFFSET, rest, SHIM_SECTOR);
    }
}

void shim_set_chip(uint32_t version)
{
    shim_dev->efuse_secver = (uint32_t)((1ull << version) - 1);
}

uint32_t shim_chip(void)
{
    return (uint32_t)__builtin_popcount(shim_dev->efuse_secver);
}

/* Bootloader flash access (bootloader_flash_priv.h) ----------------------------------- */

esp_err_t bootloader_flash_erase_sector(size_t sector)
{
    flash_erase((uint32_t)(sector * SHIM_SECTOR), SHIM_SECTOR);
    return ESP_OK;
}

esp_err_t bootloader_flash_write(size_t dest_addr, void *src, size_t size, bool write_encrypted)
{
    if (write_encrypted) {
        unreachable("encrypted flash write");
    }
    flash_program((uint32_t)dest_addr, src, (uint32_t)size);
    return ESP_OK;
}

static uint8_t stale_view[SHIM_OTADATA_SIZE];

const void *bootloader_mmap(uint32_t src_addr, uint32_t size)
{
    uint8_t *p = flash_ptr(src_addr, size);
    if ((shim_faults & SHIM_FAULT_STALE_READ) && src_addr == SHIM_OTADATA_ADDR && size == SHIM_OTADATA_SIZE) {
        memcpy(stale_view, p, SHIM_SECTOR);
        memcpy(stale_view + SHIM_SECTOR, p, SHIM_SECTOR);
        return stale_view;
    }
    return p;
}

void bootloader_munmap(const void *mapping)
{
    (void)mapping;
}

uint32_t bootloader_mmap_get_free_pages(void)
{
    return 50;
}

/* The image loader (esp_image_format.c), abstracted. bootloader_load_image mirrors the checks
 * of the load path that the model keeps: a complete image, a signature if
 * CONFIG_SECURE_SIGNED_ON_BOOT, and with anti-rollback the re-check of the secure version
 * after loading (esp_image_format.c, lines 293 to 304). */

esp_err_t bootloader_load_image(const esp_partition_pos_t *part, esp_image_metadata_t *data)
{
    int k = slot_at(part->offset, part->size);
    if (k < 0) {
        unreachable("bootloader_load_image outside the OTA slots");
    }
    memset(data, 0, sizeof *data);
    data->start_addr = part->offset;
    if (!image_complete(k)) {
        return ESP_ERR_IMAGE_INVALID;
    }
#ifdef CONFIG_SECURE_SIGNED_ON_BOOT
    if (!image_signed(k)) {
        return ESP_ERR_IMAGE_INVALID;
    }
#endif
#ifdef CONFIG_BOOTLOADER_APP_ANTI_ROLLBACK
    esp_app_desc_t d;
    image_desc(k, &d);
    data->secure_version = d.secure_version;
    if (!esp_efuse_check_secure_version(data->secure_version)) {
        return ESP_FAIL;
    }
#endif
    /* The factory image is stored one index past the OTA slots. Report its boot as the factory
     * index -1, as the model does, not as its storage index. */
    shim_loaded_slot = (SHIM_FACTORY && k == SHIM_FACTORY_SLOT) ? -1 : k;
    return ESP_OK;
}

esp_err_t esp_image_verify(esp_image_load_mode_t mode, const esp_partition_pos_t *part, esp_image_metadata_t *data)
{
    (void)mode;
    int k = slot_at(part->offset, part->size);
    if (k < 0) {
        unreachable("esp_image_verify outside the OTA slots");
    }
    memset(data, 0, sizeof *data);
    data->start_addr = part->offset;
    if (!image_complete(k)) {
        return ESP_ERR_IMAGE_INVALID;
    }
#ifdef CONFIG_SECURE_SIGNED_ON_UPDATE
    if (!image_signed(k)) {
        return ESP_ERR_IMAGE_INVALID;
    }
#endif
    return ESP_OK;
}

/* The bootloader hands over to the app after this call (bootloader_utility.c, load_image). */
void bootloader_random_disable(void)
{
    stop(SHIM_EXIT_START);
}

#ifdef CONFIG_SECURE_BOOT_V2_ENABLED
/* Secure boot is already enabled on the modelled device, so this returns at once. */
esp_err_t esp_secure_boot_v2_permanently_enable(const esp_image_metadata_t *image_data)
{
    (void)image_data;
    return ESP_OK;
}
#endif

void bootloader_console_deinit(void)
{
}

void esp_rom_delay_us(uint32_t us)
{
    (void)us;
}

void esp_rom_software_reset_system(void)
{
    stop(SHIM_EXIT_RESET);
}

void esp_restart(void)
{
    stop(SHIM_EXIT_RESTART);
}

/* The eFuse field SECURE_VERSION ---------------------------------------------------------- */

static bool is_secure_version(const esp_efuse_desc_t *field[])
{
    return field == ESP_EFUSE_SECURE_VERSION;
}

int esp_efuse_get_field_size(const esp_efuse_desc_t *field[])
{
    if (!is_secure_version(field)) {
        UNREACHABLE();
    }
    return (int)SHIM_SECVER_BITS;
}

esp_err_t esp_efuse_read_field_blob(const esp_efuse_desc_t *field[], void *dst, size_t dst_size_bits)
{
    if (!is_secure_version(field) || dst_size_bits > 32) {
        UNREACHABLE();
    }
    uint32_t mask = dst_size_bits == 32 ? UINT32_MAX : (uint32_t)((1ull << dst_size_bits) - 1);
    uint32_t v = shim_dev->efuse_secver & mask;
    memcpy(dst, &v, (dst_size_bits + 7) / 8);
    return ESP_OK;
}

esp_err_t esp_efuse_write_field_blob(const esp_efuse_desc_t *field[], const void *src, size_t src_size_bits)
{
    if (!is_secure_version(field) || src_size_bits > 32) {
        UNREACHABLE();
    }
    begin_op();
    uint32_t mask = src_size_bits == 32 ? UINT32_MAX : (uint32_t)((1ull << src_size_bits) - 1);
    uint32_t bits = 0;
    memcpy(&bits, src, (src_size_bits + 7) / 8);
    bits &= mask;
    if (bits & shim_dev->efuse_secver) {
        anomaly = true; /* upstream promises never to program a bit twice */
    }
    if (!(shim_faults & SHIM_FAULT_LOST_BURN)) {
        shim_dev->efuse_secver |= bits;
    }
    log_op("Burn %u", shim_chip());
    return ESP_OK;
}

esp_efuse_coding_scheme_t esp_efuse_get_coding_scheme(esp_efuse_block_t blk)
{
    (void)blk;
    return EFUSE_CODING_SCHEME_NONE;
}

void esp_efuse_utility_reset(void)
{
}

bool efuse_hal_flash_encryption_enabled(void)
{
    return false; /* flash encryption is outside the model */
}

bool efuse_ll_get_secure_boot_v2_en(void)
{
    return OTA_S != 0;
}

/* The partition table ------------------------------------------------------------------ */

static bool matches(const esp_partition_t *p, esp_partition_type_t type, esp_partition_subtype_t subtype,
                    const char *label)
{
    return (type == ESP_PARTITION_TYPE_ANY || p->type == type)
        && (subtype == ESP_PARTITION_SUBTYPE_ANY || p->subtype == subtype)
        && (label == NULL || strcmp(label, p->label) == 0);
}

struct esp_partition_iterator_opaque_ {
    esp_partition_type_t type;
    esp_partition_subtype_t subtype;
    const char *label;
    int next;
    const esp_partition_t *cur;
};

static esp_partition_iterator_t advance(esp_partition_iterator_t it)
{
    for (; it->next < 3; it->next++) {
        const esp_partition_t *p = &partitions[it->next];
        if (matches(p, it->type, it->subtype, it->label)) {
            it->cur = p;
            it->next++;
            return it;
        }
    }
    free(it);
    return NULL;
}

esp_partition_iterator_t esp_partition_find(esp_partition_type_t type, esp_partition_subtype_t subtype,
                                            const char *label)
{
    esp_partition_iterator_t it = calloc(1, sizeof *it);
    if (it == NULL) {
        exit(2);
    }
    it->type = type;
    it->subtype = subtype;
    it->label = label;
    return advance(it);
}

esp_partition_iterator_t esp_partition_next(esp_partition_iterator_t it)
{
    return advance(it);
}

const esp_partition_t *esp_partition_get(esp_partition_iterator_t it)
{
    return it->cur;
}

void esp_partition_iterator_release(esp_partition_iterator_t it)
{
    free(it);
}

const esp_partition_t *esp_partition_find_first(esp_partition_type_t type, esp_partition_subtype_t subtype,
                                                const char *label)
{
    for (int j = 0; j < 3; j++) {
        if (matches(&partitions[j], type, subtype, label)) {
            return &partitions[j];
        }
    }
    return NULL;
}

const esp_partition_t *esp_partition_verify(const esp_partition_t *partition)
{
    for (int j = 0; j < 3; j++) {
        const esp_partition_t *p = &partitions[j];
        if (partition->address == p->address && partition->size == p->size && partition->type == p->type
            && partition->subtype == p->subtype) {
            return p;
        }
    }
    return NULL;
}

static uint32_t part_addr(const esp_partition_t *p, size_t offset, size_t size)
{
    if (offset > p->size || size > p->size - offset) {
        unreachable("partition access out of range");
    }
    return p->address + (uint32_t)offset;
}

esp_err_t esp_partition_read(const esp_partition_t *partition, size_t src_offset, void *dst, size_t size)
{
    memcpy(dst, flash_ptr(part_addr(partition, src_offset, size), (uint32_t)size), size);
    return ESP_OK;
}

esp_err_t esp_partition_write(const esp_partition_t *partition, size_t dst_offset, const void *src, size_t size)
{
    flash_program(part_addr(partition, dst_offset, size), src, (uint32_t)size);
    return ESP_OK;
}

esp_err_t esp_partition_erase_range(const esp_partition_t *partition, size_t offset, size_t size)
{
    if (offset % SHIM_SECTOR != 0 || size % SHIM_SECTOR != 0) {
        return ESP_ERR_INVALID_SIZE;
    }
    flash_erase(part_addr(partition, offset, size), (uint32_t)size);
    return ESP_OK;
}

esp_err_t esp_partition_mmap(const esp_partition_t *partition, size_t offset, size_t size,
                             esp_partition_mmap_flag_t flags, const void **out_ptr,
                             esp_partition_mmap_handle_t *out_handle)
{
    (void)flags;
    *out_ptr = bootloader_mmap(part_addr(partition, offset, size), (uint32_t)size);
    *out_handle = 1;
    return ESP_OK;
}

void esp_partition_munmap(esp_partition_mmap_handle_t handle)
{
    (void)handle;
}

/* The running app. esp_ota_get_running_partition asks where its own code lies in flash. */
size_t spi_flash_cache2phys(const void *cached)
{
    (void)cached;
    if (shim_running_slot < 0) {
        unreachable("running partition asked outside an app step");
    }
    return SHIM_SLOT_ADDR(shim_running_slot) + 0x100u;
}

const esp_app_desc_t *esp_app_get_description(void)
{
    static esp_app_desc_t d;
    if (shim_running_slot < 0 || !image_desc(shim_running_slot, &d)) {
        UNREACHABLE();
    }
    return &d;
}

/* Outside the modelled path ------------------------------------------------------------ */

void bootloader_ana_clock_glitch_reset_config(bool enable)
{
    (void)enable;
    UNREACHABLE();
}

bootloader_sha256_handle_t bootloader_sha256_start(void)
{
    UNREACHABLE();
}

void bootloader_sha256_data(bootloader_sha256_handle_t handle, const void *data, size_t data_len)
{
    (void)handle;
    (void)data;
    (void)data_len;
    UNREACHABLE();
}

void bootloader_sha256_finish(bootloader_sha256_handle_t handle, uint8_t *digest)
{
    (void)handle;
    (void)digest;
    UNREACHABLE();
}

void cache_hal_disable(uint32_t level, cache_type_t type)
{
    (void)level;
    (void)type;
    UNREACHABLE();
}

void cache_hal_enable(uint32_t level, cache_type_t type)
{
    (void)level;
    (void)type;
    UNREACHABLE();
}

cache_bus_mask_t cache_ll_l1_get_bus(uint32_t cache_id, uint32_t vaddr_start, uint32_t len)
{
    (void)cache_id;
    (void)vaddr_start;
    (void)len;
    UNREACHABLE();
}

void cache_ll_l1_enable_bus(uint32_t cache_id, cache_bus_mask_t mask)
{
    (void)cache_id;
    (void)mask;
    UNREACHABLE();
}

void mmu_hal_unmap_all(void)
{
    UNREACHABLE();
}

void mmu_hal_map_region(uint32_t mmu_id, mmu_target_t mem_type, uint32_t vaddr, uint32_t paddr, uint32_t len,
                        uint32_t *out_len)
{
    (void)mmu_id;
    (void)mem_type;
    (void)vaddr;
    (void)paddr;
    (void)len;
    (void)out_len;
    UNREACHABLE();
}

uint32_t efuse_hal_chip_revision(void)
{
    UNREACHABLE();
}

uint32_t efuse_hal_blk_version(void)
{
    UNREACHABLE();
}

bool efuse_hal_get_disable_wafer_version_major(void)
{
    UNREACHABLE();
}

bool efuse_hal_get_disable_blk_version_major(void)
{
    UNREACHABLE();
}

void esp_image_bootloader_offset_set(const uint32_t offset)
{
    (void)offset;
    UNREACHABLE();
}

esp_err_t esp_flash_set_dangerous_write_protection(esp_flash_t *chip, const bool protect)
{
    (void)chip;
    (void)protect;
    UNREACHABLE();
}

esp_err_t esp_partition_copy(const esp_partition_t *dest_part, uint32_t dest_offset,
                             const esp_partition_t *src_part, uint32_t src_offset, size_t size)
{
    (void)dest_part;
    (void)dest_offset;
    (void)src_part;
    (void)src_offset;
    (void)size;
    UNREACHABLE();
}

esp_err_t esp_partition_table_verify(const esp_partition_info_t *partition_table, bool log_errors,
                                     int *num_partitions)
{
    (void)partition_table;
    (void)log_errors;
    (void)num_partitions;
    UNREACHABLE();
}
