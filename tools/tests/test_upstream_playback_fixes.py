"""Execute backported playback/playlist fixes with the real C function bodies."""
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

from test_hiby_power_ui import extract_function, disable_core_dump

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools'))
from project_materials import project_materials_root


def scratch_declaration(text):
    match = re.search(r'static struct audio_scratch_memory\s*\{.*?\}\s*\*\s*audio_scratch_memory = NULL;', text, re.S)
    if not match:
        raise AssertionError('Actual private scratch layout not found')
    return match.group(0)


@unittest.skipUnless(os.name == 'posix' and shutil.which('gcc'), 'POSIX C compiler required')
class UpstreamPlaybackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area = project_materials_root(ROOT)/'upstream-playback-tests'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        cls.area.mkdir(parents=True)

    def execute(self, label, source, expect_success=True):
        file = self.area/(label+'.c')
        file.write_text(source)
        executable = file.with_suffix('')
        compiled = subprocess.run(['gcc', '-std=gnu99', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=undefined', '-fno-sanitize-recover=all', str(file), '-o', str(executable)],
            capture_output=True, text=True, timeout=30)
        (self.area/(label+'-compile.log')).write_text(compiled.stdout+compiled.stderr)
        self.assertEqual(compiled.returncode, 0, compiled.stderr)
        result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=5,
                                preexec_fn=disable_core_dump)
        (self.area/(label+'-run.log')).write_text(result.stdout+result.stderr+f'\nexit={result.returncode}\n')
        if expect_success:
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, 'Old defective code must fail the same assertions')

    def test_scratch_lifetime_after_stop_and_reset(self):
        text = (ROOT/'apps/playback.c').read_text()
        functions = ''.join(extract_function(text, name) for name in ('id3_get', 'get_temp_mp3entry'))
        functions += extract_function(text, 'audiobuf_free')
        functions += ''.join(extract_function(text, name) for name in ('audio_reset_buffer', 'audio_hard_stop'))
        fixture = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
enum audio_id3_types { NEXTTRACK_ID3, UNBUFFERED_ID3, CODEC_ID3 };
struct mp3entry { int marker; };
static struct mp3entry static_id3_entries[3];
/* ACTUAL_SCRATCH_STRUCT */
static struct audio_scratch_memory old_memory, new_memory;
static int locked, audiobuf_handle, frees, ops;
static bool clear_before_lock;
static size_t filebuflen;
static void id3_mutex_lock(void) {
    assert(!locked);
    /* A pending buffer release can finish while this caller waits for the
     * mutex. The metadata location must be chosen after acquiring it. */
    if(clear_before_lock) { audio_scratch_memory=NULL;clear_before_lock=false; }
    locked=1;
}
static void id3_mutex_unlock(void) { assert(locked); locked=0; }
static void wipe_mp3entry(struct mp3entry *p) { memset(p,0,sizeof(*p)); }
static void playback_control_changed(void) {}
static void audio_queue_send(int event, int value) { (void)event;(void)value; }
static void pcm_play_stop(void) {}
static int core_free(int handle) {
    assert(!locked); assert(!audio_scratch_memory); assert(handle==1 || handle==0); ++frees; return 0;
}
static size_t core_allocatable(void) { return 100; }
static size_t pcmbuf_size_reqd(void) { return 0; }
static void talk_buffer_set_policy(int value) { (void)value; abort(); }
static int core_alloc_maximum(size_t *size, void *callbacks) { (void)callbacks;*size=100;return 2; }
static void *core_get_data(int handle) { assert(handle==2);return &new_memory; }
static void audio_reset_buffer_noalloc(void *memory) { audio_scratch_memory=memory; }
#define TALK_BUFFER_LOOSE 1
#define Q_AUDIO_STOP 2
#define LOGFQUEUE(...) ((void)0)
#define panicf(...) abort()
#define NO_INLINE __attribute__((noinline))
'''
        fixture = fixture.replace('/* ACTUAL_SCRATCH_STRUCT */', scratch_declaration(text))
        main = r'''
int main(void) {
    struct mp3entry *p=get_temp_mp3entry(NULL);
    assert(p==&static_id3_entries[NEXTTRACK_ID3]);
    assert(get_temp_mp3entry(&old_memory.unbuffered_id3)==NULL && locked);
    get_temp_mp3entry(p);assert(!locked);
    audio_scratch_memory=&old_memory;audiobuf_handle=1;
    p=get_temp_mp3entry(NULL);assert(p==&old_memory.unbuffered_id3);get_temp_mp3entry(p);
    audio_hard_stop(); assert(frees==1 && !audio_scratch_memory);
    p=get_temp_mp3entry(NULL);assert(p==&static_id3_entries[NEXTTRACK_ID3]);get_temp_mp3entry(p);
    audio_scratch_memory=&old_memory;audiobuf_handle=1;
    audio_reset_buffer();assert(frees==2 && audiobuf_handle==2);
    p=get_temp_mp3entry(NULL);assert(p==&new_memory.unbuffered_id3);get_temp_mp3entry(p);
    audio_scratch_memory=&old_memory;clear_before_lock=true;
    p=get_temp_mp3entry(NULL);assert(p==&static_id3_entries[NEXTTRACK_ID3]);get_temp_mp3entry(p);
    assert(!locked);return 0;
}
'''
        self.execute('scratch-current', fixture+functions+main)
        old = functions.replace('audio_scratch_memory = NULL;', '')
        self.execute('scratch-old', fixture+old+main, False)

    def test_every_buffer_free_releases_scratch_first(self):
        text = (ROOT/'apps/playback.c').read_text()
        frees = re.findall(r'core_free\(audiobuf_handle\)', text)
        self.assertEqual(len(frees), 1, 'Keep the memory-release operation in one place')
        release = extract_function(text, 'audiobuf_free')
        self.assertLess(release.index('audio_scratch_memory = NULL;'), release.index('core_free(audiobuf_handle)'))
        for name in ('audio_hard_stop', 'audio_reset_buffer', 'shrink_callback'):
            self.assertIn('audiobuf_free();', extract_function(text, name), name)

    def test_initializer_waits_for_borrower_before_publishing_storage(self):
        text = (ROOT/'apps/playback.c').read_text()
        prefix = ''.join(extract_function(text, name) for name in
                         ('id3_get', 'get_temp_mp3entry', 'id3_write_locked'))
        init = extract_function(text, 'scratch_mem_init')
        template = (ROOT/'tools/tests/fixtures/playback_scratch_init.c').read_text()
        template = template.replace('/* ACTUAL_SCRATCH_STRUCT */', scratch_declaration(text))
        self.assertEqual(template.count('/* ACTUAL_FUNCTIONS */'), 1)
        self.execute('init-current', template.replace('/* ACTUAL_FUNCTIONS */', prefix+init))
        old = init.replace('    id3_mutex_lock();\n', '', 1).replace('    id3_mutex_unlock();\n', '', 1)
        old = old.replace('id3_write(UNBUFFERED_ID3, NULL);', 'id3_write_locked(UNBUFFERED_ID3, NULL);', 1)
        self.assertNotEqual(old, init)
        self.execute('init-old', template.replace('/* ACTUAL_FUNCTIONS */', prefix+old), False)

    def test_shuffled_insert_after_queue_removal(self):
        text = (ROOT/'apps/playlist.c').read_text()
        header = (ROOT/'apps/playlist.h').read_text()
        enums = header[header.index('enum playlist_command'):header.index('struct playlist_info')]
        flags = '\n'.join(line for line in text.splitlines() if line.startswith('#define PLAYLIST_'))
        function = extract_function(text, 'rotate_index') + extract_function(text, 'add_track_to_playlist_unlocked')
        fixture = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdlib.h>
struct playlist_info { int amount, max_playlist_size, first_index, last_insert_pos, index, last_shuffled_start, control_fd; bool started; unsigned long *indices; };
static struct playlist_info current_playlist;
static void notify_buffer_full(void) {}
static int remove_all_tracks_unlocked(struct playlist_info *p) { p->amount=0;p->index=-1;return 0; }
static int update_control_unlocked(struct playlist_info *p, int command, int position, int last, const char *filename, void *unused, int *seek) {
    (void)p;(void)command;(void)position;(void)last;(void)filename;(void)unused;*seek=0;return 0;
}
static void dc_init_filerefs(struct playlist_info *p,int position,int count) { (void)p;(void)position;(void)count; }
static void iap_on_tracks_count(int amount) { (void)amount; }
'''
        main = r'''
int main(void) {
    unsigned long indices[64]={0};
    for(int amount=0;amount<10;++amount) for(int first=0;first<=amount;++first)
    for(int stale=0;stale<12;++stale) for(int sample=0;sample<10;++sample) {
        struct playlist_info p={.amount=amount,.max_playlist_size=64,.first_index=first,
            .last_insert_pos=-1,.last_shuffled_start=stale,.control_fd=-1,.indices=indices};
        int end=first>0?first:amount;
        int lower=stale>end?end:stale;
        int position=add_track_to_playlist_unlocked(&p,"owned.mp3",PLAYLIST_INSERT_LAST_SHUFFLED,false,0);
        assert(position>=lower && position<=end);assert(p.amount==amount+1);
        assert(p.last_shuffled_start==lower);
    }
    return 0;
}
'''
        self.execute('playlist-current', fixture+enums+flags+'\n'+function+main)
        old = re.sub(r'\s*if \(shuffle_start > playlist_end\)\s*shuffle_start = playlist->last_shuffled_start = playlist_end;', '', function)
        self.assertNotEqual(old, function)
        self.execute('playlist-old', fixture+enums+flags+'\n'+old+main, False)


if __name__ == '__main__':
    unittest.main()
