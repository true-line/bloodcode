#include "treewatch.h"

int32_t bloodcode_treewatch_start(const uint8_t *path, size_t len, uint64_t *watch) {
    (void)path, (void)len, (void)watch;
    return -1;
}
size_t bloodcode_treewatch_read(uint64_t watch, uint8_t *into, size_t room) {
    (void)watch, (void)into, (void)room;
    return 0;
}
void bloodcode_treewatch_stop(uint64_t watch) { (void)watch; }
