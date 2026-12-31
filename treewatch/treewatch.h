#include <stddef.h>
#include <stdint.h>

// Starts to watch a folder and everything below it. Answers a descriptor that can be read when something came, or -1.
// `watch` names it for `stop`. What comes is a row of entries: one byte for what happened, which is
// '+' for a new file, '~' for a changed one, '*' for one that was moved there, which can have replaced another,
// and '-' for one that is gone, then the path and a zero.
int32_t bloodcode_treewatch_start(const uint8_t *path, size_t len, uint64_t *watch);
// Reads what is there without waiting: how many bytes, or 0 when there is nothing.
size_t bloodcode_treewatch_read(uint64_t watch, uint8_t *into, size_t room);
void bloodcode_treewatch_stop(uint64_t watch);
