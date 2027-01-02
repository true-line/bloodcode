#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// Panels made of HTML, over the program's window. Main thread only.

// What `bloodcode_web_next` answers.
enum { BLOODCODE_WEB_NOTHING = 0, BLOODCODE_WEB_SAID = 1, BLOODCODE_WEB_LINK = 2, BLOODCODE_WEB_KEY = 3, BLOODCODE_WEB_ENDED = 4 };

// Makes an empty, hidden panel. False when there is no window yet, or this system has no web view.
bool bloodcode_web_open(uint32_t id);
// Whether the page may run scripts, whether Undo and Redo go to the window in place of the page, and the folders it may load
// files from, each with a zero after it.
void bloodcode_web_rules(uint32_t id, bool scripts, bool steps, const uint8_t *roots, size_t roots_len);
// Shows a new page. `script` runs before anything in it, also when the page itself may run none.
void bloodcode_web_page(uint32_t id, const uint8_t *script, size_t script_len, const uint8_t *html, size_t html_len);
// Runs a script in the page, once the page is there.
void bloodcode_web_run(uint32_t id, const uint8_t *script, size_t script_len);
// Puts the panel at a place that is counted from the window's top left, or hides it. `window` is the system's number of
// the window, or 0 for the one that it is in.
void bloodcode_web_place(uint32_t id, int64_t window, float x, float y, float w, float h, bool shown);
// Gives the panel the keyboard, or gives it back to the window.
void bloodcode_web_focus(uint32_t id, bool on);
void bloodcode_web_close(uint32_t id);

// A descriptor that can be read when there is something new, or -1.
int32_t bloodcode_web_fd(void);
// The kind of the oldest event, the panel it came from, and how long its text is.
uint32_t bloodcode_web_next(uint32_t *id, uint64_t *len);
// Removes that event. Copies its text when it fits.
void bloodcode_web_take(uint8_t *into, size_t room);
