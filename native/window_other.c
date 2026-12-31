#include "window.h"

// Only a Mac has these so far.
bool bloodcode_window_watch(void) { return true; }
int32_t bloodcode_window_fd(void) { return -1; }
uint32_t bloodcode_window_next(float *x, float *y, uint64_t *len) { (void)x, (void)y, (void)len; return BLOODCODE_NOTHING; }
void bloodcode_window_take(uint8_t *into, size_t room) { (void)into, (void)room; }
void bloodcode_window_open(void) {}
