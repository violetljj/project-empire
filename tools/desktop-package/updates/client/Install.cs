using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace Empire.Update
{
    internal sealed partial class Installation
    {
        private static string FileAt(string folder, PayloadFile file) =>
            Path.Combine(folder, file.path.Replace('/', Path.DirectorySeparatorChar));

        private static bool Matches(string path, PayloadFile expected)
        {
            var info = new FileInfo(path);
            if (!info.Exists || info.Length != expected.bytes) return false;
            Disk.Plain(path);
            return Digests.FileHash(path) == expected.sha256;
        }

        private static void Verify(string folder, Release release, CancellationToken token)
        {
            // Also reject leftover files (e.g. an obsolete runtime DLL) on repair or rollback.
            if (Disk.Tree(folder).Count() != release.Files.Count())
                throw new InvalidDataException("安装目录文件数量不符。");
            foreach (var f in release.Files)
            {
                token.ThrowIfCancellationRequested();
                if (!Matches(FileAt(folder, f), f)) throw new InvalidDataException("文件校验失败：" + f.path);
            }
        }

        private static void Extract(string folder, string zip, Pack pack, CancellationToken token)
        {
            var expected = pack.files.ToDictionary(f => f.path, StringComparer.Ordinal);
            Disk.Plain(zip);
            if (new FileInfo(zip).Length != pack.bytes || Digests.FileHash(zip) != pack.sha256)
                throw new InvalidDataException("下载文件校验失败。");
            using (var archive = ZipFile.OpenRead(zip))
            {
                foreach (var entry in archive.Entries)
                {
                    token.ThrowIfCancellationRequested();
                    if (!expected.TryGetValue(entry.FullName, out var f) || f.bytes != entry.Length)
                        throw new InvalidDataException("压缩包与签名清单不匹配。");
                    expected.Remove(entry.FullName);
                    var path = FileAt(folder, f);
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    using (var source = entry.Open())
                    using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                    {
                        var buffer = new byte[128 * 1024];
                        int n;
                        while ((n = source.Read(buffer, 0, buffer.Length)) > 0)
                        {
                            token.ThrowIfCancellationRequested();
                            if (output.Length + n > f.bytes) throw new InvalidDataException("文件大小异常。");
                            output.Write(buffer, 0, n);
                        }
                    }
                }
            }
            if (expected.Count != 0) throw new InvalidDataException("更新包中缺少必要文件。");
        }

        private void Retire(string id)
        {
            if (id == null || id == state.active || id == state.previous) return;
            var old = ReadSlot(id);
            var folder = Game(id);
            // Never remove an unexpected file a player has placed under an old version.
            var owned = new HashSet<string>(old.Files.Select(f => FileAt(folder, f)), StringComparer.OrdinalIgnoreCase);
            owned.Add(Path.Combine(Dir(id), "version.sig"));
            if (Disk.Tree(Dir(id)).All(p => owned.Contains(p))) Disk.Discard(Root, id);
        }

        private void EnsureRoot()
        {
            Disk.Folder(Root);
            if (!File.Exists(Mark))
            {
                if (Directory.EnumerateFileSystemEntries(Root).Any()) throw new IOException("请选择空的安装目录。");
                Disk.Atomic(Mark, System.Text.Encoding.ASCII.GetBytes(stamp));
            }
            if (File.ReadAllText(Mark) != stamp) throw new IOException("请选择同一发布渠道的安装目录。");
        }

        private static void CleanDownloads(string cache)
        {
            // A user might put notes or backups here. Delete only files named by our transfer code.
            foreach (var path in Directory.EnumerateFiles(cache))
            {
                var name = Path.GetFileName(path);
                if (!System.Text.RegularExpressions.Regex.IsMatch(name,
                    @"\A[0-9a-f]{64}\.zip(?:\.joining|\.[0-9]+\.part)?\z")) continue;
                Disk.Plain(path);
                File.Delete(path);
            }
            if (!Directory.EnumerateFileSystemEntries(cache).Any()) Directory.Delete(cache);
        }

        // Runs on a worker thread, not on the WinForms synchronization context.
        internal async Task Apply(Release next, Channel source, Action<string> phase,
            Action<long, long> progress, CancellationToken token)
        {
            RequireClosed();
            bool repairing = Current?.Id == next.Id;
            // Only the pinned, signed active version can be repaired below the high-water mark.
            if (!repairing) ShouldUpdate(next);
            EnsureRoot();
            var cache = Path.Combine(Root, ".downloads");
            var id = Guid.NewGuid().ToString("N");
            var folder = Game(id);
            var oldPrevious = state.previous;
            bool installed = false;
            try
            {
                phase("正在核对本机文件");
                var need = new List<Pack>();
                if (Current != null && Directory.Exists(Active)) Disk.Tree(Active).Count();
                foreach (Pack p in next.packs)
                {
                    bool reuse = Current != null;
                    foreach (var f in p.files)
                    {
                        token.ThrowIfCancellationRequested();
                        if (!reuse || !Matches(FileAt(Active, f), f)) { reuse = false; break; }
                    }
                    if (!reuse) need.Add(p);
                }
                if (Current?.Id == next.Id && need.Count == 0 &&
                    Disk.Tree(Active).Count() == next.Files.Count()) return;

                Disk.Folder(cache);
                Disk.Tree(cache).Count();
                long required = next.Files.Sum(f => f.bytes) + need.Sum(p => p.bytes)
                    + (need.Count > 0 ? need.Max(p => p.bytes) : 0);
                var requested = new HashSet<string>(need.Select(p => p.sha256));
                long reusable = Directory.EnumerateFiles(cache)
                    .Where(path => requested.Contains(Path.GetFileName(path).Split('.')[0]))
                    .Sum(path => new FileInfo(path).Length);
                if (new DriveInfo(Path.GetPathRoot(Root)).AvailableFreeSpace + reusable < required)
                    throw new IOException("空间不足，请预留新版本和下载缓存所需的磁盘空间。");
                if (need.Count > 0)
                {
                    phase("正在下载");
                    await source.Fetch(need.ToArray(), cache, progress, token).ConfigureAwait(false);
                }

                phase("正在安装");
                token.ThrowIfCancellationRequested();
                Disk.Folder(folder);
                foreach (Pack p in next.packs)
                {
                    token.ThrowIfCancellationRequested();
                    if (need.Contains(p))
                        Extract(folder, Path.Combine(cache, p.sha256 + ".zip"), p, token);
                    else
                        foreach (var f in p.files)
                        {
                            token.ThrowIfCancellationRequested();
                            string path = FileAt(folder, f);
                            Directory.CreateDirectory(Path.GetDirectoryName(path));
                            File.Copy(FileAt(Active, f), path);
                        }
                }

                phase("正在验证新版本");
                Verify(folder, next, token);
                Disk.Atomic(Path.Combine(Dir(id), "version.sig"), next.Signed);
                phase("正在保护存档并切换版本");
                var previous = repairing ? state.previous : state.active;
                var retired = repairing ? state.active : oldPrevious;
                Switch(new Slots { active = id, previous = previous, highest = repairing ? state.highest : next.serial,
                    digest = repairing ? state.digest : next.Id, hold = repairing ? state.hold : 0 }, next, token);
                installed = true;
                Disk.BestEffort(() => CleanDownloads(cache));
                Disk.BestEffort(() => Retire(retired));
            }
            finally
            {
                if (!installed) Disk.BestEffort(() => Disk.Discard(Root, id));
            }
        }
    }
}
