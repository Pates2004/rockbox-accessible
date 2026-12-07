"""Dependency generation must propagate every compiler failure to Make."""
import datetime
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools'))
from project_materials import project_materials_root

@unittest.skipUnless(os.name=='posix' and shutil.which('perl') and shutil.which('make'), 'Requires POSIX Perl/Make')
class DependencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area=project_materials_root(ROOT,'Workspace')/'multigcc-tests'/datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        cls.area.mkdir(parents=True)
    def setUp(self):
        self.directory=self.area/self._testMethodName
        self.directory.mkdir()
        self.compiler=self.directory/'compiler'
        self.compiler.write_text('''#!/usr/bin/python3
import pathlib,sys
if '' in sys.argv[1:]:
    print('unexpected empty compiler argument',file=sys.stderr)
    sys.exit(9)
for argument in sys.argv[1:]:
    if argument.endswith('.c'):
        if pathlib.Path(argument).name=='fail.c':
            print('actual compiler rejection',file=sys.stderr)
            sys.exit(7)
        print(pathlib.Path(argument).stem+'.o: '+argument+' lang.h')
''')
        self.compiler.chmod(0o755)
    def run_generator(self, files):
        return subprocess.run(['perl',str(ROOT/'tools/multigcc.pl'),str(self.compiler),'--',*files],
                              cwd=self.directory,capture_output=True,text=True,timeout=30)
    def test_successful_compilers_all_contribute_dependencies(self):
        result=self.run_generator(['one.c','two.c','three.c'])
        self.assertEqual(result.returncode,0,result.stderr)
        for name in ('one','two','three'):self.assertIn(name+'.o: '+name+'.c',result.stdout)
    def test_failure_in_any_worker_is_not_success(self):
        result=self.run_generator(['one.c','fail.c','three.c'])
        self.assertNotEqual(result.returncode,0)
        self.assertIn('actual compiler rejection',result.stderr)
    def test_partial_last_batch_does_not_invent_empty_filenames(self):
        cores=int(subprocess.check_output(['/usr/bin/nproc'],text=True))
        files=['unit'+str(i)+'.c' for i in range(cores*2+1)]
        result=self.run_generator(files)
        self.assertEqual(result.returncode,0,result.stderr)
        for name in files:self.assertIn(name,result.stdout)
    def test_command_arguments_are_not_reparsed_by_a_shell(self):
        result=self.run_generator(['name with spaces.c','value;touch marker.c'])
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('name with spaces.c',result.stdout)
        self.assertIn('value;touch marker.c',result.stdout)
        self.assertFalse((self.directory/'marker.c').exists())
    def test_make_rejects_failure_before_promoting_dependency_file(self):
        makefile=self.directory/'Makefile'
        makefile.write_text('TOOLSDIR := '+str(ROOT/'tools')+'\nROOTDIR := '+str(self.directory)+
            '\nBUILDDIR := '+str(self.directory)+'\nCC := '+str(self.compiler)+
            '\ninclude $(TOOLSDIR)/functions.make\nall:\n\t$(call mkdepfile,new-dependencies,one.c fail.c)\n\tmv new-dependencies accepted-dependencies\n')
        result=subprocess.run(['make','-f',str(makefile),'all'],cwd=self.directory,capture_output=True,text=True,timeout=30)
        (self.directory/'make.log').write_text(result.stdout+result.stderr)
        self.assertNotEqual(result.returncode,0)
        self.assertFalse((self.directory/'accepted-dependencies').exists())
        self.assertIn('actual compiler rejection',result.stderr)
    def test_make_preserves_header_mapping_for_success(self):
        makefile=self.directory/'Makefile'
        makefile.write_text('TOOLSDIR := '+str(ROOT/'tools')+'\nROOTDIR := '+str(self.directory)+
            '\nBUILDDIR := '+str(self.directory)+'\nCC := '+str(self.compiler)+
            '\ninclude $(TOOLSDIR)/functions.make\nall:\n\t$(call mkdepfile,new-dependencies,one.c)\n')
        result=subprocess.run(['make','-f',str(makefile),'all'],cwd=self.directory,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertIn('/lang/lang.h',(self.directory/'new-dependencies').read_text())
        self.assertFalse((self.directory/'new-dependencies.raw').exists())
        self.assertFalse((self.directory/'new-dependencies.mapped').exists())
    def test_actual_dependency_recipe_replaces_old_partial_attempt(self):
        source=(ROOT/'tools/root.make').read_text()
        recipe='$(DEPFILE) dep:'+source.split('$(DEPFILE) dep:',1)[1].split('\n\n',1)[0]
        makefile=self.directory/'Makefile'
        makefile.write_text('TOOLSDIR := '+str(ROOT/'tools')+'\nROOTDIR := '+str(self.directory)+
            '\nBUILDDIR := '+str(self.directory)+'\nCC := '+str(self.compiler)+
            '\nDEPFILE := '+str(self.directory/'accepted-dependencies')+'\nSRC := one.c\n'+
            'include $(TOOLSDIR)/functions.make\n'+recipe+'\n')
        (self.directory/'accepted-dependencies_').write_text('stale failed attempt\n')
        # This isolated producer fixture has no firmware configuration; its
        # explicit input still exercises the real recipe's invalidation contract.
        (self.directory/'autoconf.h').write_text('/* dependency fixture configuration */\n')
        result=subprocess.run(['make','-f',str(makefile),'dep'],cwd=self.directory,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        actual=(self.directory/'accepted-dependencies').read_text()
        self.assertIn('one.c',actual)
        self.assertNotIn('stale failed attempt',actual)
        accepted=self.directory/'accepted-dependencies'
        accepted.write_text('stale_configuration: one.c\n')
        stamp=accepted.stat().st_mtime
        os.utime(makefile,(stamp-20,stamp-20))
        os.utime(accepted,(stamp-10,stamp-10))
        os.utime(self.directory/'autoconf.h',(stamp-1,stamp-1))
        result=subprocess.run(['make','-f',str(makefile),str(accepted)],cwd=self.directory,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertNotIn('stale_configuration',accepted.read_text())
        self.assertIn('one.c',accepted.read_text())

    def test_source_list_preprocessor_failure_stops_make(self):
        makefile=self.directory/'Makefile'
        makefile.write_text('TOOLSDIR := '+str(ROOT/'tools')+'\nCC := '+str(self.compiler)+
            '\ninclude $(TOOLSDIR)/functions.make\nSOURCES := $(call preprocess,fail.c)\nall:\n\t@touch incorrectly-accepted\n')
        result=subprocess.run(['make','-f',str(makefile),'all'],cwd=self.directory,capture_output=True,text=True,timeout=30)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('C preprocessor failed for fail.c',result.stderr)
        self.assertFalse((self.directory/'incorrectly-accepted').exists())

    @unittest.skipUnless(shutil.which('gcc'),'Requires actual source-list preprocessor')
    def test_source_list_preprocessing_retains_feature_selection_and_tracks_input(self):
        (self.directory/'config.h').write_text('#define SELECTED_FEATURE 1\n')
        sources=self.directory/'SOURCES'
        sources.write_text('#ifdef SELECTED_FEATURE\nfirst.c\n#else\nwrong.c\n#endif\n\nsecond.c\n')
        makefile=self.directory/'Makefile'
        makefile.write_text('TOOLSDIR := '+str(ROOT/'tools')+'\nCC := gcc\nPPCFLAGS := -I.\n'+
            'include $(TOOLSDIR)/functions.make\nSOURCES := $(call preprocess,'+str(sources)+')\n'+
            'all:\n\t@printf "%s\\n" "$(SOURCES)" "$(PREPROCESS_INPUTS)"\n')
        result=subprocess.run(['make','-f',str(makefile),'all'],cwd=self.directory,capture_output=True,text=True,timeout=30)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual(result.stdout.strip().splitlines(),[str(self.directory/'first.c')+' '+str(self.directory/'second.c'),str(sources)])

if __name__=='__main__':unittest.main()
