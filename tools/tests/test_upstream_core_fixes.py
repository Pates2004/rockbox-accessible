"""Run actual C buffer accounting, battery parsing and shortcut regressions."""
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
sys.path.insert(0, str(ROOT / 'tools'))
from project_materials import project_materials_root


def declaration(text, kind, name):
    match = re.search(r'\b' + kind + r'\s+' + name + r'\s*\{.*?^\};', text, re.M | re.S)
    if not match:
        raise AssertionError('Production declaration not found: ' + name)
    return match[0] + '\n'


@unittest.skipUnless(os.name == 'posix' and shutil.which('gcc'), 'POSIX C compiler required')
class UpstreamCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area = project_materials_root(ROOT) / 'upstream-core-tests' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        cls.area.mkdir(parents=True)

    def execute(self, label, source, success=True):
        file = self.area / (label + '.c')
        file.write_text(source)
        executable = file.with_suffix('')
        result = subprocess.run(['gcc', '-std=gnu11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=undefined', '-fno-sanitize-recover=all', str(file), '-o', str(executable)],
            capture_output=True, text=True, timeout=30)
        (self.area / (label + '-compile.log')).write_text(result.stdout + result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=5,
                                preexec_fn=disable_core_dump)
        (self.area / (label + '-run.log')).write_text(result.stdout + result.stderr + f'\nexit={result.returncode}\n')
        if success:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, 'Old defective code must fail the same behavior check')

    def test_fragmented_pool_capacity_excludes_each_block_header(self):
        text = (ROOT / 'firmware/buflib_mempool.c').read_text()
        # The allocator puts return types on their own lines; join only that
        # whitespace so the existing extractor retains the real function body.
        for name in ('find_first_free', 'free_space_at_end', 'buflib_allocatable'):
            text = text.replace('\n' + name + '(', ' ' + name + '(')
        header = (ROOT / 'firmware/include/buflib_mempool.h').read_text()
        layout = header[header.index('enum {'):header.index('#define BUFLIB_ALLOC_OVERHEAD')]
        movable = re.search(r'#define IS_MOVABLE\(a\) \\\n[^\n]+', text)[0]
        functions = ''.join(extract_function(text, name) for name in
                            ('find_first_free', 'free_space_at_end', 'buflib_allocatable'))
        prefix = r'''
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#define MAX(a,b) ((a) > (b) ? (a) : (b))
struct buflib_callbacks { void (*move_callback)(void); };
'''
        support = r'''
static void check_block_length(struct buflib_context *ctx, union buflib_data *block) {
    assert(block->val && block >= ctx->buf_start && block < ctx->alloc_end);
}
static void buflib_compact(struct buflib_context *ctx) { ctx->compact = true; }
'''
        main = r'''
int main(void) {
    union buflib_data pool[128];
    struct buflib_callbacks pinned = {0};
    for (int hole = 1; hole <= 40; ++hole) {
        memset(pool, 0, sizeof pool);
        pool[0].val = -hole;
        pool[hole].val = BUFLIB_NUM_FIELDS + 2;
        pool[hole + BUFLIB_IDX_OPS].ops = &pinned;
        struct buflib_context ctx = {.buf_start=pool, .alloc_end=pool+hole+BUFLIB_NUM_FIELDS+2,
            .last_handle=pool+hole+BUFLIB_NUM_FIELDS+2, .compact=true};
        size_t expected = hole > BUFLIB_NUM_FIELDS ? (hole-BUFLIB_NUM_FIELDS)*sizeof(*pool) : 0;
        assert(buflib_allocatable(&ctx) == expected);
        ctx.compact = false;
        assert(buflib_allocatable(&ctx) == expected && ctx.compact);
        ctx.last_handle = pool+127;
        size_t tail = free_space_at_end(&ctx);
        assert(buflib_allocatable(&ctx) == MAX(expected, tail));
    }
    return 0;
}
'''
        self.execute('buflib', prefix + layout + movable + '\n' + support + functions + main)
        old = re.sub(r'    /\* a hole has to hold.*?max_free_space - BUFLIB_NUM_FIELDS : 0;\n', '', functions, flags=re.S)
        self.assertNotEqual(old, functions)
        self.execute('buflib-old', prefix + layout + movable + '\n' + support + old + main, False)

    def test_custom_battery_curves_copy_all_short_values(self):
        function = extract_function((ROOT / 'firmware/powermgmt.c').read_text(), 'init_battery_tables')
        prefix = r'''
#include <assert.h>
#include <stdbool.h>
#include <ctype.h>
#include <stdlib.h>
#include <string.h>
#define BATTERY_CAPACITY_DEFAULT 1000
#define ARRAYLEN(a) (sizeof(a)/sizeof((a)[0]))
#define MAX_PATH 256
#define BATTERY_LEVELS_USER "fixture-battery-levels.txt"
#define O_RDONLY 0
#define HZ 100
#define DEBUGF(...) ((void)0)
static unsigned short percent_to_volt_discharge[11], discharge[11], charge[11], disk=3000, stop=2900;
static struct { unsigned short *disksafe, *shutoff, *discharge, *charge; bool isdefault; }
    device_battery_tables = {&disk, &stop, discharge, charge, true};
static bool missing, invalid;
static int closes, updates, errors;
static int open(const char *p, int mode) { (void)p; (void)mode; return missing ? -1 : 7; }
static int close(int fd) { assert(fd==7); ++closes; return 0; }
static void battery_status_update(void) { ++updates; }
#define splashf(...) (++errors)
static bool battery_table_readln(int fd, char *buf, size_t size, const char *key, char **value, int *line) {
    assert(fd==7 && size==MAX_PATH && key); ++*line;
    const char *data = !strcmp(key,"shutoff") ? "2950" : !strcmp(key,"disksafe") ? "3050" :
        !strcmp(key,"discharge") ? (invalid ? "3100 3200 3000 3400 3500 3600 3700 3800 3900 4000 4100" :
        "3100 3200 3300 3400 3500 3600 3700 3800 3900 4000 4100") :
        "3150 3250 3350 3450 3550 3650 3750 3850 3950 4050 4150";
    strcpy(buf,data); *value=buf; return true;
}
'''
        main = r'''
int main(void) {
    for (int i=0; i<11; ++i) discharge[i]=charge[i]=0xaaaa;
    missing=true; init_battery_tables(); assert(!closes && !updates);
    missing=false; invalid=true; init_battery_tables();
    assert(errors==1 && closes==1 && !updates && discharge[0]==0xaaaa);
    invalid=false; init_battery_tables();
    for (int i=0; i<11; ++i) {
        assert(discharge[i] == 3100+100*i);
#if CONFIG_CHARGING
        assert(charge[i] == 3150+100*i);
#else
        assert(charge[i] == 0xaaaa);
#endif
    }
    assert(closes==2 && updates==1 && disk==3050 && stop==2950 && !device_battery_tables.isdefault);
    return 0;
}
'''
        for charging in (0, 1):
            setup = f'#define CONFIG_CHARGING {charging}\n' + prefix
            self.execute(f'battery-{charging}', setup + function + main)
        old = function.replace('PWRELEMS * sizeof(tmparr[0])', 'PWRELEMS')
        self.assertNotEqual(old, function)
        self.execute('battery-old', '#define CONFIG_CHARGING 1\n' + prefix + old + main, False)

    def test_tagcache_checks_capacity_before_lookup_clear(self):
        text = (ROOT / 'apps/tagcache.c').read_text()
        function = extract_function(text, 'build_index')
        # This projection executes the complete allocation prelude, before tag
        # I/O. It does not claim to test the rest of the database build.
        boundary = function.index('    if (fd >= 0)\n    {\n        /**')
        prelude = function[:boundary] + r'''
    (void)i; (void)idxbuf; (void)idxbuf_pos; (void)error; (void)init;
    (void)masterfd_pos; (void)tmpfd;
    return 1;
}
'''
        layout = declaration(text, 'struct', 'tempbuf_id_list') + declaration(text, 'struct', 'tempbuf_searchidx')
        prefix = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define logf(...) ((void)0)
#define IDX_BUF_DEPTH 4
#define TAGFILE_ENTRY_AVG_LENGTH 16
#define TAGFILE_ENTRY_CHUNK_LENGTH 32
struct tagcache_header { int entry_count, datasize; };
struct master_header { struct tagcache_header tch; };
struct index_entry { int dummy; };
static char storage[8192], *tempbuf=storage;
static size_t tempbuf_size;
static long commit_entry_count, lookup_buffer_depth, tempbuf_pos, tempbuf_left;
static int tempbufidx, tagfd, closes, writes;
static void *lookup;
static int open_master_fd(struct master_header *h, bool b) { (void)h; (void)b; return -1; }
static void remove_files(void) {}
static int open_tag_fd(struct tagcache_header *h, int type, bool b) {
    (void)type; (void)b; h->datasize=64; return tagfd;
}
static int close(int fd) { assert(fd>=0); ++closes; return 0; }
static void *checked_clear(void *p, int value, size_t size) {
    assert((char*)p >= tempbuf && (char*)p <= tempbuf+tempbuf_size);
    assert(size <= tempbuf_size-(size_t)((char*)p-tempbuf));
    ++writes; return memset(p,value,size);
}
#define memset checked_clear
'''
        main = r'''
#undef memset
int main(void) {
    for (tagfd=-1; tagfd<=0; ++tagfd) {
        struct tagcache_header large = {.entry_count=50000};
        tempbuf_size=512; writes=closes=0;
        assert(build_index(0,&large,-1)==0 && !writes && closes==(tagfd>=0));
        for (int count=0; count<=120; count+=3) {
            struct tagcache_header h = {.entry_count=count};
            long entries=count+1, depth=1+entries+(tagfd>=0 ? 2 : 0);
            size_t need=entries*sizeof(struct tempbuf_searchidx)+depth*sizeof(void**)+8+16*entries;
            for (int delta=-1; delta<=1; ++delta) {
                tempbuf_size=need+delta; writes=closes=0;
                int result=build_index(0,&h,-1);
                assert(result==(delta>=0));
                assert(writes==(delta>=0));
                assert(closes==(delta<0 && tagfd>=0));
                if (delta>=0) assert(tempbuf_left >= 16*entries);
            }
        }
    }
    return 0;
}
'''
        self.execute('tagcache', prefix + layout + prelude + main)
        old = re.sub(r'    /\* Check that the index,.*?^    }\n\n', '', prelude, count=1, flags=re.M | re.S)
        self.assertNotEqual(old, prelude)
        self.execute('tagcache-old', prefix + layout + old + main, False)

    def test_shortcut_audio_icon_includes_enum_zero(self):
        text = (ROOT / 'apps/shortcuts.c').read_text()
        enums = declaration((ROOT / 'apps/gui/icon.h').read_text(), 'enum', 'themable_icons')
        enums += declaration((ROOT / 'apps/shortcuts.h').read_text(), 'enum', 'shortcut_type')
        prefix = r'''
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
struct shortcut { int type, icon; union { char path[16]; } u; };
static struct shortcut sc;
static int detected;
static struct shortcut *get_shortcut(int i, void *p) { (void)p; return i<0 ? NULL : &sc; }
static int filetype_get_attr(const char *p) { (void)p; return 0; }
static int filetype_get_icon(int attr) { (void)attr; return detected; }
'''
        function = extract_function(text, 'shortcut_menu_get_icon')
        main = r'''
int main(void) {
    assert(Icon_Audio==0);
    assert(shortcut_menu_get_icon(-1,NULL)==Icon_NOICON);
    for(int type=0; type<SHORTCUT_TYPE_COUNT; ++type) {
        sc.type=type; sc.icon=Icon_NOICON; detected=Icon_Audio;
        if (type==SHORTCUT_FILE || type==SHORTCUT_BROWSER)
            assert(shortcut_menu_get_icon(0,NULL)==Icon_Audio);
        sc.icon=Icon_Plugin; assert(shortcut_menu_get_icon(0,NULL)==Icon_Plugin);
    }
    sc.type=SHORTCUT_BROWSER; sc.icon=Icon_NOICON; detected=Icon_NOICON;
    assert(shortcut_menu_get_icon(0,NULL)==Icon_Folder);
    return 0;
}
'''
        self.execute('shortcut-icons', enums + prefix + function + main)
        old = function.replace('icon >= 0', 'icon > 0')
        self.assertNotEqual(old, function)
        self.execute('shortcut-icons-old', enums + prefix + old + main, False)

    def test_browser_shortcuts_keep_ui_and_reload_paths_bounded_and_equal(self):
        text = (ROOT / 'apps/shortcuts.c').read_text()
        enums = declaration((ROOT / 'apps/shortcuts.h').read_text(), 'enum', 'shortcut_type')
        copy = extract_function((ROOT / 'firmware/common/strmemccpy.c').read_text(), 'strmemccpy')
        copy += extract_function((ROOT / 'firmware/common/strlcpy.c').read_text(), 'strlcpy')
        paths = (ROOT / 'firmware/common/pathfuncs.c').read_text()
        copy += extract_function(paths, 'path_append_ex') + extract_function(paths, 'path_append')
        helper = extract_function(text, 'set_shortcut_path') if 'static void set_shortcut_path(' in text else ''
        add = extract_function(text, 'shortcuts_add')
        parser = extract_function(text, 'readline_cb')
        start = min(parser.index('            case SHORTCUT_BROWSER:'), parser.index('            case SHORTCUT_FILE:'))
        cases = parser[start:parser.index('            case SHORTCUT_SETTING_APPLY:')]
        reload = 'static void reload_path(struct shortcut *sc, const char *value) { switch(sc->type) {\n' + cases + '\n default: assert(0); } }\n'
        prefix = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define MAX_PATH 32
#define PATH_SEPCH '/'
#define MIN(a,b) ((a)<(b) ? (a) : (b))
/* The actual caller supplies no component; volume replacement is outside
   this projection and must never be reached. */
static bool path_is_absolute(const char *p) { assert(p==NULL); return false; }
struct shortcut { int type; void *setting; union { char path[MAX_PATH]; } u; uint32_t guard; };
static struct shortcut slot;
static int shortcut_count, first_idx_to_writeback=-1;
static bool overwrite_shortcuts;
static struct shortcut *get_shortcut(int i, void *p) { (void)i; (void)p; return &slot; }
static void init_shortcut(struct shortcut *sc) { memset(sc,0,sizeof(*sc)); sc->guard=0x12345678; }
static void cfg_to_string(void *s, char *p, size_t size) { (void)s; assert(size>1); strcpy(p,"1"); }
static void shortcuts_ata_idle_callback(void) {}
static void register_storage_idle_func(void (*callback)(void)) { assert(callback==shortcuts_ata_idle_callback); }
static bool dir_exists(const char *p) { return p[0] && strcmp(p,"plain.mp3"); }
'''
        main = r'''
int main(void) {
    char input[MAX_PATH+3], ui[MAX_PATH];
    memset(input,'a',sizeof(input)); input[MAX_PATH-1]=0;
    init_shortcut(&slot); slot.type=SHORTCUT_BROWSER; reload_path(&slot,input);
    assert(slot.guard==0x12345678 && strlen(slot.u.path)==MAX_PATH-1);
    for (size_t length=0; length<=MAX_PATH+1; ++length) {
        memset(input,'a',sizeof(input)); input[length]=0;
        shortcuts_add(SHORTCUT_BROWSER,input);
        assert(slot.guard==0x12345678);
        size_t expected=length<MAX_PATH ? length : MAX_PATH-1;
        if (length && length<MAX_PATH-1) ++expected;
        assert(strlen(slot.u.path)==expected);
        strcpy(ui,slot.u.path);
        init_shortcut(&slot); slot.type=SHORTCUT_BROWSER; reload_path(&slot,input);
        assert(slot.guard==0x12345678 && !strcmp(ui,slot.u.path));
    }
    const char *paths[]={"/", "/Books/", "plain.mp3", ""};
    for (unsigned i=0; i<sizeof(paths)/sizeof(paths[0]); ++i) {
        shortcuts_add(SHORTCUT_BROWSER,paths[i]); assert(!strcmp(slot.u.path,paths[i]));
    }
    shortcuts_add(SHORTCUT_FILE,"/Books"); assert(!strcmp(slot.u.path,"/Books"));
    return 0;
}
'''
        self.execute('shortcut-paths', enums + prefix + copy + helper + add + reload + main)
        old_add = add.replace('set_shortcut_path(sc, value);', 'strmemccpy(sc->u.path, value, MAX_PATH);')
        self.assertNotEqual(old_add, add)
        self.execute('shortcut-ui-old', enums + prefix + copy + helper + old_add + reload + main, False)
        old_helper = r'''
static void set_shortcut_path(struct shortcut *sc, const char *value) {
    char *p = strmemccpy(sc->u.path, value, sizeof sc->u.path);
    if (sc->type==SHORTCUT_BROWSER && p && dir_exists(value)) {
        *p=0;
        if (*(p-2)!=PATH_SEPCH) *(p-1)=PATH_SEPCH;
    }
}
'''
        self.execute('shortcut-capacity-old', enums + prefix + copy + old_helper + add + reload + main, False)


if __name__ == '__main__':
    unittest.main()
