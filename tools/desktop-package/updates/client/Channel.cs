using System;
using System.IO;
using System.Reflection;
using System.Runtime.Serialization;
using System.Threading;
using System.Threading.Tasks;

namespace Empire.Update
{
    // Choose local layout vs CNB at build time, never from an unsigned network redirect.
    internal sealed class Channel : IDisposable
    {
        private readonly string layout;
        private readonly Transfer remote;
        internal readonly byte[] Key;
        internal readonly string Repo;

        [DataContract] private sealed class Layout
        {
            [DataMember] public Descriptor[] layers { get; set; }
        }
        [DataContract] private sealed class Descriptor
        {
            [DataMember] public string digest { get; set; }
        }

        internal static byte[] Resource(string name)
        {
            using (var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
            using (var bytes = new MemoryStream())
            {
                s.CopyTo(bytes);
                return bytes.ToArray();
            }
        }

        public Channel(string testOrigin = null)
        {
            Key = Resource("publisher.pub");
            Repo = System.Text.Encoding.UTF8.GetString(Resource("channel.txt")).Trim();
            if (Repo == "local")
                layout = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "channel");
            else remote = new Transfer(Repo, testOrigin);
        }

        private string Blob(string sha) => Path.Combine(layout, "blobs", "sha256", sha);

        public async Task<Release> Check(CancellationToken token)
        {
            byte[] envelope;
            if (layout == null) envelope = await remote.ReadEnvelopeAsync(token).ConfigureAwait(false);
            else
            {
                string path = Path.Combine(layout, "stable.json");
                if (!File.Exists(path))
                    throw new IOException("未找到本地发行包，请把启动器与 channel 文件夹放在一起。");
                var image = Json.Read<Layout>(File.ReadAllBytes(path));
                var digest = image.layers[0].digest;
                if (!System.Text.RegularExpressions.Regex.IsMatch(digest, @"\Asha256:[a-f0-9]{64}\z"))
                    throw new InvalidDataException("本地发行清单不正确。");
                string blob = Blob(digest.Substring(7));
                if (new FileInfo(blob).Length > 16 * 1024 * 1024) throw new InvalidDataException();
                envelope = File.ReadAllBytes(blob);
                if ("sha256:" + Digests.Hash(envelope) != digest) throw new InvalidDataException("本地清单损坏。");
            }
            return Release.Open(envelope, Key);
        }

        public Task Fetch(Pack[] packs, string cache, Action<long, long> progress, CancellationToken token)
        {
            if (remote != null) return remote.DownloadAsync(packs, cache, progress, token);
            long total = 0, done = 0;
            foreach (var p in packs) total += p.bytes;
            foreach (var p in packs)
            {
                token.ThrowIfCancellationRequested();
                var target = Path.Combine(cache, p.sha256 + ".zip");
                if (File.Exists(target)) { Disk.Plain(target); File.Delete(target); }
                File.Copy(Blob(p.sha256), target);
                done += p.bytes;
                progress?.Invoke(done, total);
            }
            return Task.CompletedTask;
        }

        public void Dispose() => remote?.Dispose();
    }
}
