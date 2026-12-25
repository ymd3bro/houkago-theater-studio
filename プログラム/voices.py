# 声のソフト（合成エンジン）とのやりとり。
#   voicevox = VOICEVOX（制作データ\voicevox_engine。はじめから入っている）
#   aivis    = AivisSpeech（制作データ\aivisspeech_engine。VOICEVOX と同じ形の API）
#   aivoice  = A.I.VOICE Editor（公式の「A.I.VOICE Editor API」でつなぐ。別売りのソフトが入っている PC でだけ使える）
#   VOICEROID2 など API のないソフトは、書き出した音声ファイルを行に割り当てて使う（to_wav で形をそろえる）。
#   声の名前は、エンジンの (名前, スタイル)。VOICEVOX 以外は「aivis:まお」のように、名前の前にエンジンを付けて持つ。
import os, sys, json, glob, subprocess, urllib.request, urllib.parse

import paths
HERE = paths.HERE; DATA = paths.DATA
NOWIN = 0x08000000
ENG = dict(
    voicevox=dict(label='VOICEVOX', kind='vv', url='http://127.0.0.1:50021', port=50021, own=('voicevox_engine', 'windows-cpu'), app=('VOICEVOX', 'vv-engine')),
    aivis=dict(label='AivisSpeech', kind='vv', url='http://127.0.0.1:10101', port=10101, own=('aivisspeech_engine', 'Windows-x64'), app=('AivisSpeech', 'AivisSpeech-Engine')),
    aivoice=dict(label='A.I.VOICE', kind='aivoice'))
AIV_DLL = 'AI.Talk.Editor.Api.dll'

def exe(eng, conf=None):
    """声のエンジン（run.exe）の場所。なければ None。
       さがす順: 「声の設定」に書いた場所 → このアプリのとなりに置いたエンジン（手元版）→ ふつうにインストールした VOICEVOX / AivisSpeech のアプリの中のエンジン"""
    e = ENG[eng]
    if e['kind'] != 'vv': return None
    c = (((conf if conf is not None else paths.conf()).get('voice') or {}).get('exe') or {}).get(eng) or ''
    cands = [c, os.path.join(c, 'run.exe'), os.path.join(c, e['app'][1], 'run.exe')] if c else []
    cands.append(os.path.join(DATA, *e['own'], 'run.exe'))
    for env in ('LOCALAPPDATA', 'ProgramW6432', 'ProgramFiles'):
        b = os.environ.get(env)
        if not b: continue
        b = os.path.join(b, 'Programs', e['app'][0]) if env == 'LOCALAPPDATA' else os.path.join(b, e['app'][0])
        cands += [os.path.join(b, e['app'][1], 'run.exe'), os.path.join(b, 'run.exe')]
    for p in cands:
        if p and os.path.isfile(p) and os.path.basename(p).lower() == 'run.exe': return p
    return None

def split(name):
    """声の名前 -> (エンジン, そのエンジンでの名前)"""
    e, _, n = str(name).partition(':')
    return (e, n) if n and e in ENG else ('voicevox', str(name))
def join(eng, name): return name if eng == 'voicevox' else f'{eng}:{name}'
def ff():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()
SR = 44100                                                              # 動画エンジン（core.SR）と同じ
def to_wav(src, dst, sr=SR):
    """どんな音声ファイルでも、動画エンジンが読める形（モノラル・16bit・sr Hz の wav）に直して dst に置く"""
    tmp = dst + '.part.wav'
    r = subprocess.run([ff(), '-v', 'error', '-y', '-i', src, '-vn', '-ac', '1', '-ar', str(sr), '-c:a', 'pcm_s16le', tmp], capture_output=True, creationflags=NOWIN)
    if r.returncode != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) < 100:
        if os.path.exists(tmp): os.remove(tmp)
        raise RuntimeError('音声ファイルとして読めませんでした')
    os.replace(tmp, dst); return dst

# ---------- VOICEVOX と同じ形の API（VOICEVOX / AivisSpeech） ----------
def vv(url, path, method='GET', body=None, timeout=600, **q):
    u = url + path + ('?' + urllib.parse.urlencode(q) if q else '')
    r = urllib.request.Request(u, method=method, data=None if body is None else json.dumps(body).encode(), headers={'Content-Type': 'application/json'})
    return urllib.request.urlopen(r, timeout=timeout).read()
def up(eng):
    try: vv(ENG[eng]['url'], '/version', timeout=1.5); return True
    except Exception: return False
def vv_speakers(eng): return [dict(name=s['name'], styles=[st['name'] for st in s['styles']]) for s in json.loads(vv(ENG[eng]['url'], '/speakers', timeout=30))]
def vv_synth(eng, items, sr, done):
    url = ENG[eng]['url']; sp = {}; first = {}
    for s in json.loads(vv(url, '/speakers', timeout=30)):
        for st in s['styles']: sp[(s['name'], st['name'])] = st['id']; first.setdefault(s['name'], st['id'])
    for it in items:
        sid = sp.get((it['name'], it['style']), first.get(it['name']))          # スタイルの名前が変わっていたら、その人の最初のスタイルで作る
        if sid is None: raise RuntimeError(f"{ENG[eng]['label']} に「{it['name']}」という声がありません（「声の設定」でえらび直してください）")
        q = json.loads(vv(url, '/audio_query', 'POST', text=it['text'], speaker=sid))
        q.update(speedScale=it['speed'], pitchScale=it['pitch'], intonationScale=it['inton'], volumeScale=1.0, pauseLengthScale=it.get('pause', .7), prePhonemeLength=.05, postPhonemeLength=.1, outputSamplingRate=sr, outputStereo=False)
        data = vv(url, '/synthesis', 'POST', body=q, speaker=sid)
        with open(it['path'] + '.part', 'wb') as f: f.write(data)
        os.replace(it['path'] + '.part', it['path']); done(it, q.get('kana', ''))

# ---------- A.I.VOICE Editor（公式の API。https://aivoice.jp/manual/editor/api.html ） ----------
#   この PC には A.I.VOICE が入っていないので、ここは公式の説明どおりに書いただけで、動かして確かめてはいない（2026-12-25）。
def aivoice_dll(conf=None):
    c = ((conf or {}).get('voice') or {}).get('aivoice_dll') or ''
    cands = [c] if c else []
    for env in ('ProgramW6432', 'ProgramFiles', 'ProgramFiles(x86)'):
        b = os.environ.get(env)
        if b: cands += [os.path.join(b, 'AI', 'AIVoice', 'AIVoiceEditor', AIV_DLL), os.path.join(b, 'AI', 'AIVoice2', 'AIVoice2Editor', AIV_DLL)]
    for p in cands:
        if os.path.isdir(p): p = os.path.join(p, AIV_DLL)
        if os.path.isfile(p): return p
    return None
def aivoice_open(conf=None):
    dll = aivoice_dll(conf)
    if not dll: raise RuntimeError('A.I.VOICE Editor が見つかりません（入っているのに出ないときは、「声の設定」で AI.Talk.Editor.Api.dll の場所を入れてください）')
    d = os.path.dirname(dll)
    if d not in sys.path: sys.path.append(d)
    import clr
    clr.AddReference('AI.Talk.Editor.Api')
    from AI.Talk.Editor.Api import TtsControl, HostStatus
    t = TtsControl(); hosts = list(t.GetAvailableHostNames())
    if not hosts: raise RuntimeError('A.I.VOICE Editor が見つかりません（インストールされているか、確かめてください）')
    t.Initialize(hosts[0])
    if t.Status == HostStatus.NotRunning: t.StartHost()
    t.Connect(); return t
def aivoice_speakers(conf=None):
    t = aivoice_open(conf)
    try: return [dict(name=str(n), styles=['']) for n in t.VoicePresetNames]
    finally: t.Disconnect()
def aivoice_synth(items, sr, done, conf=None):
    t = aivoice_open(conf); mc0 = None
    try:
        try: mc0 = str(t.MasterControl)
        except Exception: pass
        for it in items:
            t.CurrentVoicePresetName = it['name']
            if mc0:                                                       # 話す速さだけ合わせる（終わったら、エディターの元の値に戻す）
                try: m = json.loads(mc0); m['Speed'] = round(min(4.0, max(.5, float(it['speed']))), 2); t.MasterControl = json.dumps(m)
                except Exception: pass
            t.Text = it['text']; tmp = it['path'] + '.src.wav'
            for p in glob.glob(glob.escape(tmp) + '*'): os.remove(p)
            t.SaveAudioToFile(tmp)
            got = [p for p in glob.glob(glob.escape(tmp) + '*') if not p.lower().endswith('.txt') and os.path.getsize(p) > 100]
            if not got: raise RuntimeError('A.I.VOICE が音声を保存しませんでした（エディターの「音声ファイルパスの指定方法」が「ファイル命名規則」になっていると、ここで指定した場所に保存されません。「毎回指定」にしてください）')
            to_wav(got[0], it['path'], sr)
            for p in glob.glob(glob.escape(tmp) + '*'): os.remove(p)
            done(it, '')
    finally:
        if mc0:
            try: t.MasterControl = mc0
            except Exception: pass
        try: t.Disconnect()
        except Exception: pass

# ---------- まとめ ----------
def speakers(eng, conf=None): return aivoice_speakers(conf) if ENG[eng]['kind'] == 'aivoice' else vv_speakers(eng)
def synth(eng, items, sr, done, conf=None):
    if ENG[eng]['kind'] == 'aivoice': aivoice_synth(items, sr, done, conf)
    else: vv_synth(eng, items, sr, done)
def state(eng, conf=None):
    """'up' = いま動いている / 'can' = この PC にあって、起動できる / 'none' = 見つからない"""
    e = ENG[eng]
    if e['kind'] == 'aivoice': return 'can' if aivoice_dll(conf) else 'none'
    if up(eng): return 'up'                                             # エンジンが見つからなくても、同じ番号で自分で起動してあれば使える（VOICEVOX のアプリを開いている など）
    return 'can' if exe(eng, conf) else 'none'
