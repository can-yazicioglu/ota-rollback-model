/* Host shim for the conformance check (docs/model.md, section on conformance).
 *
 * The shim stands in for the flash chip, the eFuse field that holds the secure version,
 * the partition table and the image loader. Upstream ESP-IDF code is compiled unchanged
 * against it. Every flash erase, flash program and eFuse write is recorded as one
 * operation of the model (docs/model.md, section 4), so that the harness can compare
 * the operations the C code performs with the operations the explorer predicts.
 */
#pragma once

#include <setjmp.h>
#include <stdbool.h>
#include <stdint.h>

/* The number of OTA app partitions, and whether a factory partition is present. Set at build time
 * by conformance/build.sh (-DSHIM_SLOTS, -DSHIM_FACTORY). The default is the two-slot layout. The
 * factory partition is stored one index past the OTA slots, at SHIM_SLOT_ADDR(SHIM_SLOTS). */
#ifndef SHIM_SLOTS
#define SHIM_SLOTS 2
#endif
#ifndef SHIM_FACTORY
#define SHIM_FACTORY 0
#endif
#define SHIM_MAX_SLOTS 3
#define SHIM_NPART (SHIM_SLOTS + SHIM_FACTORY)  /* OTA slots plus the factory, each with its own storage */
#define SHIM_FACTORY_SLOT SHIM_SLOTS            /* the storage index of the factory image */

#define SHIM_SECTOR 0x1000u
#define SHIM_OTADATA_ADDR 0xD000u
#define SHIM_OTADATA_SIZE (2u * SHIM_SECTOR)
#define SHIM_SLOT_SIZE (2u * SHIM_SECTOR)
#define SHIM_SLOT_ADDR(k) (0x10000u + 0x10000u * (uint32_t)(k))
#define SHIM_FACTORY_ADDR SHIM_SLOT_ADDR(SHIM_FACTORY_SLOT)

/* Layout of an image inside its slot. The real loader checks a hash and a signature over the
 * whole image. The shim checks two marker words instead: one written with the first sector of
 * the image (the signature, present only for signed images) and one written with the second
 * sector (present once the image is complete). */
#define SHIM_DESC_OFFSET 0x20u
#define SHIM_SIG_OFFSET 0x800u
#define SHIM_BODY_OFFSET SHIM_SECTOR
#define SHIM_SIG_MARK 0x5A5A0051u
#define SHIM_BODY_MARK 0x5A5A00B0u

#define SHIM_SECVER_BITS 16u

typedef struct {
    uint8_t otadata[SHIM_OTADATA_SIZE];
    uint8_t slot[SHIM_MAX_SLOTS][SHIM_SLOT_SIZE]; /* OTA slots 0..SHIM_SLOTS-1, then the factory image */
    uint32_t efuse_secver; /* the SECURE_VERSION eFuse field, one bit per version */
} shim_device_t;

enum shim_exit {
    SHIM_EXIT_NONE,
    SHIM_EXIT_START,       /* the bootloader hands over to the loaded app */
    SHIM_EXIT_RESET,       /* the bootloader resets the chip (no bootable app) */
    SHIM_EXIT_RESTART,     /* the app calls esp_restart */
    SHIM_EXIT_POWERLOSS,   /* the harness cuts the power before an operation */
    SHIM_EXIT_UNREACHABLE, /* the code called a function outside the modelled path */
};

/* Planted faults in the shim (scripts/planted_faults.py), chosen with SHIM_FAULT=name. */
enum {
    SHIM_FAULT_IGNORE_SIGNATURE = 1u << 0, /* the loader accepts unsigned images */
    SHIM_FAULT_LOST_BURN = 1u << 1,        /* eFuse writes have no effect */
    SHIM_FAULT_SKIP_BODY = 1u << 2,        /* the loader accepts images whose second sector is missing */
    SHIM_FAULT_STALE_READ = 1u << 3,       /* a mapped read of the OTA data shows the first sector twice */
};

extern shim_device_t *shim_dev;
extern jmp_buf shim_jmp;
extern volatile enum shim_exit shim_exit_reason;
extern const char *volatile shim_unreachable_name;
extern volatile int shim_loaded_slot;
extern int shim_running_slot;
extern int shim_cut_at;
extern int shim_op_count;
extern unsigned shim_faults;

void shim_init(void);
void shim_begin_step(int cut_at);
const char *shim_ops(void);
bool shim_anomaly(void);

/* Encoding of model states into flash bytes, with a choice of representative values. */
typedef struct {
    uint32_t seq_offset; /* even, added to every sequence number of a valid entry */
    uint32_t undef_value; /* the state value used for UNDEF */
    uint32_t bad_seq;     /* the sequence number of a bad-CRC entry */
    uint32_t bad_crc_xor; /* non-zero, applied to the CRC of a bad-CRC entry */
    uint32_t erased_crc;  /* the CRC field of an entry whose sequence number is erased */
    uint8_t label_byte;   /* filler for seq_label */
} shim_variant_t;

extern const shim_variant_t shim_variants[];
extern const int shim_variant_count;

void shim_clear_flash(void);
void shim_put_entry(int i, char kind, uint32_t seq, int st, const shim_variant_t *var);
void shim_put_image(int k, uint32_t version, bool sig, bool complete);
void shim_image_bytes(uint8_t *head, uint8_t *rest, uint32_t version, bool sig);
void shim_set_chip(uint32_t version);
uint32_t shim_chip(void);
