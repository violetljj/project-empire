using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace Empire.Update
{
    internal sealed class Controller
    {
        private readonly Shell ui;
        private readonly Channel channel;
        private readonly string saves, preference;
        private readonly ScreenState view = new ScreenState();
        private Installation app;
        private Release offer;
        private CancellationTokenSource pending;
        private bool closing;
        private Action main, alt;

        internal Controller(Shell shell, Channel source, string config, string saves)
        {
            this.saves = saves;
            ui = shell;
            channel = source;
            preference = Path.Combine(config, "location.txt");
            view.Folder = File.Exists(preference) ? File.ReadAllText(preference) :
                Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "ProjectEmpire");
            ui.Primary += () => main?.Invoke();
            ui.Secondary += () => alt?.Invoke();
            ui.Rollback += ConfirmRollback;
            ui.Repair += () => Run(Operation.Repair);
            ui.Browse += Browse;
            ui.FormClosing += (sender, e) =>
            {
                if (pending == null || e.CloseReason == CloseReason.WindowsShutDown) return;
                e.Cancel = true;
                closing = true;
                Cancel();
            };
            ui.Shown += (sender, e) => Check();
        }

        private void Browse()
        {
            if (pending != null || app?.Current != null) return;
            using (var picker = new FolderBrowserDialog {
                Description = "选择存放游戏的文件夹。启动器会在其中建立 ProjectEmpire 目录。",
                ShowNewFolderButton = true
            })
            {
                if (picker.ShowDialog(ui) != DialogResult.OK) return;
                var dir = picker.SelectedPath;
                view.Folder = File.Exists(Path.Combine(dir, ".empire-install")) ? dir : Path.Combine(dir, "ProjectEmpire");
                app = null;
                Check();
            }
        }

        private void ConfirmRollback()
        {
            if (pending != null || app?.HasPrevious != true) return;
            if (MessageBox.Show(ui, "切换到上一个本机版本？会先备份存档，不会用旧进度覆盖当前存档。\n" +
                "切回较早版本后，将暂停自动安装当前更新，直到下一版发布。",
                "代号：帝国", MessageBoxButtons.OKCancel, MessageBoxIcon.Question) == DialogResult.OK)
                Run(Operation.Rollback);
        }

        private void Show(string status, string detail, string label, Action primary, string other = "",
            Action secondary = null, bool error = false)
        {
            var current = app?.Current;
            view.Installed = current?.version ?? "";
            view.Available = offer?.version ?? "";
            view.Notes = (offer ?? current)?.notes ?? "";
            view.Status = status;
            view.Detail = detail;
            view.MainText = label;
            view.AltText = other;
            view.Busy = pending != null;
            view.CanBrowse = !view.Busy && current == null;
            view.CanRepair = !view.Busy && current != null;
            view.CanRollback = !view.Busy && app?.HasPrevious == true;
            view.Error = error;
            view.MainEnabled = primary != null;
            view.Rate = view.Amount = "";
            view.Fraction = -1;
            main = primary;
            alt = secondary;
            ui.Present(view);
        }

        private static string Size(double n) => n >= 1e9 ? $"{n / 1e9:0.0} GB" :
            n >= 1e6 ? $"{n / 1e6:0.0} MB" : $"{n / 1000:0.#} KB";

        private void Check() => Run(Operation.Check);
        private void Install() => Run(Operation.Install);
        private void Cancel()
        {
            pending?.Cancel();
            Show("正在暂停", "已下载并校验的分片会保留。", "请稍候", null);
        }

        private void Ready(string detail = "可从大厅开始新手引导或加入朋友的房间。")
        {
            if (offer != null && offer.serial > app.Current.serial)
                Show("自动更新已暂停", "本机版本可用，也可以手动安装 " + offer.version + "。", "开始游戏", Play, "安装新版", Install);
            else Show("已准备就绪", detail, "开始游戏", Play, "检查更新", Check);
        }

        private void Failed(Exception ex)
        {
            if (ex is Unpublished && app?.Current == null)
            {
                Show("等待首发", "启动器已连接到试玩频道。首版发布后，重新打开即可安装，无需邀请码。",
                    "检查更新", Check);
                view.Notes = "选择游戏存放位置后，首次安装会下载完整游戏。此后打开启动器，只更新有变化的资源包。";
                ui.Present(view);
                return;
            }
            bool paused = ex is OperationCanceledException;
            string detail = paused ? "已完成的分片会保留，继续时无需从头下载。" : ex.Message;
            if (app?.Current != null)
                Show(paused ? "更新已暂停" : "暂时无法更新", detail,
                    "离线游玩", Play, paused ? "继续" : "重试", Check, !paused);
            else Show(paused ? "安装已暂停" : "暂时无法安装", detail,
                    paused ? "继续安装" : "重试", Check, error: !paused);
        }

        private enum Operation { Check, Install, Repair, Rollback, Launch }
        private void Play() => Run(Operation.Launch);

        private async void Run(Operation op)
        {
            if (pending != null) return;
            pending = new CancellationTokenSource();
            var ct = pending.Token;
            Exception failure = null;
            bool first = false;
            try
            {
                Show(op == Operation.Launch ? "正在启动游戏" : op == Operation.Rollback ?
                    "正在校验旧版本" : "正在检查更新", "正在确认本机版本。", "取消", Cancel);
                if (op == Operation.Check)
                {
                    offer = null;
                    app = new Installation(view.Folder, saves, channel.Key);
                }
                if (op == Operation.Launch)
                {
                    Show("正在启动游戏", "正在核对游戏程序。", "请稍候", null);
                    await Task.Run(() => app.Launch());
                }
                else if (op == Operation.Rollback)
                {
                    await Task.Run(() => app.Rollback(ct));
                    offer = null;
                }
                else
                {
                    if (op != Operation.Install) offer = await Task.Run(() => channel.Check(ct), ct);
                    bool update = app.ShouldUpdate(offer);
                    first = app.Current == null && op == Operation.Check;
                    if (!first && (update || op == Operation.Install || op == Operation.Repair))
                    {
                        var selected = op == Operation.Repair && !update && offer.serial > app.Current.serial
                            ? app.Current : offer;
                        Remember();
                        await Apply(selected, ct);
                    }
                    else if (app.Current != null) Remember();
                }
            }
            catch (Exception ex) { failure = ct.IsCancellationRequested ? new OperationCanceledException() : ex; }
            finally { pending.Dispose(); pending = null; }
            if (closing || (op == Operation.Launch && failure == null)) { ui.Close(); return; }
            if (failure != null)
            {
                if (op == Operation.Launch)
                    Show("无法启动游戏", failure.Message, "修复安装", () => Run(Operation.Repair), "重试", Play, true);
                else Failed(failure);
            }
            else if (first)
                Show("准备安装", "首次下载 " + Size(offer.packs.Sum(p => p.bytes)) + " · 安装后占用 " +
                    Size(offer.Files.Sum(f => f.bytes)), "安装游戏", Install);
            else if (op == Operation.Rollback) Ready("版本已切换，存档未覆盖。");
            else Ready();
        }

        private Task Apply(Release next, CancellationToken ct)
        {
            var watch = Stopwatch.StartNew();
            long last = 0;
            Action<string> phase = text => Post(ct, () => Show(text,
                text == "正在下载" ? "下载完成后会自动校验并安装。" : "切换完成前保留原版本。",
                text == "正在下载" ? "暂停下载" : "取消", Cancel));
            Action<long, long> meter = (done, total) => Post(ct, () =>
            {
                if (total == 0) return;
                view.Fraction = Math.Min(1, Math.Max(0, (double)done / total));
                view.Amount = Size(done) + " / " + Size(total);
                if (watch.ElapsedMilliseconds >= 650)
                {
                    view.Rate = Size(Math.Max(0, done - last) / watch.Elapsed.TotalSeconds) + "/s";
                    last = done;
                    watch.Restart();
                }
                ui.Present(view);
            });
            return Task.Run(() => app.Apply(next, channel, phase, meter, ct), ct);
        }

        private void Remember()
        {
            Disk.Folder(Path.GetDirectoryName(preference));
            Disk.Atomic(preference, Encoding.UTF8.GetBytes(view.Folder));
        }

        private void Post(CancellationToken captured, Action callback)
        {
            if (!ui.IsDisposed && !captured.IsCancellationRequested)
                ui.BeginInvoke((Action)(() =>
                {
                    if (pending != null && pending.Token == captured && !captured.IsCancellationRequested) callback();
                }));
        }
    }
}
