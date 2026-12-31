#include "window.h"

// Only a Mac has these so far.
bool bloodcode_window_watch(void) { return true; }
int32_t bloodcode_window_fd(void) { return -1; }
uint32_t bloodcode_window_next(float *x, float *y, uint64_t *len) { (void)x, (void)y, (void)len; return BLOODCODE_NOTHING; }
void bloodcode_window_take(uint8_t *into, size_t room) { (void)into, (void)room; }
void bloodcode_window_open(void) {}
bool bloodcode_window_choosing(void) { return false; }
bool bloodcode_window_name(const uint8_t *path, size_t path_len) { (void)path, (void)path_len; return false; }
void bloodcode_option_keys(const uint8_t *keys, size_t len) { (void)keys, (void)len; }
bool bloodcode_menu_set(const uint8_t *text, size_t len) { (void)text, (void)len; return true; }
void bloodcode_menu_mark(const uint8_t *marks, size_t len) { (void)marks, (void)len; }
bool bloodcode_trash(const uint8_t *path, size_t path_len) { (void)path, (void)path_len; return false; }
size_t bloodcode_clip_picture(void) { return 0; }
void bloodcode_clip_take(uint8_t *into, size_t room) { (void)into, (void)room; }
