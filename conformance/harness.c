/* Conformance harness: runs one modelled step of upstream ESP-IDF code per input line.
 *
 * Case mode (default) reads lines of the form
 *
 *     <id> <action> <chip> <img0> <img1> <od0> <od1> <variant>
 *
 * sets up the simulated device, runs the action and prints
 *
 *     <id> <operations> <outcome> <chip after>
 *
 * Actions are boot, state, confirm, reject, update<v> and switch. An image
 * is "-" (no readable app description) or "<version>.<signed>.<complete>". An OTA data entry is
 * "E.<st>", "B.<st>" or "V.<seq>.<st>", with st from 0 to 4 or 5 for every other value.
 * The running slot of app actions is fixed for the whole process (--running k), because
 * esp_ota_get_running_partition keeps its answer in a static variable.
 *
 * Replay mode (--replay) runs a trace on one persistent device. Each boot starts a new
 * process, so that every static variable of the app starts afresh as after a reset.
 * See scripts/conformance.py for both formats.
 */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

#include "shim.h"

#include "sdkconfig.h"
#include "bootloader_config.h"
#include "bootloader_utility.h"
#include "esp_app_desc.h"
#include "esp_flash_partitions.h"
#include "esp_ota_ops.h"
#include "esp_rom_crc.h"
#include "esp_system.h"

#define MAX_STEPS 64

typedef struct {
    int present;
    unsigned v, sig, complete;
} image_t;

typedef struct {
    char kind;
    unsigned seq;
    int st;
} entry_t;

static int parse_image(const char *tok, image_t *im)
{
    memset(im, 0, sizeof *im);
    if (strcmp(tok, "-") == 0) {
        return 0;
    }
    im->present = 1;
    return sscanf(tok, "%u.%u.%u", &im->v, &im->sig, &im->complete) == 3 ? 0 : -1;
}

static int parse_entry(const char *tok, entry_t *e)
{
    memset(e, 0, sizeof *e);
    e->kind = tok[0];
    if (e->kind == 'V') {
        return sscanf(tok, "V.%u.%d", &e->seq, &e->st) == 2 ? 0 : -1;
    }
    if (e->kind == 'E' || e->kind == 'B') {
        return sscanf(tok + 1, ".%d", &e->st) == 1 ? 0 : -1;
    }
    return -1;
}

static void put_device(unsigned chip, const image_t im[SHIM_SLOTS], const entry_t od[2], const shim_variant_t *var)
{
    shim_clear_flash();
    for (int k = 0; k < SHIM_SLOTS; k++) {
        if (im[k].present) {
            shim_put_image(k, im[k].v, im[k].sig, im[k].complete);
        }
    }
#if SHIM_FACTORY
    shim_put_image(SHIM_FACTORY_SLOT, 0, true, true);  /* a fixed signed and loadable factory image */
#endif
    for (int i = 0; i < 2; i++) {
        shim_put_entry(i, od[i].kind, od[i].seq, od[i].st, var);
    }
    shim_set_chip(chip);
}

static void boot(void)
{
    bootloader_state_t bs;
    memset(&bs, 0, sizeof bs);
    bs.ota_info.offset = SHIM_OTADATA_ADDR;
    bs.ota_info.size = SHIM_OTADATA_SIZE;
    bs.app_count = SHIM_SLOTS;
    for (int k = 0; k < SHIM_SLOTS; k++) {
        bs.ota[k].offset = SHIM_SLOT_ADDR(k);
        bs.ota[k].size = SHIM_SLOT_SIZE;
    }
#if SHIM_FACTORY
    bs.factory.offset = SHIM_FACTORY_ADDR;
    bs.factory.size = SHIM_SLOT_SIZE;
#endif
    /* as call_start_cpu0 and selected_boot_partition in bootloader_start.c */
    int index = bootloader_utility_get_selected_boot_partition(&bs);
    if (index == INVALID_INDEX) {
        bootloader_reset();
    }
    bootloader_utility_load_boot_image(&bs, index);
}

static const esp_partition_t *other_slot(void)
{
    return esp_ota_get_next_update_partition(NULL);
}

static volatile esp_ota_handle_t open_handle;

static esp_err_t update(unsigned version)
{
    static uint8_t head[SHIM_SECTOR], rest[SHIM_SECTOR];
    const esp_partition_t *target = other_slot();
    esp_ota_handle_t h = 0;
    esp_err_t err = esp_ota_begin(target, OTA_SIZE_UNKNOWN, &h);
    if (err != ESP_OK) {
        return err;
    }
    open_handle = h;
    /* the image as it arrives over the network: first sector with the app description and
       the signature, then the second sector that completes it */
    shim_image_bytes(head, rest, version, true);
    err = esp_ota_write(h, head, sizeof head);
    if (err == ESP_OK) {
        err = esp_ota_write(h, rest, sizeof rest);
    }
    if (err != ESP_OK) {
        esp_ota_abort(h);
        open_handle = 0;
        return err;
    }
    open_handle = 0;
    err = esp_ota_end(h);
    if (err != ESP_OK) {
        return err;
    }
    err = esp_ota_set_boot_partition(target);
    if (err == ESP_OK) {
        esp_restart();
    }
    return err;
}

static const char *state_class(esp_ota_img_states_t st)
{
    switch ((uint32_t)st) {
    case ESP_OTA_IMG_NEW: return "NEW";
    case ESP_OTA_IMG_PENDING_VERIFY: return "PENDING";
    case ESP_OTA_IMG_VALID: return "VALID";
    case ESP_OTA_IMG_INVALID: return "INVALID";
    case ESP_OTA_IMG_ABORTED: return "ABORTED";
    default: return "UNDEF";
    }
}

/* Runs one action. Returns the outcome text in out. */
static void run_action(const char *action, int cut, char *out, size_t outlen)
{
    static volatile esp_err_t err;
    static char state_text[32];
    err = ESP_OK;
    state_text[0] = '\0';
    shim_begin_step(cut);
    if (setjmp(shim_jmp) == 0) {
        if (strcmp(action, "boot") == 0) {
            boot();
            snprintf(out, outlen, "returned");
            return;
        } else if (strcmp(action, "state") == 0) {
            esp_ota_img_states_t st;
            if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &st) == ESP_OK) {
                snprintf(state_text, sizeof state_text, "state:%s", state_class(st));
            } else {
                snprintf(state_text, sizeof state_text, "state:none");
            }
        } else if (strcmp(action, "confirm") == 0) {
            err = esp_ota_mark_app_valid_cancel_rollback();
        } else if (strcmp(action, "reject") == 0) {
            err = esp_ota_mark_app_invalid_rollback_and_reboot();
        } else if (strncmp(action, "update", 6) == 0) {
            err = update((unsigned)atoi(action + 6));
        } else if (strcmp(action, "switch") == 0) {
            const esp_partition_t *target = other_slot();
            err = esp_ota_set_boot_partition(target);
            if (err == ESP_OK) {
                esp_restart();
            }
        } else {
            fprintf(stderr, "unknown action %s\n", action);
            exit(2);
        }
        if (state_text[0] != '\0') {
            snprintf(out, outlen, "%s", state_text);
        } else {
            snprintf(out, outlen, "stay:%d", (int)err);
        }
        return;
    }
    if (open_handle != 0) {
        /* power lost in the middle of an update: the RAM state of the OTA API is gone */
        esp_ota_abort(open_handle);
        open_handle = 0;
    }
    switch (shim_exit_reason) {
    case SHIM_EXIT_START: snprintf(out, outlen, "run:%d", shim_loaded_slot); break;
    case SHIM_EXIT_RESET: snprintf(out, outlen, "noapp"); break;
    case SHIM_EXIT_RESTART: snprintf(out, outlen, "restart"); break;
    case SHIM_EXIT_POWERLOSS: snprintf(out, outlen, "powerloss"); break;
    case SHIM_EXIT_UNREACHABLE: snprintf(out, outlen, "unreachable:%s", shim_unreachable_name); break;
    default: snprintf(out, outlen, "exit"); break;
    }
}

/* Prints a field with its spaces turned into underscores, so that output lines split on spaces. */
static void put_field(const char *text)
{
    putchar(' ');
    for (const char *c = text; *c != '\0'; c++) {
        putchar(*c == ' ' ? '_' : *c);
    }
}

static void print_device(void)
{
    printf(" chip=%u", shim_chip());
    for (int k = 0; k < 2; k++) {
        esp_app_desc_t d;
        const uint8_t *p = shim_dev->slot[k];
        memcpy(&d, p + SHIM_DESC_OFFSET, sizeof d);
        if (p[0] != 0xE9 || d.magic_word != ESP_APP_DESC_MAGIC_WORD) {
            printf(" img%d=-", k);
        } else {
            uint32_t sig, body;
            memcpy(&sig, p + SHIM_SIG_OFFSET, 4);
            memcpy(&body, p + SHIM_BODY_OFFSET, 4);
            printf(" img%d=%u.%d.%d", k, (unsigned)d.secure_version, sig == SHIM_SIG_MARK, body == SHIM_BODY_MARK);
        }
    }
    for (int i = 0; i < 2; i++) {
        esp_ota_select_entry_t e;
        memcpy(&e, shim_dev->otadata + (uint32_t)i * SHIM_SECTOR, sizeof e);
        int st = e.ota_state <= 4 ? (int)e.ota_state : 5;
        if (e.ota_seq == UINT32_MAX) {
            printf(" od%d=E.%d", i, st);
        } else if (e.crc == esp_rom_crc32_le(UINT32_MAX, (const uint8_t *)&e.ota_seq, 4)) {
            printf(" od%d=V.%u.%d", i, (unsigned)e.ota_seq, st);
        } else {
            printf(" od%d=B.%d", i, st);
        }
    }
}

/* A case line is: <id> <action> <chip> <img 0..SHIM_SLOTS-1> <od0> <od1> <variant>. It is read
 * token by token so that the number of image fields follows the slot count of this build. */
static int case_mode(void)
{
    char line[512];
    while (fgets(line, sizeof line, stdin) != NULL) {
        char *tok = strtok(line, " \t\n");
        char *id = tok;
        char *action = strtok(NULL, " \t\n");
        char *t_chip = strtok(NULL, " \t\n");
        if (id == NULL || action == NULL || t_chip == NULL) {
            fprintf(stderr, "bad line: %s", line);
            return 2;
        }
        unsigned chip = (unsigned)strtoul(t_chip, NULL, 10);
        image_t im[SHIM_SLOTS];
        for (int k = 0; k < SHIM_SLOTS; k++) {
            char *t = strtok(NULL, " \t\n");
            if (t == NULL || parse_image(t, &im[k])) {
                fprintf(stderr, "bad image field in: %s", action);
                return 2;
            }
        }
        entry_t od[2];
        for (int i = 0; i < 2; i++) {
            char *t = strtok(NULL, " \t\n");
            if (t == NULL || parse_entry(t, &od[i])) {
                fprintf(stderr, "bad entry field\n");
                return 2;
            }
        }
        char *t_var = strtok(NULL, " \t\n");
        int variant = t_var != NULL ? atoi(t_var) : -1;
        if (t_var == NULL || variant < 0 || variant >= shim_variant_count) {
            fprintf(stderr, "bad variant field\n");
            return 2;
        }
        put_device(chip, im, od, &shim_variants[variant]);
        char out[160];
        run_action(action, -1, out, sizeof out);
        printf("%s", id);
        put_field(shim_ops());
        put_field(out);
        printf(" %u%s\n", shim_chip(), shim_anomaly() ? " anomaly" : "");
    }
    return 0;
}

/* Replay mode --------------------------------------------------------------------------- */

typedef struct {
    char action[32];
    int cut;
    char args[4][32];
} step_t;

static step_t steps[MAX_STEPS];
static int nsteps;

static int is_off_outcome(const char *out)
{
    return strcmp(out, "restart") == 0 || strcmp(out, "powerloss") == 0 || strcmp(out, "noapp") == 0
        || strncmp(out, "unreachable", 11) == 0;
}

/* Runs one device life: a boot and the app steps after it, until the device is off.
   Returns the index of the first step it did not run. */
static int run_life(int first)
{
    int i = first;
    char out[160];
    run_action("boot", steps[i].cut, out, sizeof out);
    printf("%d", i);
    put_field(shim_ops());
    put_field(out);
    print_device();
    printf("\n");
    i++;
    if (strncmp(out, "run:", 4) != 0) {
        return i;
    }
    shim_running_slot = atoi(out + 4);
    while (i < nsteps && strcmp(steps[i].action, "boot") != 0 && strcmp(steps[i].action, "write") != 0
           && strcmp(steps[i].action, "corrupt") != 0) {
        run_action(steps[i].action, steps[i].cut, out, sizeof out);
        printf("%d", i);
        put_field(shim_ops());
        put_field(out);
        print_device();
        printf("\n");
        i++;
        if (is_off_outcome(out)) {
            break;
        }
    }
    return i;
}

/* Replay mode is used only in the two-slot builds (the trace tests and the private evidence). The
 * image array is sized to the build's slot count so that put_device never reads past its end. */
static int replay_mode(void)
{
    char line[512];
    image_t im[SHIM_SLOTS];
    entry_t od[2];
    unsigned chip;
    char t_img[2][32], t_od[2][32];
    memset(im, 0, sizeof im);
    if (fgets(line, sizeof line, stdin) == NULL
        || sscanf(line, "init %u %31s %31s %31s %31s", &chip, t_img[0], t_img[1], t_od[0], t_od[1]) != 5
        || parse_image(t_img[0], &im[0]) || parse_image(t_img[1], &im[1]) || parse_entry(t_od[0], &od[0])
        || parse_entry(t_od[1], &od[1])) {
        fprintf(stderr, "replay needs an init line first\n");
        return 2;
    }
    put_device(chip, im, od, &shim_variants[0]);
    while (fgets(line, sizeof line, stdin) != NULL && nsteps < MAX_STEPS) {
        step_t *s = &steps[nsteps];
        memset(s, 0, sizeof *s);
        s->cut = -1;
        int n = sscanf(line, "%31s %31s %31s %31s %31s", s->action, s->args[0], s->args[1], s->args[2], s->args[3]);
        if (n < 1) {
            continue;
        }
        if (n >= 3 && strcmp(s->args[0], "cut") == 0) {
            s->cut = atoi(s->args[1]);
        }
        nsteps++;
    }
    int i = 0;
    while (i < nsteps) {
        step_t *s = &steps[i];
        if (strcmp(s->action, "write") == 0) {
            /* E3: the adversary writes the whole flash */
            if (parse_image(s->args[0], &im[0]) || parse_image(s->args[1], &im[1]) || parse_entry(s->args[2], &od[0])
                || parse_entry(s->args[3], &od[1])) {
                fprintf(stderr, "bad write step\n");
                return 2;
            }
            put_device(shim_chip(), im, od, &shim_variants[0]);
            printf("%d - written", i);
            print_device();
            printf("\n");
            i++;
            continue;
        }
        if (strcmp(s->action, "corrupt") == 0) {
            /* E2: one image stops loading, or loses its app description */
            int k = atoi(s->args[0]);
            uint8_t *p = shim_dev->slot[k];
            if (strcmp(s->args[1], "empty") == 0) {
                memset(p, 0xFF, SHIM_SLOT_SIZE);
            } else {
                memset(p + SHIM_BODY_OFFSET, 0xFF, SHIM_SECTOR);
            }
            printf("%d - corrupted", i);
            print_device();
            printf("\n");
            i++;
            continue;
        }
        if (strcmp(s->action, "boot") != 0) {
            fprintf(stderr, "step %d: app step while the device is off\n", i);
            return 2;
        }
        fflush(stdout);
        pid_t pid = fork();
        if (pid < 0) {
            perror("fork");
            return 2;
        }
        if (pid == 0) {
            int next = run_life(i);
            fflush(stdout);
            _exit(next - i);
        }
        int status;
        while (waitpid(pid, &status, 0) < 0 && errno == EINTR) {
        }
        if (!WIFEXITED(status) || WEXITSTATUS(status) == 0) {
            fprintf(stderr, "device life at step %d failed\n", i);
            return 2;
        }
        i += WEXITSTATUS(status);
    }
    return 0;
}

int main(int argc, char **argv)
{
    int replay = 0;
    for (int a = 1; a < argc; a++) {
        if (strcmp(argv[a], "--running") == 0 && a + 1 < argc) {
            shim_running_slot = atoi(argv[++a]);
        } else if (strcmp(argv[a], "--replay") == 0) {
            replay = 1;
        } else {
            fprintf(stderr, "usage: harness [--running 0|1] [--replay]\n");
            return 2;
        }
    }
    shim_init();
    int rc = replay ? replay_mode() : case_mode();
    fflush(stdout);
    return rc;
}
