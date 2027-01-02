#include "window.h"

// Only a Mac has these so far.
bool bloodcode_window_watch(uint64_t id) { (void)id; return true; }
bool bloodcode_window_raise(uint64_t id) { (void)id; return false; }
bool bloodcode_window_fill(bool on) { (void)on; return false; }
bool bloodcode_window_full(void) { return false; }
bool bloodcode_window_clear(uint64_t id, bool on) { (void)id, (void)on; return false; }
bool bloodcode_window_clears(void) { return false; }
bool bloodcode_window_left_full(void) { return false; }
bool bloodcode_window_fits(float x, float y, float w, float h) { (void)x, (void)y, (void)w, (void)h; return true; }
int64_t bloodcode_window_number(uint64_t id) { (void)id; return 0; }
bool bloodcode_window_under(uint64_t *id, float *x, float *y) { (void)id, (void)x, (void)y; return false; }
bool bloodcode_window_place(uint64_t id, float *x, float *y) { (void)id, (void)x, (void)y; return false; }
bool bloodcode_window_pointer(float *x, float *y) { (void)x, (void)y; return false; }
int32_t bloodcode_window_fd(void) { return -1; }
uint32_t bloodcode_window_next(uint64_t *window, float *x, float *y, uint64_t *len) { (void)window, (void)x, (void)y, (void)len; return BLOODCODE_NOTHING; }
void bloodcode_window_take(uint8_t *into, size_t room) { (void)into, (void)room; }
void bloodcode_window_open(void) {}
bool bloodcode_window_choosing(void) { return false; }
bool bloodcode_window_name(const uint8_t *path, size_t path_len) { (void)path, (void)path_len; return false; }
void bloodcode_option_keys(const uint8_t *keys, size_t len) { (void)keys, (void)len; }
bool bloodcode_menu_set(const uint8_t *text, size_t len) { (void)text, (void)len; return true; }
void bloodcode_menu_mark(const uint8_t *marks, size_t len) { (void)marks, (void)len; }
uint32_t bloodcode_senses(void) { return 0; }
bool bloodcode_keys_down(void) { return false; }
bool bloodcode_window_front(uint64_t number) { (void)number; return false; }
bool bloodcode_screen_room(float *x, float *y, float *w, float *h) { (void)x, (void)y, (void)w, (void)h; return false; }
void bloodcode_spoken_moved(void) {}
void bloodcode_play(const uint8_t *wav, size_t len, float volume) { (void)wav, (void)len, (void)volume; }
bool bloodcode_trash(const uint8_t *path, size_t path_len) { (void)path, (void)path_len; return false; }
size_t bloodcode_clip_picture(void) { return 0; }
void bloodcode_clip_take(uint8_t *into, size_t room) { (void)into, (void)room; }
bool bloodcode_clip_page(const uint8_t *page, size_t len) { (void)page, (void)len; return false; }
void bloodcode_call(const uint8_t *text, size_t len) { (void)text, (void)len; }
