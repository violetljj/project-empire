using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Text;
using System.Threading;

namespace Empire.Update
{
    // The one replaceable file is the commit point. Both version directories are immutable.
    [DataContract]
    internal sealed class Slots
    {
        [DataMember] public string active { get; set; }
        [DataMember] public string previous { get; set; }
        [DataMember] public int highest { get; set; }
        [DataMember] public string digest { get; set; }
        [DataMember] public int hold { get; set; }
    }

    internal static class Disk
    {
        public static void Plain(string path)
        {
            if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                throw new IOException("安装目录中有重定向链接，请选择独立文件夹。");
        }

        public static void Folder(string path)
        {
            var dir = new DirectoryInfo(path);
            for (var d = dir; d != null; d = d.Parent)
                if (d.Exists) Plain(d.FullName);
            dir.Create();
            Plain(dir.FullName);
        }

        public static void Atomic(string file, byte[] data)
        {
            string tmp = file + "." + Guid.NewGuid().ToString("N");
            try
            {
                using (var stream = new FileStream(tmp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    stream.Write(data, 0, data.Length);
                    stream.Flush(true);
                }
                if (File.Exists(file)) { Plain(file); File.Replace(tmp, file, null); }
                else File.Move(tmp, file);
            }
            finally { if (File.Exists(tmp)) File.Delete(tmp); }
        }

        public static IEnumerable<string> Tree(string folder)
        {
            Plain(folder);
            foreach (string path in Directory.EnumerateFileSystemEntries(folder))
            {
                Plain(path);
                if (!Directory.Exists(path)) yield return path;
                else foreach (var child in Tree(path)) yield return child;
            }
        }

        // Only for launcher-created, disposable paths, not arbitrary game folders or save backups.
        public static void Discard(string parent, string name)
        {
            if (Path.GetFileName(name) != name || name == "." || name == "..") throw new IOException();
            string folder = Path.Combine(parent, name);
            if (!Directory.Exists(folder)) return;
            Tree(folder).Count(); // refuse links at every depth before removing a tree
            Directory.Delete(folder, true);
        }

        public static void BestEffort(Action work)
        {
            try { work(); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }

    internal sealed partial class Installation
    {
        public readonly string Root;
        private readonly string saves;
        private readonly byte[] publicKey;
        private readonly string stamp;
        private Slots state = new Slots();
        public Release Current { get; private set; }
        internal bool HasPrevious => state.previous != null;
        internal string Active => Game(state.active);
        private string Pointer => Path.Combine(Root, "current.json");
        private string Dir(string id)
        {
            if (!Guid.TryParseExact(id, "N", out _)) throw new InvalidDataException("安装记录不完整。");
            return Path.Combine(Root, id);
        }
        private string Game(string id) => Path.Combine(Dir(id), "game");
        private string Mark => Path.Combine(Root, ".empire-install");

        internal Installation(string root, string saves, byte[] publicKey)
        {
            Root = Path.GetFullPath(root);
            this.publicKey = publicKey;
            this.saves = saves;
            stamp = Digests.Hash(publicKey);
            if (!Directory.Exists(Root)) return;
            Disk.Plain(Root);
            if (!File.Exists(Mark))
            {
                if (Directory.EnumerateFileSystemEntries(Root).Any())
                    throw new IOException("请选择空文件夹，或已有的代号帝国启动器安装位置。");
                return;
            }
            if (File.ReadAllText(Mark) != stamp) throw new IOException("此目录属于另一发行渠道，请重新选择。");
            if (!File.Exists(Pointer)) return;
            Disk.Plain(Pointer);
            state = Json.Read<Slots>(File.ReadAllBytes(Pointer));
            if (state?.active == null) throw new IOException("本地安装记录已损坏，请选择新目录。");
            Current = ReadSlot(state.active);
            if (Current.serial > state.highest || (Current.serial == state.highest && Current.Id != state.digest))
                throw new InvalidDataException("本机版本记录不一致。");
        }

        private Release ReadSlot(string id)
        {
            string path = Path.Combine(Dir(id), "version.sig");
            Disk.Plain(Dir(id));
            Disk.Plain(path);
            return Release.Open(File.ReadAllBytes(path), publicKey);
        }

        internal bool ShouldUpdate(Release next)
        {
            if (next.serial < state.highest || (next.serial == state.highest && next.Id != state.digest))
                throw new InvalidDataException("服务器版本过旧或序号被重复使用，已保留本机版本。");
            return Current != null && next.serial > Current.serial && next.serial > state.hold;
        }

        public static void RequireClosed()
        {
#if !TESTING
            var clients = Process.GetProcessesByName("empire-client");
            foreach (var process in clients) process.Dispose();
            if (clients.Length != 0) throw new IOException("请先退出游戏，再切换版本。");
#endif
        }

        public void Launch()
        {
            Disk.Plain(Active);
            var file = Current.Files.Single(f => f.path == Release.Exe);
            var program = Path.Combine(Active, Release.Exe);
            if (!Matches(program, file)) throw new IOException("程序文件不完整，请点击「修复」。");
            var start = new ProcessStartInfo(program) { WorkingDirectory = Active, UseShellExecute = false };
            foreach (var env in new[] { "BEVY_ASSET_ROOT", "EMPIRE_ASSET_WATCH", "NODE_OPTIONS", "NODE_PATH" })
                start.EnvironmentVariables.Remove(env);
#if TESTING
            start.EnvironmentVariables["EMPIRE_LAUNCH_TEST"] = Path.Combine(Root, "started.txt");
#endif
            using (Process.Start(start)) { }
        }

        private void Backup(CancellationToken token)
        {
            if (Current == null || !Directory.Exists(saves)) return;
            var dest = Path.Combine(Root, "backups", DateTime.UtcNow.ToString("yyyyMMdd-HHmmss") + "-" +
                Current.serial + "-" + Guid.NewGuid().ToString("N").Substring(0, 6));
            foreach (string path in Disk.Tree(saves))
            {
                token.ThrowIfCancellationRequested();
                string file = Path.Combine(dest, path.Substring(saves.Length + 1));
                Disk.Folder(Path.GetDirectoryName(file));
                File.Copy(path, file);
            }
        }

        private void Switch(Slots next, Release release, CancellationToken token)
        {
            RequireClosed();
            Backup(token);
            token.ThrowIfCancellationRequested();
            RequireClosed();
            Disk.Atomic(Pointer, Json.Write(next));
            state = next;
            Current = release;
        }

        public void Rollback(CancellationToken token)
        {
            if (!HasPrevious) throw new IOException("没有可回退的版本。");
            var old = ReadSlot(state.previous);
            Verify(Game(state.previous), old, token);
            Switch(new Slots {
                active = state.previous, previous = state.active, highest = state.highest,
                digest = state.digest, hold = old.serial < state.highest ? state.highest : 0
            }, old, token);
        }
    }
}
