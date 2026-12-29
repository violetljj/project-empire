using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Security.Cryptography;
using System.Text.RegularExpressions;

namespace Empire.Update
{
    internal static class Json
    {
        private static DataContractJsonSerializer For<T>() =>
            new DataContractJsonSerializer(typeof(T), new DataContractJsonSerializerSettings {
                MaxItemsInObjectGraph = 500000, UseSimpleDictionaryFormat = true
            });
        internal static T Read<T>(byte[] bytes)
        {
            using (var stream = new MemoryStream(bytes, false))
                return (T)For<T>().ReadObject(stream);
        }
        internal static byte[] Write<T>(T value)
        {
            using (var stream = new MemoryStream())
            {
                For<T>().WriteObject(stream, value);
                return stream.ToArray();
            }
        }
    }

    internal static class Digests
    {
        private static string Hex(byte[] data) => BitConverter.ToString(data).Replace("-", "").ToLowerInvariant();
        public static string Hash(byte[] data)
        {
            using (var sha = SHA256.Create()) return Hex(sha.ComputeHash(data));
        }
        public static string FileHash(string path)
        {
            using (var stream = File.OpenRead(path))
            using (var sha = SHA256.Create()) return Hex(sha.ComputeHash(stream));
        }
    }

    [DataContract]
    internal sealed class PayloadFile
    {
        [DataMember] public string path { get; set; }
        [DataMember] public string sha256 { get; set; }
        [DataMember] public long bytes { get; set; }
    }

    [DataContract]
    internal sealed class Pack
    {
        [DataMember] public string sha256 { get; set; }
        [DataMember] public long bytes { get; set; }
        [DataMember] public string[] parts { get; set; }
        [DataMember] public PayloadFile[] files { get; set; }
    }

    [DataContract]
    internal sealed class Release
    {
        [DataContract]
        private sealed class Envelope
        {
            [DataMember] public string payload { get; set; }
            [DataMember] public string signature { get; set; }
        }

        [DataMember] public int schema { get; set; }
        [DataMember] public string product { get; set; }
        [DataMember] public int serial { get; set; }
        [DataMember] public string version { get; set; }
        [DataMember] public string notes { get; set; }
        [DataMember] public Pack[] packs { get; set; }
        internal byte[] Signed;
        internal string Id;
        internal IEnumerable<PayloadFile> Files => packs.SelectMany(p => p.files);
        internal const string Exe = "empire-client.exe";
        private static readonly Regex Digest = new Regex(@"\A[a-f0-9]{64}\z");
        private static readonly Regex Device = new Regex(
            @"\A(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³]|CONIN\$|CONOUT\$) *(?:\.|\z)",
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

        public static Release Open(byte[] bytes, byte[] key)
        {
            if (bytes.Length > 16 * 1024 * 1024 || key.Length != 65 || key[0] != 4)
                throw new InvalidDataException("发布凭据格式不正确。");
            var env = Json.Read<Envelope>(bytes);
            if (env?.payload == null || env.signature == null) throw new InvalidDataException("缺少版本签名。");
            byte[] payload = Convert.FromBase64String(env.payload), sig = Convert.FromBase64String(env.signature);
            // ECDSA P-256 public point: X9.62 uncompressed -> Windows BCRYPT_ECCPUBLIC_BLOB.
            byte[] blob = { 0x45, 0x43, 0x53, 0x31, 32, 0, 0, 0 };
            Array.Resize(ref blob, 72);
            Buffer.BlockCopy(key, 1, blob, 8, 64);
            using (var pub = CngKey.Import(blob, CngKeyBlobFormat.EccPublicBlob))
            using (var ecdsa = new ECDsaCng(pub) { HashAlgorithm = CngAlgorithm.Sha256 })
                if (sig.Length != 64 || !ecdsa.VerifyData(payload, sig))
                    throw new InvalidDataException("版本签名不匹配，已拒绝安装。");
            var data = Json.Read<Release>(payload);
            if (data == null) throw new InvalidDataException("版本清单为空。");
            data.Signed = bytes;
            data.Id = Digests.Hash(payload);
            data.Validate();
            return data;
        }

        private void Validate()
        {
            if (schema != 1 || product != "project-empire-win64" || serial < 1 ||
                !Regex.IsMatch(version ?? "", @"\A[0-9A-Za-z][0-9A-Za-z.+_-]{0,47}\z") ||
                notes == null || notes.Length > 800 || packs == null || packs.Length < 1 || packs.Length > 4096)
                throw new InvalidDataException("这份更新不适用于当前启动器。");
            var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            var packsSeen = new HashSet<string>();
            const int block = 8388608;
            foreach (var pack in packs)
            {
                if (pack == null || !Digest.IsMatch(pack.sha256 ?? "") || !packsSeen.Add(pack.sha256) ||
                    pack.bytes < 1 || pack.bytes > 32L << 30 || pack.parts == null ||
                    pack.parts.Length != (pack.bytes + block - 1) / block ||
                    pack.parts.Any(p => !Digest.IsMatch(p ?? "")) || pack.files == null || pack.files.Length < 1)
                    throw new InvalidDataException("更新分块信息不完整。");
                foreach (var file in pack.files)
                {
                    if (file == null || file.bytes < 0 || file.bytes > 32L << 30 ||
                        !Digest.IsMatch(file.sha256 ?? "") || !ValidPath(file.path) || !names.Add(file.path))
                        throw new InvalidDataException("安装文件名或指纹无效。");
                }
            }
            if (!names.Contains(Exe) || !names.Contains("support/version.json") ||
                !names.Contains("support/inventory.json") || Files.Sum(f => f.bytes) > 128L << 30)
                throw new InvalidDataException("请使用完整的 Windows 便携版。");
        }

        private static bool ValidPath(string name) =>
            !string.IsNullOrEmpty(name) && name.Length <= 400 && !name.Contains("\\") &&
            name.Split('/').All(p => p.Length > 0 && p.Length <= 255 &&
                !p.EndsWith(".", StringComparison.Ordinal) && !p.EndsWith(" ", StringComparison.Ordinal) &&
                p.IndexOfAny(Path.GetInvalidFileNameChars()) < 0 && !Device.IsMatch(p));
    }
}
