#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>

// What `bloodcode_window_next` answers.
enum { BLOODCODE_NOTHING = 0, BLOODCODE_OVER = 1, BLOODCODE_LEFT = 2, BLOODCODE_DROPPED = 3, BLOODCODE_CHOSEN = 4, BLOODCODE_AWAY = 5, BLOODCODE_BACK = 6, BLOODCODE_NAMED = 7, BLOODCODE_PICKED = 8, BLOODCODE_SENSES = 9, BLOODCODE_SELECT = 10 };

// Gives the oldest of the program's windows that has no number this one, and asks it for drops. False while there is
// none. Main thread only, as all of these.
bool bloodcode_window_watch(uint64_t id);
// Brings that window to the front of this program's and gives it the keyboard. False when there is none.
bool bloodcode_window_raise(uint64_t id);
// Makes the main window fill the screen, or stop doing so. False when it was so already.
bool bloodcode_window_fill(bool on);
// Whether the main window fills the screen.
bool bloodcode_window_full(void);
// Lets what lies behind a window show where it draws nothing solid, or stops that. False when that can't be done.
bool bloodcode_window_clear(uint64_t id, bool on);
bool bloodcode_window_clears(void);
// Whether it stopped doing so since the last call.
bool bloodcode_window_left_full(void);
// Whether the title bar of a window of this size, with its bottom left there, could be reached on one of the screens.
bool bloodcode_window_fits(float x, float y, float w, float h);
// The system's own number of that window, or 0.
int64_t bloodcode_window_number(uint64_t id);
// The numbered window that the pointer is over, with nothing in between, and where it is from its top left.
bool bloodcode_window_under(uint64_t *id, float *x, float *y);
// Where the bottom left of a window is on the screen, and where the pointer is. Both count from the bottom left.
bool bloodcode_window_place(uint64_t id, float *x, float *y);
bool bloodcode_window_pointer(float *x, float *y);
// A descriptor that can be read when there is something new, or -1.
int32_t bloodcode_window_fd(void);
// The kind of the oldest event, in which window, where it was from the window's top left, and how long its paths are.
uint32_t bloodcode_window_next(uint64_t *window, float *x, float *y, uint64_t *len);
// Removes that event. Copies its paths, each with a zero after it, when they fit.
void bloodcode_window_take(uint8_t *into, size_t room);
// Shows the Open dialog. Its answer comes as an event.
void bloodcode_window_open(void);
// Shows the Save dialog with the folder and the name of `path`. False when there is none, or when a dialog is
// open already. Its answer comes as an event, without a path when it was cancelled.
bool bloodcode_window_name(const uint8_t *path, size_t path_len);
bool bloodcode_window_choosing(void);

// Puts an event without a place in the queue, with one text.
void bloodcode_window_tell(uint32_t kind, const char *text);

// Puts menus in the bar, as `native.menus` describes them. False while there is no bar.
bool bloodcode_menu_set(const uint8_t *text, size_t len);
// A byte for each row: 1 when it can be chosen, and 2 more when it has a tick.
void bloodcode_menu_mark(const uint8_t *marks, size_t len);

// What the person set for all apps: 1 for a screen reader, 2 for less motion, 4 for more contrast, 8 for no meaning in
// colour alone. A change comes as an event.
uint32_t bloodcode_senses(void);
// Tells a screen reader that the caret of the text in use moved.
void bloodcode_spoken_moved(void);

// Plays a WAV file, which is copied. The volume is from 0 to 1.
void bloodcode_play(const uint8_t *wav, size_t len, float volume);
// Shows a notice of the system, and a mark on the icon until the app is in front.
void bloodcode_call(const uint8_t *text, size_t len);

// The keys that are shortcuts with Option, as they are on the keyboard without it. Two bytes each: 1 when Shift
// belongs to it or else 0, and the letter. With Option every other key types what the person's keyboard makes of it.
void bloodcode_option_keys(const uint8_t *keys, size_t len);

// Moves a file or a folder to the Trash. False when it stayed where it was.
bool bloodcode_trash(const uint8_t *path, size_t path_len);

// Starts a program with a pipe to it and one from it, and gives an error number, or 0. `words` ends each word with a 0.
int32_t bloodcode_start(const uint8_t *words, size_t len, int32_t *pid, int32_t *to, int32_t *from);
void bloodcode_shut(int32_t fd);
void bloodcode_end(int32_t pid);
void bloodcode_ends_with_us(int32_t pid);
bool bloodcode_runs(int32_t pid);
// The terminal that this program was started in (lend.c).
int32_t bloodcode_tty_raw(void);
void bloodcode_tty_usual(void);
void bloodcode_tty_asks(bool now);
bool bloodcode_tty_called_off(void);
bool bloodcode_tty_size(uint64_t *columns, uint64_t *rows);
bool bloodcode_program(int32_t pid, int32_t *parent, uint64_t *tty, uint64_t *born, uint8_t *name, size_t room, size_t *len);
// Gives a file or a folder another name. Never replaces what is there, even when it came a moment ago. Returns 0 or an errno.
int32_t bloodcode_move_new(const uint8_t *from, size_t from_len, const uint8_t *to, size_t to_len);
// Whether `path`, or the part of it that there is, is `folder` or in it, with links followed.
bool bloodcode_is_within(const uint8_t *path, size_t path_len, const uint8_t *folder, size_t folder_len);
int64_t bloodcode_read_within(const uint8_t *path, size_t path_len, const uint8_t *folder, size_t folder_len, size_t most);
void bloodcode_read_take(uint8_t *into, size_t room);
int32_t bloodcode_move_within(const uint8_t *from, size_t from_len, const uint8_t *in, size_t in_len, const uint8_t *to, size_t to_len, const uint8_t *into, size_t into_len, bool over);
int32_t bloodcode_folder_within(const uint8_t *path, size_t path_len, const uint8_t *folder, size_t folder_len);

// Looks for a picture on the clipboard, and says how many bytes `take` gives. 0 when there is none.
size_t bloodcode_clip_picture(void);
void bloodcode_clip_take(uint8_t *into, size_t room);
// Adds HTML to what this program has just put on the clipboard.
bool bloodcode_clip_page(const uint8_t *page, size_t len);

// Writes into the file that is there, so that it stays the same file. Returns 0 or an errno.
int32_t bloodcode_save_new(const uint8_t *path, size_t path_len, const uint8_t *text, size_t len);
int32_t bloodcode_write_into(const uint8_t *path, size_t path_len, const uint8_t *text, size_t len);
// Whether replacing the file with a new one would lose something: another name, or what the system
// keeps with it, such as who may read it.
bool bloodcode_is_marked(const uint8_t *path, size_t path_len);
