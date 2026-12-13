Set-Location $PSScriptRoot
$jdk = Get-ChildItem "$env:USERPROFILE\Java21" -Directory -Filter 'jdk-21*' -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1
if ($jdk) {
    $env:JAVA_HOME = $jdk.FullName
    $env:Path = "$env:JAVA_HOME\bin;$env:Path"
}
Remove-Item Env:SPARK_HOME -ErrorAction SilentlyContinue
. .\.venv\Scripts\Activate.ps1
$env:PYSPARK_PYTHON = "$PSScriptRoot\.venv\Scripts\python.exe"
python --version
java -version
