// 放課後シアタースタジオ.exe（入り口）の中身。
//   はじめて開いたとき: 動かすのに必要な部品（Python と、絵・動画・画面・AI の部品）を、部品.tsv のとおりに公式の配布元からダウンロードし、
//                       中身（SHA-256）を確かめてから、プログラム\python に入れる。入れる先はこのフォルダーの中だけで、Windows の設定は変えない。
//   2 回目から:         窓を出さずに、プログラム\python\pythonw.exe で プログラム\app.py（アプリの本体）を起動するだけ。
//   放課後シアタースタジオ.exe --prepare … 窓を出さずに準備だけをする（記録は プログラム\準備の記録.txt。終わりの番号 0 = できた）。
// 作り直すとき: プログラム\exeを作り直す.bat（Windows に入っている C# コンパイラだけで作れる）
using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("放課後シアター スタジオ")]
[assembly: AssemblyProduct("放課後シアター スタジオ")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

static class Where {
    public const string Title = "放課後シアター スタジオ";
    public const int PyMax = 100;                          // プログラム\python の場所の長さの上限（中に入る部品のファイル名が長いので、これより長い場所では入れられない）
    public static readonly string Dir = AppDomain.CurrentDomain.BaseDirectory;
    public static string Prog { get { return Path.Combine(Dir, "プログラム"); } }
    public static string PyDir { get { return Path.Combine(Prog, "python"); } }
    public static string PartsFile { get { return Path.Combine(Prog, "部品.tsv"); } }
    public static string App { get { return Path.Combine(Prog, "app.py"); } }
    public static string Parts() { return File.ReadAllText(PartsFile, Encoding.UTF8).Replace("\r", ""); }
    public static string Hex(byte[] b) { return BitConverter.ToString(b).Replace("-", "").ToLowerInvariant(); }
    public static string Sha(string s) { using (var h = SHA256.Create()) return Hex(h.ComputeHash(Encoding.UTF8.GetBytes(s))); }
    public static string ShaFile(string p) { using (var h = SHA256.Create()) using (var f = File.OpenRead(p)) return Hex(h.ComputeHash(f)); }
    public static bool Prepared { get { try { return File.Exists(Path.Combine(PyDir, "pythonw.exe")) && File.ReadAllText(Path.Combine(PyDir, "準備ずみ.txt")).Trim() == Sha(Parts()); } catch { return false; } } }
    public static string StartApp() {                      // アプリの本体を起動する。だめなら、わけを返す
        try { Process.Start(new ProcessStartInfo(Path.Combine(PyDir, "pythonw.exe"), "-X utf8 \"" + App + "\"") { WorkingDirectory = Prog, UseShellExecute = false }); return null; }
        catch (Exception e) { return e.Message; }
    }
}

// はじめの準備そのもの（窓からも、--prepare からも使う）
class Prep {
    public Action<string> Say = delegate { }; public Action<int> Progress = delegate { }; public Action Working = delegate { };
    public volatile bool Stopped; public volatile Process Proc;
    void Check() { if (Stopped) throw new OperationCanceledException(); }
    static string NameOf(string url) { return url.Substring(url.LastIndexOf('/') + 1); }
    public void Run() {
        ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
        string tmp = Path.Combine(Where.Prog, "_準備中"), get = Path.Combine(tmp, "d"), py = Path.Combine(tmp, "python");
        if (Where.PyDir.Length > Where.PyMax) throw new Exception("このアプリのフォルダーの場所が長すぎます。D:\\放課後シアタースタジオ のような短い場所に動かしてから、もう一度ためしてください。\r\n（いまの場所: " + Where.Dir + "）");
        try { Directory.CreateDirectory(get); } catch (UnauthorizedAccessException) { throw new Exception("このフォルダーには書きこめません。デスクトップやドキュメントなど、別の場所に動かしてください: " + Where.Dir); }
        try { if (new DriveInfo(Path.GetPathRoot(Path.GetFullPath(Where.Dir))).AvailableFreeSpace < 1200L << 20) throw new Exception("空き容量が足りません（1.2GB くらい必要です）。"); } catch (ArgumentException) { }
        string text = Where.Parts(); var rows = text.Split('\n').Where(l => l != "").Select(l => l.Split('\t')).ToList(); double sum = rows.Sum(x => double.Parse(x[3])), sofar = 0;
        foreach (var x in rows) {
            Check(); string q = Path.Combine(get, NameOf(x[4])), n = x[0] + " " + x[1];
            if (!File.Exists(q) || Where.ShaFile(q) != x[2]) { Say(n + " をダウンロードしています…（" + (double.Parse(x[3]) / 1e6).ToString("0.0") + "MB）"); Download(x.Skip(4).ToArray(), q, x[2], n, sofar, sum); }
            sofar += double.Parse(x[3]); Progress((int)Math.Min(100, 100 * sofar / sum));
        }
        Check(); Working(); Say("部品を入れています…（数分かかることがあります）");
        if (Directory.Exists(py)) Directory.Delete(py, true);
        string zip = Path.Combine(get, NameOf(rows[0][4]));                                             // 1 行目は Python
        ZipFile.ExtractToDirectory(zip, py);
        File.WriteAllText(Directory.GetFiles(py, "python3*._pth")[0], Path.GetFileName(Directory.GetFiles(py, "python3*.zip")[0]) + "\r\n.\r\nLib\\site-packages\r\n..\r\n", new UTF8Encoding(false));      // 「..」= プログラム（アプリの .py の場所）
        Check();                                                                                        // 準備.py が、ダウンロードした部品（.whl / .tar.gz）を、いま開いた Python に入れる
        var p = new Process { StartInfo = new ProcessStartInfo(Path.Combine(py, "python.exe"), "-B -u -X utf8 \"" + Path.Combine(Where.Prog, "準備.py") + "\" \"" + get + "\"") { UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true, StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8, WorkingDirectory = Where.Prog } };
        DataReceivedEventHandler h = (s, e) => { if (e.Data != null) Say(e.Data); }; p.OutputDataReceived += h; p.ErrorDataReceived += h;
        p.Start(); Proc = p; p.BeginOutputReadLine(); p.BeginErrorReadLine(); p.WaitForExit(); Proc = null; Check();
        if (p.ExitCode != 0) throw new Exception("部品を入れられませんでした（" + p.ExitCode + "）。ウイルス対策ソフトが止めていないか確かめてください。");
        File.WriteAllText(Path.Combine(py, "準備ずみ.txt"), Where.Sha(text));
        for (int i = 0; ; i++) try { if (Directory.Exists(Where.PyDir)) Directory.Delete(Where.PyDir, true); Directory.Move(py, Where.PyDir); break; } catch (Exception e) { if (i >= 40 || !(e is IOException || e is UnauthorizedAccessException)) throw; Thread.Sleep(500); }      // ウイルス対策ソフトが調べている間は動かせない
        try { Directory.Delete(tmp, true); } catch { }
    }
    void Download(string[] urls, string q, string sha, string name, double sofar, double sum) {
        string err = "";
        for (int i = 0; i < 3 * urls.Length; i++) {
            Check();
            try {
                var w = (HttpWebRequest)WebRequest.Create(urls[i % urls.Length]); w.UserAgent = "Mozilla/5.0"; w.Timeout = w.ReadWriteTimeout = 30000;
                using (var r = w.GetResponse()) using (var a = r.GetResponseStream()) using (var b = File.Create(q)) {
                    var buf = new byte[1 << 16]; int k, last = -1; double n = sofar;
                    while ((k = a.Read(buf, 0, buf.Length)) > 0) { Check(); b.Write(buf, 0, k); n += k; int pc = (int)Math.Min(100, 100 * n / sum); if (pc != last) { last = pc; Progress(pc); } }
                }
                if (Where.ShaFile(q) == sha) return;
                err = "中身が正しくありませんでした";
            } catch (OperationCanceledException) { throw; } catch (Exception e) { err = e.Message; }
            try { File.Delete(q); } catch { }
            Thread.Sleep(1000);
        }
        throw new Exception(name + " をダウンロードできませんでした: " + err + "\r\nインターネットにつながっているか確かめてください。");
    }
}

class Setup : Form {
    readonly Label head = new Label(), foot = new Label(); readonly TextBox log = new TextBox(); readonly ProgressBar bar = new ProgressBar();
    readonly Button go = B("準備を始める"), stop = B("中止"), quit = B("閉じる"); bool busy; Prep prep;
    static Button B(string s) { return new Button { Text = s, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Padding = new Padding(12, 4, 12, 4), Margin = new Padding(0, 0, 8, 0), FlatStyle = FlatStyle.System }; }

    Setup() {
        Text = Where.Title + " " + Assembly.GetExecutingAssembly().GetName().Version.ToString(3) + " ― はじめの準備"; Font = new Font("Yu Gothic UI", 10.5f); AutoScaleMode = AutoScaleMode.Dpi; ClientSize = new Size(720, 470); MinimumSize = new Size(560, 400); StartPosition = FormStartPosition.CenterScreen;
        try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
        var t = new TableLayoutPanel { Dock = DockStyle.Fill, ColumnCount = 1, RowCount = 5, Padding = new Padding(16) }; t.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        foreach (var r in new[] { new RowStyle(SizeType.AutoSize), new RowStyle(SizeType.Percent, 100), new RowStyle(SizeType.Absolute, 16), new RowStyle(SizeType.AutoSize), new RowStyle(SizeType.AutoSize) }) t.RowStyles.Add(r);
        head.AutoSize = true; head.Font = new Font(Font.FontFamily, 13f, FontStyle.Bold); head.Margin = new Padding(0, 0, 0, 10); head.Text = "はじめに、動かすのに必要な部品を入れます";
        log.Dock = DockStyle.Fill; log.Multiline = true; log.ReadOnly = true; log.ScrollBars = ScrollBars.Vertical; log.BackColor = Color.White; log.Margin = new Padding(0); log.AccessibleName = "ようす"; log.MaxLength = 0; log.TabStop = false;
        bar.Dock = DockStyle.Fill; bar.Margin = new Padding(0, 6, 0, 2); bar.MarqueeAnimationSpeed = 30; foot.AutoSize = true; foot.ForeColor = Color.DimGray; foot.Margin = new Padding(0, 2, 0, 0);
        foot.Text = "準備が終わると、アプリがそのまま開きます。2 回目からは、この窓は出ません。";
        var row = new FlowLayoutPanel { AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Dock = DockStyle.Fill, Margin = new Padding(0, 10, 0, 8) }; row.Controls.AddRange(new Control[] { go, stop, quit });
        t.Controls.Add(head); t.Controls.Add(log); t.Controls.Add(bar); t.Controls.Add(row); t.Controls.Add(foot); Controls.Add(t);
        go.Font = new Font(Font, FontStyle.Bold); stop.Enabled = false; AcceptButton = go;
        Say("約 130MB をダウンロードします（はじめの 1 回だけ）。インターネットにつないで、「準備を始める」を押してください。\r\n");
        Say("ダウンロード元: python.org（Python）、pypi.org（絵・動画・画面・AI の部品）。どれを入れるかは、プログラム\\部品.tsv に書いてあります。");
        Say("入れる先は、このフォルダーの中だけです（入れたあとは、ぜんぶで約 400MB）。Windows の設定は変えません。いらなくなったら、フォルダーごと消せば元どおりです。");
        Say("ゲームの素材と、声のソフトは入っていません（なくても、動画は作れます）。");
        go.Click += delegate { Start(); }; stop.Click += delegate { Stop(); }; quit.Click += delegate { Close(); };
        FormClosing += (s, e) => { if (busy && !Stop()) e.Cancel = true; };
        Shown += delegate { if (Environment.GetEnvironmentVariable("BA_SETUP_AUTO") == "1") Start(); };      // 点検用: ボタンを押さなくても、準備を始める
    }
    void Ui(Action a) { try { if (!IsDisposed && IsHandleCreated) BeginInvoke(a); } catch (InvalidOperationException) { } }
    void Say(string s) { log.AppendText(s + "\r\n"); }
    void Busy(bool b) { busy = b; go.Enabled = quit.Enabled = !b; stop.Enabled = b; bar.Value = 0; bar.Style = b ? ProgressBarStyle.Marquee : ProgressBarStyle.Blocks; }
    bool Stop() {
        if (!busy) return true;
        if (MessageBox.Show(this, "準備を途中でやめますか？\n次に開いたときに、もう一度始められます。", Where.Title, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return false;
        if (!busy) return true;
        var pr = prep; if (pr == null) return true; pr.Stopped = true; var p = pr.Proc;
        if (p != null) try { Process.Start(new ProcessStartInfo("taskkill", "/PID " + p.Id + " /T /F") { UseShellExecute = false, CreateNoWindow = true }).WaitForExit(10000); } catch { }      // ここで始めたものだけを止める
        return true;
    }
    void Start() {
        log.Clear(); var pr = prep = new Prep(); Busy(true); head.Text = "準備しています…";
        pr.Say = s => Ui(delegate { Say(s); }); pr.Progress = pc => Ui(delegate { if (busy) { bar.Style = ProgressBarStyle.Blocks; bar.Value = pc; head.Text = "準備しています…（ダウンロード " + pc + "%）"; } }); pr.Working = () => Ui(delegate { if (busy) { bar.Style = ProgressBarStyle.Marquee; head.Text = "準備しています…（部品を入れています）"; } });
        ThreadPool.QueueUserWorkItem(delegate {
            string err = null; try { pr.Run(); } catch (OperationCanceledException) { err = ""; } catch (Exception e) { err = e.Message; }
            Ui(delegate {
                bool cut = pr.Stopped; Busy(false);
                if (err == null) {
                    head.Text = "準備ができました。アプリを開きます…"; string e2 = Where.StartApp();
                    if (e2 == null) { var tm = new System.Windows.Forms.Timer { Interval = 1500 }; tm.Tick += delegate { tm.Stop(); Close(); }; tm.Start(); go.Enabled = false; return; }
                    head.Text = "アプリを開けませんでした（下を見てください）"; Say(e2); return;
                }
                if (cut || err == "") head.Text = "準備を途中でやめました"; else { head.Text = "準備できませんでした（下を見てください）"; Say(err); }
                Say("「準備を始める」で、もう一度ためせます（ダウンロードずみのものは、そのまま使います）。");
            });
        });
    }

    [STAThread] static int Main(string[] args) {
        if (!File.Exists(Where.App) || !File.Exists(Where.PartsFile)) {
            MessageBox.Show("「プログラム」フォルダーが見つかりません。\n\nzip の中から直接開いたときは、zip を右クリックして「すべて展開」してから、出てきたフォルダーの中の exe を開いてください。\nこの exe は、いっしょに入っているフォルダーと同じ場所に置いたまま使ってください。", Where.Title, MessageBoxButtons.OK, MessageBoxIcon.Warning); return 1;
        }
        if (args.Contains("--prepare")) {                 // 窓を出さずに、準備だけをする
            string rec = Path.Combine(Where.Prog, "準備の記録.txt"); var sb = new object(); int last = -10;
            Action<string> w = s => { lock (sb) try { File.AppendAllText(rec, DateTime.Now.ToString("HH:mm:ss") + " " + s + "\r\n", new UTF8Encoding(false)); } catch { } };
            if (Where.Prepared) { w("もう準備ができています。"); return 0; }
            var pr = new Prep(); pr.Say = w; pr.Progress = pc => { if (pc >= last + 10) { last = pc; w("ダウンロード " + pc + "%"); } };
            try { pr.Run(); return 0; } catch (Exception e) { w("準備できませんでした: " + e.Message); return 2; }
        }
        if (Where.Prepared) {
            string err = Where.StartApp(); if (err == null) return 0;
            MessageBox.Show("起動できませんでした。\n" + err, Where.Title, MessageBoxButtons.OK, MessageBoxIcon.Error); return 1;
        }
        Application.EnableVisualStyles(); Application.SetCompatibleTextRenderingDefault(false); Application.Run(new Setup()); return 0;
    }
}
