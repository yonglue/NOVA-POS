# Send raw ESC/POS bytes to a Windows print queue.
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File raw-print.ps1 -PrinterName "POS-80" -FilePath "C:\tmp\ticket.bin"
param(
    [Parameter(Mandatory = $true)][string]$PrinterName,
    [Parameter(Mandatory = $true)][string]$FilePath
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $FilePath)) {
    throw "File not found: $FilePath"
}

$source = @"
using System;
using System.IO;
using System.Runtime.InteropServices;

public class TosRawPrinter {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public class DOCINFOA {
        [MarshalAs(UnmanagedType.LPWStr)] public string pDocName;
        [MarshalAs(UnmanagedType.LPWStr)] public string pOutputFile;
        [MarshalAs(UnmanagedType.LPWStr)] public string pDatatype;
    }

    [DllImport("winspool.drv", EntryPoint = "OpenPrinterW", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern bool OpenPrinter(string src, out IntPtr hPrinter, IntPtr pd);

    [DllImport("winspool.drv", EntryPoint = "ClosePrinter", SetLastError = true)]
    public static extern bool ClosePrinter(IntPtr hPrinter);

    [DllImport("winspool.drv", EntryPoint = "StartDocPrinterW", SetLastError = true, CharSet = CharSet.Unicode)]
    public static extern bool StartDocPrinter(IntPtr hPrinter, int level, [In, MarshalAs(UnmanagedType.LPStruct)] DOCINFOA di);

    [DllImport("winspool.drv", EntryPoint = "EndDocPrinter", SetLastError = true)]
    public static extern bool EndDocPrinter(IntPtr hPrinter);

    [DllImport("winspool.drv", EntryPoint = "StartPagePrinter", SetLastError = true)]
    public static extern bool StartPagePrinter(IntPtr hPrinter);

    [DllImport("winspool.drv", EntryPoint = "EndPagePrinter", SetLastError = true)]
    public static extern bool EndPagePrinter(IntPtr hPrinter);

    [DllImport("winspool.drv", EntryPoint = "WritePrinter", SetLastError = true)]
    public static extern bool WritePrinter(IntPtr hPrinter, IntPtr pBytes, int dwCount, out int dwWritten);

    public static bool SendFile(string printerName, string filePath) {
        byte[] bytes = File.ReadAllBytes(filePath);
        IntPtr hPrinter = IntPtr.Zero;
        if (!OpenPrinter(printerName, out hPrinter, IntPtr.Zero)) {
            throw new Exception("OpenPrinter failed for " + printerName + " (error " + Marshal.GetLastWin32Error() + ")");
        }
        IntPtr pBytes = IntPtr.Zero;
        try {
            DOCINFOA di = new DOCINFOA();
            di.pDocName = "NOVA POS Ticket";
            di.pDatatype = "RAW";
            if (!StartDocPrinter(hPrinter, 1, di)) {
                throw new Exception("StartDocPrinter failed (error " + Marshal.GetLastWin32Error() + ")");
            }
            try {
                if (!StartPagePrinter(hPrinter)) {
                    throw new Exception("StartPagePrinter failed (error " + Marshal.GetLastWin32Error() + ")");
                }
                pBytes = Marshal.AllocCoTaskMem(bytes.Length);
                Marshal.Copy(bytes, 0, pBytes, bytes.Length);
                int written = 0;
                bool ok = WritePrinter(hPrinter, pBytes, bytes.Length, out written);
                EndPagePrinter(hPrinter);
                if (!ok || written != bytes.Length) {
                    throw new Exception("WritePrinter failed (error " + Marshal.GetLastWin32Error() + ", written " + written + "/" + bytes.Length + ")");
                }
            } finally {
                EndDocPrinter(hPrinter);
            }
        } finally {
            if (pBytes != IntPtr.Zero) Marshal.FreeCoTaskMem(pBytes);
            ClosePrinter(hPrinter);
        }
        return true;
    }
}
"@

Add-Type -TypeDefinition $source -Language CSharp
[TosRawPrinter]::SendFile($PrinterName, $FilePath) | Out-Null
Write-Output "OK"
