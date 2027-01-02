#include "web.h"

// Only a Mac has these so far.
bool bloodcode_web_open(uint32_t id) { (void)id; return false; }
void bloodcode_web_rules(uint32_t id, bool scripts, bool steps, const uint8_t *roots, size_t n) { (void)id, (void)scripts, (void)steps, (void)roots, (void)n; }
void bloodcode_web_page(uint32_t id, const uint8_t *script, size_t n, const uint8_t *html, size_t m) { (void)id, (void)script, (void)n, (void)html, (void)m; }
void bloodcode_web_run(uint32_t id, const uint8_t *script, size_t n) { (void)id, (void)script, (void)n; }
void bloodcode_web_place(uint32_t id, int64_t window, float x, float y, float w, float h, bool shown) { (void)id, (void)window, (void)x, (void)y, (void)w, (void)h, (void)shown; }
void bloodcode_web_focus(uint32_t id, bool on) { (void)id, (void)on; }
void bloodcode_web_close(uint32_t id) { (void)id; }
int32_t bloodcode_web_fd(void) { return -1; }
uint32_t bloodcode_web_next(uint32_t *id, uint64_t *len) { (void)id, (void)len; return BLOODCODE_WEB_NOTHING; }
void bloodcode_web_take(uint8_t *into, size_t room) { (void)into, (void)room; }
