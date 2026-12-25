"""Exercise the actual OrangeFox startup and reload functions with fake GUI I/O."""
import os, subprocess, tempfile, unittest
from pathlib import Path

class Theme(unittest.TestCase):
    @unittest.skipUnless(os.getenv('FOX_CORE'), 'needs the staged OrangeFox checkout')
    def test_reload(self):
        root=Path(os.environ['FOX_CORE'])
        app=(root/'twrp.cpp').read_text()
        startup=app.split('// Launch the main GUI')[1].split('delete adb_bu_fifo;')[0]
        pages=(root/'gui/pages.cpp').read_text()
        reload=pages[pages.index('int PageManager::RunReload()'):pages.index('void PageManager::RequestReload()')]
        code=r'''
#include <string>
#include <iostream>
#define LOGINFO(...) ((void)0)
#define LOGERR(...) ((void)0)
#define TWRES "/twres/"
using std::string;
bool custom=false, mReloadTheme=false;
string mStartPage="main", current, back, pass="locked";
int loads=0;
bool Fox_CheckReload_Themes(){return custom;}
struct DataManager {
 static void GetValue(string k,string &s){s=k=="pass_open"?pass:back;}
 static void SetValue(string k,string s){(k=="pass_open"?pass:back)=s;}
 static string GetSettingsStoragePath(){return "/sdcard";}
 static string GetStrValue(string){return "en";}
 static void ReadSettingsFile(){back="reapply_settings";pass="changed";}
};
struct PM { int Mount_By_Path(const char*,int){return 1;} } PartitionManager;
struct PageManager {
 static int RunReload();
 static void SetStartPage(string p){mStartPage=p;}
 static void RequestReload(){mReloadTheme=true;}
 static int ReloadPackage(string,string path){
   if(path!="/twres/ui.xml")return -1;
   ++loads;current=mStartPage;return 0;
 }
 static void LoadLanguage(string){}
};
void gui_changePage(string p){current=p;}
void gui_forceRender(){}
void gui_startPage(string p,int,int){current=mStartPage=p;PageManager::RunReload();}
void gui_start(){gui_startPage("main",1,0);}
''' + reload + '\nvoid start(){\n' + startup + r'''
}
int main(){
 start();if(current!="main"||loads!=0)return 1;
 custom=true;
 for(int i=1;i<=2;i++){
  start();
  if(current!="main"||mStartPage!="main"||loads!=i||pass!="locked"||mReloadTheme){
   std::cerr<<"stuck on "<<current<<" after reload\n";return 2;
  }
 }
 for(auto dest:{"ext_custom_nav","reapply_settings",""}){
  back=dest;PageManager::RequestReload();PageManager::RunReload();
  if(current!=(string(dest)=="ext_custom_nav"?"ext_custom_nav":"main")||pass!="locked")return 3;
 }
}
'''
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['g++','-std=c++17','-x','c++','-','-o',t+'/test'],input=code,text=True,check=True)
            subprocess.run([t+'/test'],check=True)
