#include "keychain.h"

int32_t bloodcode_keychain_get(const uint8_t *place, size_t a, const uint8_t *key, size_t b, uint8_t *into, size_t room, uint64_t *len) {
    (void)place, (void)a, (void)key, (void)b, (void)into, (void)room, (void)len;
    return BLOODCODE_KEYCHAIN_UNSUPPORTED;
}
int32_t bloodcode_keychain_set(const uint8_t *place, size_t a, const uint8_t *key, size_t b, const uint8_t *value, size_t c) {
    (void)place, (void)a, (void)key, (void)b, (void)value, (void)c;
    return BLOODCODE_KEYCHAIN_UNSUPPORTED;
}
int32_t bloodcode_keychain_drop(const uint8_t *place, size_t a, const uint8_t *key, size_t b) {
    (void)place, (void)a, (void)key, (void)b;
    return BLOODCODE_KEYCHAIN_UNSUPPORTED;
}
int32_t bloodcode_keychain_keys(const uint8_t *place, size_t a, uint8_t *into, size_t room, uint64_t *len) {
    (void)place, (void)a, (void)into, (void)room, (void)len;
    return BLOODCODE_KEYCHAIN_UNSUPPORTED;
}
