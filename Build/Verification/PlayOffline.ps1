param([Parameter(Mandatory=$true)][string]$PackageDir,[Parameter(Mandatory=$true)][string]$SessionDir,[Parameter(Mandatory=$true)][string]$RoutesDir)
$ErrorActionPreference='Stop'
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Runtime.InteropServices;
using System.ComponentModel;

public static class RealmOffline {
    [StructLayout(LayoutKind.Sequential,CharSet=CharSet.Unicode)]
    struct STARTUP {
        public int cb;
        public string reserved,desktop,title;
        public int x,y,width,height,xChars,yChars,fill,flags;
        public short show,cbReserved;
        public IntPtr reserved2,input,output,error;
    }
    [StructLayout(LayoutKind.Sequential)] struct STARTUPX { public STARTUP startup; public IntPtr attrs; }
    [StructLayout(LayoutKind.Sequential)] struct CAPS { public IntPtr sid,list; public int count,reserved; }
    [StructLayout(LayoutKind.Sequential)] struct PROCESS { public IntPtr p,t; public uint pid,tid; }
    [DllImport("userenv",CharSet=CharSet.Unicode)] static extern int CreateAppContainerProfile(string name,string display,string description,IntPtr capabilities,int count,out IntPtr sid);
    [DllImport("userenv",CharSet=CharSet.Unicode)] public static extern int DeleteAppContainerProfile(string name);
    [DllImport("advapi32",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool ConvertSidToStringSid(IntPtr sid,out IntPtr text);
    [DllImport("advapi32")] static extern IntPtr FreeSid(IntPtr sid);
    [DllImport("kernel32")] static extern IntPtr LocalFree(IntPtr ptr);
    [DllImport("kernel32",SetLastError=true)] static extern bool InitializeProcThreadAttributeList(IntPtr list,int n,int flags,ref IntPtr size);
    [DllImport("kernel32",SetLastError=true)] static extern bool UpdateProcThreadAttribute(IntPtr list,uint flags,IntPtr attr,IntPtr val,IntPtr size,IntPtr previous,IntPtr returned);
    [DllImport("kernel32")] static extern void DeleteProcThreadAttributeList(IntPtr list);
    [DllImport("kernel32",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool CreateProcess(string app,StringBuilder args,IntPtr ps,IntPtr ts,bool inherit,uint flags,IntPtr env,string cwd,ref STARTUPX startup,out PROCESS process);
    [DllImport("kernel32")] static extern uint WaitForSingleObject(IntPtr handle,uint ms);
    [DllImport("kernel32")] static extern bool GetExitCodeProcess(IntPtr handle,out uint code);
    [DllImport("kernel32")] static extern bool TerminateProcess(IntPtr handle,uint code);
    [DllImport("kernel32")] static extern bool CloseHandle(IntPtr handle);
    [DllImport("advapi32",SetLastError=true)] static extern bool OpenProcessToken(IntPtr handle,uint desired,out IntPtr token);
    [DllImport("advapi32",SetLastError=true)] static extern bool GetTokenInformation(IntPtr token,int kind,IntPtr buffer,int length,out int required);
    static IntPtr sid;
    public static string Prepare(string name) {
        int status=CreateAppContainerProfile(name,name,"Offline game verification",IntPtr.Zero,0,out sid);
        if(status!=0)Marshal.ThrowExceptionForHR(status);
        IntPtr text;
        if(!ConvertSidToStringSid(sid,out text))throw new Win32Exception();
        string result=Marshal.PtrToStringUni(text);LocalFree(text);return result;
    }
    static int ReadTokenInt(IntPtr token,int kind) {
        int length=0;GetTokenInformation(token,kind,IntPtr.Zero,0,out length);
        IntPtr data=Marshal.AllocHGlobal(length);
        try {if(!GetTokenInformation(token,kind,data,length,out length))throw new Win32Exception();return Marshal.ReadInt32(data);}
        finally {Marshal.FreeHGlobal(data);}
    }
    public static uint Run(string app,string arguments,string cwd) {
        IntPtr length=IntPtr.Zero;InitializeProcThreadAttributeList(IntPtr.Zero,1,0,ref length);
        IntPtr attrs=Marshal.AllocHGlobal(length),caps=Marshal.AllocHGlobal(Marshal.SizeOf(typeof(CAPS)));
        try {
            if(!InitializeProcThreadAttributeList(attrs,1,0,ref length))throw new Win32Exception();
            Marshal.StructureToPtr(new CAPS{sid=sid},caps,false);
            if(!UpdateProcThreadAttribute(attrs,0,new IntPtr(0x00020009),caps,new IntPtr(Marshal.SizeOf(typeof(CAPS))),IntPtr.Zero,IntPtr.Zero))throw new Win32Exception();
            STARTUPX start=new STARTUPX{attrs=attrs};start.startup.cb=Marshal.SizeOf(typeof(STARTUPX));
            PROCESS child;
            var command=new StringBuilder("\""+app+"\" "+arguments);
            if(!CreateProcess(app,command,IntPtr.Zero,IntPtr.Zero,false,0x00080000,IntPtr.Zero,cwd,ref start,out child))throw new Win32Exception();
            try {
                IntPtr token;
                if(!OpenProcessToken(child.p,8,out token))throw new Win32Exception();
                try {
                    int sandbox=ReadTokenInt(token,29), capabilityCount=ReadTokenInt(token,30);
                    Console.WriteLine("Windows token: AppContainer="+sandbox+", granted capabilities="+capabilityCount);
                    if(sandbox!=1 || capabilityCount!=0)throw new Exception("Unexpected process token");
                } finally {CloseHandle(token);}
                if(WaitForSingleObject(child.p,160000)!=0){TerminateProcess(child.p,20);throw new TimeoutException();}
                uint code;GetExitCodeProcess(child.p,out code);return code;
            } finally {CloseHandle(child.t);CloseHandle(child.p);}
        } finally {DeleteProcThreadAttributeList(attrs);Marshal.FreeHGlobal(attrs);Marshal.FreeHGlobal(caps);}
    }
    public static void Release(string name){if(sid!=IntPtr.Zero){FreeSid(sid);sid=IntPtr.Zero;}DeleteAppContainerProfile(name);}
}
'@
$session=(New-Item -ItemType Directory -Force $SessionDir).FullName
$profile=Join-Path $session 'Profile'
$routes=Join-Path $session 'Routes'
New-Item -ItemType Directory -Path $profile,$routes -Force|Out-Null
$set=@('ReleaseStreet','ReleaseClimb','ReleaseCall')
foreach($r in $set){Copy-Item -LiteralPath (Join-Path $RoutesDir "$r.route") -Destination $routes}
Copy-Item -LiteralPath (Join-Path $RoutesDir 'NorthBridgeCrossing.inputs') -Destination $routes
$name='RealmShiftOfflineQA'+[Guid]::NewGuid().ToString('N')
$sid=[RealmOffline]::Prepare($name)
try {
    foreach($item in @(@($PackageDir,'RX'),@($routes,'RX'),@($profile,'M'))){
        $entry="*${sid}:(OI)(CI)($($item[1]))"
        & icacls $item[0] /grant $entry /T /Q |Out-Null
        if($LASTEXITCODE -ne 0){throw "Could not grant isolated process access to $($item[0])"}
    }
    $exe=Join-Path $PackageDir 'RealmShift\Binaries\Win64\RealmShift-Win64-Shipping.exe'
    foreach($r in $set){
        $routeFile=Join-Path $routes "$r.route"
        $argsText="-windowed -RenderOffscreen -AudioMixerRenderToNull -NoSplash -unattended -NoVSync -ResX=1280 -ResY=720 -ForceRes -usefixedtimestep -fps=60 -UserDir=`"$profile`" -RealmAcceptance=`"$routeFile`""
        $code=[RealmOffline]::Run($exe,$argsText,$PackageDir)
        $result=Join-Path $profile "Saved\Playtest\$r-result.txt"
        if(!(Test-Path -LiteralPath $result) -or (Get-Content -LiteralPath $result -Tail 1) -ne 'PASS'){throw "Process exited $code without a passing $r result"}
        "$r PASS in Windows AppContainer"
    }
} finally {[RealmOffline]::Release($name)}
