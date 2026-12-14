/* Deterministic borrower/initializer handoff using actual playback functions. */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
enum audio_id3_types { NEXTTRACK_ID3, UNBUFFERED_ID3, CODEC_ID3 };
struct mp3entry { int marker; };
struct cuesheet { int marker; };
static struct mp3entry static_id3_entries[3];
static struct audio_scratch_memory {
    struct mp3entry codec_id3, unbuffered_id3;
    struct cuesheet *curr_cue;
} *audio_scratch_memory, memory;
static struct { struct mp3entry *id3; } ci;
static struct { bool cuesheet; } global_settings;
static int locked, handoffs;
static struct mp3entry *borrowed;
struct mp3entry *get_temp_mp3entry(struct mp3entry *free);
static void id3_mutex_lock(void)
{
    /* Let the current borrower finish before granting the initializer's lock.
     * Publishing a new pointer before this handoff prevents its valid return. */
    if (locked) {
        ++handoffs;
        get_temp_mp3entry(borrowed);
        assert(!locked);
    }
    locked = 1;
}
static void id3_mutex_unlock(void) { assert(locked); locked = 0; }
static void wipe_mp3entry(struct mp3entry *p) { memset(p, 0, sizeof(*p)); }
static void id3_write(enum audio_id3_types type, const struct mp3entry *p)
{ (void)type; (void)p; }
#define SKIPBYTES(pointer, count) ((void *)((char *)(pointer) + (count)))

/* ACTUAL_FUNCTIONS */

int main(void)
{
    borrowed = get_temp_mp3entry(NULL);
    assert(locked && borrowed == &static_id3_entries[NEXTTRACK_ID3]);
    scratch_mem_init(&memory);
    assert(!locked && handoffs == 1 && ci.id3 == &memory.codec_id3);
    borrowed = get_temp_mp3entry(NULL);
    assert(borrowed == &memory.unbuffered_id3);
    get_temp_mp3entry(borrowed);
    assert(!locked);
    id3_write_locked(UNBUFFERED_ID3, NULL);
    assert(!locked);
    return 0;
}
