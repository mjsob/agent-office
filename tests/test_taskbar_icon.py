"""작업 표시줄 아이콘 연결과 창 열기 실패 처리를 확인해요."""
import base64,importlib.util,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch, Mock
SOURCE=Path(sys.argv.pop(1)) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'payload'/'office.py'
class TaskbarIcon(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='office-taskbar-test-');self.addCleanup(self.tmp.cleanup)
  old=os.environ.copy();self.addCleanup(lambda:(os.environ.clear(),os.environ.update(old)))
  for key in list(os.environ):
   if key.startswith('OFFICE_'):del os.environ[key]
  os.environ['OFFICE_DIR']=self.tmp.name
  sp=importlib.util.spec_from_file_location('target',SOURCE);self.o=importlib.util.module_from_spec(sp);sp.loader.exec_module(self.o);self.o.server_log=lambda *a:None;self.restore=self.o.restore_windows_assets;self.o.restore_windows_assets=lambda:False
 def test_helper_updates_icon_and_missing_helper_is_nonfatal(self):
  with patch.object(self.o, 'native_windows_call', return_value={'updated': 1}), patch.object(self.o.subprocess, 'run') as run:
   self.assertTrue(self.o.configure_taskbar_icon());run.assert_not_called()
  with patch.object(self.o, 'native_windows_call', return_value=None), patch.object(self.o.subprocess, 'run') as run:
   self.assertFalse(self.o.configure_taskbar_icon());run.assert_not_called()
 def test_browser_open_starts_bounded_icon_worker(self):
  created=[]
  def make_thread(*args,**kwargs):
   obj=Mock();created.append((kwargs,obj));return obj
  with patch.object(Path,'exists',return_value=True),patch.object(self.o.subprocess,'Popen') as launch,patch.object(self.o.threading,'Thread',side_effect=make_thread):
   self.assertTrue(self.o.open_window(12345,app_only=True));self.assertEqual(launch.call_count,1)
  icon_threads=[(kw,obj) for kw,obj in created if kw.get('target')==self.o.configure_taskbar_icon]
  self.assertEqual(len(icon_threads),1);kw,obj=icon_threads[0];obj.start.assert_called_once();self.assertTrue(kw['daemon'])
 def test_icon_worker_start_failure_keeps_open_browser_successful(self):
  def make_thread(*args,**kwargs):
   obj=Mock()
   if kwargs.get('target')==self.o.configure_taskbar_icon:obj.start.side_effect=RuntimeError('no threads')
   return obj
  with patch.object(Path,'exists',return_value=True),patch.object(self.o.subprocess,'Popen'),patch.object(self.o.threading,'Thread',side_effect=make_thread):
   self.assertTrue(self.o.open_window(12345,app_only=True))
 def test_no_app_browser_does_not_start_icon_worker(self):
  with patch.object(Path,'exists',return_value=False),patch.object(self.o.threading,'Thread') as thread:
   self.assertFalse(self.o.open_window(12345,app_only=True));thread.assert_not_called()
 def test_failed_browsers_do_not_start_icon_worker(self):
  with patch.object(Path,'exists',return_value=True),patch.object(self.o.subprocess,'Popen',side_effect=OSError('failed')),patch.object(self.o.threading,'Thread') as thread:
   self.assertFalse(self.o.open_window(12345,app_only=True));thread.assert_not_called()
class PlatformAvailability(unittest.TestCase):
 def setUp(self):
  spec=importlib.util.spec_from_file_location('availability_target',SOURCE)
  self.o=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.o)
 def test_storage_requires_wsl_script_and_helper(self):
  for mac,wsl,exists,helper,expected in [(False,'',True,True,False),(False,'Ubuntu',False,True,False),(False,'Ubuntu',True,False,False),(False,'Ubuntu',True,True,True),(True,'Ubuntu',True,True,False)]:
   with self.subTest(mac=mac,wsl=wsl,exists=exists,helper=helper),patch.object(self.o,'IS_MAC',mac),patch.dict(os.environ,{'WSL_DISTRO_NAME':wsl}),patch.object(self.o.Path,'is_file',return_value=exists),patch.object(self.o,'windows_helper_available',return_value=helper):
    self.assertEqual(self.o.platform_features()['storage'],expected)
 def test_probe_is_cached(self):
  o=self.o
  with patch.object(o,'IS_MAC',False),patch.dict(os.environ,{'WSL_DISTRO_NAME':'Ubuntu'}),patch.object(o,'native_windows_call',return_value=None) as call:
   self.assertFalse(o.windows_helper_available(wait=True));self.assertFalse(o.windows_helper_available(wait=True));self.assertEqual(call.call_count,1)

class RestoreWindowsAssets(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='office-assets-test-');self.addCleanup(self.tmp.cleanup)
  old=os.environ.copy();self.addCleanup(lambda:(os.environ.clear(),os.environ.update(old)))
  for key in list(os.environ):
   if key.startswith('OFFICE_'):del os.environ[key]
  os.environ['OFFICE_DIR']=self.tmp.name;os.environ['WSL_DISTRO_NAME']='Ubuntu'
  sp=importlib.util.spec_from_file_location('target2',SOURCE);self.o=importlib.util.module_from_spec(sp);sp.loader.exec_module(self.o);self.o.server_log=lambda *a:None
  root=Path(self.tmp.name);self.app=root/'app';self.app.mkdir();(self.app/'office.ico').write_bytes(b'ICO');(self.app/'office_win_build.sh').write_text('#')
  self.o.HERE=self.app;self.o.IS_MAC=False;self.o.WINDOWS_ASSET_REPAIR['at']=0.0;self.win=root/'Local'/'Office'
  self.record=root/'windows-helper.json'
 def built(self,path):
  return subprocess.CompletedProcess([],0,stdout='noise\n'+'{"ok":true,"status":"built","reason":"x","path":"%s"}\n'%path,stderr='')
 def test_deleted_folder_rebuilds_helper_and_icon(self):
  self.record.write_text('{"path": "%s", "api": 1}'%(self.win/'office-win.exe'))
  def run(cmd,**kw):
   self.win.mkdir(parents=True);(self.win/'office-win.exe').write_bytes(b'x');return self.built(self.win/'office-win.exe')
  with patch.object(self.o.subprocess,'run',side_effect=run) as r:
   self.assertTrue(self.o.restore_windows_assets())
  self.assertEqual(r.call_args.args[0][:2],['bash',str(self.app/'office_win_build.sh')])
  self.assertEqual((self.win/'office.ico').read_bytes(),b'ICO')
  self.assertIn(str(self.win/'office-win.exe'),self.record.read_text())
 def test_existing_helper_only_fills_missing_icon_and_keeps_custom_icon(self):
  self.win.mkdir(parents=True);(self.win/'office-win.exe').write_bytes(b'x');self.record.write_text('{"path": "%s", "api": 1}'%(self.win/'office-win.exe'))
  with patch.object(self.o.subprocess,'run') as r:
   self.assertTrue(self.o.restore_windows_assets());r.assert_not_called()
   self.assertEqual((self.win/'office.ico').read_bytes(),b'ICO')
   (self.win/'office.ico').write_bytes(b'MINE');self.o.restore_windows_assets()
  self.assertEqual((self.win/'office.ico').read_bytes(),b'MINE')
 def test_failed_build_is_throttled_and_nonfatal(self):
  with patch.object(self.o.subprocess,'run',return_value=subprocess.CompletedProcess([],1,stdout='{"ok":false,"reason":"no csc"}\n',stderr='')) as r:
   self.assertFalse(self.o.restore_windows_assets());self.assertFalse(self.o.restore_windows_assets())
  self.assertEqual(r.call_count,1);self.assertFalse(self.record.exists())
  with patch.object(self.o.subprocess,'run',side_effect=subprocess.TimeoutExpired([],200)):
   self.o.WINDOWS_ASSET_REPAIR['at']=0.0;self.assertFalse(self.o.restore_windows_assets())
 def test_not_wsl_or_mac_does_nothing(self):
  del os.environ['WSL_DISTRO_NAME']
  with patch.object(self.o.subprocess,'run') as r:
   self.assertFalse(self.o.restore_windows_assets());r.assert_not_called()
  os.environ['WSL_DISTRO_NAME']='Ubuntu';self.o.IS_MAC=True
  with patch.object(self.o.subprocess,'run') as r:
   self.assertFalse(self.o.restore_windows_assets());r.assert_not_called()

if __name__=='__main__':unittest.main()
