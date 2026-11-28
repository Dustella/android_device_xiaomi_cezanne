// SPDX-License-Identifier: Apache-2.0

// Give the header's inline function a private name so we can export its old ABI.
#define CBS_init boringssl_inline_CBS_init
#include <openssl/bytestring.h>
#undef CBS_init

#include <stddef.h>

_Static_assert(offsetof(CBS, data) == 0 && offsetof(CBS, len) == sizeof(void *) &&
               sizeof(CBS) == sizeof(void *) + sizeof(size_t), "legacy CBS layout");

void CBS_init(CBS *cbs, const uint8_t *data, size_t len) {
    boringssl_inline_CBS_init(cbs, data, len);
}
