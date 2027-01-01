$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$csc="$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
$wpf=Join-Path (Split-Path $csc) WPF
foreach($file in "Scene","Scene40","Listen40"){
  if($file -eq 'Listen40'){
    $reference=(Get-ChildItem "$env:WINDIR\Microsoft.NET\assembly\GAC_MSIL\System.Speech" -Recurse -Filter System.Speech.dll |Select-Object -First 1).FullName
  }else{
    $reference="$wpf\UIAutomationClient.dll,$wpf\UIAutomationTypes.dll,$wpf\WindowsBase.dll"
  }
  & $csc /nologo /codepage:65001 /optimize+ "/r:$reference" "$file.cs"
  if($LASTEXITCODE){throw $file}
}
& $csc /nologo /codepage:65001 /target:winexe /platform:x64 /optimize+ /r:System.IO.Compression.dll,System.IO.Compression.FileSystem.dll,Microsoft.CSharp.dll Setup.cs
if($LASTEXITCODE){throw "Setup"}
