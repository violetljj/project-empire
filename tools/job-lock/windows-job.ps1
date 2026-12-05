[CmdletBinding(DefaultParameterSetName = 'Run')]
param(
    [Parameter(Mandatory = $true, Position = 0, ParameterSetName = 'Run')][string] $ControlPipe,
    [Parameter(Mandatory = $true, ParameterSetName = 'Build')][string] $OutputAssembly
)

$ErrorActionPreference = 'Stop'

$source = @'
using System;
using System.ComponentModel;
using System.IO;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;

public static class EmpireJob
{
    [StructLayout(LayoutKind.Sequential)]
    struct BasicLimits
    {
        public long ProcessTime, JobTime;
        public uint Flags;
        public UIntPtr MinimumWorkingSet, MaximumWorkingSet;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass, SchedulingClass;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct ExtendedLimits
    {
        public BasicLimits Basic;
        public ulong Reads, Writes, OtherOps, ReadBytes, WriteBytes, OtherBytes;
        public UIntPtr ProcessMemory, JobMemory, PeakProcessMemory, PeakJobMemory;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct Accounting
    {
        public long UserTime, KernelTime, PeriodUserTime, PeriodKernelTime;
        public uint PageFaults, TotalProcesses, ActiveProcesses, TerminatedProcesses;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Startup
    {
        public int Size;
        public string Reserved, Desktop, Title;
        public int X, Y, Width, Height, Columns, Rows, Fill, Flags;
        public short ShowWindow, ReservedBytes;
        public IntPtr ReservedPointer, Input, Output, Error;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct ProcessInfo
    {
        public IntPtr Process, Thread;
        public uint ProcessId, ThreadId;
    }

    [DllImport("kernel32", SetLastError = true)]
    static extern IntPtr CreateJobObject(IntPtr security, IntPtr name);
    [DllImport("kernel32", SetLastError = true)]
    static extern bool SetInformationJobObject(IntPtr job, int type, ref ExtendedLimits limits, int size);
    [DllImport("kernel32", SetLastError = true)]
    static extern bool QueryInformationJobObject(IntPtr job, int type, out Accounting info, int size, IntPtr returned);
    [DllImport("kernel32", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool CreateProcess(string application, StringBuilder command, IntPtr pSecurity, IntPtr tSecurity,
        bool inheritHandles, uint flags, IntPtr environment, string cwd, ref Startup startup, out ProcessInfo process);
    [DllImport("kernel32", SetLastError = true)]
    static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
    [DllImport("kernel32", SetLastError = true)]
    static extern uint ResumeThread(IntPtr thread);
    [DllImport("kernel32", SetLastError = true)]
    static extern uint WaitForSingleObject(IntPtr handle, uint milliseconds);
    [DllImport("kernel32", SetLastError = true)]
    static extern bool GetExitCodeProcess(IntPtr process, out uint code);
    [DllImport("kernel32", SetLastError = true)]
    static extern bool TerminateProcess(IntPtr process, uint code);
    [DllImport("kernel32", SetLastError = true)]
    static extern bool TerminateJobObject(IntPtr job, uint code);
    [DllImport("kernel32", SetLastError = true)]
    static extern bool CloseHandle(IntPtr handle);
    [DllImport("kernel32")]
    static extern IntPtr GetStdHandle(int which);

    static void Require(bool success)
    {
        if (!success) throw new Win32Exception(Marshal.GetLastWin32Error());
    }

    static void SetKillOnClose(IntPtr job, bool enabled)
    {
        var limits = new ExtendedLimits();
        limits.Basic.Flags = enabled ? 0x2000u : 0u; // JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        Require(SetInformationJobObject(job, 9, ref limits, Marshal.SizeOf(limits)));
    }

    static void StopJob(IntPtr job, uint code)
    {
        Require(TerminateJobObject(job, code));
        Accounting usage;
        do
        {
            Require(QueryInformationJobObject(job, 1, out usage, Marshal.SizeOf(typeof(Accounting)), IntPtr.Zero));
            if (usage.ActiveProcesses != 0) Thread.Sleep(15);
        } while (usage.ActiveProcesses != 0);
    }

    public static int Main(string[] args)
    {
        try
        {
            string command = Environment.GetEnvironmentVariable("EMPIRE_JOB_LOCK_COMMAND_LINE");
            Environment.SetEnvironmentVariable("EMPIRE_JOB_LOCK_COMMAND_LINE", null);
            if (args.Length != 1 || String.IsNullOrEmpty(command))
                throw new ArgumentException("Expected a control pipe and EMPIRE_JOB_LOCK_COMMAND_LINE.");
            return Run(args[0], command);
        }
        catch (Exception error)
        {
            Console.Error.WriteLine("[job-lock] " + error);
            return 1;
        }
    }

    public static int Run(string pipe, string command)
    {
        using (var channel = new NamedPipeClientStream(".", pipe, PipeDirection.InOut))
        {
            channel.Connect(15000);
            var encoding = new UTF8Encoding(false);
            var reader = new StreamReader(channel, encoding, false, 256, true);
            if (reader.ReadLine() != "run") return 130;
            var report = new StreamWriter(channel, encoding, 256, true) { AutoFlush = true };

            IntPtr job = CreateJobObject(IntPtr.Zero, IntPtr.Zero);
            Require(job != IntPtr.Zero);
            try
            {
                SetKillOnClose(job, true);
                var startup = new Startup {
                    Size = Marshal.SizeOf(typeof(Startup)), Flags = 0x100, // STARTF_USESTDHANDLES
                    Input = GetStdHandle(-10), Output = GetStdHandle(-11), Error = GetStdHandle(-12),
                };
                ProcessInfo child;
                // Start suspended so the command cannot create any subprocess before it belongs to this job.
                Require(CreateProcess(null, new StringBuilder(command), IntPtr.Zero, IntPtr.Zero,
                    true, 0x4, IntPtr.Zero, null, ref startup, out child)); // CREATE_SUSPENDED
                try
                {
                    if (!AssignProcessToJobObject(job, child.Process))
                    {
                        var failure = new Win32Exception(Marshal.GetLastWin32Error());
                        TerminateProcess(child.Process, 1);
                        throw failure;
                    }
                    Require(ResumeThread(child.Thread) != uint.MaxValue);
                    report.WriteLine(child.ProcessId);

                    Task<string> stop = Task.Run(() => reader.ReadLine());
                    while (true)
                    {
                        uint result = WaitForSingleObject(child.Process, 30);
                        if (stop.IsCompleted)
                        {
                            StopJob(job, 130);
                            return 130;
                        }
                        if (result == 0)
                        {
                            uint code;
                            Require(GetExitCodeProcess(child.Process, out code));
                            // A successful launcher can leave a shared daemon such as sccache alive.
                            if (code == 0) SetKillOnClose(job, false);
                            else StopJob(job, code);
                            return unchecked((int) code);
                        }
                        Require(result == 258); // WAIT_TIMEOUT
                    }
                }
                finally
                {
                    CloseHandle(child.Thread);
                    CloseHandle(child.Process);
                }
            }
            finally { CloseHandle(job); }
        }
    }
}
'@

if ($PSCmdlet.ParameterSetName -eq 'Build') {
    Add-Type -TypeDefinition $source -OutputAssembly $OutputAssembly -OutputType ConsoleApplication
} else {
    Add-Type -TypeDefinition $source
    exit ([EmpireJob]::Main([string[]]@($ControlPipe)))
}
