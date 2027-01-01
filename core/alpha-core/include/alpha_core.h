#ifndef ALPHA_CORE_H
#define ALPHA_CORE_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

const char *alpha_core_version(void);

/*
 * Processes UTF-8 input into a caller-owned output buffer.
 * Returns required output bytes (excluding NUL), or 0 for invalid input.
 * If capacity is too small, no output is written and the required size is returned.
 */
size_t alpha_core_process(
    const uint8_t *input,
    size_t input_len,
    uint8_t *output,
    size_t output_capacity
);

#ifdef __cplusplus
}
#endif

#endif
