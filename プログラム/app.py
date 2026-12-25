# 専用ウィンドウ版の本体。放課後シアタースタジオ.exe が、pythonw.exe でこれを起動する。
#   中身は server.py（PC の中だけで動く Web サーバー）と同じで、画面をブラウザーのタブではなく、アプリ用の窓（Windows の WebView2）に出す。
#   窓を閉じると、絵を描く係・書き出し・このアプリが起動した声のソフトを止めて終わる。
#   WebView2 が入っていない PC では、かわりに、いつものブラウザーで画面を開く（終わるときは、画面の「ファイル」→「終了」）。
import os, sys, ctypes
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); sys.path.insert(0, HERE)
import paths
CACHE = paths.CACHE; os.makedirs(CACHE, exist_ok=True)
if sys.stdout is None or sys.stderr is None:                      # pythonw.exe には出力先がないので、記録はファイルへ
    sys.stdout = sys.stderr = open(os.path.join(CACHE, 'app.log'), 'a', encoding='utf-8', buffering=1)
TITLE = '放課後シアター スタジオ'

def box(text): ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x40)

def set_icon(win):
    """窓の左上とタスクバーの絵を、このアプリのものにする（何もしないと Python の絵になる）"""
    try:
        u = ctypes.windll.user32; u.LoadImageW.restype = ctypes.c_void_p; u.FindWindowW.restype = ctypes.c_void_p; u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p]
        try: h = int(win.native.Handle.ToInt64())
        except Exception: h = u.FindWindowW(None, TITLE)
        ico = os.path.join(HERE, 'ui', 'app.ico')
        for which, size in ((0, 16), (1, 48)):
            hi = u.LoadImageW(None, ico, 1, size, size, 0x10)
            if h and hi: u.SendMessageW(h, 0x80, which, hi)
    except Exception as e: print('icon', repr(e))

def probe(win):
    """動作の点検用（ふだんは何もしない）: 環境変数 BA_PROBE にフォルダーを指定して起動すると、そこに置かれた cmd.js を画面の中で実行して、最後の式の値を out.json に書く。
    cmd.js の中身が //stop なら、点検を終える（窓を閉じたときも終わる）。"""
    d = os.environ.get('BA_PROBE')
    if not d or not os.path.isdir(d): return
    import json, threading
    stop = threading.Event(); win.events.closed += lambda *a: stop.set()
    cmd, out = os.path.join(d, 'cmd.js'), os.path.join(d, 'out.json')
    while not stop.wait(.25):
        if not os.path.exists(cmd): continue
        try:
            stop.wait(.1); src = open(cmd, encoding='utf-8-sig').read(); os.remove(cmd)
            if src.strip() == '//stop': r = 'stopped'; stop.set()
            else: r = win.evaluate_js(src)
        except Exception as e: r = {'error': repr(e)}
        with open(out + '.tmp', 'w', encoding='utf-8') as f: json.dump(r, f, ensure_ascii=False)
        os.replace(out + '.tmp', out)

def has_webview2():
    """アプリ用の窓の部品（Microsoft Edge WebView2 ランタイム）が入っているか。Windows 11 には、はじめから入っている"""
    import winreg
    k = r'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    for root, sub in ((winreg.HKEY_LOCAL_MACHINE, 'SOFTWARE\\WOW6432Node\\' + k), (winreg.HKEY_LOCAL_MACHINE, 'SOFTWARE\\' + k), (winreg.HKEY_CURRENT_USER, 'Software\\' + k)):
        try:
            with winreg.OpenKey(root, sub) as h:
                v = winreg.QueryValueEx(h, 'pv')[0]
                if v and v != '0.0.0.0': return True
        except OSError: pass
    return False

def in_browser(server, url, why):
    """いつものブラウザーで画面を開いて、画面の「終了」が押されるまで動きつづける"""
    import threading, webbrowser
    done = threading.Event(); server.HOOK['quit'] = lambda: (server.shutdown(), done.set()); server.MODE['ui'] = 'browser'
    if not os.environ.get('BA_NOBROWSER'):
        box(why + '\nかわりに、いつものブラウザーで画面を開きます。\n\n終わるときは、画面の左上の「ファイル」→「終了」を押してください（ブラウザーを閉じただけでは、アプリは裏で動いたままです）。')
        webbrowser.open(url)
    done.wait()

def main():
    import server
    if server.running():
        if server.running_ui() == 'browser':
            import webbrowser; webbrowser.open(f'http://127.0.0.1:{server.PORT}/'); return      # ブラウザーで動かしている: その画面をもう一度開く
        box('もう起動しています。\nタスクバーの「放課後シアター スタジオ」を見てください。'); return
    try: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('HoukagoTheater.Studio')      # タスクバーで、Python とは別のアプリとして並ぶようにする
    except Exception: pass
    try: url = server.start_thread()
    except OSError as e: box(f'起動できませんでした（通信の番号 {server.PORT} が、ほかで使われています）。\n{e}'); return
    try:
        if os.environ.get('BA_UI') == 'browser' or not has_webview2(): return in_browser(server, url, 'アプリ用の窓の部品（Microsoft Edge WebView2）が、この PC に見つかりません。')
        try:
            import webview
            win = webview.create_window(TITLE, url, width=1600, height=960, min_size=(1180, 720), maximized=True, background_color='#16181c', text_select=True)
        except Exception as e:
            import traceback; traceback.print_exc(); return in_browser(server, url, f'アプリ用の窓を開けませんでした（{type(e).__name__}）。')
        def pick(title):
            r = win.create_file_dialog(webview.FOLDER_DIALOG, directory='', allow_multiple=False)      # フォルダーをえらぶ窓（「抽出」タブ用）
            return (r[0] if r else '') if isinstance(r, (list, tuple)) else (r or '')
        server.HOOK['title'] = lambda t: win.set_title(f'{t} — {TITLE}' if t else TITLE)
        server.HOOK['quit'] = lambda: win.destroy()
        server.HOOK['pick'] = pick
        win.events.shown += lambda *a: set_icon(win)
        shown = []; win.events.shown += lambda *a: shown.append(1)
        try: webview.start(probe, win, gui='edgechromium', private_mode=False, storage_path=os.path.join(CACHE, 'webview'))       # 最後に開いた台本などを、次に開くときまで覚えておく
        except Exception as e:
            import traceback; traceback.print_exc()
            if shown: box(f'窓が止まりました。\n{type(e).__name__}: {e}')
            else: in_browser(server, url, f'アプリ用の窓を開けませんでした（{type(e).__name__}）。')
    finally: server.cleanup()

if __name__ == '__main__': main()
