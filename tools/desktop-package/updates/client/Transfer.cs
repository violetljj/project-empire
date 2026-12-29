using System;
using System.Globalization;
using System.IO;
using System.Net;
using System.Net.Cache;
using System.Runtime.Serialization;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

namespace Empire.Update
{
    internal sealed class Unpublished : IOException
    {
        internal Unpublished() : base("这个频道还没有发布试玩版本。") { }
    }

    // Anonymous OCI pull only. Neither a registry challenge nor a manifest can select a new host.
    internal sealed partial class Transfer : IDisposable
    {
        private const int PartSize = 8 * 1024 * 1024;
        private const int IndexLimit = 16 * 1024 * 1024;
        private const string ManifestType = "application/vnd.oci.image.manifest.v1+json";
        private readonly string root, tokenUri;
        private readonly object auth = new object();
        private readonly CancellationTokenSource lifetime = new CancellationTokenSource();
        private string bearer;

        [DataContract]
        private sealed class Access
        {
            [DataMember] public string token { get; set; }
            [DataMember] public string access_token { get; set; }
        }

        [DataContract]
        private sealed class Manifest
        {
            [DataMember] public int schemaVersion { get; set; }
            [DataMember] public Layer[] layers { get; set; }
        }

        [DataContract]
        private sealed class Layer
        {
            [DataMember] public string digest { get; set; }
            [DataMember] public long size { get; set; }
            [DataMember] public string mediaType { get; set; }
        }

        public Transfer(string repo, string testOrigin = null)
        {
            if (repo == null || repo.Length > 255 ||
                !Regex.IsMatch(repo, @"\A[a-z0-9][a-z0-9._-]*(?:/[a-z0-9][a-z0-9._-]*)+\z"))
                throw new ArgumentException("发布仓库地址无效。");
            var origin = "https://oci.cnb.cool";
            if (testOrigin != null)
            {
#if TESTING
                if (!Regex.IsMatch(testOrigin, @"\Ahttp://127\.0\.0\.1:[0-9]{1,5}/?\z"))
                    throw new ArgumentException("测试仅允许本机。");
                origin = testOrigin.TrimEnd('/');
#else
                throw new ArgumentException("不支持自定义下载地址。");
#endif
            }
            root = origin + "/v2/" + repo + "/";
            tokenUri = origin + "/service/token?service=cnb-registry&scope=" +
                Uri.EscapeDataString("repository:" + repo + ":pull");
            // The standalone .NET Framework executable may inherit legacy TLS defaults.
            if (ServicePointManager.SecurityProtocol != SecurityProtocolType.SystemDefault)
                ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
        }

        public void Dispose()
        {
            lifetime.Cancel();
            lifetime.Dispose();
        }

        private static bool IsDigest(string value) =>
            value != null && Regex.IsMatch(value, @"\A[0-9a-f]{64}\z");

        public async Task<byte[]> ReadEnvelopeAsync(CancellationToken token)
        {
            using (var stop = CancellationTokenSource.CreateLinkedTokenSource(token, lifetime.Token))
            {
                try
                {
                    return await Task.Run(() => ReadEnvelope(stop.Token), stop.Token).ConfigureAwait(false);
                }
                catch (Exception) when (stop.IsCancellationRequested)
                {
                    // Abort() can close the response stream while Read is in progress.
                    throw new OperationCanceledException(stop.Token);
                }
            }
        }

        private byte[] ReadEnvelope(CancellationToken token)
        {
            var raw = Pull(root + "manifests/stable", 4 * 1024 * 1024, token, manifest: true);
            var image = Json.Read<Manifest>(raw);
            var entry = image?.layers != null && image.layers.Length > 0 ? image.layers[0] : null;
            if (image?.schemaVersion != 2 || entry?.mediaType != "application/octet-stream" ||
                entry.size <= 0 || entry.size > IndexLimit || entry.digest == null ||
                !entry.digest.StartsWith("sha256:", StringComparison.Ordinal) ||
                !IsDigest(entry.digest.Substring(7)))
                throw new InvalidDataException("发行清单格式不正确。");
            var data = Pull(root + "blobs/" + entry.digest, (int)entry.size, token);
            if (data.Length != entry.size || "sha256:" + Digests.Hash(data) != entry.digest)
                throw new InvalidDataException("发行清单校验失败，不会更新。");
            return data;
        }

#if TESTING
        internal Task<byte[]> ProbeAsync(string sha256, long bytes, CancellationToken token)
        {
            if (!IsDigest(sha256) || bytes < 1) throw new ArgumentException("请指定有效的制品。");
            return Task.Run(() => Pull(root + "blobs/sha256:" + sha256, (int)Math.Min(PartSize, bytes),
                token, offset: 0, total: bytes), token);
        }
#endif

        // Only refresh the failed token; other workers can reuse the new one after a simultaneous 401.
        private string Authorize(string rejected, CancellationToken token)
        {
            lock (auth)
            {
                token.ThrowIfCancellationRequested();
                if (bearer != null && !ReferenceEquals(bearer, rejected)) return bearer;
                var data = Request(tokenUri, null, 65536, token, false, 0, 0, null);
                var access = Json.Read<Access>(data);
                var value = access?.token ?? access?.access_token;
                if (string.IsNullOrWhiteSpace(value) || value.Length > 32768 ||
                    !Regex.IsMatch(value, @"\A[a-zA-Z0-9._~+/-]+=*\z"))
                    throw new InvalidDataException("更新服务未返回有效的匿名访问凭证。");
                bearer = value;
                return value;
            }
        }

        private byte[] Pull(string url, int limit, CancellationToken token, bool manifest = false,
            long offset = 0, long total = 0, Action<int> progress = null, string digest = null)
        {
            // Metadata should fail over to offline play quickly; a failed part gets two more attempts.
            int retries = total == 0 ? 1 : 2;
            string rejected = null;
            for (int retry = 0; ; )
            {
                token.ThrowIfCancellationRequested();
                int counted = 0;
                string credential = null;
                try
                {
                    credential = Authorize(rejected, token);
                    var data = Request(url, credential, limit, token, manifest, offset, total,
                        n => { counted += n; progress?.Invoke(n); });
                    if (digest != null && Digests.Hash(data) != digest)
                        throw new IOException("下载分片校验失败。");
                    return data;
                }
                catch (Exception e) when (e is WebException || e is IOException)
                {
                    if (counted > 0) progress?.Invoke(-counted);
                    var response = (e as WebException)?.Response as HttpWebResponse;
                    int status = (int?)response?.StatusCode ?? 0;
                    response?.Dispose();
                    token.ThrowIfCancellationRequested();
                    if (status == 401 && rejected == null && credential != null)
                    {
                        rejected = credential;
                        continue;
                    }
                    if (status == 401 || status == 403)
                        throw new IOException("未开放下载，请联系发布者检查仓库的公开权限。");
                    if (status == 404 && manifest) throw new Unpublished();
                    if (status == 404)
                        throw new IOException("没有找到已发布的游戏或更新文件。");
                    if (status == 429)
                        throw new IOException("更新服务繁忙，请稍后重试。");
                    if (++retry > retries || (status >= 400 && status < 500 && status != 408))
                    {
                        if (status > 0) throw new IOException($"更新服务暂时不可用（HTTP {status}）。");
                        if (e is IOException) throw;
                        throw new IOException("无法连接到更新服务，请检查网络后重试。");
                    }
                    if (token.WaitHandle.WaitOne(400 * retry)) token.ThrowIfCancellationRequested();
                }
            }
        }

        private static byte[] Request(string url, string credential, int limit, CancellationToken token,
            bool manifest, long offset, long total, Action<int> progress)
        {
            var request = (HttpWebRequest)WebRequest.Create(url);
            request.Method = "GET";
            request.AllowAutoRedirect = false;
            request.UseDefaultCredentials = false;
            request.Proxy = null;
            request.CachePolicy = new RequestCachePolicy(RequestCacheLevel.BypassCache);
            request.ServicePoint.ConnectionLimit = 4;
            request.Timeout = request.ReadWriteTimeout = total == 0 ? 6000 : 15000;
            request.Accept = manifest ? ManifestType : "*/*";
            request.Headers[HttpRequestHeader.AcceptEncoding] = "identity";
            if (credential != null) request.Headers[HttpRequestHeader.Authorization] = "Bearer " + credential;
            if (total > 0) request.AddRange(offset, offset + limit - 1);
            token.ThrowIfCancellationRequested();
            using (token.Register(request.Abort))
            using (var response = (HttpWebResponse)request.GetResponse())
            {
                if (total > 0)
                {
                    var range = string.Format(CultureInfo.InvariantCulture,
                        "bytes {0}-{1}/{2}", offset, offset + limit - 1, total);
                    if (response.StatusCode != HttpStatusCode.PartialContent ||
                        response.Headers[HttpResponseHeader.ContentRange] != range ||
                        (response.ContentLength >= 0 && response.ContentLength != limit))
                        throw new InvalidDataException("下载服务返回的文件范围不正确。");
                }
                else if (response.StatusCode != HttpStatusCode.OK || response.ContentLength > limit)
                    throw new InvalidDataException("更新服务返回的清单不正确。");

                int length = response.ContentLength >= 0 ? (int)response.ContentLength : limit;
                var data = new byte[length];
                using (var input = response.GetResponseStream())
                {
                    int position = 0;
                    while (position < length)
                    {
                        token.ThrowIfCancellationRequested();
                        int read = input.Read(data, position, Math.Min(length - position, 65536));
                        if (read == 0) break;
                        position += read;
                        progress?.Invoke(read);
                    }
                    if (position != length && (total > 0 || response.ContentLength >= 0))
                        throw new IOException("下载中断，已完成的分片会保留。");
                    if (response.ContentLength < 0 && position == length && input.ReadByte() != -1)
                        throw new InvalidDataException("下载内容超出了声明的长度。");
                    if (position != length) Array.Resize(ref data, position);
                    return data;
                }
            }
        }
    }
}
