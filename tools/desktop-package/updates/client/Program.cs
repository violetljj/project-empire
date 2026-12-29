using System;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

[assembly: AssemblyTitle("代号：帝国 · 启动器")]
[assembly: AssemblyProduct("Project Empire")]
[assembly: AssemblyVersion("1.0.0.0")]

namespace Empire.Update
{
    internal sealed class ScreenState
    {
        public string Installed = "", Available = "", Folder = "", Notes = "", Status = "", Detail = "";
        public string MainText = "", AltText = "", Rate = "", Amount = "";
        public double Fraction = -1;
        public bool MainEnabled, CanBrowse, CanRepair, CanRollback, Error, Busy;
    }

    internal static class Program
    {
        [STAThread]
        private static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
#if TESTING
            return Harness.Run(args);
#else
            try
            {
                using (var single = new Mutex(true, @"Local\ProjectEmpire.Launcher.v1", out bool owned))
                {
                    if (!owned)
                    {
                        MessageBox.Show("启动器已打开，请切换至原窗口。", "代号：帝国");
                        return 1;
                    }
                    using (var channel = new Channel())
                    using (var shell = new Shell())
                    {
                        var profile = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                            "ProjectEmpireLauncher", Digests.Hash(channel.Key).Substring(0, 16));
                        var saves = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData),
                            "ProjectEmpire", "saves");
                        new Controller(shell, channel, profile, saves);
                        Application.Run(shell);
                    }
                }
                return 0;
            }
            catch (Exception ex)
            {
                MessageBox.Show("无法打开启动器：" + ex.Message, "代号：帝国");
                return 1;
            }
#endif
        }
    }
}
