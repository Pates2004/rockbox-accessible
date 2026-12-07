"""Run the actual launcher with an owned PortMaster adapter and inert app."""
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from project_materials import project_materials_root

@unittest.skipUnless(os.name=='posix' and shutil.which('bash'),'POSIX bash fixture required')
class LauncherTests(unittest.TestCase):
    def test_controller_mapping_exit_and_idle_restoration(self):
        area=project_materials_root(ROOT)/'rg35xxh-launcher-tests'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        area.mkdir(parents=True)
        launcher=(ROOT/'tools/run-espeak-rg35xxh.sh').read_text()
        # Extracted-fixture adapter replaces only hardware search roots. This
        # keeps every shell operation and ownership check inside the real script.
        for value in ('/opt/system/Tools/PortMaster','/opt/tools/PortMaster','/roms/ports/PortMaster','/sys/class/backlight','/sys/kernel/debug/dispdbg','/var/run/battery-saver'):
            self.assertIn(value,launcher)
            launcher=launcher.replace(value,str(area/'absent'/value.lstrip('/')))
        for cfw,terminated in (('knulli',False),('muos',False),('knulli',True)):
            with self.subTest(cfw=cfw,terminated=terminated):
                location=area/(cfw+('-terminated' if terminated else '')+' Polish Żółć');location.mkdir()
                script=location/'Rockbox Accessible.sh';script.write_text(launcher)
                app=location/'rockbox-accessible';(app/'.rockbox').mkdir(parents=True)
                executable=app/'rockbox'
                executable.write_text('#!/bin/bash\nprintf "%s\\n%s\\n%s\\n" "$ROCKBOX_CFW" "$SDL_GAMECONTROLLERCONFIG" "$PWD" > "$RESULT/app.txt"\nif [[ "$TEST_SIGNAL" == 1 ]]; then echo $$ > "$RESULT/child.pid"; exec sleep 20; fi\nexit 7\n')
                executable.chmod(0o755)
                backlight=area/'absent/sys/kernel/debug/dispdbg';backlight.mkdir(parents=True,exist_ok=True)
                for attribute in ('name','command','param','start'): (backlight/attribute).write_text('0\n')
                (backlight/'info').write_text('42\n')
                pm=location/'data/PortMaster';pm.mkdir(parents=True)
                control=r'''
CFW_NAME=$TEST_CFW
get_controls() { sdl_controllerconfig='guid,Console,a:b0,b:b1,x:b2,y:b3,'; }
GET_VAR() { case "$2" in */idle_display) echo 3;; */idle_mute) echo 5;; */idle_sleep) echo 7;; esac; }
SET_VAR() { printf '%s=%s\n' "$2" "$3" >> "$RESULT/settings.txt"; }
HOTKEY() { printf '%s\n' "$1" >> "$RESULT/hotkey.txt"; }
pm_finish() { printf '%s\n' finish > "$RESULT/finish.txt"; }
'''
                (pm/'control.txt').write_text(control)
                battery=area/'absent/var/run/battery-saver';battery.mkdir(parents=True,exist_ok=True)
                other=battery/'other.pause';other.write_text('other owner')
                environment=dict(os.environ,XDG_DATA_HOME=str(location/'data'),RESULT=str(location),TEST_CFW=cfw,TEST_SIGNAL=str(int(terminated)))
                if terminated:
                    child=subprocess.Popen(['bash',str(script)],cwd='/',env=environment,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
                    try:
                        deadline=time.monotonic()+3
                        while not (location/'child.pid').exists() and time.monotonic()<deadline: time.sleep(0.02)
                        self.assertTrue((location/'child.pid').exists(),'Owned app did not start')
                        app_pid=int((location/'child.pid').read_text())
                        child.terminate()
                        output,_=child.communicate(timeout=5)
                        result=subprocess.CompletedProcess(child.args,child.returncode,output,'')
                        with self.assertRaises(ProcessLookupError):os.kill(app_pid,0)
                    finally:
                        if child.poll() is None:os.killpg(child.pid,signal.SIGKILL)
                        child.wait(timeout=5)
                else:
                    result=subprocess.run(['bash',str(script)],cwd='/',env=environment,capture_output=True,text=True,timeout=10)
                (location/'runner.log').write_text(result.stdout+result.stderr)
                self.assertEqual(result.returncode,143 if terminated else 7)
                lines=(location/'app.txt').read_text().splitlines()
                self.assertEqual(lines[0],cfw)
                self.assertIn('a:b1,b:b0,x:b3,y:b2' if cfw=='knulli' else 'a:b0,b:b1,x:b2,y:b3',lines[1])
                self.assertEqual(lines[2],str(app))
                self.assertEqual((location/'finish.txt').read_text(),'finish\n')
                self.assertEqual(list(battery.glob('*.pause')),[other])
                self.assertEqual((backlight/'param').read_text(),'42\n')
                self.assertEqual((backlight/'command').read_text(),'setbl\n')
                if cfw=='muos':
                    self.assertEqual((location/'settings.txt').read_text().splitlines(),[
                        'settings/power/idle_display=0','settings/power/idle_mute=0','settings/power/idle_sleep=0',
                        'settings/power/idle_display=3','settings/power/idle_mute=5','settings/power/idle_sleep=7'])
                    self.assertEqual((location/'hotkey.txt').read_text(),'restart\nrestart\n')

if __name__=='__main__':unittest.main()
