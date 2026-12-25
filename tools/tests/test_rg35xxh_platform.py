"""Run actual hosted C hardware/process services against isolated owned inputs."""
import ctypes
import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from project_materials import project_materials_root


class Command(ctypes.Structure):
    _fields_ = [('pid', ctypes.c_int), ('fd', ctypes.c_int), ('exit_code', ctypes.c_int),
                ('deadline_ms', ctypes.c_ulonglong), ('cancel_ms', ctypes.c_ulonglong),
                *[(name, ctypes.c_bool) for name in ('active', 'cancelled', 'timed_out', 'overflow', 'reaped', 'eof', 'io_error')],
                ('length', ctypes.c_size_t), ('output', ctypes.c_char * 16384)]


class Media(ctypes.Structure):
    _fields_ = [('path', ctypes.c_char * 512), ('kind', ctypes.c_int)]


def worker(library):
    request = json.load(sys.stdin)
    native = ctypes.CDLL(library)
    native.rg35xxh_battery_percent.restype = ctypes.c_int
    native.rg35xxh_process_id.restype = ctypes.c_int
    native.rg35xxh_brightness_percent.restype = ctypes.c_int
    native.rg35xxh_set_brightness.argtypes = [ctypes.c_int]
    native.rg35xxh_set_brightness.restype = ctypes.c_bool
    native.rg35xxh_mounted_media.argtypes = [ctypes.POINTER(Media), ctypes.c_int]
    native.rg35xxh_data_directory.argtypes = [ctypes.c_char_p, ctypes.c_size_t]
    native.rg35xxh_data_directory.restype = ctypes.c_bool
    native.rg35xxh_command_start.argtypes = [ctypes.POINTER(Command), ctypes.POINTER(ctypes.c_char_p), ctypes.c_uint]
    native.rg35xxh_command_start.restype = ctypes.c_bool
    native.rg35xxh_command_poll.argtypes = [ctypes.POINTER(Command)]
    native.rg35xxh_command_poll.restype = ctypes.c_bool
    native.rg35xxh_command_cancel.argtypes = [ctypes.POINTER(Command)]
    result = {}
    if request['operation'] == 'process':
        result['value'] = native.rg35xxh_process_id()
        result['actual'] = os.getpid()
    elif request['operation'] == 'battery':
        result['value'] = native.rg35xxh_battery_percent()
    elif request['operation'] == 'battery_sequence':
        path = Path(os.environ['RG35XXH_TEST_BATTERYPLUS'])
        result['values'] = []
        for value in request['values']:
            if value is None:
                path.unlink(missing_ok=True)
            else:
                path.write_text(value)
            result['values'].append(native.rg35xxh_battery_percent())
    elif request['operation'] == 'battery_pipe':
        # An owned kernel pipe also works on NTFS, which cannot host mkfifo.
        read_fd, write_fd = os.pipe()
        try:
            os.environ['RG35XXH_TEST_BATTERYPLUS'] = '/proc/self/fd/'+str(read_fd)
            result['value'] = native.rg35xxh_battery_percent()
        finally:
            os.close(write_fd)
            os.close(read_fd)
    elif request['operation'] == 'brightness':
        result['before'] = native.rg35xxh_brightness_percent()
        result['accepted'] = [native.rg35xxh_set_brightness(value) for value in request.get('values', [])]
        result['after'] = native.rg35xxh_brightness_percent()
        result['raw'] = Path(request['path']).read_text() if 'path' in request else None
    elif request['operation'] == 'backlight':
        result['before'] = native.rg35xxh_brightness_percent()
        path = Path(request['path'])
        result['steps'] = []
        for action in request['actions']:
            if action == 'fail_writes':
                os.environ['RG35XXH_TEST_IOCTL_FAIL'] = '1'
                continue
            if action == 'allow_writes':
                os.environ.pop('RG35XXH_TEST_IOCTL_FAIL', None)
                continue
            if isinstance(action, int):
                accepted = native.rg35xxh_set_brightness(action)
            else:
                getattr(native, 'backlight_hw_' + action)()
                accepted = None
            result['steps'].append(dict(accepted=accepted, raw=path.read_text()))
        result['after'] = native.rg35xxh_brightness_percent()
    elif request['operation'] == 'media':
        media = (Media * 16)()
        count = native.rg35xxh_mounted_media(media, len(media))
        result['count'] = count
        result['media'] = [(media[i].path.decode(), media[i].kind) for i in range(max(0, count))]
    elif request['operation'] == 'directory':
        buffer = ctypes.create_string_buffer(request.get('size', 512))
        result['accepted'] = native.rg35xxh_data_directory(buffer, len(buffer))
        result['path'] = buffer.value.decode()
    elif request['operation'] == 'command':
        command = Command()
        arguments = (ctypes.c_char_p * (len(request['argv']) + 1))()
        for i, value in enumerate(request['argv']): arguments[i] = value.encode()
        started = time.monotonic()
        result['accepted'] = native.rg35xxh_command_start(command, arguments, request.get('timeout', 1000))
        if result['accepted']:
            if request.get('second'):
                result['second_accepted'] = native.rg35xxh_command_start(command, arguments, 1000)
            try:
                deadline = started + 5
                while not native.rg35xxh_command_poll(command):
                    if request.get('cancel') and time.monotonic() - started > .05:
                        native.rg35xxh_command_cancel(command)
                    if time.monotonic() > deadline: raise AssertionError('Owned command failed to close')
                    time.sleep(.005)
            finally:
                if command.active:
                    native.rg35xxh_command_cancel(command)
                    while command.active and time.monotonic() - started < 7:
                        native.rg35xxh_command_poll(command)
                        time.sleep(.005)
            result.update(exit=command.exit_code, active=command.active, reaped=command.reaped,
                          timeout=command.timed_out, cancelled=command.cancelled, overflow=command.overflow,
                          output=bytes(command.output).decode(errors='replace'), pid=command.pid,
                          elapsed=time.monotonic()-started)
    print(json.dumps(result, ensure_ascii=False))


@unittest.skipUnless(os.name == 'posix' and shutil.which('gcc'), 'Requires POSIX hosted compiler/processes')
class PlatformTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area = project_materials_root(ROOT, 'Workspace') / 'rg35xxh-platform-tests' / datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        cls.area.mkdir(parents=True)
        cls.library = cls.area / 'platform.so'
        source = ROOT / 'firmware/target/hosted/sdl/rg35xxh/platform-rg35xxh.c'
        argv = ['gcc', '-shared', '-fPIC', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror',
                '-DRG35XXH_PLATFORM_TEST', '-iquote', str(ROOT/'firmware/export'), str(source),
                str(ROOT/'tools/tests/fixtures/rg35xxh_display_ioctl.c'),
                '-Wl,--wrap=ioctl', '-o', str(cls.library)]
        result = subprocess.run(argv, capture_output=True, text=True, timeout=60)
        (cls.area/'compiler.log').write_text(result.stdout+result.stderr)
        if result.returncode: raise AssertionError(result.stdout+result.stderr)
        print('RG35XXH actual-C evidence:', cls.area, flush=True)

    def setUp(self):
        self.directory = self.area / self._testMethodName
        self.directory.mkdir()
        self.sysfs = self.directory/'sysfs'
        self.bin = self.directory/'bin'
        self.bin.mkdir()

    def write(self, relative, text):
        path = self.sysfs/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def call(self, operation, **values):
        environment = dict(os.environ, RG35XXH_TEST_SYSFS=str(self.sysfs),
                           RG35XXH_TEST_BATTERYPLUS=str(self.directory/'battery.percent'),
                           RG35XXH_TEST_MOUNTS=str(self.directory/'mounts'), PATH=str(self.bin)+':/usr/bin:/bin')
        result = subprocess.run([sys.executable, '-B', str(Path(__file__)), '--worker', str(self.library)],
            input=json.dumps(dict(operation=operation, **values)), text=True, capture_output=True,
            env=environment, timeout=10)
        (self.directory/'worker.log').write_text(result.stdout+result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def script(self, text):
        path = self.bin/'owned-command'
        path.write_text('#!/usr/bin/python3\n'+text+'\n')
        path.chmod(0o755)

    def test_missing_battery_is_unknown(self):
        self.assertEqual(self.call('battery')['value'], -1)

    def test_audio_routing_identity_is_this_process(self):
        result=self.call('process')
        self.assertEqual(result['value'],result['actual'])

    def test_peripheral_battery_is_not_console_battery(self):
        self.write('class/power_supply/aaa-controller/type','Battery\n')
        self.write('class/power_supply/aaa-controller/scope','Device\n')
        self.write('class/power_supply/aaa-controller/capacity','99\n')
        self.write('class/power_supply/console/type','Battery\n')
        self.write('class/power_supply/console/scope','System\n')
        self.write('class/power_supply/console/capacity','42\n')
        self.assertEqual(self.call('battery')['value'],42)

    def test_charger_capacity_is_not_battery_capacity(self):
        self.write('class/power_supply/charger/type', 'USB\n')
        self.write('class/power_supply/charger/capacity', '100\n')
        self.assertEqual(self.call('battery')['value'], -1)

    def test_actual_battery_type_and_percentage(self):
        self.write('class/power_supply/actual/type', 'Battery\n')
        self.write('class/power_supply/actual/capacity', '73\n')
        self.assertEqual(self.call('battery')['value'], 73)

    def test_invalid_battery_values_are_unknown(self):
        self.write('class/power_supply/actual/type', 'Battery\n')
        for value in ('101\n', '-1\n', '42garbage\n', '', '999999999999999999999999\n'):
            with self.subTest(value=value):
                self.write('class/power_supply/actual/capacity', value)
                self.assertEqual(self.call('battery')['value'], -1)

    def test_batteryplus_precedes_raw_capacity_and_accepts_boundaries(self):
        self.write('class/power_supply/actual/type', 'Battery\n')
        self.write('class/power_supply/actual/capacity', '73\n')
        path = self.directory/'battery.percent'
        for text, expected in (('56\n', 56), ('0\n', 0), ('100 \n', 100),
                               ('42\r\n', 42), ('00057\t\n', 57)):
            with self.subTest(text=text):
                path.write_text(text)
                self.assertEqual(self.call('battery')['value'], expected)

    def test_batteryplus_does_not_require_sysfs_percentage(self):
        (self.directory/'battery.percent').write_text('61\n')
        self.assertEqual(self.call('battery')['value'], 61)

    def test_invalid_first_batteryplus_sample_uses_sysfs(self):
        self.write('class/power_supply/actual/type', 'Battery\n')
        self.write('class/power_supply/actual/capacity', '73\n')
        for text in ('', ' \n', '-1\n', '+44\n', '101\n', '42bad\n',
                     '4 2\n', '42\n99\n', '9'*80, '42\0\n'):
            with self.subTest(text=text):
                (self.directory/'battery.percent').write_text(text)
                self.assertEqual(self.call('battery')['value'], 73)

    def test_invalid_batteryplus_without_any_measurement_is_unknown(self):
        (self.directory/'battery.percent').write_text('invalid\n')
        self.assertEqual(self.call('battery')['value'], -1)

    def test_batteryplus_transient_rewrite_and_source_disappearance(self):
        self.write('class/power_supply/actual/type', 'Battery\n')
        self.write('class/power_supply/actual/capacity', '73\n')
        result = self.call('battery_sequence',
                           values=['56\n', '', '101\n', '55\n', None, 'bad', '57\n', None])
        self.assertEqual(result['values'], [56, 56, 56, 55, 73, 73, 57, 73])

    def test_batteryplus_tracks_new_samples_without_clamping(self):
        result = self.call('battery_sequence', values=['71\n', '70\n', '69\n', '100\n', '0\n'])
        self.assertEqual(result['values'], [71, 70, 69, 100, 0])

    def test_batteryplus_directory_is_not_a_measurement(self):
        self.write('class/power_supply/actual/type', 'Battery\n')
        self.write('class/power_supply/actual/capacity', '73\n')
        (self.directory/'battery.percent').mkdir()
        self.assertEqual(self.call('battery')['value'], 73)

    def test_batteryplus_fifo_does_not_block_status_queries(self):
        self.write('class/power_supply/actual/type', 'Battery\n')
        self.write('class/power_supply/actual/capacity', '73\n')
        self.assertEqual(self.call('battery_pipe')['value'], 73)

    def test_brightness_scaling_and_exit_restoration(self):
        self.write('class/backlight/lcd/max_brightness', '255\n')
        path = self.write('class/backlight/lcd/brightness', '153\n')
        result = self.call('brightness', values=[1], path=str(path))
        self.assertEqual(result['before'], 60)
        self.assertEqual(result['accepted'], [True])
        self.assertEqual(int(result['raw']), 3)
        self.assertEqual(int(path.read_text()), 153)

    def test_h700_display_ioctl_without_sysfs_or_debugfs(self):
        path = self.write('dev/disp', '153\n')
        result = self.call('backlight', path=str(path), actions=[25, 'off', 'on', 'off', 'on'])
        self.assertEqual(result['before'], 60)
        self.assertEqual([int(step['raw']) for step in result['steps']], [64, 0, 64, 0, 64])
        self.assertTrue(result['steps'][0]['accepted'])
        self.assertEqual(int(path.read_text()), 153)

    def test_sysfs_without_power_control_wakes_at_chosen_brightness(self):
        self.write('class/backlight/lcd/max_brightness', '255\n')
        path = self.write('class/backlight/lcd/brightness', '153\n')
        result = self.call('backlight', path=str(path), actions=[25, 'off', 'on', 'off', 'on'])
        self.assertEqual([int(step['raw']) for step in result['steps']], [64, 0, 64, 0, 64])
        self.assertEqual(int(path.read_text()), 153)

    def test_failed_display_write_does_not_replace_chosen_brightness(self):
        path = self.write('dev/disp', '153\n')
        result = self.call('backlight', path=str(path), actions=[25, 'fail_writes', 75, 'allow_writes', 'off', 'on'])
        self.assertEqual([step['accepted'] for step in result['steps'][:2]], [True, False])
        self.assertEqual([int(step['raw']) for step in result['steps']], [64, 64, 0, 64])
        self.assertEqual(int(path.read_text()), 153)

    def test_invalid_display_measurement_never_becomes_writable(self):
        path = self.write('dev/disp', '256\n')
        result = self.call('brightness', values=[50], path=str(path))
        self.assertEqual(result['before'], -1)
        self.assertEqual(result['accepted'], [False])
        self.assertEqual(path.read_text(), '256\n')

    def test_sysfs_takes_precedence_over_display_ioctl(self):
        self.write('class/backlight/lcd/max_brightness', '255\n')
        path = self.write('class/backlight/lcd/brightness', '153\n')
        display = self.write('dev/disp', '137\n')
        result = self.call('brightness', values=[25], path=str(path))
        self.assertEqual(int(result['raw']), 64)
        self.assertEqual(int(display.read_text()), 137)

    def test_backlight_power_and_brightness_restore_independently(self):
        self.write('class/backlight/lcd/max_brightness', '255\n')
        brightness = self.write('class/backlight/lcd/brightness', '153\n')
        power = self.write('class/backlight/lcd/bl_power', '3\n')
        result = self.call('backlight', path=str(power), actions=[25, 'off', 'on'])
        self.assertEqual([int(step['raw']) for step in result['steps']], [3, 4, 0])
        self.assertEqual(int(brightness.read_text()), 153)
        self.assertEqual(int(power.read_text()), 3)

    def test_rejects_brightness_outside_setting_range(self):
        self.write('class/backlight/lcd/max_brightness', '255\n')
        path = self.write('class/backlight/lcd/brightness', '153\n')
        result = self.call('brightness', values=[-1, 101], path=str(path))
        self.assertEqual(result['accepted'], [False, False])
        self.assertEqual(int(result['raw']), 153)

    def test_invalid_initial_brightness_never_becomes_writable(self):
        self.write('class/backlight/lcd/max_brightness', '255\n')
        path = self.write('class/backlight/lcd/brightness', 'bad\n')
        result = self.call('brightness', values=[50], path=str(path))
        self.assertEqual(result['before'], -1)
        self.assertEqual(result['accepted'], [False])
        self.assertEqual(path.read_text(), 'bad\n')

    def test_zero_maximum_brightness_is_unavailable(self):
        self.write('class/backlight/lcd/max_brightness', '0\n')
        path = self.write('class/backlight/lcd/brightness', '0\n')
        self.assertEqual(self.call('brightness', values=[50], path=str(path))['accepted'], [False])

    def test_legacy_h700_brightness_commands_and_exit_restoration(self):
        for attribute in ('name', 'command', 'param', 'start'):
            self.write('kernel/debug/dispdbg/'+attribute, '')
        self.write('kernel/debug/dispdbg/info', '153\n')
        param = self.sysfs/'kernel/debug/dispdbg/param'
        result = self.call('brightness', values=[1], path=str(param))
        self.assertEqual(result['before'], 60)
        self.assertEqual(result['accepted'], [True])
        self.assertEqual(result['raw'], '3')
        self.assertEqual(param.read_text(), '153')
        self.assertEqual((param.parent/'command').read_text(), 'setbl')

    def test_invalid_legacy_brightness_is_not_used_for_writes(self):
        for attribute in ('name', 'command', 'param', 'start'):
            self.write('kernel/debug/dispdbg/'+attribute, '')
        self.write('kernel/debug/dispdbg/info', 'invalid\n')
        result = self.call('brightness', values=[50])
        self.assertEqual(result['before'], -1)
        self.assertEqual(result['accepted'], [False])
        self.assertEqual((self.sysfs/'kernel/debug/dispdbg/param').read_text(), '')

    def test_large_brightness_values_do_not_overflow(self):
        self.write('class/backlight/lcd/max_brightness', '2147483647\n')
        path = self.write('class/backlight/lcd/brightness', '1073741824\n')
        result = self.call('brightness', values=[100], path=str(path))
        self.assertEqual(int(result['raw']), 2147483647)
        self.assertEqual(result['after'], 100)
        self.assertEqual(int(path.read_text()), 1073741824)

    def test_mounts_include_both_cards_usb_spaces_and_deduplication(self):
        (self.directory/'mounts').write_text('/dev/mmcblk0p1 /boot vfat rw 0 0\n'
            '/dev/mmcblk0p2 /mnt/SD1 ext4 rw 0 0\n/dev/mmcblk1p1 /mnt/Żółć\\040muzyka vfat rw 0 0\n'
            '/dev/sda1 /media/USB ext4 rw 0 0\n/dev/sda1 /media/USB ext4 rw 0 0\n'
            'tmpfs /tmp tmpfs rw 0 0\n/dev/mmcblk0p2 / ext4 rw 0 0\n')
        self.assertEqual(self.call('media')['media'], [['/mnt/SD1', 1], ['/mnt/Żółć muzyka', 2], ['/media/USB', 3]])

    def test_missing_mount_table_is_not_an_empty_success(self):
        self.assertEqual(self.call('media')['count'], -1)

    def test_long_mount_line_does_not_hide_following_valid_entry(self):
        (self.directory/'mounts').write_text('/dev/sda1 /'+('x'*3000)+' ext4 rw 0 0\n/dev/sdb1 /media/music ext4 rw 0 0\n')
        self.assertEqual(self.call('media')['media'], [['/media/music', 3]])

    def test_data_directory_uses_actual_executable(self):
        result = self.call('directory')
        self.assertTrue(result['accepted'])
        self.assertEqual(Path(result['path']), Path(sys.executable).resolve().parent/'.rockbox')

    def test_data_directory_rejects_short_output_buffer(self):
        self.assertFalse(self.call('directory', size=3)['accepted'])

    def test_command_preserves_unicode_and_shell_metacharacters(self):
        self.script('import json,sys; print(json.dumps(sys.argv[1:],ensure_ascii=False))')
        values = ['Żółć i spacja', '$(touch unwanted); `id`', 'a"b', '--name']
        result = self.call('command', argv=['owned-command', *values])
        self.assertEqual(result['exit'], 0)
        self.assertEqual(json.loads(result['output']), values)
        self.assertTrue(result['reaped'])
        self.assertFalse(result['active'])
        self.assertFalse((ROOT/'unwanted').exists())

    def test_command_failure_retains_nonzero_exit(self):
        self.script('import sys; print("actual failure",file=sys.stderr); sys.exit(7)')
        result = self.call('command', argv=['owned-command'])
        self.assertEqual(result['exit'], 7)
        self.assertIn('actual failure', result['output'])

    def test_absolute_service_path_is_executed_without_shell(self):
        self.script('import json,sys; print(json.dumps(sys.argv[1:]))')
        result=self.call('command',argv=[str(self.bin/'owned-command'),'enable','name with spaces'])
        self.assertEqual(result['exit'],0)
        self.assertEqual(json.loads(result['output']),['enable','name with spaces'])
    def test_command_uses_stable_child_locale(self):
        self.script('import os; print(os.environ["LC_ALL"]+"/"+os.environ["LANG"])')
        result = self.call('command', argv=['owned-command'])
        self.assertEqual(result['output'].strip(), 'C/C')
    def test_detached_pipe_holder_cannot_keep_ui_waiting_indefinitely(self):
        self.script('import os,time\npid=os.fork()\nif pid==0:\n os.setsid(); time.sleep(1.4); os._exit(0)\nprint(pid,flush=True)')
        result = self.call('command', argv=['owned-command'], timeout=100)
        self.assertTrue(result['timeout'])
        self.assertTrue(result['reaped'])
        self.assertFalse(result['active'])
        self.assertLess(result['elapsed'], 2)
        # The isolated, finite fixture child exits naturally; no host service
        # or unrelated process group is terminated to satisfy this assertion.
        time.sleep(.5)

    def test_command_timeout_collects_owned_child(self):
        self.script('import time; time.sleep(20)')
        result = self.call('command', argv=['owned-command'], timeout=100)
        self.assertTrue(result['timeout'])
        self.assertTrue(result['reaped'])
        self.assertFalse(result['active'])
        self.assertLess(result['elapsed'], 3)

    def test_cancellation_escalates_and_collects_stubborn_child(self):
        self.script('import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(20)')
        result = self.call('command', argv=['owned-command'], cancel=True, timeout=4000)
        self.assertTrue(result['cancelled'])
        self.assertFalse(result['timeout'])
        self.assertTrue(result['reaped'])
        self.assertLess(result['elapsed'], 3)

    def test_output_overflow_is_reported(self):
        self.script('print("x"*20000)')
        result = self.call('command', argv=['owned-command'])
        self.assertTrue(result['overflow'])
        self.assertTrue(result['reaped'])
        self.assertLessEqual(len(result['output']), 16383)

    def test_second_command_cannot_replace_active_owner(self):
        self.script('import time; time.sleep(.1); print("original")')
        result = self.call('command', argv=['owned-command'], second=True)
        self.assertFalse(result['second_accepted'])
        self.assertEqual(result['output'].strip(), 'original')

    def test_missing_command_does_not_create_an_owner(self):
        self.assertFalse(self.call('command', argv=['nonexistent-rg35xxh-test-command'])['accepted'])


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--worker': worker(sys.argv[2])
    else: unittest.main()
