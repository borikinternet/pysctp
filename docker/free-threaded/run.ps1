param(
    [switch]$Regular
)

$repo = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$mode = if ($Regular) { "regular" } else { "free-threaded" }
$freeThreaded = if ($Regular) { "0" } else { "1" }
$image = "pysctp-dt-1-002:$mode"
$artifactDir = Join-Path $repo "artifacts\$mode"

New-Item -ItemType Directory -Force -Path $artifactDir | Out-Null
docker build --file (Join-Path $repo "docker\free-threaded\Dockerfile") --build-arg FREE_THREADED=$freeThreaded --tag $image $repo
docker run --rm --env FREE_THREADED=$freeThreaded --volume "${artifactDir}:/artifacts" $image
