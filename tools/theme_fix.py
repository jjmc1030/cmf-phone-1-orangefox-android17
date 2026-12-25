"""RC2 theme lifecycle for the pinned OrangeFox checkout."""
from pathlib import Path
from hashlib import sha256
import sys

def apply(root):
    app=root/'twrp.cpp'
    gui=root/'gui/pages.cpp'
    for p,h in [(app,'eed7e7d112c4cc99cb71200acedd3e61ecda117f66d5e96b53bee4d3f8472e4c'),
                (gui,'d4c677a4f27c877f5c8c94855a9e7144103787bd21abd10711e27e508ef7e5a6')]:
        if sha256(p.read_bytes()).hexdigest()!=h:
            raise ValueError('Review changed GUI sources before applying RC2')
    a=app.read_text()
    a=a[:a.index('\t// Launch the main GUI')]+r'''	// Launch the main GUI
	if (Fox_CheckReload_Themes()) {
		// Finish the reload before opening the normal UI event loop.
		DataManager::SetValue("of_reload_back", "main");
		PageManager::SetStartPage("reapply_settings");
		PageManager::RequestReload();
		if (PageManager::RunReload() != 0) {
			LOGERR("Tetris RC2: using previous UI after theme reload failure\n");
		}
	}
	LOGINFO("Tetris RC2: starting main UI\n");
	gui_start();

'''+a[a.index('\tdelete adb_bu_fifo;',a.index('// Launch the main GUI')):]
    g=gui.read_text()
    start=g.index('int PageManager::RunReload()')
    i=g.index('\tmReloadTheme = false;',start)
    j=g.index('\tstd::string page_return;',i)
    k=g.index('\tLOGINFO("Theme reloaded',j)
    g=g[:i]+'''	// Resource and settings loading may overwrite the navigation variable.
	const bool startup = mStartPage == "reapply_settings";
	std::string page_return;
	DataManager::GetValue("of_reload_back", page_return);
	if (startup || page_return.empty() || page_return == "reapply_settings")
		page_return = "main";
'''+g[i:j]+'''	DataManager::SetValue("pass_open", isPassOpen);
	DataManager::SetValue("of_reload_back", page_return);
	if (!startup)
		gui_changePage(page_return);

'''+g[k:]
    app.write_text(a)
    gui.write_text(g)

if __name__=='__main__':
    apply(Path(sys.argv[1]))
