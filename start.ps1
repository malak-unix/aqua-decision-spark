$env:JAVA_HOME = "$env:USERPROFILE\Java21\jdk-21.0.13.1+2"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

Remove-Item Env:SPARK_HOME -ErrorAction SilentlyContinue

Set-Location $PSScriptRoot

. .\.venv\Scripts\Activate.ps1

$env:PYSPARK_PYTHON = "$PSScriptRoot\.venv\Scripts\python.exe"

Write-Host "AquaDecision environment ready!" -ForegroundColor Green

python --version
java -version
