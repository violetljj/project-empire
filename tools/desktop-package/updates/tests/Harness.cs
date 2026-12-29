using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Threading;
using System.Windows.Forms;

namespace Empire.Update
{
    // Only compiled into the test executable. No loopback, command mode or test keys in the player.
    internal static class Harness
    {
        internal static int Run(string[] args)
        {
            try
            {
                string op = args[0], root = args[1];
                var ct = CancellationToken.None;
                string saves = Path.Combine(root, "profile", "saves");
                using (var channel = new Channel(op == "live" || op == "live-ui" ? null : args[2]))
                {
                    if (op == "live")
                    {
                        var live = channel.Check(ct).GetAwaiter().GetResult();
                        var pack = live.packs.OrderByDescending(p => p.bytes).First();
                        using (var probe = new Transfer(channel.Repo))
                        {
                            var blob = probe.ProbeAsync(pack.sha256, pack.bytes, ct).GetAwaiter().GetResult();
                            if (Digests.Hash(blob) != pack.parts[0]) throw new InvalidDataException("CNB range");
                            Console.WriteLine("signed:" + live.version + " " + pack.parts[0]);
                        }
                        return 0;
                    }
                    if (op == "live-ui")
                        return ExerciseWindow(channel, root, saves, "first", args[2], true);
                    if (op == "ui")
                        return ExerciseWindow(channel, root, saves, args[3], args[4]);
                    var app = new Installation(Path.Combine(root, "ProjectEmpire"), saves, channel.Key);
                    if (op == "rollback") app.Rollback(ct);
                    else if (op == "repair-current")
                        app.Apply(app.Current, channel, Console.WriteLine, null, ct).GetAwaiter().GetResult();
                    else if (op == "play") app.Launch();
                    else
                    {
                        var offer = channel.Check(ct).GetAwaiter().GetResult();
                        bool update = app.ShouldUpdate(offer);
                        if (op == "install" || update)
                            app.Apply(offer, channel, Console.WriteLine, null, ct).GetAwaiter().GetResult();
                    }
                    Console.WriteLine("Active: " + app.Current?.version);
                }
                return 0;
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine(ex);
                return 1;
            }
        }

        private static int ExerciseWindow(Channel channel, string root, string saves, string mode, string picture,
            bool full = false)
        {
            string config = Path.Combine(root, "profile");
            Directory.CreateDirectory(config);
            File.WriteAllText(Path.Combine(config, "location.txt"), Path.Combine(root, "ProjectEmpire"));
            using (var ui = new Shell { ShowInTaskbar = false, Opacity = 0 })
            using (var timer = new System.Windows.Forms.Timer { Interval = 60 })
            {
                new Controller(ui, channel, config, saves);
                int ticks = 0;
                bool installed = false, success = false;
                var clock = System.Diagnostics.Stopwatch.StartNew();
                string phase = null;
                timer.Tick += (_, __) =>
                {
                    var main = (Button)ui.Controls["主操作"];
                    if (full && (ticks % 300 == 0 || phase != ui.AccessibleDescription))
                    {
                        phase = ui.AccessibleDescription;
                        Console.WriteLine(clock.ElapsedMilliseconds + "ms " + phase + " " +
                            ui.Controls["查看详情"].AccessibleDescription);
                    }
                    if (++ticks >= (full ? 54000 : 600) || (full && main.Text == "重试"))
                    {
                        timer.Stop();
                        Console.Error.WriteLine("UI timeout: " + main.Text + ": " + ui.Controls["查看详情"].AccessibleDescription);
                        ui.Close();
                        return;
                    }
                    if (mode == "first" && main.Text == "安装游戏" && !installed)
                    {
                        using (var bmp = new Bitmap(ui.Width, ui.Height))
                        {
                            ui.DrawToBitmap(bmp, ui.ClientRectangle);
                            bmp.Save(picture, ImageFormat.Png);
                        }
                        installed = true;
                        main.PerformClick();
                        return;
                    }
                    if (main.Text != (mode == "offline" ? "离线游玩" : "开始游戏")) return;
                    success = mode != "first" || installed;
                    timer.Stop();
                    if (mode == "offline") main.PerformClick();
                    else ui.Close();
                };
                timer.Start();
                Application.Run(ui);
                return success ? 0 : 2;
            }
        }
    }
}
