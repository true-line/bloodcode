#include <stddef.h>
#include <stdint.h>

// Each answers 0, or the system's error. A `place` is the name that the keychain shows for the entry.
// Text comes back in `into` when it fits, and `len` says how long it is.
enum { BLOODCODE_KEYCHAIN_NOTHING = 1, BLOODCODE_KEYCHAIN_UNSUPPORTED = 2 };
int32_t bloodcode_keychain_get(const uint8_t *place, size_t place_len, const uint8_t *key, size_t key_len, uint8_t *into, size_t room, uint64_t *len);
int32_t bloodcode_keychain_set(const uint8_t *place, size_t place_len, const uint8_t *key, size_t key_len, const uint8_t *value, size_t value_len);
int32_t bloodcode_keychain_drop(const uint8_t *place, size_t place_len, const uint8_t *key, size_t key_len);
// The keys at a place, each with a zero after it.
int32_t bloodcode_keychain_keys(const uint8_t *place, size_t place_len, uint8_t *into, size_t room, uint64_t *len);
