#import <Foundation/Foundation.h>
#import <Security/Security.h>
#include "keychain.h"

static NSString *text_of(const uint8_t *bytes, size_t len) {
    return [[NSString alloc] initWithBytes:bytes length:len encoding:NSUTF8StringEncoding] ?: @"";
}

static NSMutableDictionary *entry(const uint8_t *place, size_t place_len) {
    return [@{(id)kSecClass : (id)kSecClassGenericPassword, (id)kSecAttrService : text_of(place, place_len)} mutableCopy];
}

static int32_t answer(OSStatus status) { return status == errSecItemNotFound ? BLOODCODE_KEYCHAIN_NOTHING : status; }

static void give(NSData *data, uint8_t *into, size_t room, uint64_t *len) {
    *len = data.length;
    if (data.length && data.length <= room) [data getBytes:into length:data.length];
}

int32_t bloodcode_keychain_get(const uint8_t *place, size_t place_len, const uint8_t *key, size_t key_len, uint8_t *into, size_t room, uint64_t *len) {
    NSMutableDictionary *which = entry(place, place_len);
    which[(id)kSecAttrAccount] = text_of(key, key_len);
    which[(id)kSecReturnData] = @YES;
    CFTypeRef found = NULL;
    OSStatus status = SecItemCopyMatching((__bridge CFDictionaryRef)which, &found);
    *len = 0;
    if (status == errSecSuccess) give((__bridge_transfer NSData *)found, into, room, len);
    return answer(status);
}

int32_t bloodcode_keychain_set(const uint8_t *place, size_t place_len, const uint8_t *key, size_t key_len, const uint8_t *value, size_t value_len) {
    NSMutableDictionary *which = entry(place, place_len);
    which[(id)kSecAttrAccount] = text_of(key, key_len);
    NSDictionary *what = @{(id)kSecValueData : [NSData dataWithBytes:value length:value_len]};
    OSStatus status = SecItemUpdate((__bridge CFDictionaryRef)which, (__bridge CFDictionaryRef)what);
    if (status != errSecItemNotFound) return status;
    [which addEntriesFromDictionary:what];
    return SecItemAdd((__bridge CFDictionaryRef)which, NULL);
}

int32_t bloodcode_keychain_drop(const uint8_t *place, size_t place_len, const uint8_t *key, size_t key_len) {
    NSMutableDictionary *which = entry(place, place_len);
    which[(id)kSecAttrAccount] = text_of(key, key_len);
    return answer(SecItemDelete((__bridge CFDictionaryRef)which));
}

int32_t bloodcode_keychain_keys(const uint8_t *place, size_t place_len, uint8_t *into, size_t room, uint64_t *len) {
    NSMutableDictionary *which = entry(place, place_len);
    which[(id)kSecMatchLimit] = (id)kSecMatchLimitAll;
    which[(id)kSecReturnAttributes] = @YES;
    CFTypeRef found = NULL;
    OSStatus status = SecItemCopyMatching((__bridge CFDictionaryRef)which, &found);
    *len = 0;
    if (status != errSecSuccess) return answer(status);
    NSMutableData *all = [NSMutableData new];
    for (NSDictionary *one in (__bridge_transfer NSArray *)found) {
        NSString *key = one[(id)kSecAttrAccount];
        if (![key isKindOfClass:NSString.class]) continue;
        [all appendData:[key dataUsingEncoding:NSUTF8StringEncoding]];
        [all appendBytes:"" length:1];
    }
    give(all, into, room, len);
    return 0;
}
