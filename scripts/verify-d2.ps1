# Verify D2 from a fresh clone of the current commit, on a throwaway database.
# Usage, from the repository root:   powershell -ExecutionPolicy Bypass -File scripts\verify-d2.ps1
# Stop your normal stack first (docker compose stop) because port 8000 is shared.
$ErrorActionPreference = "Stop"

function Step($name, [scriptblock]$command) {
    Write-Host "`n=== $name ===" -ForegroundColor Cyan
    & $command
    if ($LASTEXITCODE -ne 0) { throw "FAILED: $name (exit code $LASTEXITCODE)" }
}

$source = (git rev-parse --show-toplevel)
if ($LASTEXITCODE -ne 0) { throw "Run this inside the repository." }
if (git -C $source status --porcelain) { throw "Commit your changes first. A clone only contains commits." }

$stamp = Get-Date -Format "yyyyMMddHHmmss"
$project = "pq-verify-$stamp"
$work = Join-Path ([IO.Path]::GetTempPath()) $project
Step "Fresh clone" { git clone --quiet $source $work }
Push-Location $work
try {
    Step "Build and start" { docker compose -p $project up -d --build }

    Write-Host "`n=== Wait for the web page ===" -ForegroundColor Cyan
    $ready = $false
    foreach ($try in 1..90) {
        try {
            $page = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:8000/accounts/register/"
            if ($page.StatusCode -eq 200) { $ready = $true; break }
        } catch { Start-Sleep -Seconds 2 }
    }
    if (-not $ready) { docker compose -p $project logs web; throw "FAILED: web did not start" }

    $manage = @("compose", "-p", $project, "exec", "-T", "web", "python", "manage.py")
    Step "System check" { docker @manage check }
    Step "Migrations are complete" { docker @manage makemigrations --check --dry-run }
    Step "All tests" { docker @manage test }

    Step "Create teacher" { docker @manage create_teacher verify-teacher }
    $ids = "from courses.models import Question; print(list(Question.objects.filter(lesson__course__title='Python Fundamentals').order_by('id').values_list('id', flat=True)))"
    Step "First import" { docker @manage import_course_1 --teacher verify-teacher }
    $first = (docker @manage shell -c $ids) -join ""
    Step "Repeat import" { docker @manage import_course_1 --teacher verify-teacher }
    Step "Publish" { docker @manage import_course_1 --teacher verify-teacher --publish }
    Step "Repeat publish" { docker @manage import_course_1 --teacher verify-teacher --publish }
    $last = (docker @manage shell -c $ids) -join ""
    $count = ($first -split ",").Count
    if ($count -ne 31) { throw "FAILED: expected 31 exercises, found $count" }
    if ($first -ne $last) { throw "FAILED: exercise IDs changed between imports" }

    Write-Host "`nPASSED: fresh clone, tests and repeat import ($count exercises, same IDs)." -ForegroundColor Green
    Write-Host "Commit: $(git rev-parse HEAD)"
} finally {
    # Removes only the temporary project created above, including its own database volume.
    docker compose -p $project down -v
    Pop-Location
    Write-Host "Temporary clone left at $work"
}
