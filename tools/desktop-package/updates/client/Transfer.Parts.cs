using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Runtime.ExceptionServices;
using System.Threading;
using System.Threading.Tasks;

namespace Empire.Update
{
    internal sealed partial class Transfer
    {
        private sealed class Meter
        {
            private readonly Action<long, long> report;
            private readonly Stopwatch clock = Stopwatch.StartNew();
            private readonly long total;
            private long received;

            public Meter(Action<long, long> report, long total)
            {
                this.report = report;
                this.total = total;
            }

            public void Add(long change, bool flush = false)
            {
                lock (clock)
                {
                    received += change;
                    if (flush || clock.ElapsedMilliseconds >= 100)
                    {
                        report?.Invoke(received, total);
                        clock.Restart();
                    }
                }
            }
        }

        private sealed class Pending
        {
            public Pack Pack;
            public string Zip;
            public int Remaining;

            public string Part(int i) => Zip + "." + i + ".part";
            public int Size(int i) => (int)Math.Min(PartSize, Pack.bytes - (long)i * PartSize);
        }

        public async Task DownloadAsync(Pack[] packs, string cache, Action<long, long> progress,
            CancellationToken token)
        {
            using (var stop = CancellationTokenSource.CreateLinkedTokenSource(token, lifetime.Token))
            {
                // Never hash a previously downloaded package on the WinForms thread.
                try
                {
                    await Task.Run(() => Download(packs, cache, progress, stop), stop.Token).ConfigureAwait(false);
                }
                catch (Exception) when (token.IsCancellationRequested || lifetime.IsCancellationRequested)
                {
                    throw new OperationCanceledException(stop.Token);
                }
            }
        }

        private static long ValidatePacks(Pack[] packs)
        {
            var seen = new HashSet<string>(StringComparer.Ordinal);
            long sum = 0;
            foreach (var p in packs)
            {
                if (p == null || !IsDigest(p.sha256) || !seen.Add(p.sha256) || p.bytes <= 0 ||
                    p.parts == null || p.parts.Length != 1 + (p.bytes - 1) / PartSize ||
                    !Array.TrueForAll(p.parts, IsDigest) || (p.parts.Length == 1 && p.parts[0] != p.sha256))
                    throw new InvalidDataException("下载分片清单无效。");
                sum = checked(sum + p.bytes);
            }
            return sum;
        }

        private async Task Download(Pack[] packs, string cache, Action<long, long> progress,
            CancellationTokenSource stop)
        {
            var token = stop.Token;
            var meter = new Meter(progress, ValidatePacks(packs));
            var queue = new List<(Pending file, int index)>();
            foreach (var p in packs)
            {
                token.ThrowIfCancellationRequested();
                var path = Path.Combine(cache, p.sha256 + ".zip");
                if (Reuse(path, p.bytes, p.sha256))
                {
                    meter.Add(p.bytes);
                    continue;
                }
                var pending = new Pending { Pack = p, Zip = path, Remaining = p.parts.Length };
                for (int i = 0; i < p.parts.Length; i++) queue.Add((pending, i));
            }
            meter.Add(0, true);

            // One queue across packages, not four connections per package. Preserve the real first
            // failure while interrupting reads in the other workers.
            int next = -1;
            Exception first = null;
            var assembling = new object();
            void Worker()
            {
                try
                {
                    while (!token.IsCancellationRequested)
                    {
                        int j = Interlocked.Increment(ref next);
                        if (j >= queue.Count) return;
                        var item = queue[j];
                        Fetch(item.file, item.index, meter, token);
                        if (Interlocked.Decrement(ref item.file.Remaining) == 0)
                        {
                            lock (assembling) Finish(item.file, token);
                        }
                    }
                }
                catch (Exception error)
                {
                    if (Interlocked.CompareExchange(ref first, error, null) == null) stop.Cancel();
                }
            }
            var pool = new Task[Math.Min(4, queue.Count)];
            for (int i = 0; i < pool.Length; i++) pool[i] = Task.Run(Worker);
            await Task.WhenAll(pool).ConfigureAwait(false);
            if (first != null) ExceptionDispatchInfo.Capture(first).Throw();
            token.ThrowIfCancellationRequested();
            meter.Add(0, true);
        }

        // The launcher owns this cache. Never follow a reparse point or write over existing bytes;
        // even a hard-linked invalid entry is removed by name and replaced with a new file.
        private static bool Exists(string path)
        {
            FileAttributes attrs;
            try { attrs = File.GetAttributes(path); }
            catch (FileNotFoundException) { return false; }
            if ((attrs & (FileAttributes.ReparsePoint | FileAttributes.Directory)) != 0)
                throw new IOException("缓存中存在异常链接或目录，已停止更新。");
            return true;
        }

        private static bool Reuse(string path, long size, string digest)
        {
            if (!Exists(path)) return false;
            if (new FileInfo(path).Length == size && Digests.FileHash(path) == digest) return true;
            File.Delete(path);
            return false;
        }

        private void Fetch(Pending file, int i, Meter meter, CancellationToken token)
        {
            var p = file.Pack;
            string path = file.Part(i);
            int length = file.Size(i);
            if (Reuse(path, length, p.parts[i]))
            {
                meter.Add(length);
                return;
            }
            var data = Pull(root + "blobs/sha256:" + p.sha256, length, token, offset: (long)i * PartSize,
                total: p.bytes, progress: n => meter.Add(n), digest: p.parts[i]);
            using (var output = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                output.Write(data, 0, data.Length);
        }

        // If interrupted before publication, only hash-checked parts count as progress next time.
        // Assemble at most one package at a time to keep additional disk space bounded.
        private static void Finish(Pending file, CancellationToken token)
        {
            token.ThrowIfCancellationRequested();
            int count = file.Pack.parts.Length;
            if (count == 1)
            {
                File.Move(file.Part(0), file.Zip);
                return;
            }
            var joined = file.Zip + ".joining";
            if (Exists(joined)) File.Delete(joined);
            using (var output = new FileStream(joined, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                for (int i = 0; i < count; i++)
                {
                    token.ThrowIfCancellationRequested();
                    var path = file.Part(i);
                    if (!Exists(path)) throw new IOException("已下载的分片不见了，请重试。");
                    using (var input = File.OpenRead(path)) input.CopyTo(output, 131072);
                }
            }
            if (!Reuse(joined, file.Pack.bytes, file.Pack.sha256))
                throw new InvalidDataException("更新包合并校验失败，原版保持不变。");
            File.Move(joined, file.Zip);
            for (int i = 0; i < count; i++) File.Delete(file.Part(i));
        }
    }
}
