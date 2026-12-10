"""Compile both real button generators with object and function-like macros."""
from datetime import datetime, timezone
import os
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from project_materials import project_materials_root
ROOT=Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.name=='posix','Run actual Perl/C generators under WSL')
class ButtonHelpersTests(unittest.TestCase):
    def test_function_macros_are_not_exported_as_button_constants(self):
        area=project_materials_root(ROOT)/'controls-20261210'/('button-helpers-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
        area.mkdir(parents=True)
        header=(ROOT/'firmware/export/button.h').read_text(encoding='utf-8')
        macros=header[header.index('#define BUTTON_NONE'):header.index('#define BUTTON_MULTIMEDIA_PLAYPAUSE')]
        (area/'button.h').write_text('#include <stdbool.h>\n#include "'+(ROOT/'firmware/target/hosted/sdl/rg35xxh/button-target.h').as_posix()+'"\n'+macros)
        (area/'plugin.h').write_text('#include <stddef.h>\nstruct mock_api { size_t (*strlcat)(char *,const char *,size_t); };\nextern struct mock_api *rb;\n')
        defined=subprocess.run(['gcc','-dM','-E','-x','c','-include',str(area/'button.h'),'-'],input='',capture_output=True,text=True,check=True).stdout
        self.assertIn('#define BUTTON_AUXILIARY(index)',defined)
        self.assertIn('#define BUTTON_IS_AUXILIARY(button)',defined)
        for kind in ('lib','lua'):
            script=ROOT/f'apps/plugins/{kind}/button_helper.pl'
            source=script.read_text(encoding='utf-8')
            for mutant in (False,True):
                text=source
                if mutant:
                    old='(BUTTON_[A-Za-z0-9_]+)\\s+(.+)'
                    self.assertEqual(source.count(old),1)
                    text=source.replace(old,'(BUTTON_[^\\s]+) (.+)')
                label=kind+('-old-regex' if mutant else '')
                generator=area/(label+'.pl');generator.write_text(text)
                generated=subprocess.run(['perl',str(generator)],input=defined,text=True,capture_output=True,check=True).stdout
                unit=area/(label+'.c');unit.write_text(generated)
                command=['gcc','-std=c99','-Wall','-Wextra','-Werror','-I'+str(area),'-I'+str(ROOT/'apps/plugins/lib'),'-fsyntax-only',str(unit)]
                result=subprocess.run(command,capture_output=True,text=True,timeout=30)
                (area/(label+'.log')).write_text(result.stdout+result.stderr)
                if mutant:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn('undeclared',result.stderr)
                else:
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertNotIn('"BUTTON_AUXILIARY(index)"',generated)
                    self.assertNotIn('"BUTTON_IS_AUXILIARY(button)"',generated)
                    self.assertIn('"BUTTON_UP"',generated)


if __name__=='__main__': unittest.main()
